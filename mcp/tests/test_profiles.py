"""프로필: 스키마를 코드로 강제하고, 저장 → 새 대화에서 resolve → 값이 그대로인지 확인한다.

실제 사례: VPS clients/ 의 두 파일이 _example.yaml 스키마가 아니었다(에이전트가 저장할 때마다 키를 지어냄).
 A) 파일명 = 카카오 사용자 ID: name, channel, measurements.clothing_size(리스트), shipping.default_region,
    preferences.activities(리스트), avoid …
 B) client-20261112120539.yaml: name, channel, channel_user_id, shipping_address.city, preferences, shopping_rules …
B 는 resolve 에 실패했다. 아래 샘플은 키 구조만 같고 값은 가짜다.
"""
import yaml
import pytest

from shopping_tools import migrate_profiles, profiles, server

KAKAO_ID = "a1b2c3d4e5f6"
STANDARD_KEYS = set(profiles.empty_profile())

SAMPLE_A = {  # 파일 이름 = 카카오 user_id
    "client_id": "kakaoStemUserId123", "name": "어머니", "channel": "kakao",
    "measurements": {"clothing_size": ["55", "M"]}, "shipping": {"default_region": "경북 구미"},
    "preferences": {"activities": ["라인댄스"]}, "avoid": ["목 파인 옷"], "history": [], "updated_at": "2026-11-11",
}
SAMPLE_B = {
    "name": "엄마", "channel": "kakao", "channel_user_id": "kakaoUserB999",
    "shipping_address": {"city": "전주", "street": "가짜로 1"}, "preferences": {"likes": ["밝은 색"], "style": "여성스러운"},
    "shopping_rules": {"payment": "self", "budget": "3만원"}, "client_id": "client-20261112120539",
    "history": [{"at": "2026-11-12", "request": {"item": "생활한복"}}], "updated_at": "2026-11-12",
}


@pytest.fixture(autouse=True)
def tmp_clients(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "CLIENTS_DIR", tmp_path)
    return tmp_path


def _write(dirpath, name, data):
    (dirpath / name).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


# ---------- 왕복 ----------

def test_save_then_resolve_in_new_conversation_keeps_values(tmp_clients) -> None:
    saved = server.save_client_profile(
        "kakao", KAKAO_ID, display_name="어머니", top_size="55", bottom_size="M", shoe_size_mm="235",
        delivery_region="경북 구미", likes=["여성스러운 핏"], dislikes=["목 파인 옷"], notes=["라인댄스를 함"])
    assert saved["saved"] and saved["created"]
    # 파일 이름 규칙은 하나: <채널>-<sha256 앞 16자>.yaml, 원래 user_id 는 파일 이름에 없다
    assert [p.name for p in tmp_clients.glob("*.yaml")] == [f"{profiles.client_id_for('kakao', KAKAO_ID)}.yaml"]
    assert KAKAO_ID not in saved["client_id"]

    # 새 대화: 메시지 앞의 [channel=kakao user_id=...] 만 안다
    r = server.resolve_client("kakao", KAKAO_ID)
    assert r["found"] and r["client_id"] == saved["client_id"]
    p = r["profile"]
    assert p["display_name"] == "어머니"
    assert p["body"] == {"top_size": "55", "bottom_size": "M", "shoe_size_mm": "235", "height_cm": "", "notes": ""}
    assert p["delivery"]["region"] == "경북 구미"
    assert p["preferences"]["likes"] == ["여성스러운 핏"] and p["preferences"]["dislikes"] == ["목 파인 옷"]
    assert p["notes"] == ["라인댄스를 함"]
    assert set(p) == STANDARD_KEYS  # 지어낸 키가 없다


def test_saving_again_updates_same_file_without_erasing() -> None:
    server.save_client_profile("kakao", KAKAO_ID, display_name="어머니", dislikes=["목 파인 옷"])
    r = server.save_client_profile("kakao", KAKAO_ID, delivery_region="부산", dislikes=["야구모자"])
    assert r["created"] is False
    p = server.resolve_client("kakao", KAKAO_ID)["profile"]
    assert p["display_name"] == "어머니"                       # 빈 값은 기존 값을 지우지 않는다
    assert p["delivery"]["region"] == "부산"
    assert p["preferences"]["dislikes"] == ["목 파인 옷", "야구모자"]  # 목록은 합친다


def test_save_requires_channel_and_user_id() -> None:
    assert server.save_client_profile("", KAKAO_ID)["saved"] is False
    assert server.save_client_profile("kakao", " ")["saved"] is False
    assert server.save_client_profile("line", KAKAO_ID)["saved"] is False


def test_other_user_and_record_item() -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID, display_name="어머니")["client_id"]
    assert server.resolve_client("kakao", "someone-else")["found"] is False
    assert server.record_item(cid, "found", "쿠션")["recorded"] is True
    assert server.resolve_client("kakao", KAKAO_ID)["profile"]["items"][0]["name"] == "쿠션"
    assert not hasattr(server, "log_recommendation")   # 자유 형식 기록 도구는 없앴다


# ---------- 옛 형식 A, B ----------

def test_legacy_b_resolves_even_before_migration(tmp_clients) -> None:
    _write(tmp_clients, "client-20261112120539.yaml", SAMPLE_B)
    r = server.resolve_client("kakao", "kakaoUserB999")
    assert r["found"] and r["profile"]["display_name"] == "엄마" and r["profile"]["delivery"]["region"] == "전주"


def test_standardize_a_and_b_keeps_every_value() -> None:
    a, a_left = profiles.standardize(SAMPLE_A, "kakaoStemUserId123")
    assert a["display_name"] == "어머니" and a["body"]["top_size"] == "55, M"
    assert a["delivery"]["region"] == "경북 구미" and a["preferences"]["dislikes"] == ["목 파인 옷"]
    assert "preferences.activities: 라인댄스" in a["notes"] and a_left == ["preferences.activities"]
    assert not any(a["channels"].values())                   # A 는 파일 안에 user_id 가 없다

    b, _ = profiles.standardize(SAMPLE_B, "client-20261112120539")
    assert b["channels"]["kakao_user_id"] == "kakaoUserB999"
    assert b["preferences"]["likes"] == ["밝은 색"]
    assert "payment" not in b["shopping_rules"] and b["payment"]["by"] == ""   # 옛 기본값 self 는 옮기지 않는다
    assert {"shipping_address.street: 가짜로 1", "preferences.style: 여성스러운",
            "shopping_rules.budget: 3만원"} <= set(b["notes"])   # 표준 자리가 없는 값은 notes 로
    assert b["history"] == SAMPLE_B["history"]
    assert set(a) == set(b) == set(profiles.empty_profile())


def test_migration_dry_run_changes_nothing(tmp_clients, capsys) -> None:
    _write(tmp_clients, "client-20261112120539.yaml", SAMPLE_B)
    before = (tmp_clients / "client-20261112120539.yaml").read_text(encoding="utf-8")
    migrate_profiles.main(["--dir", str(tmp_clients)])
    assert (tmp_clients / "client-20261112120539.yaml").read_text(encoding="utf-8") == before
    assert not (tmp_clients / "_legacy").exists()
    out = capsys.readouterr().out
    assert "전주" not in out and "엄마" not in out and "kakaoUserB999" not in out  # 값은 출력하지 않는다


def test_migration_apply_moves_a_and_b_to_standard(tmp_clients, capsys) -> None:
    _write(tmp_clients, "kakaoStemUserId123.yaml", SAMPLE_A)
    _write(tmp_clients, "client-20261112120539.yaml", SAMPLE_B)

    migrate_profiles.main(["--dir", str(tmp_clients), "--apply"])
    out = capsys.readouterr().out
    assert "채널ID=없음" in out and "확인 필요" in out              # A 는 추측하지 않는다
    b_file = f"{profiles.client_id_for('kakao', 'kakaoUserB999')}.yaml"
    assert sorted(p.name for p in tmp_clients.glob("*.yaml")) == sorted([b_file, "kakaoStemUserId123.yaml"])
    assert sorted(p.name for p in (tmp_clients / "_legacy").glob("*.yaml")) == \
        ["client-20261112120539.yaml", "kakaoStemUserId123.yaml"]  # 원본 보관

    on_disk = yaml.safe_load((tmp_clients / b_file).read_text(encoding="utf-8"))
    assert set(on_disk) == STANDARD_KEYS
    r = server.resolve_client("kakao", "kakaoUserB999")
    assert r["client_id"] == b_file[:-5] and r["profile"]["delivery"]["region"] == "전주"
    assert server.resolve_client("kakao", "kakaoStemUserId123")["found"] is False

    # 파일 이름이 카카오 user_id 그대로라고 확인한 뒤 다시 돌리면 A 도 찾아진다
    migrate_profiles.main(["--dir", str(tmp_clients), "--apply", "--stem-as-kakao-id"])
    a = server.resolve_client("kakao", "kakaoStemUserId123")
    assert a["found"] and a["profile"]["display_name"] == "어머니"
    assert a["client_id"] == profiles.client_id_for("kakao", "kakaoStemUserId123")
    assert not (tmp_clients / "kakaoStemUserId123.yaml").exists()


def test_standardize_does_not_mutate_input() -> None:
    import copy
    before = copy.deepcopy(SAMPLE_B)
    profiles.standardize(SAMPLE_B, "client-20261112120539")
    assert SAMPLE_B == before


# ---------- 결제 방식(payment) ----------

def test_old_profile_without_new_fields_still_reads(tmp_clients) -> None:
    """VPS 에 이미 있는 프로필(새 칸 없음, 옛 결제 칸 있음)이 그대로 읽히고 resolve 된다."""
    old = {"client_id": profiles.client_id_for("kakao", KAKAO_ID), "display_name": "어머니",
           "channels": {"kakao_user_id": KAKAO_ID},
           "shopping_rules": {"max_candidates": 3, "payment": "self", "payment_delegate_contact": ""},
           "notes": [], "history": [{"at": "2026-11-10", "request": {"item": "쿠션"}}]}
    _write(tmp_clients, f"{old['client_id']}.yaml", old)
    p = server.resolve_client("kakao", KAKAO_ID)["profile"]
    assert p["display_name"] == "어머니"
    assert p["payment"] == {"places": [], "by": "", "asked_on": "", "shop_mode": ""}   # self 는 옮기지 않아 "모름", 물어본 적도 없음
    assert p["items"] == [] and p["notes"] == []            # 빈 연락처는 버린다
    assert p["history"] == old["history"]                   # history 는 읽기만
    assert set(p) == STANDARD_KEYS


def test_old_delegate_moves_to_family_and_contact_is_kept_in_notes() -> None:
    std, _ = profiles.standardize({"shopping_rules": {"payment": "delegate",
                                                      "payment_delegate_contact": "가짜-딸-010-0000-0000"}})
    assert std["payment"]["by"] == "family"
    assert "shopping_rules.payment_delegate_contact: 가짜-딸-010-0000-0000" in std["notes"]  # 지우지 않고 남긴다
    assert "payment" not in std["shopping_rules"] and "payment_delegate_contact" not in std["shopping_rules"]


def test_payment_fields_save_validate_and_do_not_erase() -> None:
    r = server.save_client_profile("kakao", KAKAO_ID, payment_place="쿠팡", payment_by="family")
    assert r["profile"]["payment"] == {"places": ["쿠팡"], "by": "family", "asked_on": "", "shop_mode": ""}
    server.save_client_profile("kakao", KAKAO_ID, display_name="어머니")          # 빈 값은 지우지 않는다
    assert server.resolve_client("kakao", KAKAO_ID)["profile"]["payment"] == {"places": ["쿠팡"], "by": "family",
                                                                               "asked_on": "", "shop_mode": ""}
    assert server.save_client_profile("kakao", KAKAO_ID, payment_by="delegate")["saved"] is False
    assert server.save_client_profile("kakao", KAKAO_ID, payment_place="가" * 21)["saved"] is False


# ---------- 찾아 드린 물건(items) ----------

def _cid() -> str:
    return server.save_client_profile("kakao", KAKAO_ID, display_name="어머니")["client_id"]


def test_record_item_schema_is_enforced() -> None:
    cid = _cid()
    ok = server.record_item(cid, "found", "플라워 텀블러", brand="ELO", options={"용량": "240ml", "색": "네이비"},
                            seller="11번가", seen_price_krw=18900)
    assert ok["recorded"] is True
    item = ok["item"]
    assert set(item) == {"date", "status", "brand", "name", "options", "seller", "seen_price_krw", "url", "match"}
    assert item["match"] == ""                                            # 선택 칸: 안 주면 모름
    assert item["url"] == ""                                              # 선택 칸: 안 주면 빈 값
    assert len(item["date"]) == 10 and item["seen_price_krw"] == 18900
    bad = [dict(status="bought"), dict(name=" "), dict(seen_price_krw=0), dict(seen_price_krw=-1),
           dict(seen_price_krw="18900"), dict(seen_price_krw=True), dict(options=["240ml"]),
           dict(options={str(i): "x" for i in range(7)}), dict(seller="가" * 81), dict(match="exact")]
    for kw in bad:
        args = {"status": "found", "name": "텀블러", **kw}
        assert server.record_item(cid, **args)["recorded"] is False, kw
    with pytest.raises(ValueError):                                      # 정해지지 않은 칸
        profiles._clean_item({"date": "2026-11-19", "status": "found", "name": "x", "paid": True})
    assert server.record_item("kakao-none", "found", "x")["recorded"] is False   # 없는 프로필


def test_found_then_chosen_is_one_entry_and_chosen_is_not_downgraded(tmp_clients) -> None:
    cid = _cid()
    opts = {"용량": "240ml", "색": "네이비"}
    profiles.record_item(cid, status="found", name="플라워 텀블러", brand="ELO", options=opts, seller="11번가",
                         seen_price_krw=18900, today="2026-11-19")
    profiles.record_item(cid, status="chosen", name="플라워 텀블러", brand="ELO", options=opts, today="2026-11-19")
    items = profiles.get_profile(cid)["items"]
    assert len(items) == 1 and items[0]["status"] == "chosen"
    assert items[0]["seller"] == "11번가" and items[0]["seen_price_krw"] == 18900   # 빈 값은 옛 값을 지킨다
    profiles.record_item(cid, status="found", name="플라워 텀블러", brand="ELO", options=opts, today="2026-11-19")
    assert [i["status"] for i in profiles.get_profile(cid)["items"]] == ["chosen"]  # 고르신 기록은 그대로
    profiles.record_item(cid, status="found", name="플라워 텀블러", brand="ELO", options=opts, today="2026-11-25")
    assert [(i["date"], i["status"]) for i in profiles.get_profile(cid)["items"]] == \
        [("2026-11-25", "found"), ("2026-11-19", "chosen")]                       # 다른 날은 새 항목, 최신이 앞


def test_items_cap_50_keeps_chosen() -> None:
    cid = _cid()
    for i in range(5):
        profiles.record_item(cid, status="chosen", name=f"고른 물건 {i}", today="2026-10-01")
    for i in range(60):
        profiles.record_item(cid, status="found", name=f"찾은 물건 {i}", today="2026-11-01")
    items = profiles.get_profile(cid)["items"]
    assert len(items) == profiles.MAX_ITEMS == 50
    assert sum(i["status"] == "chosen" for i in items) == 5          # 오래돼도 고르신 기록은 남는다
    assert items[0]["name"] == "찾은 물건 59" and "찾은 물건 14" not in [i["name"] for i in items]


def test_resolve_returns_all_chosen_and_recent_10_found() -> None:
    cid = _cid()
    for i in range(3):
        profiles.record_item(cid, status="chosen", name=f"고른 물건 {i}", today="2026-10-01")
    for i in range(15):
        profiles.record_item(cid, status="found", name=f"찾은 물건 {i}", today="2026-11-01")
    r = server.resolve_client("kakao", KAKAO_ID)
    names = [i["name"] for i in r["profile"]["items"]]
    assert sum(n.startswith("고른") for n in names) == 3
    assert [n for n in names if n.startswith("찾은")] == [f"찾은 물건 {i}" for i in range(14, 4, -1)]
    assert r["items_omitted"] == 5
    assert len(profiles.get_profile(cid)["items"]) == 18                # 파일에는 그대로 있다
    g = server.get_client_profile(cid)
    assert len(g["profile"]["items"]) == 13 and g["items_omitted"] == 5


def test_new_fields_survive_reread_and_migration(tmp_clients) -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID, payment_place="네이버", payment_by="self")["client_id"]
    profiles.record_item(cid, status="chosen", name="보온병", options={"색": "네이비"}, today="2026-11-19")
    before = profiles.get_profile(cid)
    assert before["notes"] == []                                         # 새 칸이 notes 로 새지 않는다
    migrate_profiles.main(["--dir", str(tmp_clients), "--apply"])
    after = profiles.get_profile(cid)
    assert after["payment"] == before["payment"] and after["items"] == before["items"] and after["notes"] == []


# ---------- 결제 질문은 평생 한 번 (payment.asked_on) ----------

def _found(cid, name, day="2026-11-20"):
    return profiles.record_item(cid, status="found", name=name, today=day)


def test_ask_payment_true_once_per_lifetime_even_without_answer() -> None:
    cid = _cid()
    asks = [_found(cid, f"후보 {i}")[1] for i in range(3)]        # 한 답에서 후보 3개 기록
    assert asks == [True, False, False]
    assert profiles.get_profile(cid)["payment"]["asked_on"] == "2026-11-20"
    # 답을 안 하셨고, 30분 뒤 새 대화·다른 날이어도 다시 묻지 않는다
    assert _found(cid, "다른 날 후보", day="2026-12-01")[1] is False
    r = server.record_item(cid, "found", "도구로 기록")
    assert r["recorded"] is True and r["ask_payment"] is False
    assert profiles.get_profile(cid)["payment"]["asked_on"] == "2026-11-20"   # 처음 물은 날 그대로


def test_ask_payment_false_when_payment_known_or_chosen_or_invalid() -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID, payment_by="self")["client_id"]
    assert _found(cid, "후보")[1] is False                             # 이미 알면 묻지 않는다
    assert profiles.get_profile(cid)["payment"]["asked_on"] == ""

    other = server.save_client_profile("kakao", "other-user", display_name="아버지")["client_id"]
    assert profiles.record_item(other, status="chosen", name="고른 물건", today="2026-11-20")[1] is False
    bad = server.record_item(other, "found", " ")                      # 칸이 틀리면 asked_on 을 채우지 않는다
    assert bad["recorded"] is False and bad["ask_payment"] is False
    assert profiles.get_profile(other)["payment"]["asked_on"] == ""
    assert _found(other, "후보")[1] is True                            # 첫 found 에서 묻는다


def test_user_can_tell_payment_later_regardless_of_asked_on() -> None:
    cid = _cid()
    assert _found(cid, "후보")[1] is True                              # 물었지만 답이 없었다
    r = server.save_client_profile("kakao", KAKAO_ID, payment_place="네이버", payment_by="family")
    assert r["saved"] is True
    assert r["profile"]["payment"] == {"places": ["네이버"], "by": "family", "asked_on": "2026-11-20", "shop_mode": ""}


def test_asked_on_survives_reread_migration_and_bad_value_is_kept_in_notes(tmp_clients) -> None:
    cid = _cid()
    _found(cid, "후보")
    migrate_profiles.main(["--dir", str(tmp_clients), "--apply"])
    assert profiles.get_profile(cid)["payment"]["asked_on"] == "2026-11-20"
    std, _ = profiles.standardize({"payment": {"by": "", "asked_on": "어제"}})
    assert std["payment"]["asked_on"] == "" and "payment.asked_on: 어제" in std["notes"]


def test_record_item_tells_where_to_put_the_payment_question() -> None:
    """11/20 실사용: 후보를 기록하고도 답에 결제 질문만 썼다. ask_payment=true 응답에 자리를 알려 준다."""
    cid = _cid()
    first = server.record_item(cid, "found", "ELO 플라워 텀블러", options={"용량": "240ml", "색": "네이비"})
    assert first["ask_payment"] is True
    assert first["ask_payment_note"] == server.ASK_PAYMENT_NOTE
    assert "맨 끝" in first["ask_payment_note"] and "결제 질문만 있는 답은 쓰지 않는다" in first["ask_payment_note"]
    second = server.record_item(cid, "found", "ELO 플라워 텀블러", options={"용량": "350ml", "색": "네이비"})
    assert second["ask_payment"] is False and "ask_payment_note" not in second



# ---------- 상품 페이지 주소(items[].url) ----------
PAGE = "https://smartstore.naver.com/elo/products/123?NaPm=ct%3Dabc"


def test_item_url_is_optional_and_kept_exactly() -> None:
    cid = _cid()
    r = server.record_item(cid, "found", "플라워 텀블러", brand="ELO", options={"용량": "240ml"}, url=PAGE)
    assert r["recorded"] is True and r["item"]["url"] == PAGE              # 글자 그대로
    assert server.resolve_client("kakao", KAKAO_ID)["profile"]["items"][0]["url"] == PAGE
    for bad in ("smartstore.naver.com/x", "javascript:alert(1)", "https://x.com/" + "a" * 500, "https://a b"):
        assert server.record_item(cid, "found", "텀블러", url=bad)["recorded"] is False, bad


def test_crowdfunding_url_is_not_recorded() -> None:
    cid = _cid()
    for url in ("https://www.wadiz.kr/web/campaign/detail/1", "https://tumblbug.com/x",
                "https://WWW.WADIZ.KR./x", "https://user@wadiz.kr/x"):
        r = server.record_item(cid, "found", "펀딩 텀블러", url=url)
        assert r["recorded"] is False and "크라우드펀딩" in r["error"], url
    assert profiles.get_profile(cid)["items"] == []
    assert profiles.get_profile(cid)["payment"]["asked_on"] == ""          # 거절된 기록으로 결제 질문 기회를 쓰지 않는다


def test_old_items_without_url_still_read_and_url_is_filled_later(tmp_clients) -> None:
    cid = profiles.client_id_for("kakao", KAKAO_ID)
    old_item = {"date": "2026-11-18", "status": "chosen", "brand": "ELO", "name": "플라워 텀블러",
                "options": {"색": "네이비"}, "seller": "11번가", "seen_price_krw": 15900}   # url 칸 없는 옛 기록
    _write(tmp_clients, f"{cid}.yaml", {"client_id": cid, "channels": {"kakao_user_id": KAKAO_ID}, "items": [old_item]})
    it = server.resolve_client("kakao", KAKAO_ID)["profile"]["items"][0]
    assert it["url"] == "" and it["seen_price_krw"] == 15900 and it["status"] == "chosen"
    profiles.record_item(cid, status="found", name="플라워 텀블러", brand="ELO", options={"색": "네이비"},
                         url=PAGE, today="2026-11-18")
    items = profiles.get_profile(cid)["items"]
    assert len(items) == 1 and items[0]["status"] == "chosen" and items[0]["url"] == PAGE   # 고르신 기록에 주소만 채움
    profiles.record_item(cid, status="chosen", name="플라워 텀블러", brand="ELO", options={"색": "네이비"},
                         today="2026-11-18")
    assert profiles.get_profile(cid)["items"][0]["url"] == PAGE            # 빈 값은 옛 주소를 지키는다


# ---------- 확인 문장(confirm_phrase): found/chosen 구분을 코드가 정한다 ----------

def test_confirm_phrase_differs_for_found_and_chosen() -> None:
    cid = _cid()
    profiles.record_item(cid, status="found", name="플라워 텀블러", brand="ELO",
                         options={"색": "네이비", "용량": "240ml"}, match="same", today="2026-11-19")
    profiles.record_item(cid, status="chosen", name="보온병", brand="예시", today="2026-11-18")
    by_name = {i["name"]: i["confirm_phrase"] for i in server.resolve_client("kakao", KAKAO_ID)["profile"]["items"]}
    assert by_name["플라워 텀블러"] == "지난번에 찾아 드렸던 ELO 플라워 텀블러 네이비 240ml 말씀이세요?"
    assert by_name["보온병"] == "지난번 예시 보온병 맞으세요?"
    assert all("confirm_phrase" not in i for i in profiles.get_profile(cid)["items"])  # 보기용 칸. 파일에는 남기지 않는다


# ---------- 주로 사는 곳 여러 곳(payment.places) ----------

def test_multiple_places_are_saved_and_replace_previous() -> None:
    r = server.save_client_profile("kakao", KAKAO_ID, payment_places=["쿠팡", "네이버"], payment_by="self")
    assert r["saved"] is True and r["profile"]["payment"]["places"] == ["쿠팡", "네이버"]
    r = server.save_client_profile("kakao", KAKAO_ID, payment_place="쿠팡, 네이버 · 11번가")   # 옛 한 줄 형식도 나눈다
    assert r["profile"]["payment"]["places"] == ["쿠팡", "네이버", "11번가"]
    r = server.save_client_profile("kakao", KAKAO_ID, payment_places=["네이버"])           # 새로 말하면 바꾼다
    assert r["profile"]["payment"]["places"] == ["네이버"]
    server.save_client_profile("kakao", KAKAO_ID, display_name="어머니")                  # 빈 값은 지우지 않는다
    assert profiles.get_profile(r["client_id"])["payment"]["places"] == ["네이버"]
    assert server.save_client_profile("kakao", KAKAO_ID, payment_places=[str(i) for i in range(6)])["saved"] is False
    assert server.save_client_profile("kakao", KAKAO_ID, payment_places=["가" * 21])["saved"] is False


def test_old_single_place_reads_as_list() -> None:
    std, leftovers = profiles.standardize({"payment": {"place": "쿠팡, 네이버", "by": "self"}})
    assert std["payment"] == {"places": ["쿠팡", "네이버"], "by": "self", "asked_on": "", "shop_mode": ""} and leftovers == []
    std, _ = profiles.standardize({"payment": {"place": "쿠팡/네이버"}})
    assert std["payment"]["places"] == ["쿠팡", "네이버"]


def test_coupang_in_places_puts_coupang_first_rule_in_tool_replies() -> None:
    # 쿠팡 하나뿐이면 coupang_only(2026-11-27). 쿠팡 검색이 꺼져 있으면 웹 검색 없이 쿠팡 앱 검색어 줄만
    only = server.save_client_profile("kakao", "onlyUser", payment_places=["쿠팡"], payment_by="self")
    assert only["place_rules"] == [server.COUPANG_ONLY_OFF_NOTE] and only["shop_mode"] == "coupang_only"
    assert "웹 검색을 하지 않는다" in server.COUPANG_ONLY_OFF_NOTE
    r = server.save_client_profile("kakao", KAKAO_ID, payment_places=["쿠팡", "11번가"], payment_by="self")
    assert r["place_rules"] == [server.COUPANG_FIRST_NOTE]
    assert "쿠팡은 제가 직접 볼 수 없어서 검색어를 드려요" in server.COUPANG_FIRST_NOTE
    assert "맨 앞" in server.COUPANG_FIRST_NOTE
    assert server.resolve_client("kakao", KAKAO_ID)["place_rules"] == [server.COUPANG_FIRST_NOTE]
    found = server.record_item(r["client_id"], "found", "플라워 텀블러")
    assert found["place_rules"] == [server.COUPANG_FIRST_NOTE]            # 후보를 기록하는 그 순간에도 알려 준다
    assert "place_rules" not in server.record_item(r["client_id"], "chosen", "플라워 텀블러")


def test_no_known_place_no_place_rules() -> None:
    r = server.save_client_profile("kakao", KAKAO_ID, payment_places=["11번가"])
    assert "place_rules" not in r and "place_rules" not in server.resolve_client("kakao", KAKAO_ID)
    assert "place_rules" not in server.record_item(r["client_id"], "found", "텀블러")
    assert profiles.has_coupang({"payment": {"places": ["Coupang"]}}) is True


def test_naver_in_places_puts_naver_first_rule() -> None:
    r = server.save_client_profile("kakao", KAKAO_ID, payment_places=["네이버"])
    assert r["place_rules"] == [server.NAVER_FIRST_NOTE]
    assert "smartstore.naver.com" in server.NAVER_FIRST_NOTE and "brand.naver.com" in server.NAVER_FIRST_NOTE
    assert "앞에 둔다" in server.NAVER_FIRST_NOTE
    assert server.resolve_client("kakao", KAKAO_ID)["place_rules"] == [server.NAVER_FIRST_NOTE]
    assert server.record_item(r["client_id"], "found", "텀블러")["place_rules"] == [server.NAVER_FIRST_NOTE]
    for name in ("Naver", "스마트스토어", "네이버쇼핑"):
        assert profiles.has_naver({"payment": {"places": [name]}}) is True, name


def test_coupang_and_naver_both_rules_coupang_first() -> None:
    r = server.save_client_profile("kakao", KAKAO_ID, payment_places=["쿠팡", "네이버"])
    assert r["place_rules"] == [server.COUPANG_FIRST_NOTE, server.NAVER_FIRST_NOTE]   # 쿠팡 줄이 답 맨 앞


# ---------- 비슷한 것으로 드린 기록(match=similar): 같은 물건이냐고 묻지 않는다 ----------

def test_similar_found_asks_to_pick_among_group_not_identity() -> None:
    """f3f5b0c 실사용: 브랜드 모르는 귀마개 사진에 비슷한 것 셋을 드렸는데, 다시 온 사진에
    "지난번에 찾아 드렸던 엑스웜 … 말씀이세요?"라고 물었다(사진 속 물건이 그 제품이냐는 질문처럼 들림)."""
    cid = _cid()
    for name in ("페이크퍼 접이식 귀마개", "털 귀마개", "니트 귀마개"):
        server.record_item(cid, "found", name, brand="예시" if name.startswith("페") else "", match="similar")
    items = server.resolve_client("kakao", KAKAO_ID)["profile"]["items"]
    phrases = {i["confirm_phrase"] for i in items}
    assert len(phrases) == 1                                                     # 세 후보가 한 문장으로 묶인다
    p = phrases.pop()
    assert p.startswith("지난번에 비슷한 걸로 ") and " 등 3개 찾아 드렸어요." in p
    assert p.endswith("그중에서 고르실래요, 다시 찾아볼까요?")
    assert "말씀이세요" not in p


def test_similar_single_and_old_unknown_match_do_not_ask_identity(tmp_clients) -> None:
    cid = _cid()
    server.record_item(cid, "found", "털 귀마개", match="similar")
    p = server.resolve_client("kakao", KAKAO_ID)["profile"]["items"][0]["confirm_phrase"]
    assert p == "지난번에 비슷한 걸로 털 귀마개 찾아 드렸어요. 그걸로 보실래요, 다시 찾아볼까요?"
    # 옛 기록(match 칸 없음)은 같은 물건인지 모르므로 "말씀이세요?"로 묻지 않는다. 파일은 그대로 읽힌다.
    raw = yaml.safe_load((tmp_clients / f"{cid}.yaml").read_text(encoding="utf-8"))
    for it in raw["items"]:
        it.pop("match")
    raw["items"].append({"date": raw["items"][0]["date"], "status": "found", "brand": "", "name": "니트 귀마개",
                         "options": {}, "seller": "", "seen_price_krw": None})
    (tmp_clients / f"{cid}.yaml").write_text(yaml.safe_dump(raw, allow_unicode=True), encoding="utf-8")
    items = server.resolve_client("kakao", KAKAO_ID)["profile"]["items"]
    assert {i["match"] for i in items} == {""}
    assert items[0]["confirm_phrase"].endswith("등 2개 찾아 드렸어요. 그중에서 고르실래요, 다시 찾아볼까요?")
    assert "비슷한 걸로" not in items[0]["confirm_phrase"] and "말씀이세요" not in items[0]["confirm_phrase"]


def test_same_and_similar_are_not_grouped_and_match_survives_chosen() -> None:
    cid = _cid()
    server.record_item(cid, "found", "플라워 텀블러", brand="ELO", match="same")
    server.record_item(cid, "found", "꽃무늬 보온병", match="similar")
    by_name = {i["name"]: i["confirm_phrase"] for i in server.resolve_client("kakao", KAKAO_ID)["profile"]["items"]}
    assert by_name["플라워 텀블러"] == "지난번에 찾아 드렸던 ELO 플라워 텀블러 말씀이세요?"
    assert "꽃무늬 보온병 찾아 드렸어요" in by_name["꽃무늬 보온병"]                # 같은 날이어도 same 과 묶이지 않는다
    server.record_item(cid, "chosen", "꽃무늬 보온병")                             # 고르실 때 match 를 안 줘도 지킨다
    item = profiles.get_profile(cid)["items"][0]
    assert item["status"] == "chosen" and item["match"] == "similar"


def test_confirm_note_is_in_replies_when_there_are_items() -> None:
    assert "confirm_note" not in server.resolve_client("kakao", KAKAO_ID)        # 처음 온 분
    cid = _cid()
    assert "confirm_note" not in server.resolve_client("kakao", KAKAO_ID)        # 기록 없음
    server.record_item(cid, "found", "털 귀마개", match="similar")
    note = server.resolve_client("kakao", KAKAO_ID)["confirm_note"]
    assert "첫 글자부터" in note and "프로필" in note and "해요체" in note


# ---------- 합치기 조건에 판매처(12/1) ----------
# 실사용: 같은 날 "메구리즘 유자향"을 다시 찾으면서 11번가 found 가 겐키몰(해외배송)의 판매처·주소·가격으로 덮였다.

def _items(cid):
    return profiles.get_profile(cid)["items"]


def test_same_thing_from_different_sellers_stays_two_rows() -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID)["client_id"]
    opts = {"향": "유자", "매수": "12매"}
    a = server.record_item(cid, "found", "증기 아이마스크", brand="메구리즘", options=opts, seller="11번가",
                           seen_price_krw=12500, url="https://www.11st.co.kr/products/1", match="same")
    b = server.record_item(cid, "found", "증기 아이마스크", brand="메구리즘", options=opts, seller="겐키몰",
                           seen_price_krw=17900, url="https://genki.test/p/9", match="same")
    items = _items(cid)
    assert len(items) == 2 and [x["seller"] for x in items] == ["겐키몰", "11번가"]
    assert items[1]["url"] == "https://www.11st.co.kr/products/1" and items[1]["seen_price_krw"] == 12500   # 덮이지 않음
    assert a["recorded"] and b["recorded"]


def test_same_seller_same_thing_is_one_row_with_new_values() -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID)["client_id"]
    server.record_item(cid, "found", "증기 아이마스크", brand="메구리즘", seller="11번가", seen_price_krw=12500,
                       url="https://www.11st.co.kr/products/1", match="same")
    server.record_item(cid, "found", "증기 아이마스크", brand="메구리즘", seller="11번가", seen_price_krw=11900,
                       url="https://www.11st.co.kr/products/2", match="same")
    items = _items(cid)
    assert len(items) == 1 and items[0]["seen_price_krw"] == 11900 and items[0]["url"].endswith("/2")


def test_coupang_record_twice_is_one_row_and_empty_seller_still_merges() -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID)["client_id"]
    server.record_item(cid, "found", "쌀 소면", seller="쿠팡")
    server.record_item(cid, "found", "쌀 소면", seller="쿠팡")
    assert len(_items(cid)) == 1
    server.record_item(cid, "found", "핸드크림", brand="록시땅", seller="")                    # 한쪽이 비어 있으면 합친다
    server.record_item(cid, "found", "핸드크림", brand="록시땅", seller="쿠팡")
    rows = [x for x in _items(cid) if x["name"] == "핸드크림"]
    assert len(rows) == 1 and rows[0]["seller"] == "쿠팡"


def test_found_from_other_seller_does_not_fill_chosen_url() -> None:
    cid = server.save_client_profile("kakao", KAKAO_ID)["client_id"]
    server.record_item(cid, "chosen", "증기 아이마스크", brand="메구리즘", seller="11번가")                 # 주소 없는 고르심
    server.record_item(cid, "found", "증기 아이마스크", brand="메구리즘", seller="겐키몰", url="https://genki.test/p/9")
    chosen = [x for x in _items(cid) if x["status"] == "chosen"]
    assert len(chosen) == 1 and chosen[0]["url"] == ""                                              # 다른 가게 주소로 안 채움
    assert len(_items(cid)) == 2                                                                    # 겐키몰 found 는 따로
    server.record_item(cid, "found", "증기 아이마스크", brand="메구리즘", seller="11번가", url="https://www.11st.co.kr/products/1")
    chosen = [x for x in _items(cid) if x["status"] == "chosen"]
    assert chosen[0]["url"] == "https://www.11st.co.kr/products/1" and len(_items(cid)) == 2        # 같은 가게면 채움
