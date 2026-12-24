"""효자손 MCP 서버.

도구:
  resolve_client / get_client_profile / save_client_profile(정해진 필드만, 저장·수정 겸용)
  make_search_links        정확한 상품명 → 네이버쇼핑 검색 링크 + 쿠팡 앱 검색어 (페이지는 읽지 않음)
  search_products          provider 구조: 네이버 (키 있을 때만, 2026-07-31 종료). 없으면 웹 검색 안내
  coupang_search           쿠팡 파트너스 검색 → 같은 상품(pageKey) 묶음 + 답 규칙 (주로 사는 곳에 쿠팡이 있는 분만)
  coupang_search_link      쿠팡 검색 화면 → 파트너스 주소(deeplink). 쿠팡 상품 후보를 못 낸 답의 쿠팡 검색 버튼
  check_product            사용자가 보낸 링크 하나를 읽고 Jev 게이트(재고·국내발송·기한·금지조건) 통과 여부
  check_candidates         웹 검색 후보 최대 3개를 동시에 읽고 낼지(show)·붙일 말(say)을 정함
  ask_priority             고르는 기준(똑같은 것 / 싼 것) 질문. 평생 한 번만 ask=true
  record_item              찾아 드린(found)·고르신(chosen) 물건 기록 (칸·50건 상한을 코드로 강제)
  list_chosen              고르신 물건(chosen) 목록 → 정해진 꼴의 글(card_text). 브릿지가 카카오 listCard 로 바꾼다

실행:  uv run --project mcp python -m shopping_tools.server   (stdio)
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from bs4 import BeautifulSoup
try:  # mcp SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from . import coupang_partners, gates, naver, profiles

mcp = _Server("hyojason-shopping-tools")

# HTTP 라이브러리(httpx·httpcore)는 INFO 로 요청 주소를 남긴다. 쿠팡 검색 주소에는 검색어가, 후보 확인 주소에는
# 상품 주소가 들어간다(11/25 mcp-stderr.log 에서 확인). 경고 이상만 남긴다.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)


# ---------- 클라이언트 프로필 ----------

def _view_response(cid: str | None) -> tuple[dict[str, Any] | None, int]:
    return profiles.agent_view(profiles.get_profile(cid) if cid else None)


# 주로 사는 곳에 쿠팡이 있을 때 후보 답에 걸 규칙. 23e409b 실사용: "쿠팡도 좋고 네이버도 좋아"라고 답했는데
# 그 뒤 후보에 쿠팡 검색어 줄이 없었다. 글 규칙("쿠팡이면 …")에만 맡기지 않고 도구 응답에 붙인다(ask_payment_note 와 같은 방식).
# 쿠팡 파트너스 검색을 쓸 수 없을 때(키 또는 COUPANG_PARTNERS_VERIFIED 가 없음)의 옛 규칙. 쓸 수 있으면 COUPANG_SEARCH_FIRST_NOTE.
COUPANG_FIRST_NOTE = ("주로 사는 곳에 쿠팡이 있다. 후보를 드리는 답에서는 make_search_links(정확한 상품명)의 coupang_query 로 "
                      "\"쿠팡은 제가 직접 볼 수 없어서 검색어를 드려요. 쿠팡 앱에서는 '<coupang_query>'로 검색해 보세요\" 줄을 "
                      "답 맨 앞에 두고, 다른 곳 후보를 이어서 보여 준다. '쿠팡에서는 못 찾았어요'라고 말하지 않는다.")


# 주로 사는 곳에 네이버가 있을 때(사용자 결정 A, 2026-11-20). 효자손은 네이버 상품 페이지 본문을 읽지 못하므로
# 웹 검색 결과에 나온 스마트스토어·브랜드스토어 상품 페이지를 앞에 두는 것까지만 한다.
NAVER_FIRST_NOTE = ("주로 사는 곳에 네이버가 있다. 웹 검색 후보 중 네이버 스마트스토어(smartstore.naver.com)·"
                    "브랜드스토어(brand.naver.com) 상품 페이지를 다른 가게 후보보다 앞에 둔다(후보 번호도 앞 번호). "
                    "검색 결과 페이지는 후보가 아니다. 웹 검색에 네이버 상품 페이지가 없으면 다른 가게 후보를 그대로 보여 주고, "
                    "네이버를 직접 확인한 것이 아니므로 '네이버에서는 못 찾았어요'라고 말하지 않는다.")


# 네이버를 쓰시는 분의 네이버 쇼핑 검색 버튼(의뢰인 결정, 2026-12-22). 네이버 쇼핑 검색 API 는 종료됐고 11번가 API 는 판매자만 쓸 수 있어,
# 상품을 대신 찾아 드리는 대신 검색 화면을 열어 직접 견주시게 한다(12/21 아버지 시험: 쿠팡 검색 화면에서 직접 고르는 것이 좋았다).
# 카카오 카드 버튼은 3개까지라 이 버튼 몫으로 후보를 하나 줄인다. 브릿지 NAVER_SEARCH_LABEL("네이버에서 찾아보기")과 버튼 이름을 맞춘다.
NAVER_BUTTON_LINE = "'네이버에서 찾아보기' 버튼을 누르면 네이버 쇼핑에서 더 비교해 보실 수 있어요. 위쪽은 광고일 수 있어요."
NAVER_BUTTON_NOTE = ("주로 사는 곳에 네이버가 있다. 물건을 새로 찾아 후보를 드리는 답에는 네이버 검색 버튼도 함께 드린다. "
                     "후보를 정한 뒤 make_search_links(브랜드 + 종류 + 사용자가 말한 특징·규격)를 한 번 부르고, 링크 줄 맨 아래에 번호 없이 "
                     "'네이버쇼핑: <naver_shopping>' 을 글자 그대로 쓴다. "
                     f"안내는 후보 줄 아래에 \"{NAVER_BUTTON_LINE}\" 한 줄로 한다. "
                     "버튼은 모두 합쳐 3개까지라 후보(쿠팡 상품·웹 후보 모두)를 줄인다: 쿠팡 검색 버튼이 있는 답은 후보 1개, 없는 답은 후보 최대 2개. "
                     "이 개수가 다른 규칙의 '최대 3개', '최대 2개'보다 먼저다. 드리지 않는 후보는 본문에도 쓰지 않고 record_item 으로 기록하지 않는다. "
                     "후보를 못 찾은 답에도 이 버튼을 드린다. 네이버 검색 버튼은 record_item 으로 기록하지 않는다. "
                     "붙이지 않는 답: 질문만 하는 답, 원하는 값 아래로 찾다가 '그 값 아래로는 못 찾았어요.'라고 하는 답, 확인받은 지난 물건을 다시 드리는 답(SKILL 1-d), 보내신 링크 확인, 고르신 물건 목록, "
                     "이번에만 '쿠팡에서만 찾아줘'라고 하신 답.")


# 쿠팡 검색어 순서(2026-11-25 사용자 결정, 같은 날 실사용 반영). 한 물건에 coupang_search 최대 3번.
# 실사용: "메구리즘 유자향"을 "메구리즘 유자"로 줄여 불렀더니 채움 결과(검색 결과 없음)가 왔다. "메구리즘 유자향"·
# "스팀 아이마스크 유자"는 정상 결과였다. 쿠팡 이름은 "멕리듬 …"이라 브랜드 표기가 달랐다.
# "R.LUX", "알럭스" 같은 유통 관련 말을 더하면 무관한 상품이 섞였다(용량·색·유통 관련 말은 넣지 않는다).
MAX_COUPANG_ATTEMPTS = 3
COUPANG_QUERY_ORDER = ("검색어 순서(한 물건에 coupang_search 최대 3번, attempt=1·2·3): "
                       "① 브랜드 + 사용자가 말한 특징을 말 그대로(예: '메구리즘 유자향'. '유자향'을 '유자'로 줄이지 않는다) "
                       "② 브랜드를 빼고 종류 + 특징(예: '스팀 아이마스크 유자향') ③ 브랜드만(예: '메구리즘'). "
                       "특징은 향·라인·시리즈 이름처럼 제품을 가르는 말이다. 용량·색·유통 관련 말(정품, 공식, 유통사 이름)은 넣지 않는다. "
                       "앞에서 쓴 검색어와 같아지거나 넣을 말이 없는 단계는 건너뛴다.")
# 쿠팡 파트너스 검색이 켜져 있을 때(2026-11-25 사용자 결정).
COUPANG_SEARCH_FIRST_NOTE = ("쿠팡을 같이 찾는다. 후보를 찾을 때 웹 검색보다 먼저 coupang_search 를 부른다. "
                             + COUPANG_QUERY_ORDER +
                             " 그 응답의 rules·next_step 을 따른다. 웹 검색은 세 번 다 맞는 것이 없을 때, 또는 브랜드를 짚어 말한 "
                             "물건인데 맞는 쿠팡 후보가 로켓배송이 아닌 것뿐일 때 한다.")


# 쇼핑 방식(사용자 결정, 2026-11-27). 결제 질문에서 사용자가 직접 고른다(profiles.effective_shop_mode).
# coupang_only: 결제할 수 없는 가게 링크는 쓸모없어 웹 검색을 하지 않는다(쿠팡 후보를 못 낸 답이 50초쯤 빨라진다).
# coupang_plus: 쿠팡 검색 버튼을 맨 앞에, 그 아래 웹 후보. no_coupang·"": 쿠팡 규칙 없음(지금 흐름 그대로).
SHOP_MODE_NOTE = ("이번 요청에만 다르게 찾아 달라고 하시면('다른 데서도 찾아줘', '쿠팡에서만 찾아줘') 이번 요청에만 그 방식으로 하고 "
                  "coupang_search·coupang_search_link 의 shop_mode 에 그 값(coupang_plus / coupang_only)을 넣는다. "
                  "'앞으로', '항상' 같은 말이 있을 때만 save_client_profile(shop_mode=…) 로 저장한다.")
COUPANG_ONLY_NOTE = ("쇼핑 방식이 '쿠팡만'이다(shop_mode=coupang_only). 웹 검색을 하지 않는다. coupang_search·coupang_search_link 에 "
                     "shop_mode='coupang_only' 를 넣고 그 응답의 rules·next_step 을 따른다.")
COUPANG_ONLY_OFF_NOTE = ("쇼핑 방식이 '쿠팡만'이다(shop_mode=coupang_only). 웹 검색을 하지 않는다. 후보를 드리는 답에서는 "
                         "make_search_links(정확한 상품명)의 coupang_query 로 \"쿠팡 앱에서는 '<coupang_query>'로 검색해 보세요\" 줄만 드린다. "
                         "'쿠팡에서는 못 찾았어요'라고 말하지 않는다.")
COUPANG_PLUS_NOTE = ("쇼핑 방식이 '쿠팡과 다른 가게도'다(shop_mode=coupang_plus). coupang_search·coupang_search_link 에 "
                     "shop_mode='coupang_plus' 를 넣는다. 쿠팡 상품 후보를 못 내면 쿠팡 검색 버튼을 맨 앞에, 그 아래 웹 후보를 둔다.")


# 쇼핑 방식을 아직 모르는 분(shop_mode "", 처음 온 분 포함)도 쿠팡을 같이 찾는다(의뢰인 결정, 2026-12-01).
# 12/1 23:00 실사용: 새 프로필의 첫 답이 11번가 후보만이었는데, 쿠팡 검색 화면에는 로켓배송 10,390원이 있었다(11번가 11,920원 + 배송비).
# 쿠팡이 늘 최적은 아니지만 최저가가 쿠팡에 있을 때 놓치지 않으려는 것이다. 쿠팡 검색이 꺼져 있으면 지금처럼 웹 검색만.
COUPANG_UNSET_NOTE = ("쇼핑 방식을 아직 모른다(shop_mode=\"\"). '쿠팡과 다른 가게도'(coupang_plus)처럼 찾는다: "
                      "coupang_search·coupang_search_link 에 shop_mode='coupang_plus' 를 넣는다. 쿠팡 상품 후보를 못 내면 "
                      "쿠팡 검색 버튼을 맨 앞에, 그 아래 국내 웹 후보를 둔다.")


# 고르는 기준(의뢰인 결정, 2026-12-22). 12/21 아버지 시험: 쿠팡 검색 화면에서 더 나은 것을 직접 고를 수 있어 좋았고,
# 값이 가장 중요할 때는 지금 답이 맞지 않았다. 찾기 전에 한 번 묻고, 싼 게 중요한 분께는 쿠팡 검색 버튼을 늘 맨 앞에 드린다.
# 쿠팡 API 는 최대 10개만 주고 값에 배송비가 빠져 있어 최저가인지 알 수 없다. 그래서 최저가라고 말하지 않는다.
# 질문 문구는 브릿지 PRIORITY_QUESTION_MARK("싼 게 중요하세요")와 맞춘다. 브릿지가 바로가기 두 개를 붙인다.
PRIORITY_QUESTION = "똑같은 게 중요하세요, 싼 게 중요하세요?"
ASK_PRIORITY_NEXT = ("고르는 기준을 아직 묻지 않았다. 물건을 찾아 달라는 부탁이면 검색 도구를 부르기 전에 ask_priority(client_id) 를 "
                     "한 번 부르고 그 응답의 note 를 따른다. 부르지 않는 때: 고르신 물건 확인 질문(confirm_phrase)을 하는 답, "
                     "'똑같은 거', '또 사고 싶어'처럼 같은 물건을 다시 사려는 부탁, '제일 싼 걸로'처럼 부탁에 기준이 이미 있을 때(이번에만 priority='price' 로 찾는다), "
                     "링크 확인, 고른 것 알려 주기, 고르신 물건 목록, 인사.")
# 12/22 15:20 실사용: "건전지 찾아줘"에 크기·개수·기준을 한 번에 물었고, 바로가기만 누르시자 크기를 모른 채 찾아 AA+AAA 섞인
# 세트가 1번으로 나갔다. 기준 질문은 혼자 묻고, 꼭 필요한 답(NEED_FIRST)은 그다음 턴에 찾기 전에 묻는다.
# 12/22 15:44 의뢰인: 건전지뿐 아니라 모든 물건을 이 방식으로. 물건 목록이 아니라 판단 기준과 묻는 법으로 적고, resolve_client 응답에도 싣는다(need_note).
NEED_FIRST = ("어떤 물건이든 찾기 전에 '이걸 모르고 사면 안 맞거나 못 쓰게 되는 것'이 있는지 본다. 예: 건전지·전구의 크기, 프린터 잉크·필터·부품이 "
              "들어갈 기계 이름, 기저귀·옷·신발 사이즈, 휴대폰 케이스의 기종. 그것이 대화·사진·프로필에 없으면 검색하지 않고 그것부터 묻는다. "
              "묻는 법: 전문 용어나 숫자만 묻지 않고, 눈으로 보거나 쓰는 곳으로 구별되는 보기를 2~4개 드리고 규격 이름은 괄호에 넣는다"
              "(예: '리모컨에 들어가는 가는 것(AAA), 그보다 조금 굵은 것(AA)'). 보기로 나눌 수 없으면 어디를 보면 되는지 알려 드리거나 "
              "사진을 부탁한다(예: '프린터에 적힌 이름을 알려 주시거나 사진을 찍어 보내 주세요'). 확실하지 않은 규격은 보기로 지어내지 않는다. "
              "사진으로 부탁하신 물건에는 이 질문을 더하지 않는다: 사진에서 읽은 값으로 하는 확인 질문 하나(SKILL 1-a·1-c)로 끝낸다. "
              "휴지·세제·국수처럼 어느 것을 사도 쓸 수 있는 물건은 묻지 않고 바로 찾는다. "
              "함께 물을 것이 있으면 그 메시지에 모은다. 답에 그 규격이 빠졌으면 그것만 한 번 더 묻는다. 모른다거나 아무거나 괜찮다고 하시면 넓게 찾는다. "
              "개수·예산·색처럼 몰라도 찾을 수 있는 것만 빠졌으면 묻지 않고 바로 찾는다.")
ASK_PRIORITY_NOTE = (f"이번 답은 '{PRIORITY_QUESTION}' 이 질문 하나만 글자 그대로 묻는다. 이번 턴에는 검색하지 않는다. "
                     "크기·개수·사이즈·사진 확인 같은 다른 질문은 섞지 않는다(바로가기를 누르시면 다른 질문에는 답하실 수 없다). 그 질문은 이 답을 받은 다음 턴에 한다. "
                     "사진으로 부탁하셨으면 무엇으로 보이는지(이름·특징)를 질문 위에 한 줄로 쓰되 묻지 않는다. "
                     "답('똑같은 게 중요해요' / '싼 게 중요해요' 또는 같은 뜻의 말)을 받으면 save_client_profile(priority='same' / 'price') 로 저장하고, "
                     "그 응답의 next_step 을 따른다. 답이 분명하지 않으면 저장하지 않고 "
                     "평소대로 찾는다. 다시 묻지 않는다. 앞 부탁이 대화에 없으면 저장하고 '어떤 물건을 찾아 드릴까요?'라고 묻는다.")
# 쓰면서 기준 알아 가기(12/22 의뢰인 결정). 질문 문구는 브릿지 PRICE_OFFER_MARK("앞으로 싼 것부터 볼까요")와 맞춘다. 바로가기 두 개가 붙는다.
PRICE_OFFER_QUESTION = "요즘 싼 걸 자주 고르시네요. 앞으로 싼 것부터 볼까요?"
PRICE_OFFER_YES = "네, 싼 것부터요"
PRICE_OFFER_NO = "아니요, 지금처럼요"
PRICE_OFFER_NOTE = (f"이번 답은 '적어 뒀어요' 한 줄을 쓰고, 줄을 바꿔 '{PRICE_OFFER_QUESTION}'를 글자 그대로 붙인다. 다른 질문은 섞지 않는다. "
                    "아직 기준을 바꾸지 않는다. "
                    f"'{PRICE_OFFER_YES}' 또는 같은 뜻의 답을 받으면 save_client_profile(priority='price') 로 저장하고, 다시 찾지 않고 "
                    "'네, 앞으로 싼 것부터 찾아 드릴게요.' 한 줄로만 답한다. "
                    f"'{PRICE_OFFER_NO}' 또는 같은 뜻의 답이면 저장하지 않고 '네, 지금처럼 찾아 드릴게요.' 한 줄로만 답한다. "
                    "답이 없거나 다른 말씀을 하시면 그 말씀을 따르고 다시 여쭙지 않는다.")
# 싼 게 중요한 분이 "똑같은 걸로 찾아줘"로 찾아 고르셨을 때(12/22 의뢰인 결정). 브릿지 SAME_OFFER_MARK("앞으로도 똑같은 것부터 볼까요")와 맞춘다.
SAME_OFFER_QUESTION = "앞으로도 똑같은 것부터 볼까요?"
SAME_OFFER_YES = "네, 똑같은 것부터요"
SAME_OFFER_NOTE = (f"이번 답은 '적어 뒀어요' 한 줄을 쓰고, 줄을 바꿔 '{SAME_OFFER_QUESTION}'를 글자 그대로 붙인다. 다른 질문은 섞지 않는다. "
                   "아직 기준을 바꾸지 않는다. "
                   f"'{SAME_OFFER_YES}' 또는 같은 뜻의 답을 받으면 save_client_profile(priority='same') 으로 저장하고, 다시 찾지 않고 "
                   "'네, 앞으로 똑같은 것부터 찾아 드릴게요.' 한 줄로만 답한다. "
                   f"'{PRICE_OFFER_NO}' 또는 같은 뜻의 답이면 저장하지 않고 '네, 지금처럼 찾아 드릴게요.' 한 줄로만 답한다. "
                   "답이 없거나 다른 말씀을 하시면 그 말씀을 따르고 다시 여쭙지 않는다.")
PRIORITY_SAVED_NEXT = (f"'{PRICE_OFFER_YES}'·'{SAME_OFFER_YES}'에 대한 저장이면 이미 물건을 고르신 뒤이니 찾지 않고 '네, 앞으로 싼 것부터 찾아 드릴게요.'·"
                       "'네, 앞으로 똑같은 것부터 찾아 드릴게요.' 한 줄로만 답한다. "
                       "그 밖에는 이렇게 한다: 기준을 저장했다. 저장했다는 말만 하지 않는다. 앞에 부탁하신 물건이 있으면 이어서 한다. " + NEED_FIRST +
                       " 사진으로 부탁하셨는데 물건 확인이 필요하면(SKILL 1-a·1-c) 그 확인을 지금 한다. 물을 것이 없으면 바로 그 기준으로 찾아 드린다.")
# 비쌀 때 원하는 값 묻기(12/24 의뢰인 요청). 아버지가 찾던 물건을 1번으로 찾고도 "좀 비싸다" 하고 접으셨다.
# 질문 문구는 브릿지 BUDGET_QUESTION_MARK("얼마쯤이면 괜찮으세요")와 맞춘다. 바로가기 값 두 개는 브릿지가 보여 드린 값으로 만든다.
# 기준을 아직 안 물은 분·처음 온 분에게도 필요해 priority_note 가 아니라 resolve_client 의 expensive_note 로 늘 싣는다.
BUDGET_QUESTION = "얼마쯤이면 괜찮으세요?"
BUDGET_SAME_NONE = "똑같은 건 그 값 아래로 못 찾았어요."
BUDGET_NONE = "그 값 아래로는 못 찾았어요."
BUDGET_JUST_CHEAPER = "그냥 더 싼 걸로"
BUDGET_RULE = (f"후보를 드린 뒤 '비싸다', '좀 비싸네', '부담돼요'처럼 값이 부담된다고만 하시면 이번 답은 '{BUDGET_QUESTION}' 이 질문 하나만 글자 그대로 묻는다. "
               "이번 턴에는 검색하지 않는다. 값의 보기는 글에 쓰지 않는다(바로가기로 따로 나간다). 찾기 전 질문 묶음에는 세지 않는다. "
               "묻지 않는 때: 원하는 값을 같이 말씀하셨을 때(바로 그 값으로 찾는다), '더 싼 거 찾아줘'처럼 다시 찾아 달라고 하셨을 때(바로 더 싼 것을 찾는다), "
               "아직 후보를 드리지 않았을 때(사진으로 다시 사시는 부탁에도 후보 전에는 이 질문을 더하지 않는다). "
               "'10만 원 아래', '십만원쯤'처럼 값을 말씀하시면 앞 답과 같은 물건을 그 값 이하로 다시 찾는다. coupang_search 에는 priority='price' 와 "
               "max_price_krw(예: 100000)를 넣고, 웹 후보도 배송비를 더한 값(배송비를 모르면 보인 값)이 그 값 이하인 것만 싼 순서로 낸다. "
               "이미 말씀하신 조건(크기·용량·개수·브랜드)은 그대로 지키고 다시 묻지 않는다. 다시 찾기·확인 횟수는 처음부터 센다. "
               "(1) 똑같은 물건(말씀하신 브랜드·제품, 사진 속 그 물건. 브랜드 없이 종류만 말씀하셨으면 말씀하신 조건에 맞는 것)이 그 값 이하면 그것부터 드린다. "
               f"(2) 없으면 '{BUDGET_SAME_NONE}'를 먼저 말하고 그 값 이하의 비슷한 물건을 드린다(대가성 문구가 있으면 그 바로 다음 줄. 웹 후보는 match='similar'). "
               f"(3) 비슷한 것도 없으면 '{BUDGET_NONE}'라고만 말한다. 버튼도 드리지 않고, 그 값을 넘는 것이나 조건이 다른 것으로 채우지 않는다. "
               "개수나 용량이 앞 후보보다 적어서 싼 것이면 그 개수·용량을 후보 줄의 옵션에 꼭 쓴다. "
               f"'{BUDGET_JUST_CHEAPER}'라고 하시면 '더 싼 걸로 찾아줘'와 똑같이 한다. "
               "원하는 값과 고르는 기준은 저장하지 않는다(notes 에도 적지 않는다). '값이 내려가면 알려 드릴게요'처럼 나중 일을 약속하지 않는다. "
               "'최저가', '제일 싸요'라고 말하지 않는다. 이렇게 찾은 것을 고르시면 record_item(status='chosen', asked_cheap=true) 로 남긴다.")
# 바로가기 "더 싼 걸로 찾아줘"(브릿지 QUICK_CHEAPER, 12/22 의뢰인 결정). priority_note 와 싼 순서 검색의 rules 에 싣는다.
CHEAPER_RULE = ("'더 싼 걸로 찾아줘'라고 하시면 앞 답과 같은 물건을 이번에만 priority='price' 로 다시 찾는다. 기준은 저장하지 않는다. 사용자가 말한 "
                "조건(크기·용량·브랜드)은 그대로 지키고 다시 묻지 않는다. 앞 답에서 드린 것보다 싼 것만 낸다(개수가 다르면 1개 값으로 견준다). "
                "싼 것이 없으면 안내 문장 대신 '앞에서 보여 드린 것보다 싼 건 못 찾았어요.'라고 쓰고, 쿠팡을 쓰는 분이면 쿠팡 검색 버튼 하나를 드린다. "
                f"그 문장 바로 뒤에 '{BUDGET_QUESTION}'를 글자 그대로 붙인다(이 물건에서 이미 여쭤봤으면 붙이지 않는다). "
                "이렇게 찾은 것을 고르시면 record_item(status='chosen', asked_cheap=true) 로 남긴다.")
# 바로가기 "똑같은 걸로 찾아줘"(브릿지 QUICK_SAME, 12/22 의뢰인 결정). 싼 순서로 드린 답에 붙는다. "치약 찾아줘"처럼 무엇과 똑같은 것인지
# 모르면 먼저 여쭤본다. 쿠팡에서 고르신 기록은 사용자가 말한 이름뿐이라(약관) 브랜드·주소가 없으면 어느 물건인지 알 수 없다.
SAME_ASK = "쓰시던 게 어떤 거예요? 이름을 알려 주시거나 사진을 찍어 보내 주세요."
SAME_RULE = ("'똑같은 걸로 찾아줘'라고 하시면 앞 답과 같은 물건을 이번에만 priority='same' 으로 다시 찾는다. 기준은 저장하지 않는다. 이번에는 priority=price 규칙"
             "(싼 순서, 쿠팡 검색 버튼 맨 앞)을 쓰지 않는다. 무엇과 똑같은 것인지부터 본다: (1) 이 부탁에 사진이나 브랜드·제품 이름이 있으면 그 물건을 바로 찾는다. "
             "(2) 없으면 같은 종류의 고르신 기록(chosen) 중 brand 나 url 이 있는 것의 confirm_phrase 로 확인한다. 그 확인에 이미 '새로 찾아줘'라고 하셨으면 (3)으로 간다. "
             f"(3) 둘 다 없으면 찾지 않고 '{SAME_ASK}'라고만 묻는다. 모른다고 하시면 더 묻지 않고 넓게 찾는다. "
             "이렇게 찾은 것을 고르시면 record_item(status='chosen', asked_same=true) 로 남긴다.")
PRIORITY_NOTE = ("고르는 기준(priority)은 same(똑같은 게 중요) / price(싼 게 중요)이다. '이번엔 싼 걸로', '제일 싼 걸로 찾아줘'처럼 이번 부탁에만 "
                 "하신 말이면 저장하지 않고 이번에만 coupang_search·coupang_search_link 의 priority 에 'price' 를 넣고 "
                 "웹 후보도 싼 순서로 둔다. '똑같은 거', '또 사고 싶어'라고 하신 부탁은 이번에만 priority='same' 이다. '앞으로', '항상', '이제부터' 같은 말이 있거나 "
                 "'싼 게 중요해요', '똑같은 게 중요해요'라고 하시면 save_client_profile(priority=…) 로 바꾼다. 바꾸기만 하신 말이면 한 줄로 답한다: "
                 "price → '네, 앞으로 싼 것부터 찾아 드릴게요.' / same → '네, 앞으로 똑같은 것부터 찾아 드릴게요.' " + CHEAPER_RULE + " " + SAME_RULE)
NO_LOWEST_CLAIM = "'최저가', '제일 싸요', '가장 싼'이라고 말하지 않는다(모든 가게를 본 것이 아니고 배송비를 모를 수 있다)."
PRICE_FIRST_NOTE = ("이분은 싼 게 중요하다(priority=price). 웹 후보는 국내 후보 중 배송비를 더한 값(배송비를 모르면 보인 값)이 싼 순서로 둔다. "
                    "네이버·공식몰을 앞에 두는 순서보다 이 순서가 먼저다. 개수가 다르면 1개 값으로 견준다. " + NO_LOWEST_CLAIM)
PRICE_COUPANG_NOTE = ("priority=price 이므로 coupang_search·coupang_search_link 에 priority='price' 를 넣는다. 쿠팡 상품 후보가 있어도 "
                      "쿠팡 검색 버튼을 링크 줄 맨 앞에 드린다(그 응답의 rules).")


def _place_rules(profile: dict[str, Any] | None) -> list[str]:
    rules = []
    price = bool(profile) and profile["preferences"]["priority"] == "price"
    mode = profiles.effective_shop_mode(profile)   # 프로필이 없으면(처음 온 분) ""
    enabled = coupang_partners.is_enabled()
    if mode == "coupang_only":
        rules.append(COUPANG_ONLY_NOTE if enabled else COUPANG_ONLY_OFF_NOTE)
    elif mode == "coupang_plus":
        rules.append(COUPANG_SEARCH_FIRST_NOTE if enabled else COUPANG_FIRST_NOTE)
        if enabled:
            rules.append(COUPANG_PLUS_NOTE)
    elif mode == "" and enabled:                    # 꺼져 있으면 지금처럼 쿠팡 규칙 없음(웹 검색만)
        rules += [COUPANG_SEARCH_FIRST_NOTE, COUPANG_UNSET_NOTE]
    if mode != "coupang_only" and not price and profiles.has_naver(profile):   # 쿠팡만이면 웹 검색을 하지 않으니 네이버 규칙도 없다
        rules.append(NAVER_FIRST_NOTE)                                         # 싼 게 중요하면 네이버보다 값 순서가 먼저다
    if mode != "coupang_only" and profiles.has_naver(profile):   # 싼 게 중요한 분께도 드린다(직접 견주실 수 있다)
        rules.append(NAVER_BUTTON_NOTE)
    if mode in ("coupang_only", "coupang_plus", "") and enabled:
        rules.append(SHOP_MODE_NOTE)
    if price:
        if mode != "coupang_only":
            rules.append(PRICE_FIRST_NOTE)
        if mode != "no_coupang" and enabled:
            rules.append(PRICE_COUPANG_NOTE)
    return rules


# f3f5b0c 실사용: 확인 질문 앞에 "사진을 확인했습니다. 베이지색 털 귀마개네요. 프로필에 비슷한 걸 찾아 드린 기록이 있습니다."가
# 붙었다(합쇼체, 내부 용어, 군말). 확인 문장처럼 도구 응답에 싣는다.
CONFIRM_NOTE = ("지난 물건을 확인할 때는 답의 첫 글자부터 그 item 의 confirm_phrase 를 글자 그대로 쓴다. 그 앞에 사진 설명"
                "('사진을 확인했어요', '○○네요')이나 기록 이야기를 붙이지 않는다. '프로필', '기록', '저장', '도구' 같은 말은 "
                "사용자에게 하지 않는다. 말투는 해요체('~해요', '~세요')만 쓰고 '~습니다', '~합니다'는 쓰지 않는다.")


# 12/1 의뢰인 결정: 확인 질문은 고르신 것(chosen)에만. 보여 주기만 한 found 로는 묻지 않는다.
FOUND_NOTE = ("status=found 기록(찾아 드리기만 한 것)으로는 '지난번에 …' 확인 질문을 하지 않는다. 같은 물건을 다시 물으셔도 묻지 않고 "
              "새로 찾는다. found 기록은 이미 나온 조건(브랜드·옵션)을 다시 묻지 않는 데에만 쓴다.")


def _with_place_rules(out: dict[str, Any], profile: dict[str, Any] | None) -> dict[str, Any]:
    rules = _place_rules(profile)
    if rules:
        out["place_rules"] = rules
    if profile:
        out["shop_mode"] = profiles.effective_shop_mode(profile)   # 저장값, 없으면 places 로 판정한 값
        prefs = profile["preferences"]
        out["priority"] = prefs["priority"]
        out["priority_note"] = PRIORITY_NOTE if prefs["priority"] or prefs["priority_asked_on"] else ASK_PRIORITY_NEXT
    items = (profile or {}).get("items") or []
    if any(it.get("status") == "chosen" for it in items):
        out["confirm_note"] = CONFIRM_NOTE
    if any(it.get("status") == "found" for it in items):
        out["found_note"] = FOUND_NOTE
    return out


@mcp.tool()
def resolve_client(channel: str, channel_user_id: str) -> dict[str, Any]:
    """대화 시작 시 가장 먼저 부른다. 채널 + 사용자 ID 로 저장된 프로필을 찾는다.
    channel 은 "kakao", channel_user_id 는 메시지 앞 [channel=kakao user_id=...] 의 user_id 값이다.
    반환: found, client_id(record_item 에 쓸 값), profile, items_omitted, place_rules(있을 때만),
    shop_mode(coupang_only 쿠팡만 | coupang_plus 쿠팡과 다른 가게도 | no_coupang 쿠팡 안 씀 | "" 아직 안 고름).
    profile.items 는 고르신 것(chosen) 전부 + 찾아 드린 것(found) 최근 10건만 담는다(최신이 앞).
    확인 질문은 고르신 것(status=chosen)에만 한다. chosen item 에만 confirm_phrase 가 있고, 그것을 그대로 쓴다.
    confirm_note 가 있으면 따른다(확인 질문은 바로 그 문장으로 시작한다). found_note 가 있으면 따른다(found 로는 묻지 않는다).
    확인받은 chosen item 에 url 이 있으면 다시 검색하지 않고 그 주소를 드린다(seen_price_krw 는 그 날짜에 본 가격).
    쿠팡 chosen(url 없음)은 다시 검색한다.
    priority: 고르는 기준("same" 똑같은 게 중요 | "price" 싼 게 중요 | "" 모름). priority_note 를 따른다(찾기 전에 한 번 묻기, 말로 바꾸기).
    need_note: 물건을 찾아 달라는 부탁이면 찾기 전에 따른다(모르면 못 쓰게 되는 것만 먼저, 쉬운 보기로 묻기).
    expensive_note: 후보를 드린 뒤 비싸다고 하시거나 원하는 값을 말씀하시면 따른다(값 묻기, 그 값 아래로 다시 찾기).
    place_rules 가 있으면 후보를 드리는 답에서 반드시 따른다. items_omitted 는 빼고 돌려준 오래된 found 건수.
    found=false 면 처음 온 분이다."""
    cid = profiles.resolve_client_id(channel, channel_user_id)
    view, omitted = _view_response(cid)
    return _with_place_rules({"found": cid is not None, "client_id": cid, "profile": view, "items_omitted": omitted,
                              "need_note": NEED_FIRST, "expensive_note": BUDGET_RULE}, view)


@mcp.tool()
def get_client_profile(client_id: str) -> dict[str, Any]:
    """client_id 로 프로필을 읽는다. 없으면 exists=false. 보통은 resolve_client 를 쓴다.
    client_id 자리에 카카오 user_id 를 넣어도 찾아 준다. items 는 resolve_client 와 같은 방식으로 줄여 돌려준다."""
    cid = client_id if profiles.get_profile(client_id) is not None else profiles.resolve_client_id("kakao", client_id)
    view, omitted = _view_response(cid)
    return _with_place_rules({"exists": view is not None, "profile": view, "items_omitted": omitted}, view)


@mcp.tool()
def save_client_profile(channel: str, channel_user_id: str, display_name: str = "", top_size: str = "",
                        bottom_size: str = "", shoe_size_mm: str = "", height_cm: str = "", body_notes: str = "",
                        delivery_region: str = "", likes: list[str] | None = None,
                        dislikes: list[str] | None = None, brands_avoid: list[str] | None = None,
                        price_sensitivity: str = "", notes: list[str] | None = None,
                        payment_places: list[str] | None = None, payment_by: str = "",
                        payment_place: str = "", shop_mode: str = "", priority: str = "") -> dict[str, Any]:
    """프로필을 저장하거나 고친다(같은 사용자면 합친다). 정해진 필드만 받는다. 다른 키는 만들지 않는다.
    channel="kakao", channel_user_id=<[channel=kakao user_id=...] 의 user_id> 는 필수.
    display_name: 부를 호칭(예: 어머니). top_size/bottom_size: 예 "55", "M". shoe_size_mm: 예 "235".
    delivery_region: 배송 지역(시·군 정도, 정확한 주소는 받지 않는다). likes/dislikes: 좋아하는 것/싫어하는 것 목록.
    payment_places: 주로 사는 곳 목록. 여러 곳을 말하면 모두 넣는다(가게마다 20자 이내, 5곳까지, 예: ["쿠팡", "네이버"]).
    새로 말하면 이전 목록을 바꾼다. payment_place 는 옛 한 줄 형식("쿠팡, 네이버")이며 나눠서 넣는다.
    payment_by: "self"(본인) | "family"(다른 가족).
    shop_mode: 쇼핑 방식 질문("쿠팡에서만 사세요, 다른 데서도 사세요?")의 답. "coupang_only"(쿠팡에서만) |
    "coupang_plus"(다른 데서도) | "no_coupang"("쿠팡 안 써요" 같은 답). 저장한 뒤 다시 검색하지 않고 한 줄로 답한다(ask_payment_note).
    priority: 고르는 기준. "same"(똑같은 게 중요해요) | "price"(싼 게 중요해요). ask_priority 질문의 답이거나 사용자가 바꾸자고 할 때.
    저장한 뒤 next_step 을 따른다(꼭 필요한 규격이 비어 있으면 그것부터 묻고, 아니면 앞에 부탁하신 물건을 바로 찾는다).
    payment_by 는 묻지 않는다. 사용자가 먼저 말할 때만 저장한다. 나중에 "앞으로", "항상" 같은 말과 함께 바꾸시면 그때만 바꾼다.
    saved=false 면 저장되지 않은 것이다. 그때는 "기억해 둘게요"라고 말하지 않는다.
    결제 방식은 물어본 적이 있든 없든(asked_on), 사용자가 말하면 언제든 저장한다.
    결제 정보(카드·계좌)와 다른 사람 연락처는 받지 않는다.
    notes: 위에 없는 기타 메모 목록(예: "라인댄스를 함"). 빈 값은 기존 값을 지우지 않고, 목록은 합친다."""
    try:
        profile, created = profiles.upsert_profile(
            channel, channel_user_id, display_name=display_name, top_size=top_size, bottom_size=bottom_size,
            shoe_size_mm=shoe_size_mm, height_cm=height_cm, body_notes=body_notes, delivery_region=delivery_region,
            likes=likes, dislikes=dislikes, brands_avoid=brands_avoid, price_sensitivity=price_sensitivity,
            notes=notes, payment_place=payment_place, payment_by=payment_by, payment_places=payment_places,
            shop_mode=shop_mode, priority=priority)
    except ValueError as e:
        return {"saved": False, "error": str(e)}
    view, _ = profiles.agent_view(profile)
    out = {"saved": True, "created": created, "client_id": profile["client_id"], "profile": view}
    if str(priority or "").strip():
        out["next_step"] = PRIORITY_SAVED_NEXT
    return _with_place_rules(out, view)


_priority_log = logging.getLogger("hyojason.ask_priority")
if not _priority_log.handlers:
    _ph = logging.StreamHandler(sys.stderr)
    _ph.setFormatter(logging.Formatter("%(message)s"))
    _priority_log.addHandler(_ph)
    _priority_log.setLevel(logging.INFO)
    _priority_log.propagate = False


@mcp.tool()
def ask_priority(client_id: str) -> dict[str, Any]:
    """고르는 기준(똑같은 것 / 싼 것)을 이번 답에서 물어도 되는지 정한다. resolve_client·save_client_profile 의 priority_note 가
    부르라고 할 때만, 물건을 찾기 전에 한 번 부른다. client_id 는 그 도구가 준 값.
    도구가 평생 한 번만 ask=true 를 준다. true 면 note 대로 question 을 묻고 이번 턴에는 검색하지 않는다. 다른 질문과 섞지 않는다. false 면 기준을 묻지 않는다."""
    try:
        ask, priority = profiles.ask_priority(client_id)
    except ValueError as e:
        _priority_log.info("path=ask_priority outcome=no_profile")
        return {"ask": False, "priority": "", "note": f"{e}. 이번에는 묻지 않고 찾는다."}
    _priority_log.info("path=ask_priority outcome=%s", "ask" if ask else "skip")
    if ask:
        return {"ask": True, "question": PRIORITY_QUESTION, "note": ASK_PRIORITY_NOTE}
    return {"ask": False, "priority": priority, "note": "기준은 묻지 않는다. " + NEED_FIRST + " " + PRIORITY_NOTE}


# 답 쓰는 순서(사용자 결정, 2026-11-26). 실사용: 상품 답을 쓴 뒤 record_item 을 여러 번 부르고 마지막에 영어 작업 보고를
# 썼는데, 사용자에게는 그 마지막 글만 나갔다. record_item 응답(성공·거절 모두)에 항상 싣는다.
ANSWER_NOTE = ("기록은 사용자에게 보낼 답을 쓰기 전에 끝낸다. 도구 호출을 모두 끝낸 뒤 마지막에 쓰는 글 하나만 사용자에게 전달된다. "
               "그 글에 후보와 링크를 전부 담는다. 도구 호출 뒤에 요약·보고·사과를 쓰지 않는다. 한국어 해요체로만.")
# record_item 이 한 요청에 몇 번 불렸는지 보려는 로그(11/26 실사용에서 알 수 없었다). 이름·주소·사용자 ID 는 남기지 않는다.
_record_log = logging.getLogger("hyojason.record_item")
if not _record_log.handlers:
    _rh = logging.StreamHandler(sys.stderr)
    _rh.setFormatter(logging.Formatter("%(message)s"))
    _record_log.addHandler(_rh)
    _record_log.setLevel(logging.INFO)
    _record_log.propagate = False


@mcp.tool()
def record_item(client_id: str, status: str, name: str, brand: str = "", options: dict[str, str] | None = None,
                seller: str = "", seen_price_krw: int | None = None, url: str = "",
                match: str = "", asked_cheap: bool = False, asked_same: bool = False) -> dict[str, Any]:
    """찾아 드린 물건(status="found")과 사용자가 고른 물건(status="chosen")을 프로필에 남긴다. client_id 는 resolve_client 가 준 값.
    name: 제품 이름(필수). brand: 브랜드(모르면 비움). options: 그 물건에서 갈리는 것 {"용량": "240ml", "색": "네이비"} (6개까지).
    seller: 판매처 이름. seen_price_krw: 그때 본 실제 판매가(원, 줄 그어진 정가가 아님). 적혀 있던 경우만, 모르면 비운다.
    url: 답에 링크로 드린 상품 페이지 주소(도구·검색 결과가 준 그대로). 검색 결과 페이지 주소는 넣지 않는다.
    크라우드펀딩(와디즈·텀블벅) 주소는 거절된다(후보가 아니다).
    쿠팡 파트너스 주소(link.coupang.com)도 거절된다(약관상 저장 금지). 쿠팡 후보를 드린 답은 물건 하나에 한 번만 부른다:
    name 은 사용자가 말한 말 그대로, brand 는 사용자가 말했을 때만, seller="쿠팡", url·seen_price_krw 비움. 후보마다 부르지 않는다.
    부르는 때: 사용자에게 보낼 답을 쓰기 전(answer_note).
    match: found 일 때 반드시 채운다. "same" = 찾던 그 물건으로 드림(브랜드·제품명이 확인된 경우),
    "similar" = "똑같은 건 못 찾았고 비슷한 것"·"닮은 제품"으로 드림(브랜드를 모르는 사진이면 항상 similar).
    chosen 은 반드시 그 후보의 seller 를 넣는다(비우면 같은 물건의 기록 중 맨 앞 줄이 chosen 이 된다).
    바로가기 "N번으로 할게요"가 오면 바로 앞 답의 N번 후보를 다시 검색하지 않고 chosen 으로 기록한다(SKILL 7-a).
    asked_cheap: chosen 일 때만. 이 물건을 찾으면서 사용자가 "싼 걸로", "더 싼 거 없어?"(바로가기 "더 싼 걸로 찾아줘"도)처럼 싼 것을 찾아 달라고 직접 말하셨으면 true.
    고르신 것의 값이 싸 보인다는 이유로는 true 로 하지 않는다(짐작하지 않는다). 모르면 비운다.
    asked_same: chosen 일 때만. 사용자가 "똑같은 걸로 찾아줘"라고 하셔서 다시 찾은 것을 고르셨으면 true. asked_cheap 과 함께 넣지 않는다(나중에 하신 말만).
    same_offer_note 가 있을 때만 그대로 따라 똑같은 것부터 볼지 여쭤본다.
    price_offer_note 가 있을 때만 그대로 따라 싼 것부터 볼지 여쭤본다. 없으면 여쭤보지 않는다.
    결제했는지는 알 수 없으므로 기록하지 않는다. 날짜는 서버가 채운다.
    같은 날 같은 브랜드·이름·옵션의 found 를 chosen 으로 남기면 그 항목이 chosen 으로 바뀐다(판매처가 둘 다 적혀 있고 다르면
    다른 기록으로 남는다). 최근 50건까지 보관.
    ask_payment 가 true 일 때만 이번 답 끝에 결제 방식 질문을 붙인다. 도구가 평생 한 번만 true 를 준다.
    결제 질문은 후보와 링크를 모두 쓴 답의 맨 끝에만 붙인다. 결제 질문만 있는 답은 쓰지 않는다(ask_payment_note)."""
    try:
        item, ask_payment, merged = profiles.record_item(client_id, status=status, name=name, brand=brand,
                                                         options=options, seller=seller, seen_price_krw=seen_price_krw,
                                                         url=url, match=match)
    except ValueError as e:
        reason = "rejected_coupang_url" if str(e) == profiles.COUPANG_RECORD_ERROR else "rejected"
        _record_log.info("path=record_item outcome=%s status=%s", reason, status if status in profiles.ITEM_STATUSES else "?")
        return {"recorded": False, "error": str(e), "ask_payment": False, "answer_note": ANSWER_NOTE}
    _record_log.info("path=record_item outcome=%s status=%s", "merged" if merged else "recorded", item["status"])
    out = {"recorded": True, "item": item, "ask_payment": ask_payment, "answer_note": ANSWER_NOTE}
    if item["status"] == "found":   # 쿠팡을 거치지 않는 답(웹 후보)에도 후보 줄 규칙을 싣는다(12/1)
        out["line_note"] = CANDIDATE_LINE_RULE
    if ask_payment:  # 11/20 실사용: 후보를 기록하고도 답에 결제 질문만 써서 후보가 사라졌다
        out["ask_payment_note"] = ASK_PAYMENT_NOTE
    if status == "chosen" and asked_same:
        offer = profiles.note_same_pick(client_id)
        _record_log.info("path=same_pick outcome=%s", "ask" if offer else "skip")
        if offer:
            out["same_offer_note"] = SAME_OFFER_NOTE
    elif status == "chosen" and asked_cheap:
        offer = profiles.note_price_pick(client_id)
        _record_log.info("path=price_pick outcome=%s", "ask" if offer else "skip")
        if offer:
            out["price_offer_note"] = PRICE_OFFER_NOTE
    if status == "found":
        out = _with_place_rules(out, profiles.get_profile(client_id))
    return out


# ---------- 검색 ----------

# 네이버 쇼핑 검색 API 는 2026-07-31 종료(네이버 개발자센터 공지, 사용자 확인). 이 경로는 지우지 않고 남겨 둔다.
# 키가 없으면 has_credentials 가 False 라 호출하지 않는다.
async def _naver_provider(query: str, max_results: int, sort: str) -> dict[str, Any]:
    return {"items": await naver.search(query, max_results=max_results, sort=sort), "error": None}


# (이름, 키가 있는지, 검색 함수). 키가 있는 provider 만 순서대로 시도한다. 키 없는 provider 는 요청하지 않는다.
# 쿠팡 임시 스크레이퍼(coupang_scrape)는 키 없이 쿠팡에 자동 요청을 보내고 매번 403 이라 기본 경로에서 뺐다.
# 쿠팡 파트너스는 여기서 뺐다(2026-11-25): 여기 두면 쿠팡을 쓰지 않는 분에게도 쿠팡 결과가 나가고 호출 한도도 두 번 쓴다.
# 쿠팡은 주로 사는 곳에 쿠팡이 있는 분에게만 coupang_search 로 찾는다.
SEARCH_PROVIDERS = (
    ("naver_shopping", naver.has_credentials, _naver_provider),            # 2026-07-31 종료된 API (naver.py 참고)
)


@mcp.tool()
async def search_products(query: str, max_results: int = 20, sort: str = "sim") -> dict[str, Any]:
    """상품을 찾는다. sort: sim(정확도) | asc(가격 낮은순) | dsc | date (네이버에만 적용).
    반환 items[].url을 check_product(product_url=…)에 넘길 것.
    provider: 네이버(키 있을 때). 쿠팡은 여기서 찾지 않는다(coupang_search).
    실제 결과가 없으면 items=[] 와 fallback="web_search" 를 돌려준다. 그때는 SKILL 3-b(웹 검색 후보)로 간다.
    """
    tried = []
    for name, ready, run in SEARCH_PROVIDERS:
        if not ready():
            continue
        try:
            r = await run(query, max_results, sort)
        except Exception as e:  # provider 하나가 실패해도 다음으로 넘어간다
            r = {"items": [], "error": f"exception:{type(e).__name__}"}
        items = [x for x in r["items"] if x.get("source") != "mock"]  # 가짜 예시 상품은 절대 내보내지 않는다
        if items:
            return {"query": query, "count": len(items), "items": items, "provider": name}
        tried.append({"provider": name, "error": r.get("error") or "no_results"})
    return {"query": query, "count": 0, "items": [], "fallback": "web_search", "next_step": NO_RESULT_NEXT_STEP,
            "tried": tried}


NO_RESULT_NEXT_STEP = (
    "검색 API 결과가 없다. 여기서 끝내거나 링크를 달라고 하지 말고, web_search 로 상품 페이지 후보를 찾는다(SKILL 3-b). "
    "상품 페이지만 최대 3개(검색 결과·블로그·광고·쿠팡 링크 제외), 후보마다 검색 결과에서 확인된 사실로 한 줄, "
    "가격·재고·도착일은 보인 것만 말하고 '링크에서 꼭 확인하세요'. 하나도 못 찾았을 때만 못 찾았다고 말한다."
)


# ---------- 쿠팡 파트너스 검색 ----------

# 답 규칙(사용자 결정, 2026-11-25). 글 규칙만으로는 잘 안 지켜져 도구 응답에 싣는다(ask_payment_note 와 같은 방식).
# 12/1 실사용(claude-sonnet-5-5): 규칙에 없는 말을 보탰다. "유자향은 검색에 안 나왔고 무향만 보였어요"(쿠팡 검색 화면 맨 위에
# 로켓배송 유자향 10,390원이 있었다), "가장 싼 쪽이에요", "많이 쓰시면 3팩이 나아요", "검색 결과에 12,500원", "메구리즘 멕리듬"
# (브랜드 표기 둘), "🔎 쌀소면으로 세 개 찾았어요". 후보 줄에 쓸 수 있는 것을 좁힌다(사용자 결정, 2026-12-01).
CANDIDATE_LINE_RULE = ("후보 줄은 '제품 이름 · 옵션 · 가격'과 규칙에 정해진 덧붙임(배송 문구, 확인 문구)만 쓴다. 고른 이유·권유·평가"
                       "('가장 싼 쪽이에요', '많이 쓰시면 이게 나아요' 등)를 덧붙이지 않는다. 가격은 '지금 약 …원' 꼴로만 쓰고 "
                       "'검색 결과에 …원'이라고 쓰지 않는다. 제품 이름에 브랜드 표기를 둘 붙여 쓰지 않는다(그 가게에 적힌 이름대로). "
                       "이모지를 쓰지 않는다.")
COUPANG_RULES = [
    "답의 맨 첫 줄은 disclosure 문장을 글자 그대로 쓴다. 다른 어떤 말보다 앞에 두고, 조건을 붙이거나 줄이지 않는다.",
    "거르기는 상품 name 으로 한다. 브랜드를 말한 요청이면 그 브랜드의 상품만 남긴다. 다른 표기(음차, 한국 판매명, 영문)로 "
    "적힌 같은 브랜드는 같은 브랜드로 본다(예: '메구리즘'과 '멕리듬'). 표기가 다르면 답에 한 줄로 밝힌다"
    "(예: \"쿠팡에서는 '멕리듬'이라는 이름으로 팔아요\"). 같은 브랜드인지 확신이 없으면 버리지 않고 그 후보에 "
    "'같은 브랜드인지 확인해 주세요'를 붙인다. 말하지 않은 세트 상품은 버린다. "
    "향·라인 이름이 다르면 다른 제품이다(예: '버베인 아그륌', '시트러스 버베나'는 '버베나'와 다른 향).",
    "용량·색·향 같은 조건은 사용자가 말한 값이 name 에 그 값 하나로 적혀 있을 때만 맞다고 말한다. name 에 여러 값이 "
    "나열돼 있으면 그 상품은 후보에서 뺀다. name 에 아예 없을 때만 '용량은 들어가서 골라 주세요'처럼 말한다.",
    "옵션이 나열된 상품: name 에 옵션이 여러 개 나열돼 있으면(택1, a/b/c 꼴) 같은 상품의 줄마다 다른 옵션이고, 줄의 url 은 "
    "그 옵션 하나의 페이지로 가서 다른 옵션으로 바꿀 수 없다. 사진(image)은 보지 않는다. 사용자가 그중 하나를 말했으면 "
    "그 상품은 후보에서 빼고 '들어가서 골라 주세요'라고 하지 않는다. 사용자가 옵션을 말하지 않았으면 후보로 내되 "
    "'이 링크가 어느 향(옵션)인지는 들어가서 확인해 주세요'를 붙인다.",
    "브랜드를 짚어 말한 물건(화장품 등)은 값보다 유통 경로가 먼저다. 맞는 후보 중 로켓배송인 것(대표 줄이 로켓이거나 rocket_option)이 있으면 그 상품을 링크로 내고 로켓을 앞에 둔다. "
    "맞는 쿠팡 후보가 로켓이 아닌 것뿐이면 거기서 끝내지 않고 웹 검색(SKILL 3-b)도 한다. 그 뒤 쿠팡 후보의 name 에 해외 판매 표시"
    "(Amazon, 직구, 해외, 구매대행, 일본 한정 같은 말)가 있거나, 같은 양으로 견줘 웹 후보보다 눈에 띄게 비싸면(대략 1.5배 이상) "
    "그 쿠팡 후보는 뺀다. 그렇지 않으면 웹 후보 뒤에 두고 '판매자와 배송을 들어가서 확인해 주세요'를 붙인다. "
    "'공식', '정품', 유통사 이름을 확인한 것처럼 말하지 않는다. 물으시면 '공식 유통인지는 제가 확인하지 못했어요'.",
    "브랜드가 중요하지 않은 물건은 name 에 해외 판매 표시(Amazon, 직구, 해외, 구매대행, 일본 한정 같은 말)가 있는 후보만 빼고, "
    "조건에 맞는 것 중 싼 순서로 둔다.",
    "후보는 최대 3개, 상품마다 '제품 이름 · 옵션 · 가격' 한 줄. 가격은 '지금 약 19,000원, 들어가시면 달라질 수 있어요'처럼 "
    "확정하지 않는다. price_varies 가 true 면 '약 19,000원부터, 옵션에 따라 달라요'로 말한다. 단, 옵션이 나열된 상품은 "
    "링크로 낸 줄의 price_krw 하나로 '약 …원'이라고 말한다(그 링크는 그 옵션 하나의 페이지다).",
    "is_rocket 이면 '로켓배송'이라고만 하고 배송비는 단정하지 않는다. '무료배송'은 is_free_shipping 이 true 일 때만 말한다. "
    "둘 다 아니면 '배송비가 더 붙을 수 있어요'.",
    "링크 줄은 'N번 쿠팡: url' 로 쓰고 url 은 글자 하나 바꾸지 않는다(카카오에서 '쿠팡에서 보기' 버튼이 된다). "
    "쿠팡 링크에는 check_candidates 를 부르지 않는다.",
    "record_item 에는 쿠팡에서 받은 이름·가격·링크를 넣지 않는다. 쿠팡 후보를 드린 답은 물건 하나에 record_item 한 번. "
    "name 은 사용자가 말한 말 그대로(예: '쌀 소면'), brand 는 사용자가 말했을 때만, seller='쿠팡', url·seen_price_krw 비움. "
    "후보마다 기록하지 않는다. 쿠팡 기록은 다음에 다시 물으시면 다시 검색한다.",
    ANSWER_NOTE,
    CANDIDATE_LINE_RULE,
    "거른 뒤 맞는 상품이 하나도 없으면 바로 웹 검색으로 가지 않는다. 이 응답의 next_if_no_match 를 따른다"
    "(검색어 순서대로 다시 찾기, 한 물건에 최대 3번).",
    "쿠팡 상품 후보를 하나도 내지 못한 답(세 번 다 못 찾음, 옵션이 나열돼 뺌, 위 규칙으로 뺌)에는 coupang_search_link 를 "
    "한 번 불러(검색어: 브랜드 + 사용자가 말한 특징, 용량·색·유통 관련 말 제외) 그 응답의 rules 대로 쿠팡 검색 버튼을 마지막에 붙인다. "
    "unavailable 이면 버튼 없이 넘어간다.",
    "순서(답이 늦지 않게): coupang_search 를 다시 부를 때는 사이에 다른 도구를 부르지 않고 이어서 부른다. 쿠팡 상품 후보를 못 낸 것으로 "
    "정해지면 coupang_search_link 를 먼저 부르고 그다음 웹 검색을 한다(시간이 모자라도 쿠팡 검색 버튼은 남도록).",
]
# 11/25 23:27~23:59 실사용: 검색 API 가 뭐라도 돌려주면 그걸 후보로 드렸다(해외 구매대행 60,140원, 같은 날 웹 후보 11번가 12,500원).
# 쿠팡 사이트에는 로켓배송 상품이 있는데 검색 API 에는 안 나왔다. 멀쩡한 후보가 아니면 쿠팡 상품을 억지로 짚지 않고
# 쿠팡 검색 화면으로 가는 버튼을 드린다(사용자 결정).
# 쇼핑 방식별(2026-11-27): coupang_plus(기본)는 쿠팡 검색 버튼이 맨 앞(1번 버튼), coupang_only 는 버튼 하나뿐.
# 브릿지는 버튼 순서를 바꾸지 않는다(글에 주소가 나온 순서대로 앞 3개). 그래서 링크 줄 순서를 규칙으로 정한다.
# 12/1 23:20 실사용: 쿠팡 검색 버튼이 맨 앞(첫 번째 버튼)이고 웹 후보 버튼이 "1번 11번가에서 보기"라 "첫 번째 버튼"과 "1번"이
# 부딪혔다. 순서 말을 빼고 버튼 이름으로 가리킨다. 쿠팡만·쿠팡과 다른 가게도·아직 안 고름·버튼 하나뿐 모두 이 한 문장(사용자 결정).
COUPANG_LINK_FIRST_LINE = "쿠팡에서는 딱 맞는 걸 제가 짚지 못했어요. '쿠팡에서 찾아보기' 버튼을 누르면 쿠팡 검색 화면이 열려요."
COUPANG_LINK_ONLY_FIRST_LINE = COUPANG_LINK_FIRST_LINE
_LINK_COMMON = [
    "답의 맨 첫 줄은 disclosure 문장을 글자 그대로 쓴다(이 답에는 link.coupang.com 주소가 있다). 다른 어떤 말보다 앞에 둔다.",
    "이 버튼에는 가격·상품명을 붙이지 않는다. url 은 글자 하나 바꾸지 않는다(카카오에서 '쿠팡에서 찾아보기' 버튼이 된다).",
    "쿠팡 검색 버튼만 드린 답에서는 쿠팡을 record_item 으로 기록하지 않는다. check_candidates 도 부르지 않는다.",
    "쿠팡 이야기는 위 두 문장과 표기 안내 한 줄(예: \"쿠팡에서는 '멕리듬'이라는 이름으로 팔아요\")까지만 한다. coupang_search 에서 "
    "무엇이 나왔고 안 나왔는지 말하지 않는다(쿠팡 검색 화면에는 있을 수 있다).",
    "웹 후보를 '가장 싸다', '제일 싸요'라고 말하지 않는다(쿠팡 검색 화면의 값을 모른다).",
    CANDIDATE_LINE_RULE,
]
# 12/1 21:03 실사용: 버튼 검색 뒤 웹 검색을 한 번만 하고 해외배송 후보 하나(17,900원 + 배송비 6,900원, 2주)로 멈췄다.
# 같은 날 20:51 에는 11번가 12,500원을 찾았고, 쿠팡 검색 화면에는 로켓배송 10,390원이 있었다(사용자 결정, 2026-12-01).
WEB_DOMESTIC_ONLY = ("웹 후보는 국내 후보(check_candidates 의 verdict 가 ok·unverified)만 넣는다. 해외배송·해외직구·구매대행 후보"
                     "(verdict=overseas)는 show 와 상관없이 넣지 않는다. 웹 검색에서 국내 후보를 하나도 못 찾았으면(해외배송 후보만 있는 "
                     "경우 포함) 찾은 것으로 치지 않고, 검색어를 바꿔 한 번 더 찾는다(이 답에서는 추가 한 번까지만, check_candidates 는 "
                     "attempt=2). 그래도 국내 후보가 없으면 웹 후보 없이 쿠팡 검색 버튼만 드리고, 안내는 "
                     f"\"{COUPANG_LINK_ONLY_FIRST_LINE}\"로 한다.")
COUPANG_LINK_RULES = [
    _LINK_COMMON[0],
    f"쿠팡 이야기는 \"{COUPANG_LINK_FIRST_LINE}\"로 한다(국내 웹 후보가 없어 버튼이 하나뿐이어도 같다). "
    "'첫 번째 버튼', '아래 버튼'처럼 순서로 가리키지 않는다. '쿠팡에서는 제가 찾는 방법으로는 못 찾았어요'는 쓰지 않는다.",
    WEB_DOMESTIC_ONLY,
    "쿠팡 검색 링크 줄은 링크 줄 맨 앞에 번호 없이 '쿠팡 검색: url' 로 쓴다(1번 버튼이 된다). 그 아래에 웹 후보 링크 줄을 둔다.",
    "웹 후보는 최대 2개. 버튼은 쿠팡 검색 버튼과 합쳐 3개까지다.",
    *_LINK_COMMON[1:],
]
COUPANG_LINK_ONLY_RULES = [
    _LINK_COMMON[0],
    f"쿠팡 이야기는 \"{COUPANG_LINK_ONLY_FIRST_LINE}\"로 한다. '첫 번째 버튼', '아래 버튼'처럼 순서로 가리키지 않는다. "
    "'쿠팡에서는 제가 찾는 방법으로는 못 찾았어요'는 쓰지 않는다.",
    "쇼핑 방식이 '쿠팡만'이라 웹 검색을 하지 않는다. 버튼은 이 쿠팡 검색 버튼 하나다. 링크 줄은 번호 없이 '쿠팡 검색: url' 한 줄.",
    *_LINK_COMMON[1:],
]
COUPANG_LINK_UNAVAILABLE_NEXT = ("쿠팡 검색 버튼은 지금 만들 수 없다. 버튼 없이 넘어가고, 이 일은 사용자에게 말하지 않는다. "
                                 "쿠팡 링크가 없으면 대가성 문구도 넣지 않는다.")
# coupang_only 에서 쓸 수 없을 때(사용자 결정 ②): 웹 검색 없이 쿠팡 앱 검색어 줄만
COUPANG_ONLY_FALLBACK = ("웹 검색은 하지 않는다(쇼핑 방식이 '쿠팡만'). make_search_links(브랜드 + 사용자가 말한 특징)를 불러 "
                         "\"쿠팡 앱에서는 '<coupang_query>'로 검색해 보세요\" 줄만 드린다. 쓸 수 없다는 말은 사용자에게 하지 않고, "
                         "쿠팡 링크가 없으니 대가성 문구도 넣지 않는다.")
COUPANG_LINK_ONLY_UNAVAILABLE_NEXT = ("쿠팡 검색 버튼은 지금 만들 수 없다. " + COUPANG_ONLY_FALLBACK +
                                      " 답은 '쿠팡에서는 제가 찾는 방법으로는 못 찾았어요.'로 시작한다.")
# 다시 찾기(attempt 1·2 에서 없음) / 세 번 다 없음. 채움 결과(검색 결과 없음)도 empty 로 온다.
COUPANG_RETRY_NEXT = ("쿠팡에서 맞는 상품을 아직 못 찾았다. 아직 웹 검색으로 가지 않고 사용자에게도 말하지 않는다. "
                      "사이에 다른 도구를 부르지 않고 바로 검색어를 다음 단계로 바꿔 coupang_search 를 attempt={next} 로 다시 부른다. " + COUPANG_QUERY_ORDER)
COUPANG_STOP_NEXT = ("쿠팡에서 검색어를 바꿔 가며 찾아봤는데 맞는 상품이 없다. coupang_search 는 더 부르지 않는다. "
                     "먼저 coupang_search_link(검색어: 브랜드 + 사용자가 말한 특징, 용량·색·유통 관련 말 제외, shop_mode='coupang_plus')를 "
                     "한 번 부르고, 그다음 웹 검색(SKILL 3-b)으로 찾는다(시간이 모자라도 쿠팡 검색 버튼은 남도록). status=ok 면 그 응답의 "
                     "rules 대로 답한다(첫 줄 대가성 문구, \"" + COUPANG_LINK_FIRST_LINE + "\", 쿠팡 검색 버튼이 맨 앞, 국내 웹 후보 최대 2개). "
                     "웹 후보는 국내 후보만이고 해외배송·해외직구·구매대행은 넣지 않는다. 국내 후보를 못 찾았으면 검색어를 바꿔 한 번 더 "
                     "찾고(추가 한 번까지만), 그래도 없으면 웹 후보 없이 쿠팡 검색 버튼만 드린다(안내는 같은 문장). "
                     "unavailable 이면 버튼 없이 답을 '쿠팡에서는 제가 찾는 방법으로는 못 찾았어요'로 시작하고 대가성 문구는 넣지 않는다. "
                     "쿠팡 검색어 줄은 드리지 않는다.")
COUPANG_ONLY_STOP_NEXT = ("쿠팡에서 검색어를 바꿔 가며 찾아봤는데 맞는 상품이 없다. coupang_search 는 더 부르지 않는다. "
                          "쇼핑 방식이 '쿠팡만'이라 웹 검색은 하지 않는다. coupang_search_link(검색어: 브랜드 + 사용자가 말한 특징, "
                          "용량·색·유통 관련 말 제외, shop_mode='coupang_only')를 한 번 부르고, status=ok 면 그 응답의 rules 대로 답한다"
                          "(첫 줄 대가성 문구, \"" + COUPANG_LINK_ONLY_FIRST_LINE + "\", 버튼은 쿠팡 검색 하나). unavailable 이면 그 응답의 next_step 을 따른다.")
# 쿠팡만인 분의 고르는 규칙(사용자 결정 ③, 2026-11-27). 웹 후보가 없어 값으로 견줄 수 없다.
COUPANG_ONLY_RULES = [
    "쇼핑 방식이 '쿠팡만'이다(shop_mode=coupang_only). 이 규칙이 위의 웹 검색 규칙보다 먼저다: 웹 검색을 하지 않고, 웹 후보와 견주지 않는다.",
    "브랜드를 짚어 말한 물건의 맞는 쿠팡 후보가 로켓배송이 아닌 것뿐이면: name 에 해외 판매 표시(Amazon, 직구, 해외, 구매대행, 일본 한정 "
    "같은 말)가 있는 후보는 빼고(남는 것이 없으면 쿠팡 검색 버튼), 없으면 '판매자와 배송을 들어가서 확인해 주세요'를 붙여 그대로 낸다.",
    "쿠팡 상품 후보를 하나도 내지 못하면 coupang_search_link(shop_mode='coupang_only')만 부른다. 버튼은 쿠팡 검색 하나다.",
]


# 싼 게 중요한 분(priority=price, 2026-12-22 의뢰인 결정). 쿠팡 상품 후보가 있어도 쿠팡 검색 버튼을 맨 앞에 드려 직접 견주시게 한다.
PRICE_LINK_LINE = "'쿠팡에서 찾아보기' 버튼을 누르면 쿠팡 검색 화면에서 다른 것도 비교해 보실 수 있어요."
COUPANG_PRICE_RULES = [
    "이분은 싼 게 중요하다(priority=price). 아래 규칙이 위의 '로켓을 앞에', '값보다 유통 경로가 먼저', '후보는 최대 3개', "
    "'쿠팡 검색 버튼은 후보를 못 냈을 때만'보다 먼저다. 나머지 규칙(대가성 문구, 이름·옵션으로 거르기, 해외 판매 표시 빼기, 가격·배송 말, 기록)은 그대로다.",
    "순서는 싼 것부터다. name 에 개수가 하나로 적혀 있으면 1개 값으로 견준다(예: 10개 9,900원은 1개에 약 990원). 사용자가 개수를 "
    "말했으면 그 개수에 맞는 것끼리만 견준다. 1개 값으로 견줬으면 가격 뒤에 '(1개에 약 990원)'을 붙인다(정해진 덧붙임이다). "
    "개수가 안 적혀 있으면 1개 값을 짐작하지 않는다. 브랜드 물건인데 로켓배송이 아니면 '판매자와 배송을 들어가서 확인해 주세요'를 붙인다.",
    "쿠팡 상품 후보는 최대 2개(버튼은 쿠팡 검색 버튼과 합쳐 3개까지). 후보를 정하면 coupang_search_link(priority='price')를 "
    "한 번 불러 쿠팡 검색 버튼을 링크 줄 맨 앞에 드린다.",
    CHEAPER_RULE,
    SAME_RULE,
    NO_LOWEST_CLAIM,
]
COUPANG_PRICE_LINK_RULES = [
    "이분은 싼 게 중요하다(priority=price). 쿠팡 상품 후보를 낸 답이면 아래 두 규칙이 위의 안내 문장·'버튼은 하나'·'기록하지 않는다' 규칙보다 "
    "먼저다. 쿠팡 상품 후보를 못 낸 답이면 위 규칙 그대로 한다.",
    f"쿠팡 상품 후보가 있는 답: 안내는 \"{PRICE_LINK_LINE}\" 한 문장으로 하고 후보 줄 앞에 둔다. '딱 맞는 걸 제가 짚지 못했어요'는 쓰지 않는다.",
    "쿠팡 상품 후보가 있는 답의 링크 줄: 맨 앞에 번호 없이 '쿠팡 검색: url', 그 아래 '1번 쿠팡: url', '2번 쿠팡: url'. 모두 합쳐 3개까지. "
    "기록은 쿠팡 상품 후보를 드린 답의 규칙대로 record_item 한 번.",
    NO_LOWEST_CLAIM,
]
# 원하는 값 아래로 다시 찾을 때(max_price_krw, 12/24). 그 값을 넘는 줄은 코드가 빼고 준다. 못 찾은 답에는 버튼을 드리지 않는다.
COUPANG_BUDGET_RULES = [
    "원하는 값(max_price_krw)을 넘는 상품은 이미 뺐다. 값은 배송비를 뺀 것이다. 아래 규칙이 위의 '쿠팡 상품 후보를 하나도 내지 못한 답에는 "
    "coupang_search_link' 규칙보다 먼저다. 다시 부를 때도 같은 max_price_krw 를 넣는다.",
    BUDGET_RULE,
]
COUPANG_BUDGET_RETRY = " 같은 max_price_krw 를 넣는다. 똑같은 물건이 없으면 브랜드를 뺀 검색어(②)로 비슷한 물건을 찾는다."
COUPANG_BUDGET_STOP_NEXT = ("쿠팡에서 그 값 이하로 맞는 상품이 없다. coupang_search 는 더 부르지 않는다. 웹 검색(SKILL 3-b)으로 그 값 이하의 국내 후보를 찾는다. "
                            "후보가 있으면 coupang_search_link(shop_mode='coupang_plus')를 한 번 불러 그 응답의 rules 대로 쿠팡 검색 버튼과 함께 드린다. "
                            f"없으면 버튼 없이 '{BUDGET_NONE}'라고만 말한다.")
COUPANG_ONLY_BUDGET_STOP_NEXT = ("쿠팡에서 그 값 이하로 맞는 상품이 없다. coupang_search 는 더 부르지 않는다. 쇼핑 방식이 '쿠팡만'이라 웹 검색은 하지 않는다. "
                                 f"버튼 없이 '{BUDGET_NONE}'라고만 말한다.")
PRICE_LINK_UNAVAILABLE = (" 단, 이미 고른 쿠팡 상품 후보가 있으면 그 후보를 쿠팡 검색 버튼 없이 그대로 드린다(첫 줄 대가성 문구 포함). "
                          "이때 쿠팡 앱 검색어 줄은 드리지 않는다.")


def _is_price(priority: str) -> bool:
    return str(priority or "").strip() == "price"


def _is_only(shop_mode: str) -> bool:
    return str(shop_mode or "").strip() == "coupang_only"


def _budget(v: Any) -> int:
    """원하는 값(원). 숫자로 읽히지 않거나 0 이하면 0(값 제한 없음)."""
    return coupang_partners.price_krw(v) or 0


def _no_match_next(attempt: int, shop_mode: str = "", budget: int = 0) -> str:
    if attempt >= MAX_COUPANG_ATTEMPTS:
        if budget:
            return COUPANG_ONLY_BUDGET_STOP_NEXT if _is_only(shop_mode) else COUPANG_BUDGET_STOP_NEXT
        return COUPANG_ONLY_STOP_NEXT if _is_only(shop_mode) else COUPANG_STOP_NEXT
    return COUPANG_RETRY_NEXT.format(next=attempt + 1) + (COUPANG_BUDGET_RETRY if budget else "")
# 사용 불가(키·스위치 없음, 한도, 시간 초과, 오류)면 지금 흐름 그대로. 사용자에게는 말하지 않는다.
COUPANG_UNAVAILABLE_NEXT = ("지금은 쓸 수 없다. 이 일은 사용자에게 말하지 않는다. 지금까지의 흐름 그대로 한다: "
                            + COUPANG_FIRST_NOTE)
COUPANG_ONLY_UNAVAILABLE_NEXT = "지금은 쓸 수 없다. " + COUPANG_ONLY_FALLBACK


def _group_products(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """같은 pageKey(같은 상품, itemId 가 다른 옵션 줄)를 한 상품으로 묶는다. 순서는 처음 나온 줄 순서.
    대표 값(이름·로켓·무료배송·주소)은 가장 싼 줄 것이다. 링크가 그 줄이라 설명과 링크가 맞는다.
    options: 묶음의 줄 전체(처음 나온 순서). 11/25 실사용: pageKey 가 같은 줄은 같은 상품의 옵션이지만 줄의 url 은 그 옵션
    하나의 페이지로 가고(거기서 다른 옵션으로 못 바꿈), 이름에 나열된 옵션이 응답에 다 오지도 않았다. 줄의 image 로 옵션을
    구분할 수 있었다. 다만 사진 4장을 비전으로 보는 데 2분 넘게 걸려 카카오 시간 안에 답하지 못했다(11/26). 그래서 규칙에서는
    사진을 보지 않게 했고, options·image 는 나중에 쓸 수 있게 응답에만 남겨 둔다.
    옵션 글자가 이름에 있는지는 추정하지 않는다("…-200ml-가든화이트"처럼 틀리는 이름이 있다). 에이전트가 name 을 읽는다."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(r["page_key"], []).append(r)
    out = []
    for g in groups.values():
        cheapest = min(g, key=lambda r: r["price_krw"])          # 값이 같으면 앞 줄
        prices = [r["price_krw"] for r in g]
        p = {"name": cheapest["name"], "price_min_krw": min(prices), "price_max_krw": max(prices),
             "price_varies": len(set(prices)) > 1, "row_count": len(g), "is_rocket": cheapest["is_rocket"],
             "is_free_shipping": cheapest["is_free_shipping"], "url": cheapest["url"],
             "options": [{k: r[k] for k in ("price_krw", "is_rocket", "is_free_shipping", "url", "image")} for r in g]}
        rockets = [r for r in g if r["is_rocket"]]
        if not cheapest["is_rocket"] and rockets:
            ro = min(rockets, key=lambda r: r["price_krw"])
            p["rocket_option"] = {"name": ro["name"], "price_krw": ro["price_krw"],
                                  "is_free_shipping": ro["is_free_shipping"], "url": ro["url"]}
        out.append(p)
    return out


@mcp.tool()
async def coupang_search(keyword: str, attempt: int = 1, shop_mode: str = "", priority: str = "",
                         max_price_krw: int = 0) -> dict[str, Any]:
    """쿠팡 파트너스 검색. place_rules 가 coupang_search 를 먼저 부르라고 할 때만 쓴다(주로 사는 곳에 쿠팡이 있는 분).
    한 물건에 최대 3번. attempt 는 이번 물건에서 몇 번째 부르는지(1·2·3).
    shop_mode: resolve_client 가 준 shop_mode("coupang_only" | "coupang_plus"). 이번 요청에만 다르게 하라고 하시면 그 값.
    비우면 coupang_plus 로 본다. 쿠팡만이면 웹 검색 없는 규칙이 실린다.
    priority: resolve_client 가 준 priority("same" | "price"). 이번 부탁에만 싼 것을 찾아 달라고 하시면 "price". price 면 싼 순서 규칙이 실린다.
    max_price_krw: 사용자가 원하는 값을 말씀하셨을 때만(예: "10만 원 아래" → 100000). 그 값을 넘는 상품은 빼고 돌려준다. 저장하지 않는다.
    keyword 순서: ① 브랜드 + 사용자가 말한 특징을 말 그대로(예: '메구리즘 유자향') ② 브랜드를 빼고 종류 + 특징
    ③ 브랜드만. 용량·색·유통 관련 말(정품, 공식, 유통사 이름)은 넣지 않는다.
    반환 status: "ok"(products 있음, disclosure·rules 를 따르고 맞는 것이 없으면 next_if_no_match) |
    "empty"(찾아봤는데 없음, next_step) | "unavailable"(지금 쓸 수 없음, next_step. 사용자에게 말하지 않는다).
    products[]: 같은 상품의 옵션 줄을 묶은 것. name, price_min_krw~price_max_krw, price_varies, row_count,
    is_rocket, is_free_shipping, url(가장 싼 줄, 글자 그대로 쓴다), rocket_option(가장 싼 줄이 로켓이 아니고 로켓 줄이 있을 때),
    options(줄 전체: price_krw, is_rocket, is_free_shipping, url, image. 줄마다 다른 옵션 페이지로 간다).
    가격은 배송비를 뺀 값이다. 판매자·품절·해외배송 정보는 없다."""
    kw = _SPACES.sub(" ", keyword or "").strip()
    try:
        attempt = max(int(attempt), 1)
    except (TypeError, ValueError):
        attempt = 1
    only = _is_only(shop_mode)
    budget = _budget(max_price_krw)
    unavailable_next = COUPANG_ONLY_UNAVAILABLE_NEXT if only else COUPANG_UNAVAILABLE_NEXT
    if attempt > MAX_COUPANG_ATTEMPTS:   # 한 물건에 3번까지. 넘으면 요청하지 않는다
        return {"status": "empty", "keyword": kw, "attempt": attempt, "products": [],
                "next_step": _no_match_next(attempt, shop_mode, budget)}
    if not kw:
        return {"status": "unavailable", "products": [], "next_step": unavailable_next}
    r = await coupang_partners.search(kw)
    if r["status"] == "unavailable":
        return {"status": "unavailable", "products": [], "next_step": unavailable_next}
    rows = [x for x in r["rows"] if not budget or x["price_krw"] <= budget]
    if r["status"] == "empty" or not rows:
        return {"status": "empty", "keyword": kw, "attempt": attempt, "products": [],
                "next_step": _no_match_next(attempt, shop_mode, budget)}
    return {"status": "ok", "keyword": kw, "attempt": attempt, "products": _group_products(rows),
            "disclosure": coupang_partners.DISCLOSURE, "rules": (COUPANG_RULES + (COUPANG_ONLY_RULES if only else [])
                                                                + (COUPANG_PRICE_RULES if _is_price(priority) or budget else [])
                                                                + (COUPANG_BUDGET_RULES if budget else [])),
            "next_if_no_match": _no_match_next(attempt, shop_mode, budget)}


@mcp.tool()
async def coupang_search_link(keyword: str, shop_mode: str = "", priority: str = "") -> dict[str, Any]:
    """쿠팡 검색 화면으로 가는 파트너스 주소(쿠팡 검색 버튼). 쿠팡 상품 후보를 하나도 내지 못한 답에서, 또는
    싼 게 중요한 분(priority="price")의 답에서 한 번만 부른다(coupang_search 의 rules·next_step 이 알려 준다). keyword 는 브랜드 + 사용자가 말한 특징(용량·색·유통 관련 말 제외).
    반환 status: "ok"(url, disclosure, rules 를 따른다) | "unavailable"(버튼 없이 넘어간다. 사용자에게 말하지 않는다).
    shop_mode: coupang_search 와 같은 값. "coupang_only" 면 버튼 하나뿐(웹 검색 없음), 그 밖은 쿠팡 검색 버튼이 맨 앞.
    priority: coupang_search 와 같은 값. "price" 면 쿠팡 상품 후보와 함께 드리는 규칙이 실린다.
    url 은 글자 하나 바꾸지 않고 '쿠팡 검색: url' 로 쓴다(자리는 rules). 기록(record_item)하지 않는다."""
    only, price = _is_only(shop_mode), _is_price(priority)
    kw = _SPACES.sub(" ", keyword or "").strip()
    r = await coupang_partners.search_link(kw) if kw else {"status": "unavailable"}
    if r["status"] != "ok":
        return {"status": "unavailable",
                "next_step": ((COUPANG_LINK_ONLY_UNAVAILABLE_NEXT if only else COUPANG_LINK_UNAVAILABLE_NEXT)
                              + (PRICE_LINK_UNAVAILABLE if price else ""))}
    return {"status": "ok", "url": r["url"], "disclosure": coupang_partners.DISCLOSURE,
            "rules": ((COUPANG_LINK_ONLY_RULES if only else COUPANG_LINK_RULES)
                      + (COUPANG_PRICE_LINK_RULES if price else []))}


# ---------- 고르신 물건 목록(list_chosen, 2026-12-02 의뢰인 결정) ----------
# 12/1 부터 바로가기 "N번으로 할게요"로 고른 것(chosen)이 쌓인다. 어르신이 보기 쉽게 카카오 listCard 로 보여 준다.
# 프로필은 MCP 만 읽고, 브릿지는 에이전트의 글만 받는다. 그래서 이 도구가 정해진 꼴의 글(card_text)을 만들고,
# 에이전트는 그것을 글자 그대로 답으로 쓰고, 브릿지가 첫 줄 표식(CHOSEN_LIST_MARK)을 보고 listCard 로 바꾼다.
# 표식·줄 꼴은 브릿지(kakao-bridge-vps/server.py)와 같아야 한다. 바꿀 때는 둘 다 바꾼다.
# 쿠팡에서 고른 것은 주소를 저장하지 않으므로(약관) 보여 줄 때마다 쿠팡 검색 링크(deeplink)를 만들어 붙이고,
# 못 만들면 누르면 "<이름> 쿠팡에서 다시 찾아줘"가 보내지게 한다(의뢰인 결정 (가), 안 되면 (나)).
CHOSEN_LIST_MARK = "고르신 물건이에요."
CHOSEN_EMPTY_MSG = "아직 골라 두신 물건이 없어요. 후보를 보시고 'N번으로 할게요'를 눌러 주시면 여기에 모여요."
CHOSEN_MORE_LINE = "더 보기: 고른 물건 {n}번부터"
CHOSEN_AGAIN_LINE = "{i}번 다시 찾기: {text}"
LIST_CHOSEN_NOTE = ("card_text 를 글자 그대로 답 전체로 쓴다. 앞뒤에 인사·설명·질문을 붙이지 않고, 줄을 바꾸거나 고치거나 빼지 않는다"
                    "(카카오에서 목록 카드가 된다). 주소는 글자 하나 바꾸지 않는다. record_item·다른 검색 도구는 부르지 않는다. "
                    "사용자가 '고른 물건 N번부터'라고 하면 list_chosen(start=N) 을 부른다.")
_list_log = logging.getLogger("hyojason.list_chosen")
if not _list_log.handlers:
    _lh = logging.StreamHandler(sys.stderr)
    _lh.setFormatter(logging.Formatter("%(message)s"))
    _list_log.addHandler(_lh)
    _list_log.setLevel(logging.INFO)
    _list_log.propagate = False


@mcp.tool()
async def list_chosen(client_id: str, start: int = 1) -> dict[str, Any]:
    """사용자가 고른 물건(chosen) 목록을 보여 줄 때 부른다. 예: "내가 고른 물건"(바로가기), "내 기록 보여줘",
    "내가 고른 거 보여줘", "지난번에 산 거 뭐였지"처럼 목록을 보고 싶어 하는 말. 지난 물건을 다시 사려는 말
    ("지난번에 산 거 또 사고 싶어")은 목록이 아니라 평소 흐름(확인 질문·다시 찾기)이다.
    client_id 는 resolve_client 가 준 값(카카오 user_id 를 넣어도 찾는다). start: 몇 번째부터(바로가기 "고른 물건 6번부터" → 6).
    찾아 드리기만 한 것(found)은 넣지 않는다. 최신순 5개씩.
    반환: status("ok" | "empty"), card_text, note. card_text 를 글자 그대로 답 전체로 쓴다(note)."""
    cid = client_id if profiles.get_profile(client_id) is not None else profiles.resolve_client_id("kakao", client_id)
    profile = profiles.get_profile(cid) if cid else None
    rows, total, start = profiles.chosen_rows(profile, start)
    if not rows:
        _list_log.info("path=list_chosen outcome=%s total=0", "empty" if profile else "no_profile")
        return {"status": "empty", "card_text": CHOSEN_EMPTY_MSG, "note": LIST_CHOSEN_NOTE}

    coupang_rows = [r for r in rows if r["coupang"]]
    links = await asyncio.gather(*(coupang_partners.search_link(r["keyword"]) for r in coupang_rows))
    for r, link in zip(coupang_rows, links):
        r["url"] = link["url"] if link.get("status") == "ok" else ""

    end = start + len(rows) - 1
    count = f"{total}개" if total <= profiles.CHOSEN_PAGE_SIZE else f"{total}개 중 {start}~{end}"
    lines = [f"{CHOSEN_LIST_MARK} ({count})"]
    for i, r in enumerate(rows, 1):
        lines += [f"{i}) {r['title']}", f"   {r['description']}"]
    for i, r in enumerate(rows, 1):
        if r["url"]:
            lines.append(f"{i}번 {'쿠팡 검색' if r['coupang'] else (r['seller'] or '가게')}: {r['url']}")
        else:   # 주소 없는 옛 기록, 쿠팡 검색 링크를 못 만든 쿠팡 기록: 누르면 다시 찾기
            again = f"{r['keyword']} 쿠팡에서 다시 찾아줘" if r["coupang"] else f"{r['keyword']} 다시 찾아줘"
            lines.append(CHOSEN_AGAIN_LINE.format(i=i, text=again))
    if end < total:
        lines.append(CHOSEN_MORE_LINE.format(n=end + 1))
    coupang_ok = sum(1 for r in coupang_rows if r["url"])
    if coupang_ok:   # 쿠팡 파트너스 링크가 있는 답은 맨 첫 줄이 대가성 문구(브릿지는 이 줄을 말풍선으로 앞에 둔다)
        lines.insert(0, coupang_partners.DISCLOSURE)
    _list_log.info("path=list_chosen outcome=ok total=%d shown=%d coupang_link=%d coupang_again=%d",
                   total, len(rows), coupang_ok, len(coupang_rows) - coupang_ok)
    return {"status": "ok", "card_text": "\n".join(lines), "note": LIST_CHOSEN_NOTE}


_SPACES = re.compile(r"\s+")
# 쇼핑 방식 질문(사용자 결정 2026-11-27, 12/1 결제하는 사람 질문을 뺌). 브릿지 PAYMENT_QUESTION_MARK("쿠팡에서만 사세요")와 맞춘다.
# 브릿지가 이 질문이 있는 답에 바로가기 "쿠팡에서만"·"다른 데서도"·"쿠팡 안 써요"를 붙인다.
PAYMENT_QUESTION = "쿠팡에서만 사세요, 다른 데서도 사세요?"
SHOP_MODE_ANSWERS = {"coupang_only": "네, 앞으로 쿠팡에서만 찾아 드릴게요.",
                     "coupang_plus": "네, 다른 가게도 같이 볼게요.",
                     "no_coupang": "네, 쿠팡은 빼고 찾아 드릴게요."}
ASK_PAYMENT_NOTE = (f"후보와 링크를 모두 담은 그 답의 맨 끝에 '{PAYMENT_QUESTION}' 한 줄을 글자 그대로 붙인다. "
                    "결제 질문만 있는 답은 쓰지 않는다. 이번 답에서 기록한 후보는 모두 보여 준다. 결제를 누가 하는지는 묻지 않는다. "
                    "답('쿠팡에서만' / '다른 데서도' / '쿠팡 안 써요' 또는 같은 뜻의 말)을 받으면 다시 검색하지 않고 "
                    "save_client_profile 의 shop_mode(coupang_only / coupang_plus / no_coupang)로 저장한 뒤 한 줄로만 답한다: "
                    + " / ".join(f"{k} → '{v}'" for k, v in SHOP_MODE_ANSWERS.items()) + ".")
# 쿠팡 검색 링크는 카카오 인앱 브라우저에서 www·m 주소 모두 "사용권한이 없습니다"로 막혀 링크 대신 검색어만 준다.
NAVER_SHOP_SEARCH = "https://m.search.naver.com/search.naver?where=m_shop&query="


@mcp.tool()
def make_search_links(query: str) -> dict[str, Any]:
    """정확한 상품명(브랜드 + 제품명 + 호수/색상·용량·개수)으로 네이버쇼핑 검색 링크와 쿠팡 앱 검색어를 만든다.
    place_rules 의 네이버 검색 버튼에는 브랜드 + 종류 + 사용자가 말한 특징·규격을 넣는다.
    반환: naver_shopping(URL), coupang_query(쿠팡 앱에서 검색할 글자. 링크 아님).
    쿠팡은 카카오 인앱 브라우저에서 검색 링크가 막혀 URL 을 주지 않는다. 쿠팡 URL 을 직접 만들지 않는다.
    링크 URL 은 직접 조립하지 말고 이 도구가 돌려준 것을 그대로 보낸다.
    이 도구는 페이지를 읽지 않는다. 재고·가격·도착일은 확인되지 않은 상태다.
    """
    q = _SPACES.sub(" ", query or "").strip()
    if not q:
        return {"error": "상품명이 비어 있어요"}
    enc = quote(q, safe="")
    return {"query": q, "naver_shopping": NAVER_SHOP_SEARCH + enc, "coupang_query": q}


# ---------- 검증 ----------

_WS = re.compile(r"\s+")
_MIN_TEXT = 300      # 실제 상품 페이지 본문은 수천 자. 이보다 짧으면 빈 본문·JS 렌더링 페이지로 본다
_BLOCK_SCAN = 2000   # 차단·오류 페이지는 짧다. 이보다 긴 본문에서는 아래 문구를 차단 근거로 쓰지 않는다
_BLOCK_PAGE = re.compile(
    r"(captcha|access denied|are you a robot|봇\s*확인|봇\(bot\)|보안\s*문자|비정상적인\s*접근"
    r"|사용권한이\s*(없|제한)|접속이\s*불가|에러\s*페이지|시스템\s*오류)", re.I)
_KIDS = re.compile(r"(아동|키즈|주니어|kids|junior)", re.I)  # 상품명에서만 본다 (본문 추천 영역 오탐 방지)
_BUYABLE = re.compile(r"(구매하기|바로\s*구매|주문하기|장바구니\s*담기|add\s*to\s*cart|buy\s*now)", re.I)


@dataclass
class Page:
    text: str                       # 읽지 못했으면 "" (오류 페이지 본문을 판정 근거로 쓰지 않는다)
    final_url: str
    status: int | None
    unreadable_reason: str | None   # None 이면 읽음
    page_title: str = ""            # 읽었을 때만 <title>


async def _fetch_page(url: str, limit: int = 6000, *, transport: httpx.AsyncBaseTransport | None = None) -> Page:
    """상품 페이지를 가져와 본문 텍스트와 '읽었는지'를 판정한다.
    차단(403/429 등), 캡차·오류 페이지, 빈 본문(JS 렌더링 필요)은 읽지 못한 것으로 본다."""
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True, transport=transport,
                                     headers={"User-Agent": "Mozilla/5.0 (hyojason-bot)"}) as c:
            r = await c.get(url)
    except Exception as e:
        return Page("", url, None, f"페이지 요청 실패({type(e).__name__})")

    soup = BeautifulSoup(r.text, "html.parser")
    page_title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    text = _WS.sub(" ", soup.get_text(" ")).strip()[:limit]

    if r.status_code != 200:
        reason = f"HTTP {r.status_code} (차단 또는 오류 페이지)"
    elif len(text) < _BLOCK_SCAN and _BLOCK_PAGE.search(text):
        reason = "봇 차단·오류 페이지"
    elif len(text) < _MIN_TEXT:
        reason = "본문이 거의 없음 (JS 렌더링이 필요하거나 빈 페이지)"
    else:
        reason = None
    if reason is not None:
        return Page("", str(r.url), r.status_code, reason)
    return Page(text, str(r.url), r.status_code, None, page_title)


_FEE = re.compile(r"배송비\s*[:：]?\s*(무료|\d{1,3}(?:,\d{3})+\s*원|\d+\s*원)")
_FREE_SHIP = re.compile(r"무료\s*배송")


def _shipping_fee(text: str) -> tuple[int | None, bool]:
    """본문에서 배송비를 뽑는다. 반환: (원, 조건부 무료인지). 0 은 무료, None 은 모름.
    "배송비 X" 값이 하나로 정해질 때만 그 값을 쓴다. 값이 여럿이면(옵션·지역별) 모름으로 둔다.
    값이 있는데 "무료배송" 문구도 있으면 "5만원 이상 무료" 같은 조건부로 본다."""
    fees = {0 if m.group(1) == "무료" else int(re.sub(r"\D", "", m.group(1))) for m in _FEE.finditer(text or "")}
    if len(fees) == 1:
        fee = fees.pop()
        return fee, fee > 0 and bool(_FREE_SHIP.search(text))
    if not fees and _FREE_SHIP.search(text or ""):
        return 0, False
    return None, False


async def _check_one(product_url: str, title: str, mall: str, dl, forbidden: list[str],
                     seen_fee: int | None = None) -> dict[str, Any]:
    """상품 페이지 하나를 한 번 읽고(GET 1번, 다시 시도·다른 페이지 따라가기 없음) 판정한다."""
    page = await _fetch_page(product_url)
    page_text = page.text
    evidence = f"{title} {mall} {page_text}"

    # Jev 는 동기 호출이라 여러 후보를 동시에 볼 때 서로 막지 않게 스레드에서 돌린다
    result, engine = await asyncio.to_thread(gates.decide_all, evidence, deadline=dl, forbidden=forbidden)

    # 재고는 페이지에 근거(품절 표시 또는 구매 버튼 문구)가 있을 때만 판정한다.
    unreadable = page.unreadable_reason
    if unreadable is None and not (gates._OUT_OF_STOCK.search(page_text) or _BUYABLE.search(page_text)):
        unreadable = "재고 표시를 찾지 못함"
    if unreadable is not None:
        result["in_stock"] = "unknown"
    elif result["in_stock"] == "unknown" and _BUYABLE.search(page_text):
        result["in_stock"] = "yes"

    kids = _KIDS.search(f"{title} {page.page_title}")
    fee, fee_conditional = _shipping_fee(page_text)
    if fee is None and seen_fee is not None:   # 페이지에서 못 읽었으면 검색 결과에서 본 배송비를 쓴다
        fee = seen_fee

    notes = []
    if kids:
        notes.append(f"아동용 상품이에요 (상품명에 '{kids.group(1)}')")
    if unreadable is not None:
        notes.append(f"페이지를 읽지 못함: {unreadable}")
    if result["in_stock"] == "no":
        notes.append("품절 표시가 있어요")
    if result["domestic_shipping"] == "no":
        notes.append("외국에서 오는 상품이라 2주쯤 걸려요" if dl is None else "외국 발송이라 기한 안에 못 와요")
    if result["violates_profile"] == "yes":
        hit = [t for t in forbidden if t and t.lower() in evidence.lower()]
        notes.append(f"피하시는 조건에 해당: {', '.join(hit)}")

    passed = (unreadable is None
              and result["in_stock"] != "no"
              and result["violates_profile"] != "yes"
              and (dl is None or result["arrives_by_deadline"] != "no")
              and (dl is None or result["domestic_shipping"] != "no"))

    verdict, say = _candidate_verdict(result, unreadable, dl, fee, fee_conditional, kids is not None)
    return {
        **result,
        "passed": passed,
        "readable": unreadable is None,
        "unreadable_reason": unreadable,
        "kids_item": kids is not None,
        "shipping_fee_krw": fee,
        "verdict": verdict,
        "say": say,
        "http_status": page.status,
        "deadline_parsed": dl.isoformat() if dl else None,
        "note": " / ".join(notes) or "특이사항 없음",
        "buy_url": page.final_url,
        "evidence_chars": len(page_text),
        "gate_engine": engine,  # 'jev' | 'rules'
    }


OVERSEAS_SAY = "해외배송 · 외국에서 오는 거라 2주쯤 걸려요"
UNVERIFIED_SAY = "재고와 배송비는 확인하지 못했어요"


def _fee_text(fee: int, conditional: bool) -> str:
    if fee == 0:
        return "무료배송"
    return f"배송비 {fee:,}원 따로" + (" (조건에 따라 무료일 수 있어요)" if conditional else "")


def _say_line(*, overseas: bool, kids: bool, stock_unknown: bool, fee: int | None, fee_conditional: bool) -> str:
    """후보 줄 아래에 붙일 한 줄. 읽은 것과 못 읽은 것을 따로 말한다.
    8316893 실사용: "배송비 5,500원 따로" 바로 아래에 "재고와 배송비는 확인하지 못했어요"가 붙어 서로 어긋났다.
    배송비를 알면(페이지 또는 검색 결과) 배송비를 확인하지 못했다고 말하지 않는다."""
    parts = []
    if overseas:
        parts.append(OVERSEAS_SAY)
    if kids:
        parts.append("아동용 상품이에요")
    if fee is not None:
        parts.append(_fee_text(fee, fee_conditional))
    if stock_unknown and fee is None:
        parts.append(UNVERIFIED_SAY)
    elif stock_unknown:
        parts.append("재고는 확인하지 못했어요")
    elif fee is None:
        parts.append("배송비는 확인하지 못했어요")
    return " · ".join(parts)


def _candidate_verdict(result: dict[str, Any], unreadable: str | None, dl, fee: int | None,
                       fee_conditional: bool, kids: bool) -> tuple[str, str]:
    """후보로 낼지와 그 후보에 붙일 말(한 줄)을 코드가 정한다(글 규칙만으로는 실사용에서 해외직구를 밝히지 않았다).
    verdict: ok | unverified(못 읽음, 내되 밝힘) | overseas(다른 후보가 없을 때만) |
             drop_sold_out | drop_profile | drop_deadline"""
    if result["in_stock"] == "no":
        return "drop_sold_out", ""
    if result["violates_profile"] == "yes":
        return "drop_profile", ""
    if dl is not None and (result["arrives_by_deadline"] == "no" or result["domestic_shipping"] == "no"):
        return "drop_deadline", ""
    overseas = result["domestic_shipping"] == "no"
    stock_unknown = result["in_stock"] == "unknown"
    verdict = "overseas" if overseas else ("unverified" if unreadable is not None or stock_unknown else "ok")
    return verdict, _say_line(overseas=overseas, kids=kids, stock_unknown=stock_unknown, fee=fee,
                              fee_conditional=fee_conditional)


@mcp.tool()
async def check_product(product_url: str, title: str = "", mall: str = "",
                        deadline: str = "", forbidden_terms_json: str = "[]") -> dict[str, Any]:
    """사용자가 보낸 링크 하나를 검증할 때 쓴다(SKILL 1-b). 검색으로 찾은 후보는 check_candidates 로 한 번에 본다.
    product_url에는 사용자가 보낸 주소(또는 search_products 가 돌려준 url)를 그대로 넣는다. product_id가 아니다.
    deadline 은 '이번 주 안', '수요일까지', '2026-11-12' 등.
    반환: in_stock / domestic_shipping / arrives_by_deadline / violates_profile (yes|no|unknown), note, buy_url,
          readable(페이지를 읽었는지), unreadable_reason, kids_item(상품명에 아동/키즈/주니어),
          shipping_fee_krw(0 무료, null 모름), verdict, say(그 상품 줄 아래에 붙일 한 줄).
    readable=false 이면 in_stock 은 unknown 이고 passed 는 false 다. 이때 '품절'이라고 말하면 안 된다.
    """
    forbidden = json.loads(forbidden_terms_json or "[]")
    dl = gates.parse_deadline(deadline) if deadline else None
    return await _check_one(product_url, title, mall, dl, forbidden)


# 후보 검증 상한. 후보마다 상품 페이지를 GET 한 번 읽는다(사용자 요청에 대한 답으로 보여 줄 페이지만).
# 동시에 읽으므로 걸리는 시간은 가장 느린 페이지 하나 + 도구 호출 한 번이다. 카카오 콜백 240초 안에 넣으려고 상한을 둔다.
MAX_CHECK = 3
CHECK_BUDGET_S = 8   # 8316893 실사용: 한 건 163초(전 약 120초). 위험을 줄이려고 15 → 8
_NO_FETCH_HOSTS = ("coupang.com",)  # 쿠팡에는 요청하지 않는다(카카오에서 링크도 막혀 후보가 아니다)

CHECK_CANDIDATES_NOTE = (
    "show=true 인 후보만 답에 낸다(순서는 그대로). 각 후보의 say 한 줄을 그 후보의 '제품 · 옵션 · 가격' 줄 바로 아래에 "
    "글자 그대로 쓴다. say 에 없는 재고·배송비 말을 따로 덧붙이지 않는다(검색 결과에서 본 배송비는 candidates 의 "
    "shipping_fee_krw 로 넘기면 say 에 들어간다). verdict=overseas 는 다른 후보가 없을 때만 show=true 이고, say 가 "
    "'해외배송'으로 시작한다. 국내 후보(ok·unverified)가 하나도 없고 overseas 만 있으면 attempt=1 에서는 찾은 것으로 치지 않고 "
    "SKILL 3-c 대로 검색어를 바꿔 한 번 더 찾아 attempt=2 로 부른다. 쿠팡 검색 버튼이 있는 답에서는 overseas 후보를 내지 않는다. "
    + CANDIDATE_LINE_RULE + " drop_* 은 후보로 내지 않고, drop_reason 이 있으면 후보 목록 아래에 "
    "'✗ 쇼핑몰이름: drop_reason' 한 줄로 이유를 남긴다.")
# 탈락 이유 한 줄(SOUL "탈락한 것도 이유를 한 줄 남긴다"). 쿠팡·크라우드펀딩·잘못된 주소는 후보가 아니라 이유를 남기지 않는다.
DROP_REASONS = {"drop_sold_out": "품절이에요", "drop_profile": "피하시는 조건에 해당해요",
                "drop_deadline": "기한 안에 못 와요"}
# 한 요청에서 check_candidates 는 2번까지(사용자 결정, 2026-11-20). 240초 안에 넣으려는 것이다.
MAX_CHECK_ATTEMPTS = 2
NO_CANDIDATE_RETRY = "보여 드릴 후보가 없다. SKILL 3-c 대로 검색어를 바꿔 한 번 더 찾고, check_candidates 를 attempt=2 로 부른다."
NO_CANDIDATE_STOP = ("보여 드릴 후보가 없다. 이번 요청의 마지막 확인이다. 더 찾지 말고 '제가 찾는 방법으로는 못 찾았어요.'라고 "
                     "말한 뒤 다음 할 일 하나를 붙인다(SKILL 3-b 7단계).")

# 네이버 우선(NAVER_FIRST_NOTE)이 걸렸는지 보려는 개수 로그. 주소·사용자 ID·상품명은 남기지 않는다.
# stdio MCP 라 stdout 은 프로토콜이 쓴다. 로그는 stderr 로만 낸다.
_log = logging.getLogger("hyojason.check_candidates")
if not _log.handlers:
    _h = logging.StreamHandler(sys.stderr)
    _h.setFormatter(logging.Formatter("%(message)s"))
    _log.addHandler(_h)
    _log.setLevel(logging.INFO)
    _log.propagate = False
_NAVER_PRODUCT_HOSTS = ("smartstore.naver.com", "brand.naver.com")
_COUNT_KEYS = (("ok", ("ok",)), ("unreadable", ("unverified",)), ("overseas", ("overseas",)),
               ("soldout", ("drop_sold_out",)), ("avoid", ("drop_profile",)), ("deadline", ("drop_deadline",)),
               ("skipped", ("drop_not_candidate", "drop_bad_url")))


def _log_line(attempt: int, naver_rule: str, results: list[dict[str, Any]]) -> str:
    counts = " ".join(f"{name}={sum(r['verdict'] in vs for r in results)}" for name, vs in _COUNT_KEYS)
    naver_hosts = sum(_host_in(r["url"], _NAVER_PRODUCT_HOSTS) for r in results)
    return (f"path=check_candidates attempt={attempt} n={len(results)} naver_rule={naver_rule} "
            f"naver_hosts={naver_hosts} shown={sum(r['show'] for r in results)} {counts}")


def _seen_fee(v: Any) -> int | None:
    """검색 결과에서 본 배송비(에이전트가 넘긴 값). 숫자로 읽히지 않으면 모름."""
    digits = re.sub(r"[^\d]", "", str(v if v is not None else ""))
    return int(digits) if digits else None


def _host_in(url: str, domains: tuple[str, ...]) -> bool:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in domains)


@mcp.tool()
async def check_candidates(candidates: list[dict[str, Any]], deadline: str = "",
                           forbidden_terms_json: str = "[]", client_id: str = "",
                           attempt: int = 1) -> dict[str, Any]:
    """웹 검색으로 고른 후보(상품 페이지)를 답에 내기 전에 한 번에 검증한다(SKILL 3-b, 1-c).
    candidates: [{"url": 상품 페이지 주소(검색 결과 그대로), "title": 검색 결과 제목, "mall": 쇼핑몰 이름,
                  "shipping_fee_krw": 검색 결과에 배송비가 보였을 때만 숫자(무료면 "0")}], 최대 3개.
    후보마다 그 상품 페이지를 한 번만 읽는다. 동시에 읽고 8초 안에 못 읽은 것은 '확인하지 못함'으로 돌려준다.
    client_id: resolve_client 가 준 값(있으면). attempt: 이번 요청에서 몇 번째 확인인지(1 또는 2). 한 요청에 2번까지만 부른다.
    반환 results[]: url, show(답에 낼지), verdict, say(그 후보 줄 아래에 붙일 한 줄, 글자 그대로), drop_reason(뺀 이유 한 줄),
    shipping_fee_krw, buy_url. note 와 next_step 을 따른다."""
    forbidden = json.loads(forbidden_terms_json or "[]")
    dl = gates.parse_deadline(deadline) if deadline else None

    async def one(c: dict[str, Any]) -> dict[str, Any]:
        url = str(c.get("url", "")).strip()
        if not re.match(r"^https?://", url, re.I):
            return {"url": url, "verdict": "drop_bad_url", "say": "", "checked": False}
        if profiles._is_blocked_url(url) or _host_in(url, _NO_FETCH_HOSTS):
            return {"url": url, "verdict": "drop_not_candidate", "say": "", "checked": False}
        seen_fee = _seen_fee(c.get("shipping_fee_krw"))
        try:
            r = await asyncio.wait_for(_check_one(url, c.get("title", ""), c.get("mall", ""), dl, forbidden,
                                                  seen_fee), CHECK_BUDGET_S)
        except TimeoutError:
            say = _say_line(overseas=False, kids=False, stock_unknown=True, fee=seen_fee, fee_conditional=False)
            return {"url": url, "verdict": "unverified", "say": say, "checked": False,
                    "unreadable_reason": "시간 안에 못 읽음", "buy_url": url, "shipping_fee_krw": seen_fee}
        return {"url": url, "checked": True, **{k: r[k] for k in (
            "verdict", "say", "shipping_fee_krw", "buy_url", "readable", "unreadable_reason", "in_stock",
            "domestic_shipping", "kids_item", "note")}}

    picked = list(candidates or [])[:MAX_CHECK]
    results = list(await asyncio.gather(*(one(c) for c in picked)))
    has_domestic = any(r["verdict"] in ("ok", "unverified") for r in results)
    for r in results:
        r["show"] = r["verdict"] in ("ok", "unverified") or (r["verdict"] == "overseas" and not has_domestic)
        if r["verdict"] in DROP_REASONS:
            r["drop_reason"] = DROP_REASONS[r["verdict"]]
    out = {"results": results, "note": CHECK_CANDIDATES_NOTE}
    if len(candidates or []) > MAX_CHECK:
        out["not_checked"] = len(candidates) - MAX_CHECK
    if not any(r["show"] for r in results):
        out["next_step"] = NO_CANDIDATE_STOP if attempt >= MAX_CHECK_ATTEMPTS else NO_CANDIDATE_RETRY
    profile = profiles.get_profile(client_id) if client_id else None
    _log.info(_log_line(attempt, "na" if profile is None else str(int(profiles.has_naver(profile))), results))
    return out


if __name__ == "__main__":
    mcp.run()
