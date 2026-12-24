"""비쌀 때 원하는 값 묻기(2026-12-24): 값 제한 검색과 도구 응답에 실리는 규칙. 쿠팡은 부르지 않는다(가짜 응답)."""
import asyncio

import pytest

from shopping_tools import coupang_partners, profiles, server


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "CLIENTS_DIR", tmp_path)

    async def search(kw):
        rows = [{"page_key": k, "name": n, "price_krw": p, "is_rocket": True, "is_free_shipping": False,
                 "url": f"https://link.coupang.com/re/AFFSDP?{k}{p}", "image": ""}
                for k, n, p in (("1", "포트 A", 120_000), ("1", "포트 A", 100_000), ("2", "포트 B", 150_000), ("3", "포트 C", 60_000))]
        return {"status": "ok", "rows": rows}
    monkeypatch.setattr(coupang_partners, "search", search)


def _search(**kw):
    return asyncio.run(server.coupang_search("무선 전기 포트", **kw))


def test_products_over_the_wanted_price_are_removed() -> None:
    r = _search(priority="price", max_price_krw=100_000)
    assert [(p["name"], p["price_max_krw"]) for p in r["products"]] == [("포트 A", 100_000), ("포트 C", 60_000)]
    assert r["rules"][-2:] == server.COUPANG_BUDGET_RULES
    assert "max_price_krw" in r["next_if_no_match"]


def test_nothing_under_the_price_is_empty_and_ends_honestly() -> None:
    r = _search(max_price_krw=10_000)
    assert r["status"] == "empty" and r["products"] == [] and "attempt=2" in r["next_step"] and "max_price_krw" in r["next_step"]
    plus, only = (_search(max_price_krw=10_000, attempt=3, shop_mode=m)["next_step"] for m in ("coupang_plus", "coupang_only"))
    assert server.BUDGET_NONE in plus and "웹 검색(SKILL 3-b)" in plus
    assert server.BUDGET_NONE in only and "웹 검색은 하지 않는다" in only


@pytest.mark.parametrize("v", [0, -1, "", None, "없음"])
def test_no_limit_keeps_the_usual_answer(v) -> None:
    assert _search(max_price_krw=v) == _search()
    assert len(_search()["products"]) == 3


def test_rule_reaches_everyone_and_forbids_promises_and_saving() -> None:
    server.save_client_profile("kakao", "u")                                # 기준을 아직 안 물은 분
    for uid in ("u", "nobody"):
        assert server.resolve_client("kakao", uid)["expensive_note"] == server.BUDGET_RULE
    for words in (server.BUDGET_QUESTION, server.BUDGET_SAME_NONE, server.BUDGET_NONE, "저장하지 않는다", "약속하지 않는다", "후보 전에는"):
        assert words in server.BUDGET_RULE
    assert server.BUDGET_QUESTION in server.CHEAPER_RULE


def test_naver_button_is_not_added_when_nothing_is_under_the_price() -> None:
    assert server.BUDGET_NONE in server.NAVER_BUTTON_NOTE
