"""쓰면서 기준 알아 가기(2026-12-22 의뢰인 결정): 싼 걸로 찾아 고르신 날이 쌓이면 여쭤보고, 말없이 바꾸지 않는다."""
import importlib.util
from pathlib import Path

import pytest
import yaml

from shopping_tools import profiles, server


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "CLIENTS_DIR", tmp_path)
    return tmp_path


def _client(**kw) -> str:
    return server.save_client_profile("kakao", "u", **kw)["client_id"]


def _picks(cid, *days) -> list[bool]:
    return [profiles.note_price_pick(cid, today=d) for d in days]


@pytest.mark.parametrize("priority", ["same", ""])
def test_asks_on_third_day_and_does_not_change_by_itself(priority) -> None:
    cid = _client(priority=priority)
    assert _picks(cid, "2026-12-01", "2026-12-01", "2026-12-05", "2026-12-05", "2026-12-09") == [False] * 4 + [True]
    assert profiles.get_profile(cid)["preferences"]["priority"] == priority


def test_quiet_after_asking_even_without_answer() -> None:
    cid = _client(priority="same")
    assert _picks(cid, "2026-01-01", "2026-01-02", "2026-01-03")[-1] is True
    assert not any(_picks(cid, "2026-01-04", "2026-01-05", "2026-01-06", "2026-04-02"))      # 89일째까지 조용
    assert _picks(cid, "2026-04-03", "2026-04-04", "2026-04-05") == [False, False, True]     # 그 뒤 처음부터 다시 센다


def test_old_picks_do_not_count() -> None:
    cid = _client(priority="same")
    assert not any(_picks(cid, "2026-01-01", "2026-01-02", "2026-03-10"))
    assert profiles.get_profile(cid)["preferences"]["price_pick_dates"] == ["2026-03-10"]


def test_price_person_is_never_asked_and_own_choice_resets() -> None:
    cid = _client(priority="price")
    assert not any(_picks(cid, "2026-12-01", "2026-12-02", "2026-12-03"))
    _client(priority="same")
    _picks(cid, "2026-12-01", "2026-12-02")
    _client(priority="same")                                   # "똑같은 게 중요해요"라고 다시 말하심
    assert _picks(cid, "2026-12-03") == [False]


def test_record_item_counts_only_chosen_with_users_words(monkeypatch) -> None:
    cid = _client(priority="same")
    calls = []
    monkeypatch.setattr(profiles, "note_price_pick", lambda c: calls.append(c) or True)
    r = server.record_item(cid, status="found", name="쌀 소면", seller="쿠팡", match="same", asked_cheap=True)
    assert "price_offer_note" not in r
    r = server.record_item(cid, status="chosen", name="쌀 소면", seller="쿠팡")
    assert "price_offer_note" not in r and calls == []
    r = server.record_item(cid, status="chosen", name="쌀 소면", seller="쿠팡", url="https://link.coupang.com/a/x", asked_cheap=True)
    assert r["recorded"] is False and calls == []              # 거절된 기록은 세지 않는다
    r = server.record_item(cid, status="chosen", name="쌀 소면", seller="쿠팡", asked_cheap=True)
    assert r["price_offer_note"] == server.PRICE_OFFER_NOTE and server.PRICE_OFFER_QUESTION in r["price_offer_note"]


def test_file_round_trip_and_hidden_from_agent(setup) -> None:
    cid = _client(priority="same")
    _picks(cid, "2026-12-01")
    server.save_client_profile("kakao", "u", display_name="어머니")
    prefs = yaml.safe_load((setup / f"{cid}.yaml").read_text(encoding="utf-8"))["preferences"]
    assert prefs["price_pick_dates"] == ["2026-12-01"] and prefs["price_offered_on"] == ""
    view = server.resolve_client("kakao", "u")["profile"]
    assert "price_pick_dates" not in view["preferences"] and view["notes"] == []


def test_broken_dates_are_ignored(setup) -> None:
    p, left = profiles.standardize({"preferences": {"price_pick_dates": ["어제", "2026-12-01"], "price_offered_on": "?"}})
    assert p["preferences"]["price_pick_dates"] == ["2026-12-01"] and p["preferences"]["price_offered_on"] == "" and left == []


def test_yes_answer_does_not_search_again() -> None:
    assert server.PRICE_OFFER_YES in server.PRIORITY_SAVED_NEXT and "찾지 않고" in server.PRIORITY_SAVED_NEXT


def test_cheaper_rule_reaches_agent_and_does_not_save() -> None:
    assert server.CHEAPER_RULE in server.PRIORITY_NOTE and server.CHEAPER_RULE in server.COUPANG_PRICE_RULES
    assert "저장하지 않는다" in server.CHEAPER_RULE and "asked_cheap=true" in server.CHEAPER_RULE


def test_rehearsal_asks_today_and_restores_profile_exactly(setup) -> None:
    path = Path(__file__).resolve().parents[2] / "scripts" / "price_offer_rehearsal.py"
    spec = importlib.util.spec_from_file_location("rehearsal", path)
    rehearsal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rehearsal)
    cid = _client(priority="price", display_name="미묘")
    other = server.save_client_profile("kakao", "dad", priority="same")["client_id"]
    before, dad = (setup / f"{cid}.yaml").read_bytes(), (setup / f"{other}.yaml").read_bytes()
    rehearsal.start(cid)
    assert "이미 연습 중" in rehearsal.start(cid)               # 원본을 덮어쓰지 않는다
    assert server.resolve_client("kakao", "u")["client_id"] == cid
    r = server.record_item(cid, status="chosen", name="쌀 소면", seller="쿠팡", asked_cheap=True)
    assert "price_offer_note" in r
    server.save_client_profile("kakao", "u", priority="price")
    rehearsal.stop(cid)
    assert (setup / f"{cid}.yaml").read_bytes() == before and (setup / f"{other}.yaml").read_bytes() == dad
    assert "바꾼 것은 없어요" in rehearsal.stop(cid)


def test_same_pick_asks_price_person_once_and_only_changes_on_yes() -> None:
    cid = _client(priority="price")
    assert profiles.note_same_pick(cid, today="2026-01-01") is True
    assert profiles.get_profile(cid)["preferences"]["priority"] == "price"
    assert profiles.note_same_pick(cid, today="2026-03-31") is False       # 89일째
    assert profiles.note_same_pick(cid, today="2026-04-01") is True
    _client(priority="same")
    assert profiles.note_same_pick(cid, today="2026-12-01") is False       # 이미 똑같은 게 중요


def test_record_item_same_wins_over_cheap_and_found_is_ignored() -> None:
    cid = _client(priority="price")
    r = server.record_item(cid, status="found", name="치약", seller="쿠팡", match="same", asked_same=True)
    assert "same_offer_note" not in r
    r = server.record_item(cid, status="chosen", name="치약", seller="쿠팡", asked_same=True, asked_cheap=True)
    assert r["same_offer_note"] == server.SAME_OFFER_NOTE and server.SAME_OFFER_QUESTION in r["same_offer_note"]
    assert "price_offer_note" not in r
    assert "same_offered_on" not in server.resolve_client("kakao", "u")["profile"]["preferences"]


def test_same_rule_reaches_agent() -> None:
    assert server.SAME_RULE in server.PRIORITY_NOTE and server.SAME_RULE in server.COUPANG_PRICE_RULES
    assert server.SAME_ASK in server.SAME_RULE and server.SAME_OFFER_YES in server.PRIORITY_SAVED_NEXT


def test_bridge_and_server_words_match() -> None:
    """두 서비스가 문구로 이어진다. 한쪽만 바꾸면 바로가기가 조용히 사라진다."""
    bridge = (Path(__file__).resolve().parents[2] / "kakao-bridge-vps" / "server.py").read_text(encoding="utf-8")
    for q, mark in ((server.PRICE_OFFER_QUESTION, "앞으로 싼 것부터 볼까요"), (server.SAME_OFFER_QUESTION, "앞으로도 똑같은 것부터 볼까요"),
                    (server.PRICE_LINK_LINE, "쿠팡 검색 화면에서 다른 것도 비교")):
        assert mark in q and f'"{mark}"' in bridge
    for word in (server.PRICE_OFFER_YES, server.PRICE_OFFER_NO, server.SAME_OFFER_YES):
        assert f'"{word}"' in bridge
