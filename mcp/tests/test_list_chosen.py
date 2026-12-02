"""list_chosen: 고르신 물건(chosen) 목록 → 정해진 꼴의 글(card_text). 브릿지가 카카오 listCard 로 바꾼다.

쿠팡 파트너스 API 는 부르지 않는다. coupang_partners.search_link 를 가짜로 바꿔 쓴다. 프로필은 임시 폴더의 가짜 값이다.
"""
import asyncio

import pytest

from shopping_tools import coupang_partners, profiles, server

KAKAO_ID = "listUser01"
FAKE_LINK = "https://link.coupang.com/a/fake123"


@pytest.fixture(autouse=True)
def tmp_clients(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "CLIENTS_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def link_calls(monkeypatch):
    """가짜 쿠팡 검색 링크. 받은 검색어를 남긴다. 검색어에 '실패'가 있으면 unavailable."""
    calls: list[str] = []

    async def fake(keyword: str) -> dict:
        calls.append(keyword)
        if "실패" in keyword:
            return {"status": "unavailable", "rows": [], "url": None, "reason": "test"}
        return {"status": "ok", "rows": [], "url": FAKE_LINK, "reason": None}
    monkeypatch.setattr(coupang_partners, "search_link", fake)
    return calls


def _client() -> str:
    profile, _ = profiles.upsert_profile("kakao", KAKAO_ID, display_name="어머니")
    return profile["client_id"]


def _list(cid: str, start: int = 1) -> dict:
    return asyncio.run(server.list_chosen(cid, start))


def test_no_profile_or_no_chosen_gives_the_one_line_message(link_calls) -> None:
    assert _list("kakao-nobody")["card_text"] == server.CHOSEN_EMPTY_MSG
    cid = _client()
    profiles.record_item(cid, status="found", name="텀블러", seller="11번가", url="https://www.11st.co.kr/products/1",
                         match="same", today="2026-12-01")   # 보여 주기만 한 것은 넣지 않는다
    out = _list(cid)
    assert out["status"] == "empty"
    assert out["card_text"] == ("아직 골라 두신 물건이 없어요. 후보를 보시고 'N번으로 할게요'를 눌러 주시면 여기에 모여요.")
    assert link_calls == []


def test_chosen_only_latest_first_with_seller_date_price_and_link(link_calls) -> None:
    cid = _client()
    profiles.record_item(cid, status="chosen", brand="ELO", name="플라워 텀블러", options={"색": "네이비", "용량": "240ml"},
                         seller="11번가", seen_price_krw=15900, url="https://www.11st.co.kr/products/7", today="2026-11-18")
    profiles.record_item(cid, status="found", name="보온병", seller="G마켓", url="https://item.gmarket.co.kr/Item?goodscode=1",
                         match="same", today="2026-11-30")
    profiles.record_item(cid, status="chosen", brand="메구리즘", name="메구리즘 증기 아이마스크", seller="G마켓",
                         url="https://item.gmarket.co.kr/Item?goodscode=2", today="2026-12-01")
    out = _list(cid)
    assert out["status"] == "ok" and out["note"] == server.LIST_CHOSEN_NOTE
    assert out["card_text"] == "\n".join([
        "고르신 물건이에요. (2개)",
        "1) 메구리즘 증기 아이마스크",                 # 이름이 브랜드로 시작하면 브랜드를 다시 붙이지 않는다
        "   G마켓 · 12월 1일",                         # 값이 없으면 값은 빼고
        "2) ELO 플라워 텀블러 · 네이비 240ml",
        "   11번가 · 11월 18일 · 그때 본 값 15,900원",
        "1번 G마켓: https://item.gmarket.co.kr/Item?goodscode=2",
        "2번 11번가: https://www.11st.co.kr/products/7",
    ])
    assert link_calls == []                            # 쿠팡 기록이 없으면 쿠팡을 부르지 않는다


def test_coupang_chosen_gets_search_link_and_disclosure_first(link_calls) -> None:
    cid = _client()
    profiles.record_item(cid, status="chosen", name="쌀 소면", seller="쿠팡", today="2026-12-01")
    out = _list(cid)
    lines = out["card_text"].split("\n")
    assert lines[0] == coupang_partners.DISCLOSURE
    assert lines[1] == "고르신 물건이에요. (1개)"
    assert lines[-1] == f"1번 쿠팡 검색: {FAKE_LINK}"
    assert link_calls == ["쌀 소면"]                  # 검색어는 브랜드 + 이름(사용자가 말한 말)


def test_coupang_link_unavailable_falls_back_to_search_again_message(link_calls) -> None:
    cid = _client()
    profiles.record_item(cid, status="chosen", name="실패 소면", seller="쿠팡", today="2026-12-01")
    profiles.record_item(cid, status="chosen", name="옛 귀마개", seller="롯데온", today="2026-12-01")   # 주소 없는 옛 기록
    text = _list(cid)["card_text"]
    assert coupang_partners.DISCLOSURE not in text    # 쿠팡 링크가 없으면 대가성 문구도 없다
    assert "1번 다시 찾기: 옛 귀마개 다시 찾아줘" in text.split("\n")
    assert "2번 다시 찾기: 실패 소면 쿠팡에서 다시 찾아줘" in text.split("\n")


def test_pages_of_five_with_more_line(link_calls) -> None:
    cid = _client()
    for n in range(1, 8):   # 7개, 최신이 7
        profiles.record_item(cid, status="chosen", name=f"물건{n}", seller="11번가",
                             url=f"https://www.11st.co.kr/products/{n}", today=f"2026-11-{10 + n:02d}")
    first = _list(cid)["card_text"].split("\n")
    assert first[0] == "고르신 물건이에요. (7개 중 1~5)"
    assert first[1] == "1) 물건7" and first[9] == "5) 물건3"
    assert first[-1] == "더 보기: 고른 물건 6번부터"
    second = _list(cid, 6)["card_text"].split("\n")
    assert second[0] == "고르신 물건이에요. (7개 중 6~7)"
    assert second[1] == "1) 물건2" and second[3] == "2) 물건1"
    assert not any(x.startswith("더 보기") for x in second)
    assert _list(cid, 99)["card_text"] == "\n".join(second)   # 범위를 넘으면 마지막 쪽


def test_long_title_and_description_are_cut(link_calls) -> None:
    cid = _client()
    profiles.record_item(cid, status="chosen", brand="아주긴브랜드", name="가" * 40, options={"색": "연분홍"},
                         seller="아주아주아주아주아주긴가게이름" * 2, seen_price_krw=1234567,
                         url="https://shop.test/p/1", today="2026-12-01")
    lines = _list(cid)["card_text"].split("\n")
    title, desc = lines[1][3:], lines[2].strip()
    assert len(title) == profiles.CHOSEN_TITLE_MAX and title.endswith("…")
    assert len(desc) == profiles.CHOSEN_DESC_MAX and desc.endswith("…")


def test_kakao_user_id_works_as_client_id_and_log_has_counts_only(link_calls, monkeypatch) -> None:
    cid = _client()
    profiles.record_item(cid, status="chosen", name="쌀 소면", seller="쿠팡", today="2026-12-01")
    lines: list[str] = []
    monkeypatch.setattr(server._list_log, "info", lambda fmt, *a: lines.append(fmt % a))
    assert _list(KAKAO_ID)["status"] == "ok"
    assert lines == ["path=list_chosen outcome=ok total=1 shown=1 coupang_link=1 coupang_again=0"]
