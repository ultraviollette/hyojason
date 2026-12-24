"""고르는 기준(똑같은 것 / 싼 것, 2026-12-22 의뢰인 결정): 평생 한 번 묻기, 저장·바꾸기, 싼 게 중요한 분의 규칙."""
import asyncio

import pytest
import yaml

from shopping_tools import coupang_partners, profiles, server

URL = "https://link.coupang.com/a/abc"


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "CLIENTS_DIR", tmp_path)
    for k in ("COUPANG_ACCESS_KEY", "COUPANG_SECRET_KEY", "COUPANG_PARTNERS_VERIFIED"):
        monkeypatch.setenv(k, "1")
    return tmp_path


def _fake(monkeypatch, link="ok"):
    async def search(kw):
        return {"status": "ok", "rows": [{"page_key": "1", "name": "쌀소면 10개", "price_krw": 9900, "is_rocket": True,
                                          "is_free_shipping": False, "url": "https://link.coupang.com/re/AFFSDP?1", "image": ""}]}

    async def search_link(kw):
        return {"status": link, "url": URL}
    monkeypatch.setattr(coupang_partners, "search", search)
    monkeypatch.setattr(coupang_partners, "search_link", search_link)


def test_existing_profile_is_asked_once(setup) -> None:
    """이미 쓰시던 분(기준 칸이 없는 옛 파일)에게도 한 번 묻는다. 답이 없어도 다시 묻지 않는다."""
    cid = profiles.client_id_for("kakao", "dad")
    (setup / f"{cid}.yaml").write_text(yaml.safe_dump({
        "client_id": cid, "channels": {"kakao_user_id": "dad"}, "preferences": {"likes": ["밝은 색"]},
        "payment": {"places": ["쿠팡", "네이버"], "asked_on": "2026-12-01", "shop_mode": "coupang_plus"}}, allow_unicode=True), encoding="utf-8")
    r = server.resolve_client("kakao", "dad")
    assert r["priority"] == "" and r["priority_note"] == server.ASK_PRIORITY_NEXT
    first = server.ask_priority(cid)
    assert first["ask"] is True and first["question"] in first["note"]
    assert server.ask_priority(cid)["ask"] is False
    again = server.resolve_client("kakao", "dad")
    assert again["priority_note"] == server.PRIORITY_NOTE and again["profile"]["preferences"]["likes"] == ["밝은 색"]
    assert again["profile"]["notes"] == [] and again["profile"]["payment"]["shop_mode"] == "coupang_plus"


def test_not_asked_when_already_told_and_unknown_client_is_safe() -> None:
    cid = server.save_client_profile("kakao", "u", priority="price")["client_id"]
    r = server.ask_priority(cid)
    assert r["ask"] is False and r["priority"] == "price"
    assert server.ask_priority("nobody")["ask"] is False


def test_priority_saved_changed_and_validated() -> None:
    server.save_client_profile("kakao", "u", priority="price")
    assert server.save_client_profile("kakao", "u", display_name="아버지")["priority"] == "price"      # 빈 값은 안 지움
    assert server.save_client_profile("kakao", "u", priority="same")["priority"] == "same"             # 말로 바꾸기
    assert server.save_client_profile("kakao", "u", priority="cheap")["saved"] is False
    assert server.resolve_client("kakao", "u")["priority"] == "same"


def test_place_rules_for_price_first() -> None:
    def rules(uid, **kw):
        return server.save_client_profile("kakao", uid, payment_places=["쿠팡", "네이버"], **kw).get("place_rules", [])
    plus = rules("a", shop_mode="coupang_plus", priority="price")
    assert server.PRICE_FIRST_NOTE in plus and server.PRICE_COUPANG_NOTE in plus
    assert server.NAVER_FIRST_NOTE not in plus                       # 값 순서가 네이버보다 먼저
    only = rules("b", shop_mode="coupang_only", priority="price")
    assert server.PRICE_COUPANG_NOTE in only and server.PRICE_FIRST_NOTE not in only
    assert server.NAVER_BUTTON_NOTE in plus and server.NAVER_BUTTON_NOTE not in only      # 네이버 검색 버튼은 쿠팡만인 분만 뺀다
    assert rules("c", shop_mode="no_coupang", priority="price") == [server.NAVER_BUTTON_NOTE, server.PRICE_FIRST_NOTE]
    same = rules("d", shop_mode="coupang_plus", priority="same")     # 똑같은 게 중요하면 지금 흐름 그대로
    assert same == [server.COUPANG_SEARCH_FIRST_NOTE, server.COUPANG_PLUS_NOTE, server.NAVER_FIRST_NOTE,
                    server.NAVER_BUTTON_NOTE, server.SHOP_MODE_NOTE]


@pytest.mark.parametrize("mode", ["coupang_plus", "coupang_only"])
def test_price_rules_only_when_price(monkeypatch, mode) -> None:
    _fake(monkeypatch)
    base = asyncio.run(server.coupang_search("쌀 소면", shop_mode=mode))["rules"]
    assert asyncio.run(server.coupang_search("쌀 소면", shop_mode=mode, priority="same"))["rules"] == base
    price = asyncio.run(server.coupang_search("쌀 소면", shop_mode=mode, priority="price"))["rules"]
    assert price == base + server.COUPANG_PRICE_RULES
    link = asyncio.run(server.coupang_search_link("쌀 소면", shop_mode=mode))["rules"]
    assert asyncio.run(server.coupang_search_link("쌀 소면", shop_mode=mode, priority="price"))["rules"] == link + server.COUPANG_PRICE_LINK_RULES
    assert server.PRICE_LINK_LINE in " ".join(server.COUPANG_PRICE_LINK_RULES)


@pytest.mark.parametrize("mode", ["coupang_plus", "coupang_only"])
def test_button_unavailable_keeps_products(monkeypatch, mode) -> None:
    _fake(monkeypatch, link="unavailable")
    assert server.PRICE_LINK_UNAVAILABLE in asyncio.run(server.coupang_search_link("쌀 소면", shop_mode=mode, priority="price"))["next_step"]
    assert server.PRICE_LINK_UNAVAILABLE not in asyncio.run(server.coupang_search_link("쌀 소면", shop_mode=mode))["next_step"]


def test_priority_is_asked_alone_and_needed_spec_comes_before_search() -> None:
    """12/22 실사용: 건전지 크기·개수·기준을 한 번에 물었고, 바로가기만 누르시자 크기를 모른 채 찾았다."""
    cid = server.save_client_profile("kakao", "u")["client_id"]
    note = server.ask_priority(cid)["note"]
    assert "이 질문 하나만" in note and "섞지 않는다" in note
    saved = server.save_client_profile("kakao", "u", priority="price")
    assert saved["next_step"] == server.PRIORITY_SAVED_NEXT and server.NEED_FIRST in saved["next_step"]
    assert "next_step" not in server.save_client_profile("kakao", "u", display_name="아버지")
    assert server.NEED_FIRST in server.ask_priority(cid)["note"]


def test_need_note_covers_all_products_and_does_not_add_photo_questions() -> None:
    """12/22 의뢰인: 건전지처럼 묻는 방식을 모든 물건에. 기준을 이미 아는 분·처음 온 분에게도 도구 응답으로 싣는다."""
    server.save_client_profile("kakao", "u", priority="price")
    for uid in ("u", "nobody"):
        assert server.resolve_client("kakao", uid)["need_note"] == server.NEED_FIRST
    assert "어떤 물건이든" in server.NEED_FIRST and "괄호" in server.NEED_FIRST
    assert "사진으로 부탁하신 물건에는 이 질문을 더하지 않는다" in server.NEED_FIRST and "바로 찾는다" in server.NEED_FIRST
