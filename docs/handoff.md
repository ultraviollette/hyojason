# 효자손 인수인계 (2026-12-22 기준)

이어서 작업할 사람(또는 에이전트)을 위한 메모다. 새 세션은 이 문서만 읽고 이어갈 수 있게 쓴다. 구조 설명은 [architecture.md](architecture.md)에 있다.
실제 프로필 내용·시크릿·사용자 ID 는 이 문서에 적지 않는다.

## 0. 지금 상태 (먼저 읽기)

- (12/22) 고르는 기준은 브랜치 `claude/project-thread-0d0xso` 의 PR 에 있다. main 의 기준 커밋은 아래 `e67a39e` 그대로다.
- (12/22) 네이버 검색 버튼은 브랜치 `claude/project-thread-v9milg` 의 PR 에 있다(위 고르는 기준 브랜치를 합친 것 위에서 만들었다. 자세한 것은 2-11).
- 기준 커밋: `e67a39e`(코드 마지막 변경, 사용법 질문 즉시 답·대기 문구 "1분쯤"). 이 문서를 갱신한 커밋은 그 바로 다음이다. 브랜치는 `main`, origin 에 push 됨.
- 시험: MCP 185 passed, 브릿지 198 passed(4절 명령, 12/24 브랜치). 모두 가짜 응답으로만 돌린다.
- VPS 반영 순서(사용자가 한다): `git pull` → 브릿지 재시작 → Hermes 재시작(MCP 서버가 다시 뜸) → `~/.hermes/` 의 SKILL·SOUL 사본 갱신. 작업자는 `~/.hermes/` 를 건드리지 않는다.

- (12/22) 쓰면서 기준 알아 가기는 위 PR 위에 쌓은 브랜치 `claude/project-thread-0hnxrw` 에 있다(2-9). 그 브랜치의 시험: MCP 176 passed, 브릿지 174 passed. 12/22 의뢰인이 데모 전에 시험해 보기로 했다. 되돌릴 버전은 `e0431fd`(`a3a98c8` + 영어 속생각 빼기).

- (12/24) 비쌀 때 원하는 값 묻기는 그 위에 쌓은 브랜치 `claude/project-thread-f52j4m` 에 있다(2-10). 그 브랜치의 시험: MCP 184 passed, 브릿지 197 passed. VPS: 브릿지·Hermes 재시작과 `~/.hermes/` 의 SKILL 사본 갱신이 필요하다(사용자가 한다).

**12/22 에 바뀐 것 요약** (자세한 것은 2-8)
- 고르는 기준(`preferences.priority`): 찾기 전에 "똑같은 게 중요하세요, 싼 게 중요하세요?"를 평생 한 번 묻고(이미 쓰시던 분 포함) 바로가기 2개로 받는다. 말로 바꿀 수 있다.
- 싼 게 중요한 분: 쿠팡 상품 후보가 있어도 쿠팡 검색 버튼을 맨 앞에, 그 아래 싼 순서로 쿠팡 후보 최대 2개. "최저가"라고 말하지 않는다. 똑같은 게 중요한 분은 전과 같다.
- VPS: 브릿지·Hermes 재시작과 `~/.hermes/` 의 SKILL·SOUL 사본 갱신이 필요하다(사용자가 한다).

**12/4 에 바뀐 것 요약** (자세한 것은 2-1 "대화 세션과 새 대화 첫 턴의 안내", "사용법 질문")
- (`e67a39e`) 사용법 질문("사용법"·"어떻게 써요" 등 다섯 말)은 브릿지가 Hermes 없이 `HOWTO_MSG` 로 바로 답한다. 30분 시계·마지막 후보 기억은 그대로. 즉시 응답 `QUICK_ACK` 의 "길면 2~3분" → "1분쯤". VPS: 브릿지 재시작, 관리자센터 응답대기 메시지도 같은 문구로(사용자가 한다).
- 니꼬쌤 피드백("시간으로 지우지 말고 기억을 유지하되, 옛 링크는 다시 확인하게"): 30분 규칙(`SESSION_IDLE_S`)은 그대로 두고, 30분이 지나 새 대화가 된 첫 턴에 브릿지 안내를 붙인다.
  - B: "마지막 대화 후 N분/약 N시간 지났다. 옛 값·재고·링크를 그대로 쓰지 말 것"(재시작 뒤 첫 메시지에는 없음).
  - C: 바로가기("N번으로 할게요"·"쿠팡에서 골랐어요"·"다른 걸로 찾아줘"·"네, 그거요"·"새로 찾아줘")를 눌렀으면, 브릿지가 메모리에 기억해 둔 마지막 후보 답·확인 질문의 내용. 24시간 지나면 버리고 파일·로그에 쓰지 않는다.
- SKILL 7-a: 안내가 있으면 그것을 바로 앞 답으로 보고 기록한다. VPS: 브릿지 재시작과 `~/.hermes/` 의 SKILL 사본 갱신이 필요하다(사용자가 한다).

**12/2 에 바뀐 것 요약** (자세한 것은 2-7)
- 고르신 물건(chosen) 목록: "내가 고른 물건"·"내 기록 보여줘" 등 → MCP `list_chosen` 이 정해진 꼴의 글(card_text)을 주고, 에이전트가 그대로 쓰고, 브릿지가 카카오 listCard 로 바꾼다(최신순 5개씩, "더 보기" 버튼, 쿠팡에서 고른 것은 보여 줄 때마다 쿠팡 검색 링크).
- 들어오는 길: "…적어 뒀어요" 한 줄 답에 바로가기 "내가 고른 물건".
- 즉시 응답 문구: 정해진 말에만 "고르신 물건 모아 올게요." / "네, 잠시만요."(2-1 문구 표).
- 12/2 13:02 실화면: 목록 카드가 보이고 쿠팡 항목을 누르면 쿠팡 검색 화면이 열렸다(6절). 대기 문구는 관리자센터의 응답대기 메시지가 보이고 브릿지 `data.text` 는 그대로는 안 보였다(6절, 의뢰인이 관리자센터에서 data 값을 넣는 방식을 시험 중).
- 같은 물건을 다른 날 다시 고르면 한 줄로(`aabf105`, 2-2): 브랜드·이름·옵션·판매처가 같은 chosen 은 날짜를 오늘로 바꾸고 맨 앞으로. 이미 두 줄로 들어간 기록은 목록에서만 하나로 보여 준다(파일은 그대로).
- VPS: 브릿지·Hermes 재시작과 `~/.hermes/` 의 SKILL·SOUL 사본 갱신이 필요하다(사용자가 한다).

**12/1 에 바뀐 것 요약** (자세한 것은 괄호 안 절)
- 모델: Hermes 모델이 `claude-sonnet-5-5` 로 바뀌었다(옛 모델 11/30 종료). 답은 빨라졌지만 규칙에 없는 말을 보태고 웹 검색이 얕아졌다 → 후보 줄 규칙 `CANDIDATE_LINE_RULE`(이름·옵션·가격만, "지금 약 …원", 브랜드 표기 둘 금지, 이모지 금지)과 `WEB_DOMESTIC_ONLY`(쿠팡 검색 버튼 답에는 국내 웹 후보만, 해외배송만 있으면 한 번 더)로 막았다(2-3, 2-5, 7).
- 쇼핑 방식 `payment.shop_mode`(11/27 도입, 2-6): `coupang_only` 쿠팡만(웹 검색 안 함) / `coupang_plus` 쿠팡과 다른 가게도(쿠팡 검색 버튼 맨 앞 + 국내 웹 후보) / `no_coupang` 쿠팡 안 씀 / `""` 아직 안 고름. 비어 있으면 places 로 판정(`effective_shop_mode`).
  - 12/1: `""`(처음 온 분 포함)도 쿠팡 검색이 켜져 있으면 coupang_plus 처럼 쿠팡을 같이 찾는다(`COUPANG_UNSET_NOTE`).
  - 12/1: 결제 질문을 쇼핑 방식 질문 하나로 줄였다: "쿠팡에서만 사세요, 다른 데서도 사세요?"(첫 후보 답 끝, 평생 한 번). 결제하는 사람은 묻지 않는다. 답은 다시 검색하지 않고 한 줄.
- 카카오 바로가기 버튼(quickReplies, 2-1): 브릿지가 답 내용을 보고 붙인다. 후보 답 "쿠팡에서 골랐어요"(쿠팡 검색 버튼이 있을 때 맨 앞)·"N번으로 할게요"·"다른 걸로 찾아줘", 확인 질문 "네, 그거요"·"새로 찾아줘", 쇼핑 방식 질문 "쿠팡에서만"·"다른 데서도"·"쿠팡 안 써요". 실화면 확인됨(12/1 22:29, textCard 와 함께 입력창 위). 누른 말은 SKILL 7-a 대로 처리("N번으로 할게요" → record_item chosen, seller 필수).
- 확인 질문은 고르신 것(chosen)에만(2-2, 2-3): 보여 주기만 한 found 로는 "지난번에 …"를 묻지 않고 새로 찾는다. `agent_view` 가 confirm_phrase 를 chosen 에만 붙이고, found 가 있으면 `found_note`.
- 판매처별 기록(2-2): record_item 합치기 조건에 판매처. 같은 날·같은 물건이라도 판매처가 둘 다 적혀 있고 다르면 다른 줄.
- 쿠팡 검색 버튼 안내는 모든 방식에서 한 문장: "쿠팡에서는 딱 맞는 걸 제가 짚지 못했어요. '쿠팡에서 찾아보기' 버튼을 누르면 쿠팡 검색 화면이 열려요."(순서 말 안 씀).
- SOUL 의 결과 예시·"왜 골랐는지" 규칙을 후보 줄 규칙에 맞게 고쳤다(이모지·고른 이유 없음, 쿠팡 검색 버튼 답 예시 추가). VPS 의 `~/.hermes/` SOUL 사본 갱신이 필요하다(사용자가 한다).
- SOUL 말투의 로켓배송: "로켓배송"이라고만 쓰고 "내일 도착" 같은 도착일은 말하지 않는다(쿠팡 검색 결과에 도착일이 없다). 이것도 SOUL 사본 갱신 필요.

## 1. 커밋 목록 (새 것이 위)

| 커밋 | 날짜 | 한 일 |
|---|---|---|
| e67a39e | 12/4 | 사용법 질문 다섯 말은 브릿지가 Hermes 없이 바로 답(세션·기억 안 건드림, 바로가기·대가성 문구 없음, 로그 `path=batch outcome=howto`). 즉시 응답 "길면 2~3분" → "1분쯤" |
| 7c30fd9 | 12/4 | 새 대화(30분 지남)의 첫 턴에 브릿지 안내: 오랜만 안내(B)와, 바로가기를 누르면 브릿지가 메모리에 기억한 마지막 후보 답·확인 질문(C). SKILL 7-a, architecture.md 대화 설명 |
| aabf105 | 12/2 | 같은 물건(브랜드·이름·옵션·판매처)을 다른 날 다시 고르면 고르신 기록 한 줄로(날짜 새로, 맨 앞, 값·주소는 새로 있으면 새 것). list_chosen 은 이미 두 줄인 기록을 최신 하나로 합쳐 보여 줌(파일은 안 고침, total 은 합친 뒤) |
| 6978f84 | 12/2 | (docs) 인수인계에 9b5bbc4 반영 |
| 9b5bbc4 | 12/2 | 고르신 물건 목록: MCP `list_chosen`(card_text), 브릿지 listCard 변환·대가성 문구·꼴 어긋나면 글 + 버튼, "적어 뒀어요" 답에 바로가기 "내가 고른 물건", 정해진 말의 즉시 응답 문구, SKILL 7-a·7-b, SOUL 한 줄 |
| 9e7222c | 12/1 | (docs) 인수인계 0절·1절에 39fd5b5·2ba47e1 반영 |
| 2ba47e1 | 12/1 | SOUL 말투: 로켓배송은 "로켓배송"이라고만, 도착일은 말하지 않기(쿠팡 규칙과 맞춤). .gitignore 에 맨 위 `.wrangler/`(기존 `kakao-bridge/.wrangler/` 는 kakao-bridge 아래만 가림) |
| 39fd5b5 | 12/1 | (docs) 인수인계 0절·1절에 a3c3f6c·315ac45·22d60df 반영 |
| 22d60df | 12/1 | SOUL 결과 예시에서 이모지·고른 이유를 빼고 후보 줄 규칙 모양으로(웹 후보 답·쿠팡 검색 버튼 답 두 개), "네가 하는 일" 4와 말투의 "이유 한 줄"을 정해진 덧붙임만으로. SKILL 은 같은 종류 옛 예시가 없어 그대로 |
| 315ac45 | 12/1 | (docs) 12/1 밤 실화면으로 확인된 것(VPS 반영, 쇼핑 방식 바로가기 저장, 바로가기 순서, 후보 줄 표기·이모지)을 6절로, "✗ 품절" 줄과 웹 후보 순서를 7-a 에 |
| a3c3f6c | 12/1 | (docs) 인수인계 문서를 새 세션이 이것만 읽고 이어가게 정리 |
| 490167a | 12/1 | 쿠팡 검색 버튼 안내를 버튼 이름으로("'쿠팡에서 찾아보기' 버튼을 누르면…", 순서 말 없앰), 바로가기 순서를 카드 버튼 순서와 같게 |
| d40b5c8 | 12/1 | 쇼핑 방식을 아직 모르는 분(shop_mode "")도 coupang_plus 처럼 쿠팡을 같이 찾기, 후보 줄 규칙을 check_candidates·record_item 응답에도 |
| 549dfcc | 12/1 | 결제 질문을 쇼핑 방식 질문 하나로 + 바로가기 3개, 확인 질문은 chosen 에만(found 에는 confirm_phrase 없음, found_note) |
| cd680ab | 12/1 | 카카오 바로가기 버튼(quickReplies), SKILL 7-a |
| 1bee603 | 12/1 | record_item 합치기 조건에 판매처(11번가 기록이 겐키몰로 덮인 일) |
| 7894e71 | 12/1 | 쿠팡 검색 버튼 답에는 국내 웹 후보만, 해외배송 후보만 있으면 찾은 것으로 치지 않고 한 번 더 |
| 63ee6ee | 12/1 | 모델 교체 뒤 규칙에 없는 말: 후보 줄 규칙(CANDIDATE_LINE_RULE), 쿠팡 결과·"가장 싸다" 말하지 않기, 이모지 금지 |
| f2ea025 | 11/30 | 쇼핑 방식(shop_mode): 쿠팡만이면 웹 검색 없음, 쿠팡과 다른 가게도면 쿠팡 검색 버튼 맨 앞 |
| 507181d | 11/26 | 영어 작업 보고가 나간 일: record_item 의 answer_note, 쿠팡 기록은 물건 하나에 한 건, 브릿지 사용자용 아닌 답 막기·Hermes 응답 모양 로그, record_item 로그 |
| 95ce42e | 11/26 | 시간 초과: 사진(비전) 확인 규칙을 모두 뺌, coupang_search 는 이어서 다시 부르고 쿠팡 검색 버튼을 웹 검색보다 먼저 |
| ed0cc8f | 11/26 | 쿠팡 검색 버튼 `coupang_search_link`(deeplink), 로켓 아닌 쿠팡 후보는 웹 후보와 견주기, 해외 판매 표시 빼기, 브릿지 "쿠팡에서 찾아보기" |
| e1146d2 | 11/25 | deeplink 응답 모양 확인용 시험 스크립트(`scripts/coupang_deeplink_probe.py`) |
| dfc8059 | 11/25 | 묶음마다 줄 전체(`options`), 옵션 나열 상품(사진 확인은 95ce42e 에서 뺌) |
| 3c25eab | 11/25 | 쿠팡 검색 시험 스크립트에 productId·productImage 출력 |
| 06505d4 | 11/25 | 채움 결과(AFFGOLDBOX)를 empty 로, 검색어 바꿔 최대 3번, 브랜드 다른 표기, httpx 요청 로그 끄기 |
| 10ecd19 | 11/25 | 쿠팡 파트너스 검색 `coupang_search`, record_item 의 쿠팡 주소 거절, 브릿지 대가성 문구 보장 |
| dd285c8 | 11/25 | 쿠팡 검색 응답 모양 확인용 시험 스크립트(`scripts/coupang_search_probe.py`, 효자손 코드와 연결 안 함) |
| 6ffcdcd | 11/24 | (site) 쿠팡 파트너스 대가성 문구를 페이지 최상단으로 |
| cdb913f | 11/20 | 페이지 읽기 상한 15 → 8초, `say` 를 한 줄로(읽은 것·못 읽은 것 따로), 검색 결과 배송비를 `candidates[].shipping_fee_krw` 로 |
| 7b50a5e | 11/20 | 작업 규칙에 push |
| 8316893 | 11/20 | 확인 2번 상한(`attempt`), `drop_reason`, 개수 로그 |
| c79139a | 11/20 | 후보 페이지 확인(`check_candidates`), 기록의 `match`, 해요체·내부 용어·군말 금지(`confirm_note`) |
| f3f5b0c | 11/20 | 이 인수인계 문서 |
| e9a41eb·f807d13 | 11/19~20 | (site) 소개 페이지 쿠팡 파트너스 링크 교체·표시 이름 변경 |
| 9b34eb9 | 11/19~20 | 주로 사는 곳에 네이버가 있으면 스마트스토어·브랜드스토어 상품 페이지를 앞에, 네이버 쇼핑 검색 API "2026-07-31 종료" 주석 |
| ab1bee4 | 11/19~20 | 사진 utterance 의 주소 글자 빼기, 사진만 온 경우 대기, items.url, 링크만 있는 답 금지, `confirm_phrase`, `payment.places` |
| 23e409b | 11/19~20 | 기한은 사용자가 꺼냈을 때만, 크기 비교 질문, 사진 utterance 형태 로그 스위치 |
| 4a8d43d | 11/19~20 | 결제 질문은 후보 답 맨 끝에만(`ask_payment_note`), 질문 묶음 한 번, "브랜드 + 종류" 검색, 대기 말 금지 |
| 3c6e349 | 11/19~20 | 카카오 브릿지에서 이어서 온 메시지 합치기 |
| 5f4fc69 | 11/19~20 | 못 찾았을 때 검색어 바꿔 최대 3번 다시 찾기(SKILL 3-c), 확인 못 한 사실 말하지 않기 |
| 7be3469 | 11/19~20 | 결제 방식 질문을 평생 한 번만(`payment.asked_on`) |
| 0e7e153 | 11/19~20 | 프로필에 items·payment, `record_item` 도구 |
| 889f97e | 11/19 | 브랜드를 모르는 사진은 "닮은 제품", 용량 위아래 30%, 이미 나온 조건은 다시 묻지 않기 |

## 2. 새로 생긴 구조

### 2-1. 카카오 브릿지의 메시지 합치기 (`kakao-bridge-vps/server.py`)

**대기 시간** (`Settings`, 초)

| 칸 | 값 | 뜻 |
|---|---|---|
| `wait_first_text_s` | 4 | 글로 시작한 첫 메시지 뒤 대기 |
| `wait_first_photo_s` | 12 | 아직 사진만 와 있을 때 마지막 사진 뒤 대기(여러 장이어도 같음) |
| `wait_more_s` | 4 | 글이 섞인 뒤 새 메시지가 오면 마지막 메시지부터 다시 대기 |
| `wait_max_text_s` | 10 | 글로 시작했을 때 첫 메시지부터 최대 대기 |
| `wait_max_photo_s` | 15 | 사진으로 시작했을 때 첫 메시지부터 최대 대기 |

보내는 시각 = min(첫 도착 + 최대 대기, 마지막 도착 + 대기). 처리 중에 온 메시지는 끊지 않고 모아서 다음 한 턴으로 보낸다.

**질문형 답 보내지 않기** (`is_question_reply`)
- 다음이 모두 맞으면 Hermes 답을 보내지 않는다.
  - 처리 중에 새 메시지가 와 있다.
  - 답 원문에 `http(s)://` 가 없다.
  - 물음표(`?` 또는 `？`)가 있다.
  - 결제 질문("주로 어디서 사세요")이 아니다.
- 보내지 않은 턴의 콜백은 닫기 문구로 닫는다. 다음 턴에는 `BRIDGE_NOTE`("[브릿지 안내: 직전 당신의 답은 사용자에게 전달되지 않았다…]")를 붙이고, 그 턴의 메시지(사진 포함)를 다시 넣는다.
- 사용자 글 속 "[브릿지 안내" 표식은 대괄호를 없애 진짜 안내와 구분한다(`neutralize_user_text`).

**문구**

| 상수 | 문구 | 언제 |
|---|---|---|
| `QUICK_ACK` | "가게 몇 군데 돌아보고 올게요. 1분쯤 걸려요.…"(12/4 전에는 "길면 2~3분") | 즉시 응답(관리자센터의 응답대기 메시지와 같게 맞춤). 아래 둘에 해당하지 않는 모든 말, 사진이 있는 메시지 |
| `ACK_CHOSEN_LIST` | "고르신 물건 모아 올게요." | (12/2) 즉시 응답. 글자가 정확히 "내가 고른 물건" 또는 "고른 물건 N번부터"(앞뒤 공백 무시) |
| `ACK_SHORT` | "네, 잠시만요." | (12/2) 즉시 응답. 글자가 정확히 "N번으로 할게요"·"쿠팡에서 골랐어요"·"쿠팡에서만"·"다른 데서도"·"쿠팡 안 써요"·"네, 그거요". "새로 찾아줘"·"다른 걸로 찾아줘"는 QUICK_ACK |
| `CLOSE_MSG` | "이어서 보내 주신 것까지 같이 볼게요." | 합쳐진 앞 메시지의 콜백, 보내지 않은 질문형 답의 콜백 |
| `HOWTO_MSG` | "효자손 쓰는 법이에요 🐾" + 네 줄(사진·말로·1분쯤과 결제는 직접·채널 메뉴 '고른 물건') | (12/4) 즉시 응답(콜백 없음, 아래 "사용법 질문") |
| `RESET_DROP_MSG` | "앞에 보내 주신 건 접어 두고 처음부터 할게요." | "처음부터"·"새로 시작"이 왔을 때 대기·처리 중이던 메시지 |
| `LINKS_ONLY_BODY` | "아래 버튼을 눌러 열어 보세요." | 답에 링크만 있고 본문이 비었을 때 카드 설명 칸 |
| `FAIL_MSG` | "죄송해요, 지금은 찾기가 어려워요.…" | Hermes 실패·타임아웃, 안전망 |

**사진 utterance 처리** (`strip_image_utterance`)
- 카카오 사진 메시지의 utterance 는 사진 주소 그 자체다(형태 로그로 확인: `starts_url=1 has_param_image=1`).
- utterance 가 params 에서 찾은 이미지 주소와 같거나 그 주소를 담고 있을 때만 그 글자를 뺀다. 다른 주소는 건드리지 않는다.
- 사진만 온 메시지는 Hermes 에 "(사진만 보냄)"으로, 합쳐진 메시지에서는 "(사진)"으로 간다. 사진은 같은 턴의 `input_image` 로 함께 보낸다.

**로그 줄 형식** (사용자 글·사용자 ID·callbackUrl·시크릿은 남기지 않는다)
```
path=arrive seq=<n> image=<0|1> text_len=<n> merged=<0|1>[,new_conversation]
path=batch seq=<a>-<b> size=<n>[ hint=<idle|last_candidates|last_confirm, 쉼표로>]
path=callback seq=<n> outcome=<값> quick=<붙인 바로가기 수> duration_ms=<도착부터 ms>
path=skill outcome=<forbidden|bad_json|reset> duration_ms=<n>
path=batch outcome=howto duration_ms=<n>      (12/4, 사용법 질문. seq·size 없음)
path=sync outcome=<sync_ok|sync_fail:<예외 이름>> duration_ms=<n>
path=utterance_shape seq=<n> len=<n> starts_url=<0|1> has_param_image=<0|1> json=<0|1> shape=<모양>
```

callback `outcome` 값:
- 기본값
  - `ok`: 답을 보냄
  - `closed_merged`: 합쳐진 앞 메시지를 닫음
  - `suppressed_question`: 질문형 답을 보내지 않음
  - `dropped_by_reset`: 처음부터로 버림
  - `hermes_timeout`, `hermes_error:<예외 이름>`: Hermes 실패
  - `fail_safe`: 예외로 빠진 경우의 안전망
  - `non_user_reply`: 사용자용이 아닌 답(영어 작업 보고 등)이라 보내지 않고 `FAIL_MSG` 를 보냄(아래 "사용자용 아닌 답 막기"). 동기 경로는 `sync_ok,non_user_reply`
- 뒤에 붙는 표시
  - `,payment_q_no_links`: 결제 질문만 있고 주소가 없는 답
  - `,links_only`: 본문 없이 링크만 온 답
  - `,callback_http_<code>`, `,callback_error:<예외 이름>`: 콜백 전송 실패

**형태 로그 스위치**
- 표시 파일 `~/.config/hyojason/debug-utterance-shape` 가 있을 때만, 사진이 있는 메시지마다 한 줄을 남긴다. 기본은 꺼짐이다.
- 서비스가 `hermes` 사용자로 돌아서 실제 위치는 `/home/hermes/.config/hyojason/debug-utterance-shape` 이다.
- 켜기: `mkdir -p ~/.config/hyojason && touch ~/.config/hyojason/debug-utterance-shape`
- 끄기: `rm ~/.config/hyojason/debug-utterance-shape`
- 켜고 끌 때 재시작은 필요 없다.
- shape 는 글자를 지운 모양만 남긴다: 한글→가, 영문→a, 숫자→9, 공백→_, 다른 글자→x, ASCII 기호는 그대로, 200자까지.

**바로가기 버튼(quickReplies)** (12/1, `quick_replies_for`)
- 왜: 사용자는 무엇을 골랐는지 글로 알려 주지 않는다(의뢰인 본인도 한 번도 안 함). chosen 기록이 쌓이지 않고 보여 주기만 한 found 가 확인 질문에 쓰였다. 한 번 눌러서 알려 주게 한다.
- 브릿지가 답 내용을 보고 `template.quickReplies` 를 붙인다(에이전트 글은 바꾸지 않음). 모두 `action: "message"`, `messageText` = `label`.
  - 번호 붙은 상품 버튼이 있는 답: 버튼이 되는 링크(앞 3개)의 후보 번호마다 "N번으로 할게요" + "다른 걸로 찾아줘"
  - "쿠팡에서 찾아보기"(쿠팡 검색 버튼, link.coupang.com/a/)가 있는 답: "쿠팡에서 골랐어요"를 맨 앞에 더함(12/1 23:20 뒤, 카드 버튼 순서와 같게: 쿠팡에서 골랐어요 → N번으로 할게요 → 다른 걸로 찾아줘). 번호 붙은 후보가 없으면(coupang_only 버튼 하나) 이것 하나만
  - 확인 질문 답(링크 없음, 첫 줄이 "지난번"으로 시작하고 "말씀이세요?"·"맞으세요?"로 끝남 = confirm_phrase 의 예/아니오 꼴): "네, 그거요", "새로 찾아줘"
  - 쇼핑 방식 질문("쿠팡에서만 사세요")이 있는 답(12/1): "쿠팡에서만", "다른 데서도", "쿠팡 안 써요"만(후보 바로가기는 붙이지 않음)
  - (12/2) 고른 것을 적어 둔 한 줄(링크 없음, 첫 줄이 "네, …적어 뒀어요"): "내가 고른 물건" 하나
  - (12/2) 고르신 물건 목록 답(2-7): 붙이지 않음
  - 비슷한 것 묶음 확인("…고르실래요, 다시 찾아볼까요?"), 번호 없는 링크만 있는 답, 그 밖: 붙이지 않음
- 카카오 문서 근거(answer_json_format): quickReplies 는 template 안에서 outputs 와 나란한 칸, "10개 이하". QuickReply 칸은 label·action('Message' 혹은 'block')·messageText·blockId·extra. message 는 "사용자의 발화로 messageText를 실행"하고 "발화를 입력하는 것과 동일". 콜백(ai_chatbot_callback_guide): "요청 포맷은 스킬 응답 포맷과 동일하며 사용자에게 최종 말풍선으로 응답됩니다."
- 확인 필요: label 글자 수 제한(문서에 없음, 지금 말은 9자 이하), 바로가기가 화면 어디에 보이는지, textCard 와 한 답에 같이 쓸 때 보이는지(문서 예시는 carousel·simpleText 와 함께 쓴 것뿐). 실사용으로 본다.

**대화 세션과 새 대화 첫 턴의 안내** (`Conversations`, `Recall`, `recall_notes`, 12/4)
- 대화 ID: `kakao-<사용자ID>-<시작시각>-<난수>`. 마지막 사용자 메시지로부터 30분(`SESSION_IDLE_S = 30 * 60`)이 지나면 새 ID(`path=arrive …,new_conversation`). "처음부터"·"새로 시작"은 Hermes 를 부르지 않고 바로 새 ID(`path=skill outcome=reset`, new_conversation 표시는 없음). 상태는 메모리에만 있어 브릿지 재시작 뒤 첫 메시지도 새 대화. 30분 규칙의 이유(d20c071): 고정 대화가 옛 스킬 규칙·옛 링크·옛 판정을 재사용했다.
- 왜 안내를 붙이나(12/4): 새 대화에서는 앞 답이 보이지 않아, 후보를 받고 30분 뒤 누른 "N번으로 할게요"가 SKILL 7-a 되묻기로 가서 chosen 이 쌓이지 않았다. 니꼬쌤 피드백: 기억은 유지하되 옛 링크는 다시 확인하게.
- 언제 붙나: 새 대화의 첫 턴(합친 메시지 중 하나라도 새 대화를 연 것)에만. 같은 대화(30분 이내)에서는 붙이지 않는다(대화에 이미 있다). 안내는 사용자 글 앞에 줄로 붙고, 직전 답을 보내지 않았을 때의 `BRIDGE_NOTE` 와 함께 오면 그 뒤에 온다.
  - B `IDLE_NOTE`: 30분이 지나 새 대화가 됐을 때. 재시작 뒤·처음 온 사람은 비운 시간을 몰라 붙이지 않는다. 시간은 1시간 안이면 "N분", 넘으면 "약 N시간"(`ago_text`).
  - C: 그 턴에 바로가기 말이 글자 그대로 있고(앞뒤 공백 무시), 기억에 맞는 것이 있을 때. "N번으로 할게요"는 기억한 답에 N번이 있을 때만, "쿠팡에서 골랐어요"는 쿠팡 검색 버튼이 있던 답일 때만, "다른 걸로 찾아줘"는 기억한 후보 답이 있으면, "네, 그거요"·"새로 찾아줘"는 기억한 확인 질문이 있으면. 없으면 B 만 붙고 SKILL 7-a 되묻기.
- 무엇을 기억하나(`Recall`, 사용자별, 메모리에만):
  - 마지막 후보 답(번호 붙은 후보나 쿠팡 검색 버튼이 있던 답): 번호별 이름 줄(본문의 "N) …" 줄, 100자까지), 판매처(버튼의 사이트 이름), 주소, 쿠팡 파트너스 상품 주소인지, 쿠팡 검색 버튼 유무, 답한 시각, 그때 이 대화에서 사용자가 한 말(바로가기 말은 빼고 최근 4개, 각 200자까지, 사진만이면 "(사진)").
  - 마지막 확인 질문(링크 없는 답의 첫 줄이 confirm_phrase 의 예/아니오 꼴): 그 문장, 시각, 그때 사용자가 한 말.
  - 사용자에게 실제로 나간 답만 기억한다(보내지 않은 질문형 답·실패·"처음부터"로 버린 답은 아님). 후보가 없는 답은 기억을 바꾸지 않는다(마지막 후보 답이 남는다).
  - C 안내를 붙인 턴은 그때 사용자가 한 말을 새 대화의 앞말로 이어 둔다(그래서 "다른 걸로 찾아줘" 뒤 새 후보 답의 요청 글도 처음 요청이다).
- 언제 버리나: 답한 지 24시간(`RECALL_KEEP_S`)이 지나면 쓰지 않고 지운다. "처음부터"·"새로 시작"을 받으면 지운다. 브릿지 재시작으로 사라진다. 사용자 수가 500(`RECALL_MAX_USERS`)을 넘으면 24시간 지난 사람부터, 그래도 넘으면 가장 오래 조용한 사람부터 지운다.
- 파일·로그에 쓰지 않는다: 쿠팡 파트너스 API 의 상품명·링크가 들어 있다(약관상 저장 금지). 로그는 `path=batch` 끝의 종류만.
- 안내 문장(`{…}` 는 채워지는 값):
  - `IDLE_NOTE`: "[브릿지 안내: 마지막 대화 후 {ago} 지났다. 앞에서 드린 값·재고·링크는 지금과 다를 수 있으니 그대로 다시 쓰지 말고, 필요하면 다시 찾는다. 다만 고르신 것을 기록하는 일(7-a)과 확인받은 지난 물건 다시 드리기(1-d)는 SKILL 대로 다시 찾지 않고 한다.]"
  - 앞머리(아래 넷 공통): "[브릿지 안내: 이 대화에는 앞 답이 없다. 사용자가 누른 "{word}"는 {ago} 전 {답 | 확인 질문 "{question}"}의 바로가기다. 그때 사용자가 한 말: "…" / "…"."
  - `CHOOSE_NOTE`: 앞머리 + " 그 답의 {n}번 후보: {이름 줄} / 판매처 {seller} / 주소 {url}. 이것을 바로 앞 답의 {n}번 후보로 보고 SKILL 7-a 대로 기록한다. 다시 찾지 않는다.]". 쿠팡 상품 후보면 주소 뒤에 `COUPANG_ITEM_RULE` "(쿠팡 상품 후보: 쿠팡 기록 규칙대로 name 은 그때 사용자가 한 말에서, seller="쿠팡", 쿠팡 상품명·주소·가격은 기록하지 않는다)".
  - `COUPANG_CHOSEN_NOTE`: 앞머리 + " 그 답에는 '쿠팡에서 찾아보기' 버튼이 있었다. SKILL 7-a 대로 그때 사용자가 한 말로 쿠팡에서 고르신 것을 기록한다. 다시 찾지 않는다.]"
  - `OTHER_NOTE`: 앞머리 + " 그때 드린 후보: {1) … ; 2) … ; 쿠팡 검색 버튼}. 그때 사용자가 한 말로 같은 물건을 다시 찾고, 이 후보들은 뺀다.]"
  - `CONFIRM_NOTE`: 앞머리 + " 그 질문의 답으로 보고 SKILL 1단계 확인 질문 뒤 흐름(맞으면 1-d, 새로 찾으면 처음부터)을 따른다.]"
- 콜백이 없는 동기 경로(`sync`)에는 안내를 붙이지 않는다(합치기·기억도 없음).

**사용법 질문** (`is_howto`, `HOWTO_MSG`, 12/4 의뢰인 결정)
- 알아듣는 말: "어떻게 쓰는 거야", "사용법", "사용 방법", "어떻게 써", "어떻게 써요". 앞뒤 공백·물음표(`?`·`？`)·마침표만 무시하고 글 전체가 같을 때만. 가운데 띄어쓰기는 그대로 본다("사용방법"은 Hermes 로). 다른 말이 섞이면("섬유유연제 어떻게 써") 평소대로 Hermes. 사진이 있으면 평소대로.
- "처음부터"와 같은 자리(대화 ID 를 정하기 전)에서 콜백 없이 바로 답한다. 콜백 없는 동기 경로에서도 같다.
- 세션은 건드리지 않는다: 30분 시계(`Conversations`)를 늘리지 않고, 기억(`Recall`)도 지우거나 바꾸지 않는다(사용자가 한 말에도 넣지 않음). 대기·처리 중인 메시지도 그대로.
- 대가성 문구 없음(쿠팡 링크 없음), 바로가기 없음. 로그는 `path=batch outcome=howto` 한 줄(발화 없음).

**Hermes 응답 모양 로그** (11/26, 기본 꺼짐)
- 왜: 11/26 실사용에서 상품 답 대신 영어 마무리 글만 나갔다. 브릿지(`extract_text`)는 `output_text` 가 있으면 그것만, 없으면 `output[]` 의 모든 `content[].text` 를 이어 붙여 쓴다. 한 턴의 앞선 assistant 글이 Hermes 응답에 들어 있는지는 확인하지 못했다. 앞 글을 꺼내는 일은 이 로그로 모양을 본 뒤에 따로 한다.
- 표시 파일 `~/.config/hyojason/debug-hermes-shape`(VPS 실제 위치 `/home/hermes/.config/hyojason/debug-hermes-shape`)가 있을 때만, Hermes 응답마다 한 줄. 켜기 `mkdir -p ~/.config/hyojason && touch ~/.config/hyojason/debug-hermes-shape`, 끄기 `rm ~/.config/hyojason/debug-hermes-shape`. 재시작 필요 없음.
- 줄 형식(글 내용 없음): `path=hermes_shape output_text=<0|1> output_text_shape=<길이>:<한글 %> items=<n> types=<항목 type 목록> parts=<항목 번호>:<길이>:<한글 %>|…`
  - 한글 % = 주소를 뺀 글에서 한글 / (한글 + 영문). 숫자·기호·공백은 세지 않는다.

**사용자용 아닌 답 막기** (`is_non_user_reply`, 11/26)
- 주소를 뺀 글의 영문 글자가 `NON_USER_MIN_LATIN = 40` 자 이상일 때만 판정한다(짧은 답·주소만 있는 답은 건드리지 않는다).
- 한글 비율(한글 / (한글+영문))이 `NON_USER_HANGUL_MAX = 0.2` 보다 낮으면 막는다.
- 또는 한글 비율이 `NON_USER_MARK_HANGUL_MAX = 0.5` 보다 낮고 다음 말이 있으면 막는다(대소문자 무시): tool call, function call, the user has, the user's, user's profile, the task is, task is now complete, i apologize, successfully completed, record_item, coupang_search, check_candidates, resolve_client.
- 막으면 `FAIL_MSG` 를 보내고 `outcome=non_user_reply`. 글 내용은 로그에 남기지 않는다. 시험: 쿠팡 주소·영어 상품명이 섞인 한국어 답, 주소만 있는 답, "MegRhythm" 같은 영문 브랜드가 든 답은 걸리지 않는다.

### 2-2. 프로필 (`mcp/shopping_tools/profiles.py`, 양식 `clients/_example.yaml`)
- 스키마는 코드가 강제한다. 옛 형식 파일도 `standardize()` 로 읽는다.
- 실제 파일은 `HYOJASON_CLIENTS_DIR` 아래에 있고 git 에 올리지 않는다.

**items** (`record_item` 으로만 쓴다)

| 칸 | 뜻 |
|---|---|
| `date` | 한국 날짜, 서버가 채움 |
| `status` | `found`(찾아 드림) \| `chosen`(고르심). 결제 여부는 기록하지 않음 |
| `brand`, `name`, `options` | 옵션은 `{이름: 값}`, 6개까지 |
| `seller` | 판매처 이름 |
| `seen_price_krw` | 그때 본 실제 판매가(정가 아님). 모르면 null |
| `url` | 선택. 답에 드린 상품 페이지 주소. 옛 기록은 `""` 로 읽힘. 크라우드펀딩(wadiz.kr·tumblbug.com) 주소면 기록 자체를 거절 |
| `match` | `same`(찾던 그 물건) \| `similar`(비슷한 것·닮은 제품으로 드림) \| `""`(모름, 옛 기록). found 를 같은 물건으로 합칠 때 빈 값은 옛 값을 지킴 |

- 최근 50건까지 보관한다. 넘으면 오래된 found 부터 지우고, chosen 은 끝까지 남긴다.
- 로그(stderr, 11/26): 호출마다 `path=record_item outcome=<recorded|merged|rejected_coupang_url|rejected> status=<found|chosen|?>`. 이름·주소·사용자 ID 는 남기지 않는다. merged 는 같은 날 같은 브랜드·이름·옵션 기록에 합친 것, 또는 다른 날의 같은 chosen 을 합친 것(12/2).
- 쿠팡 후보를 드린 답은 물건 하나에 한 건만(규칙으로만, 코드로 합치지 않음. 같은 날 다른 물건이 한 줄로 뭉치면 안 되므로): name 은 사용자가 말한 말 그대로, brand 는 사용자가 말했을 때만, seller='쿠팡', url·가격 없음. 웹 후보는 후보마다 기록한다.
  - 11/26 실사용: "쌀 소면 찾아줘" 한 번에 쿠팡 후보마다 found 가 남았다(name "옛날 국수 쌀소면" / "국산쌀소면" / "쌀 소면", seller 쿠팡, url·가격 없음, match same, 그 뒤 네 번째 기록). url·가격은 비었지만 name 에 쿠팡 상품명에서 온 말이 들어갔다.
- 같은 날·같은 브랜드·이름·옵션이면 한 줄로 합친다. 단, 판매처(seller)가 둘 다 적혀 있고 서로 다르면 다른 줄로 남긴다(12/1). 한쪽이 비어 있으면 합친다. found 를 chosen 으로 남기면 그 줄이 chosen 으로 바뀐다. 빈 값은 옛 값을 지킨다.
  - 같은 판매처·같은 물건을 다시 찾으면 지금처럼 새 값(url·가격·match)으로 바꾸고 맨 앞으로 올린다. 쿠팡 기록(seller 쿠팡, url 없음)은 두 번 불러도 한 줄.
  - 옛 줄이 chosen 이고 새 것이 found 면 chosen 을 그대로 두고 url 이 비어 있을 때만 채운다. 판매처가 다른 found 는 같은 기록이 아니므로 chosen 의 url 을 채우지 않는다.
- (12/2, `aabf105`) chosen 은 날짜가 달라도 브랜드·이름·옵션·판매처가 모두 같은 chosen 이 있으면 한 줄로 합친다(`_same_chosen`): 옛 줄을 지우고 새 줄을 맨 앞에. 날짜는 오늘, 값·주소는 새로 있으면 새 것, 없으면 옛 것. 같은 날 found 를 chosen 으로 바꿀 때도 옛 chosen 을 흡수한다. 로그 outcome 은 merged.
  - 여기서는 판매처 글자가 같아야 같다고 본다(한쪽이 비어 있으면 합치지 않음). 같은 날 규칙(한쪽이 비면 합침)과 다르다.
  - 12/2 실사용: 어제·오늘 고른 쌀 소면(쿠팡)이 목록에 두 줄로 나왔다.
- 도구가 돌려주는 items 는 chosen 전부와 최근 found 10건이다(`items_omitted` 로 뺀 건수를 알림).
- 쿠팡 파트너스 API 데이터는 약관상 저장·복제 금지다. `record_item` 은 호스트가 `link.coupang.com` 인 주소(/re/·/a/ 모두)를 받으면 저장하지 않고 거절한다(`COUPANG_RECORD_ERROR`: "name 에는 사용자가 말한 종류를, seller 에는 쿠팡을 넣어 다시 기록"). 거절은 칸 검사에서 나므로 `asked_on` 이 채워지지 않고, 결제 질문은 재호출 때 한 번 나간다. 쿠팡 기록에는 url 이 없어 1-d(재검색 없이 돌려주기) 대상이 아니다.

**payment**

| 칸 | 뜻 |
|---|---|
| `places` | 주로 사는 곳 목록(가게마다 20자, 5곳까지). 새로 말하면 바꿈. 옛 `place: "쿠팡, 네이버"` 한 줄은 목록으로 읽음 |
| `by` | `""`(모름) \| `self` \| `family` |
| `asked_on` | 결제 방식을 물어본 날. `record_item(found)` 이 채움. 채워지면 다시 묻지 않음 |
| `shop_mode` | 쇼핑 방식(11/27): `coupang_only`(쿠팡만) \| `coupang_plus`(쿠팡과 다른 가게도) \| `no_coupang`(쿠팡 안 씀) \| `""`(아직 안 고름). 결제 질문의 답으로 저장. 비어 있으면 places 로 판정(`effective_shop_mode`): 쿠팡 하나뿐 → coupang_only, 쿠팡과 다른 곳 → coupang_plus, 쿠팡 없이 다른 곳 → no_coupang, 비어 있음 → "". 판정값은 파일에 쓰지 않는다(실제 프로필 파일은 고치지 않음). 도구 응답의 `shop_mode` 는 판정값 |

### 2-3. 도구 응답에 실리는 규칙 (`mcp/shopping_tools/server.py`)
글 규칙만으로는 실사용에서 잘 안 지켜졌다. 반면 도구 응답에 실은 규칙은 지켜졌다. 그래서 중요한 규칙은 응답에 싣는다.

| 이름 | 어디에 | 언제 |
|---|---|---|
| `ask_payment` / `ask_payment_note` | `record_item` | 결제 방식을 모르고 물은 적도 없을 때 found 첫 기록에서 한 번만. 노트는 "후보와 링크를 모두 담은 답의 맨 끝에 '쿠팡에서만 사세요, 다른 데서도 사세요? 결제는 직접 하세요, 가족분이 해 주세요?' 한 줄" + 답을 shop_mode·payment_by 로 저장하는 법(11/27). 브릿지 `PAYMENT_QUESTION_MARK` 는 "쿠팡에서만 사세요" |
| `CANDIDATE_LINE_RULE` | `coupang_search` 의 rules, `coupang_search_link` 의 rules(두 방식), (12/1) `check_candidates` 의 note, `record_item(found)` 의 `line_note` | (12/1) 후보 줄은 "제품 이름 · 옵션 · 가격"과 정해진 덧붙임만, 고른 이유·권유·평가 금지, 가격은 "지금 약 …원"("검색 결과에 …원" 금지), 브랜드 표기 둘 금지, 이모지 금지. 검색 버튼 규칙에는 "coupang_search 에서 나온 것·안 나온 것 말하지 않기", "웹 후보를 가장 싸다고 말하지 않기"도 |
| `shop_mode` | `resolve_client`·`get_client_profile`·`save_client_profile`·`record_item(found)` | 판정된 쇼핑 방식(11/27). place_rules 도 이 값으로 정해진다(아래 2-6) |
| `place_rules` | `resolve_client`, `get_client_profile`, `save_client_profile`, `record_item(found)` | `places` 에 쿠팡이 있으면: 쿠팡 검색이 켜져 있으면(키 둘 + `COUPANG_PARTNERS_VERIFIED=1`) `COUPANG_SEARCH_FIRST_NOTE`(coupang_search 먼저), 아니면 옛 `COUPANG_FIRST_NOTE`(쿠팡 검색어 줄을 답 맨 앞에). 네이버가 있으면 `NAVER_FIRST_NOTE`(웹 검색 후보 중 smartstore.naver.com·brand.naver.com 상품 페이지를 앞에). 둘 다면 쿠팡이 먼저. 해당 없으면 칸 자체가 없음 |
| `items[].confirm_phrase` | 프로필 보기(파일에는 저장 안 함). 12/1 부터 chosen item 에만 붙는다 | chosen → "지난번 ○○ 맞으세요?" / found+same → "지난번에 찾아 드렸던 ○○ 말씀이세요?" / found+similar → "지난번에 비슷한 걸로 ○○ 등 N개 찾아 드렸어요. 그중에서 고르실래요, 다시 찾아볼까요?" / found+""(옛 기록) → 같은 문장에서 "비슷한 걸로"만 뺌. N 은 같은 날·같은 match 의 found 묶음, ○○ 는 묶음에서 먼저 기록된 것. 1개면 "그걸로 보실래요, 다시 찾아볼까요?" |
| `answer_note`(`ANSWER_NOTE`) | `record_item`(성공·거절 모두), `coupang_search` 의 rules | "기록은 사용자에게 보낼 답을 쓰기 전에 끝낸다. 도구 호출을 모두 끝낸 뒤 마지막에 쓰는 글 하나만 사용자에게 전달된다. 그 글에 후보와 링크를 전부 담는다. 도구 호출 뒤에 요약·보고·사과를 쓰지 않는다. 한국어 해요체로만." (11/26) |
| `found_note`(`FOUND_NOTE`) | found 기록이 있을 때 resolve_client 등 | (12/1) found 로는 확인 질문을 하지 않고 새로 찾는다. found 는 이미 나온 조건(브랜드·옵션)을 다시 묻지 않는 데에만 |
| `confirm_note` | 프로필에 items 가 있을 때 `resolve_client` 등 `place_rules` 와 같은 응답 | 확인 질문은 confirm_phrase 로 바로 시작, 사진 설명·기록 이야기 금지, 내부 용어 금지, 해요체만 |
| `check_candidates` 의 `results[].show`·`say`, `note` | `check_candidates` | 아래 2-4 |
| `disclosure`, `rules`(`COUPANG_RULES`), `next_step`(`COUPANG_EMPTY_NEXT`·`COUPANG_UNAVAILABLE_NEXT`) | `coupang_search` | 아래 2-5 |

- `save_client_profile` 이 `saved=false` 를 주면 "기억해 둘게요"라고 말하지 않게 했다(도구 설명과 SOUL·SKILL).
- 네이버 쇼핑 검색 API 는 2026-07-31 에 종료됐다. 경로는 지우지 않고 주석만 달았다.
  - `mcp/shopping_tools/naver.py` 모듈 설명과 `NAVER_URL`
  - `mcp/shopping_tools/server.py` 의 `_naver_provider` 와 `SEARCH_PROVIDERS` 의 naver 줄
- `make_search_links` 의 네이버쇼핑 검색 링크(msearch.shopping.naver.com)는 이 API 가 아니다.

### 2-4. 후보 페이지 확인 (`check_candidates`, `mcp/shopping_tools/server.py`)
- 웹 검색 후보(3-b·1-c)를 답에 내기 전에 부른다. `candidates=[{url, title, mall}]`, 최대 `MAX_CHECK=3`. `client_id`(로그의 naver_rule 용), `attempt`(1 또는 2).
- 한 요청에 2번까지(`MAX_CHECK_ATTEMPTS=2`, 사용자 결정). 후보가 없으면 `next_step` 이 attempt=1 에서는 "3-c 로 한 번 더"(`NO_CANDIDATE_RETRY`), 2 에서는 "더 찾지 말고 '제가 찾는 방법으로는 못 찾았어요.'"(`NO_CANDIDATE_STOP`). attempt 는 에이전트가 넘기는 값이라 코드가 요청 경계를 아는 것은 아니다.
- `drop_reason`: drop_sold_out "품절이에요", drop_profile "피하시는 조건에 해당해요", drop_deadline "기한 안에 못 와요". 답에서 "✗ 쇼핑몰: 이유" 한 줄로 남긴다(SOUL "탈락한 것도 이유를 한 줄"). 쿠팡·크라우드펀딩·잘못된 주소, 국내 후보가 있어 숨긴 overseas 에는 없다.
- 로그(stderr, 주소·사용자 ID·상품명 없음, 호출마다 한 줄):
  `path=check_candidates attempt=<n> n=<확인한 수> naver_rule=<1|0|na> naver_hosts=<smartstore·brand.naver 후보 수> shown=<낸 수> ok= unreadable= overseas= soldout= avoid= deadline= skipped=`
  - naver_rule: 프로필 places 에 네이버가 있으면 1, 없으면 0, client_id 가 없거나 프로필이 없으면 na.
  - 읽는 법: naver_rule=1 이고 naver_hosts=0 이면 낸 후보에 네이버가 없었다. 검색 결과에 아예 없었는지는 이 줄로 알 수 없다(Hermes 세션 기록의 web_search 결과로 본다).
  - stdio MCP 의 stderr 가 어디에 남는지(Hermes 로그 등)는 확인 필요.
- 후보마다 상품 페이지를 GET 한 번 읽는다(`_check_one`, `check_product` 와 같은 판정). 동시에 읽고, 한 후보에 `CHECK_BUDGET_S=8`초를 넘기면 `unverified`("시간 안에 못 읽음")로 둔다.
- 쿠팡(`coupang.com`)·크라우드펀딩 주소에는 요청하지 않는다(`drop_not_candidate`). 다시 시도·링크 따라가기·주기적 확인은 없다.
- `verdict`: `ok` / `unverified`(못 읽음·재고 근거 없음, 내되 밝힘) / `overseas`(해외직구·해외배송·구매대행) / `drop_sold_out` / `drop_profile` / `drop_deadline` / `drop_not_candidate` / `drop_bad_url`.
- `show`: ok·unverified 는 true. overseas 는 ok·unverified 가 하나도 없을 때만 true.
- `say` 는 한 줄 글자다(조각을 " · " 로 잇는다). 배송비를 알면(페이지 → 없으면 `candidates[].shipping_fee_krw`, 검색 결과에서 본 값) "배송비는 확인하지 못했어요"를 넣지 않고 "배송비 5,500원 따로 · 재고는 확인하지 못했어요"처럼 따로 말한다. 조각: "해외배송 · 외국에서 오는 거라 2주쯤 걸려요", "아동용 상품이에요", "재고와 배송비는 확인하지 못했어요" / "재고는 확인하지 못했어요" / "배송비는 확인하지 못했어요", "배송비 N원 따로"(값과 "무료배송" 문구가 같이 있으면 "(조건에 따라 무료일 수 있어요)"), "무료배송".
- 배송비(`_shipping_fee`): "배송비 X" 값이 하나로 정해질 때만. 여러 값(지역·옵션별)이면 모름.
- `check_product` 는 1-b(사용자가 보낸 링크)용으로 남겼다. 반환에 `shipping_fee_krw`·`verdict`·`say` 가 더해졌다. `passed` 의 뜻은 그대로다.
- `gates._OVERSEAS` 에 "구매대행"이 더해졌다.

### 2-5. 쿠팡 파트너스 검색 (`coupang_search`, 2026-11-25)

**언제**: 쇼핑 방식이 coupang_only·coupang_plus 인 분(2-6). 처음에는 프로필 `payment.places` 에 쿠팡이 있는 분만이었다. place_rules 가 알려 준다. 웹 검색보다 먼저 부르고, 검색어를 바꿔 세 번 다 맞는 것이 없을 때만 웹 검색으로 간다. 그 밖의 분은 지금 흐름 그대로다. `search_products` 에서는 쿠팡을 뺐다(쿠팡을 안 쓰는 분에게 쿠팡 결과가 나가지 않게, 호출 한도를 두 번 쓰지 않게).

**호출** (`mcp/shopping_tools/coupang_partners.py`)
- `GET /v2/providers/affiliate_open_api/apis/openapi/v1/products/search?keyword=…&limit=10`, HMAC 서명. 경로·서명은 11/25 시험 스크립트로 200 을 확인했다.
- 분당 30회(문서 한도 50보다 낮게), 요청 시간 상한 5초.
- 반환 `status`:
  - `ok`: 상품이 있다.
  - `empty`: rCode 0 인데 0건이거나, 채움 결과(landingUrl 이 `https://link.coupang.com/re/AFFSRP` 로 시작하지 않음). 찾아봤는데 없는 것이다.
    - 11/25 실사용: 검색 결과가 없으면 API 가 골드박스 상품(코카콜라·냄비·노트북 등, 호출마다 다름)으로 채워 돌려준다. 그때 landingUrl 은 `AFFGOLDBOX`, 정상 검색이면 `AFFSRP?…pageKey=<검색어>`.
  - `unavailable`: 키·스위치가 없거나, 한도·시간 초과·네트워크 예외·HTTP 오류·rCode≠0·형식 오류. 예외를 내지 않는다.
- 로그(stderr): `path=coupang_search outcome=<ok|empty|filler|unavailable> rows=<n>` / `reason=<이유>`. 키·서명·검색어는 남기지 않는다.
- httpx·httpcore 로거는 WARNING 이상만 남긴다(`server.py` 맨 위). 11/25 mcp-stderr.log 에 httpx 가 INFO 로 요청 주소(검색어 포함)를 남기고 있었다. 후보 확인(check_candidates)의 상품 주소도 같이 빠진다.
- `isFreeShipping` 칸이 없는 줄이 많다. 없으면 무료배송이 아닌 것으로 본다.

**다시 찾기** (`coupang_search(keyword, attempt)`, `MAX_COUPANG_ATTEMPTS=3`)
- 검색어 순서(`COUPANG_QUERY_ORDER`, place_rules 에도 실림): ① 브랜드 + 사용자가 말한 특징을 말 그대로 ② 브랜드를 빼고 종류 + 특징 ③ 브랜드만. 특징은 향·라인·시리즈 이름이고 용량·색·유통 관련 말은 넣지 않는다(사용자 결정). 같아지거나 넣을 말이 없는 단계는 건너뛴다.
  - 11/25 실사용 검색어별 결과: "메구리즘 유자"·"메구리즘 아이마스크"·"멕리듬 아이마스크" 채움 / "메구리즘" 정상 1건(다른 제품) / "메구리즘 유자향" 정상(유자 포함 4줄) / "스팀 아이마스크 유자" 정상.
- empty 의 `next_step`: attempt 1·2 는 `COUPANG_RETRY_NEXT`(다음 단계로 attempt+1, 사용자에게 아직 말하지 않음), 3 은 `COUPANG_STOP_NEXT`("쿠팡에서는 제가 찾는 방법으로는 못 찾았어요"로 시작하고 웹 검색).
- ok 에는 `next_if_no_match`(거른 뒤 맞는 것이 없을 때 같은 순서로)가 실린다. attempt 4 이상은 요청하지 않고 STOP 을 돌려준다. attempt 는 에이전트가 넘기는 값이라 코드가 물건 경계를 아는 것은 아니다.

**묶기** (`server._group_products`)
- productUrl 의 `pageKey` 로 묶는다. pageKey 가 같고 itemId 가 다른 줄은 옵션 차이다. 순서는 처음 나온 줄 순서다.
- 묶음 칸: `name`, `price_min_krw`·`price_max_krw`(정수, 19000.0 → 19000), `price_varies`, `row_count`, `is_rocket`, `is_free_shipping`, `url`.
  - 대표 값(이름·로켓·무료배송·주소)은 가장 싼 줄 것이다. 값이 같으면 앞 줄이다.
- `rocket_option`: 가장 싼 줄이 로켓이 아닌데 같은 묶음에 로켓 줄이 있을 때, 그중 가장 싼 줄의 `name`, `price_krw`, `is_free_shipping`, `url`.
- `options`: 묶음의 줄 전체(처음 나온 순서). 줄마다 `price_krw`, `is_rocket`, `is_free_shipping`, `url`, `image`(productImage 그대로, 없으면 ""). 한 줄짜리 묶음에도 있다.
  - 11/25 2차 시험(22:58~23:11): "멕리듬 … 7종 택1 (무향/라벤더/캐모마일/유자/숲속/히노키/금목서)" 4줄이 이름 같고 pageKey 같고 itemId 만 달랐다. 줄마다 productUrl 을 열면 다른 향의 페이지가 열렸고, 그 페이지에서 향을 바꿀 수 없었다. productImage 도 줄마다 달라 사진으로 향을 구분할 수 있었다. 이름의 7종 중 4종만 왔고 유자는 없었다.
  - 그래서: pageKey 가 같은 줄은 같은 상품의 옵션이지만 줄의 주소는 그 옵션 하나의 페이지로 간다. 이름에 옵션이 나열돼 있어도 응답에 그 옵션이 있다는 보장이 없다.
- 이름에 옵션 글자가 있는지는 추정하지 않는다("…-200ml-가든화이트" 같은 이름에서 틀린다). 에이전트가 name 을 읽는다.
- url 은 한 글자도 바꾸지 않는다.

**응답에 싣는 규칙** (`COUPANG_RULES`)
- 맨 첫 줄은 disclosure("이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.").
- name 으로 거르기: 말한 브랜드의 상품만. 다른 표기(음차, 한국 판매명, 영문)는 같은 브랜드로 보고 답에 한 줄로 밝힌다("쿠팡에서는 '멕리듬'이라는 이름으로 팔아요"). 확신이 없으면 버리지 않고 "같은 브랜드인지 확인해 주세요". 별칭 표는 코드에 두지 않는다(사용자 결정). 말하지 않은 세트·다른 향/라인은 버린다.
- 조건(용량·색·향)은 말씀하신 값이 name 에 그 값 하나로 적혀 있을 때만 맞다고 말한다. name 에 아예 없을 때만 "들어가서 골라 주세요".
- 옵션이 나열된 상품(택1, a/b/c 꼴):
  - 사진(image)은 보지 않는다(11/26 사용자 결정. 아래). `options`·`image` 칸은 나중에 쓸 수 있게 응답에 그대로 둔다.
  - 옵션을 말씀하셨으면 그 상품은 후보에서 뺀다. 남는 것이 없으면 다시 찾기.
  - 옵션을 말씀하지 않았으면 후보로 내되 "이 링크가 어느 향(옵션)인지는 들어가서 확인해 주세요"를 붙인다.
  - 용량·색도 같다: name 에 그 값 하나로 있을 때만 맞다고 말하고, 여러 값이 나열돼 있으면 뺀다.
  - 11/26 시험(ed0cc8f): "아니, 새로 찾아줘" 00:18 → 00:22 "죄송해요, 지금은 찾기가 어려워요…". mcp-stderr.log(UTC) 15:18:28 coupang_search ok rows=10 / 15:20:57 ok rows=6 / 15:21:48 ok rows=1, coupang_search_link 호출 없음. 첫 호출과 둘째 호출 사이 2분 29초가 사진 4장을 비전으로 본 시간이었다(지난 시험 2분 22초). 웹 검색·쿠팡 검색 버튼까지 가지 못하고 브릿지 시간 한도(240초)에 걸렸다.
  - "들어가서 골라 주세요"라고 하지 않는다(그 페이지에서 못 고른다).
- 순서(답이 늦지 않게, 11/26): coupang_search 를 다시 부를 때는 사이에 다른 도구를 부르지 않는다. 쿠팡 상품 후보를 못 낸 것으로 정해지면 coupang_search_link 를 먼저, 그다음 웹 검색(시간이 모자라도 쿠팡 검색 버튼은 남도록).
- 고르는 순서(의뢰인 기준, 11/25 3차 시험 뒤 고침):
  - 브랜드 상품: 맞는 후보 중 로켓(대표 줄·`rocket_option`)이 있으면 상품 버튼, 로켓을 앞에.
    로켓이 아닌 것뿐이면 웹 검색도 한다. 그 쿠팡 후보는 name 에 해외 판매 표시(Amazon, 직구, 해외, 구매대행, 일본 한정 등)가 있거나 같은 양 기준 웹 후보의 대략 1.5배 이상이면 빼고, 아니면 웹 후보 뒤에 "판매자와 배송을 들어가서 확인해 주세요"를 붙여 둔다. 공식·정품이라고 말하지 않는다.
  - 그 밖: 해외 판매 표시가 있는 후보만 빼고 조건에 맞는 것 중 싼 순서.
  - 11/25 3차 시험(23:27~23:59): 사진으로 멕리듬 4줄에 유자가 없음을 알아낸 뒤 다시 찾아 "Amazon.co.jp 한정 … 유자향 16매입" 60,140원을 드렸다. 열어 보니 판매자 harebare, 우체국 EMS, 12/8 도착(해외 구매대행). 같은 날 웹 후보는 11번가 12매 12,500원이었다. 의뢰인: "이건 아니다". 쿠팡 사이트 검색 상단의 로켓배송 멕리듬 라벤더·무향은 검색 API 에 안 나왔다.
- 가격·배송 문구:
  - 가격: "지금 약 …원, 들어가시면 달라질 수 있어요". price_varies 면 "약 …원부터, 옵션에 따라 달라요".
  - 배송: 로켓은 "로켓배송"만, 무료배송은 is_free_shipping 일 때만, 둘 다 아니면 "배송비가 더 붙을 수 있어요".
- 링크·기록:
  - 링크 줄은 `N번 쿠팡: url`. check_candidates 는 부르지 않는다(코드도 coupang.com 하위 주소에는 요청하지 않는다).
  - record_item 에는 사용자가 말한 것 + seller="쿠팡"만 넣는다.
- `empty` → 위 "다시 찾기". 세 번 다 없으면 웹 검색 + 아래 쿠팡 검색 버튼, 쿠팡 검색어 줄 없음. `unavailable` → 옛 흐름 그대로(옛 COUPANG_FIRST_NOTE), 사용자에게 말하지 않음.

**쿠팡 검색 버튼** (`coupang_search_link(keyword)`, `coupang_partners.search_link`)
- 쿠팡 상품 후보를 하나도 내지 못한 답(세 번 다 못 찾음, 옵션이 나열돼 뺌, 위 고르는 순서로 뺌)에서 한 번 부른다. 웹 검색보다 먼저 부른다. 검색어는 브랜드 + 사용자가 말한 특징.
- deeplink: `POST /v2/providers/affiliate_open_api/apis/openapi/v1/deeplink`, 본문 `{"coupangUrls": ["https://www.coupang.com/np/search?q=<검색어>"]}`, 서명은 검색과 같은 방식(POST, 쿼리 없음). `data[0].shortenUrl`(`https://link.coupang.com/a/…`)을 그대로 돌려준다.
  - 검색어는 인코딩하지 않고 한글·공백 그대로 넣는다(연속 공백만 하나로). 11/26 사용자 실제 호출: "…?q=메구리즘 유자향" → rCode 0, landingUrl 의 pageKey 에 온전히 들어옴.
  - 11/25 사용자 확인: 이 shortenUrl 은 카카오 인앱 브라우저에서 쿠팡 검색 결과 화면으로 열린다. 상품 주소(7088615161)는 HTTP 200 rCode 400 "url convert failed" 라 상품 주소는 바꾸지 않는다.
- 키·스위치 없음, 한도(검색과 같은 분당 30회를 같이 씀), 5초 초과, 네트워크 예외, HTTP 오류, rCode≠0, shortenUrl 이 없거나 link.coupang.com 이 아님 → unavailable(예외 없음, 사용자에게 말하지 않음, 버튼 없이 넘어감).
- 로그: `path=coupang_search_link outcome=<ok|unavailable>`(+ `reason=`). 검색어·주소는 남기지 않는다.
- 응답 규칙(`COUPANG_LINK_RULES`): 첫 줄 대가성 문구, 안내 문장(아래 2-6, 12/1 뒤 "'쿠팡에서 찾아보기' 버튼을 누르면…"), 웹 후보 최대 2개 + 쿠팡 검색 버튼 1개, 링크 줄 자리는 2-6(coupang_plus 는 맨 앞), 가격·상품명 없음, record_item·check_candidates 안 함. (처음 만들 때는 "마지막 버튼", 링크 줄 맨 끝이었다.)
- unavailable 이고 세 번 다 못 찾은 답이면 옛 문장 "쿠팡에서는 제가 찾는 방법으로는 못 찾았어요"로 시작(`COUPANG_STOP_NEXT`).

**카카오 브릿지** (`kakao-bridge-vps/server.py`)
- 쿠팡 검색 버튼: 호스트 `link.coupang.com` 이고 경로가 `/a/` 로 시작하면 버튼 이름 "쿠팡에서 찾아보기"(`is_coupang_search_link`). 상품 링크(`/re/AFFSDP?…`)는 "쿠팡에서 보기" 그대로.
- 버튼으로 나가는 링크(최대 3개)에 `link.coupang.com` 주소가 있으면, 본문에서 `DISCLOSURE` 문장을 모두 지우고 맨 첫 줄에 한 번 둔다. 링크만 온 답은 `DISCLOSURE` + `LINKS_ONLY_BODY` 로 나간다.
- `DISCLOSURE` 는 브릿지와 `coupang_partners.py` 두 곳에 있다. 바꿀 때는 둘 다 바꾼다.
- 본문 속 주소는 ASCII 글자까지만 주소로 본다. 주소 바로 뒤의 한글 조사가 주소에 섞이지 않는다.
- 400자를 넘으면 나뉜다. 말풍선이 3개를 넘으면 가운데 조각이 빠지고, 카드 설명은 끝이 잘린다. 앞(첫 줄)은 남는다.
- 카카오 공식 문서(answer_json_format)의 Button `webLinkUrl` 에는 길이 제한이 적혀 있지 않다(제한은 "URL"뿐). 실제 주소 길이로 열리는지는 실사용으로 본다.

### 2-6. 쇼핑 방식 (`shop_mode`, 2026-11-27 의뢰인 결정)
- 쿠팡을 주로 쓰는지는 추측하지 않고 결제 질문에서 직접 고르게 한다. 질문 자리는 그대로(첫 후보 답의 맨 끝, record_item 의 ask_payment, 평생 한 번).
  - 문구: "쿠팡에서만 사세요, 다른 데서도 사세요? 결제는 직접 하세요, 가족분이 해 주세요?"(`server.PAYMENT_QUESTION`). 답 → `save_client_profile(shop_mode=coupang_only | coupang_plus | no_coupang, payment_by=…)`. "쿠팡 안 써" 같은 답은 no_coupang.
- place_rules(`_place_rules`):
  - coupang_only: 쿠팡 검색이 켜져 있으면 `COUPANG_ONLY_NOTE`(웹 검색 없음, 도구에 shop_mode='coupang_only'), 꺼져 있으면 `COUPANG_ONLY_OFF_NOTE`(웹 검색 없이 쿠팡 앱 검색어 줄만). 네이버 규칙은 싣지 않는다(웹 검색을 안 하므로).
  - coupang_plus: 켜져 있으면 `COUPANG_SEARCH_FIRST_NOTE` + `COUPANG_PLUS_NOTE`, 꺼져 있으면 옛 `COUPANG_FIRST_NOTE`. 네이버가 있으면 `NAVER_FIRST_NOTE`.
  - 켜져 있고 쿠팡을 쓰면 `SHOP_MODE_NOTE`: "다른 데서도 찾아줘" / "쿠팡에서만 찾아줘"는 이번 요청에만(도구의 shop_mode 에 그 값), "앞으로", "항상" 같은 말이 있을 때만 저장.
  - "": (12/1) 쿠팡 검색이 켜져 있으면 `COUPANG_SEARCH_FIRST_NOTE` + `COUPANG_UNSET_NOTE`(coupang_plus 처럼, 도구에 shop_mode='coupang_plus') + `SHOP_MODE_NOTE`. 프로필이 없는 처음 온 분(resolve_client found=false)도 같다. 꺼져 있으면 쿠팡 규칙 없음(웹 검색만). 12/1 23:00 실사용: 새 프로필 첫 답이 11번가 후보만이었는데 쿠팡 검색 화면에는 로켓배송 10,390원이 있었다.
  - no_coupang: 쿠팡 규칙 없음(지금 흐름 그대로).
  - `COUPANG_SEARCH_FIRST_NOTE` 첫 문장은 "주로 사는 곳에 쿠팡이 있다"에서 "쿠팡을 같이 찾는다"로 바뀌었다(아직 안 고른 분에게도 실리므로).
- `coupang_search(keyword, attempt, shop_mode)`, `coupang_search_link(keyword, shop_mode)`: shop_mode 를 비우면 coupang_plus 로 본다.
  - coupang_only: rules 에 `COUPANG_ONLY_RULES`(웹 검색·웹 후보와 견주기 안 함, 브랜드 물건의 로켓 아닌 후보는 해외 판매 표시가 있으면 빼고 없으면 "판매자와 배송을 들어가서 확인해 주세요"를 붙여 그대로), 세 번 다 없으면 `COUPANG_ONLY_STOP_NEXT`(검색 버튼만), 쓸 수 없으면 `COUPANG_ONLY_UNAVAILABLE_NEXT`·`COUPANG_LINK_ONLY_UNAVAILABLE_NEXT`(make_search_links 의 쿠팡 앱 검색어 줄만). 검색 버튼 규칙 `COUPANG_LINK_ONLY_RULES`(버튼 하나).
  - coupang_plus: 검색 버튼 규칙 `COUPANG_LINK_RULES`(쿠팡 검색 줄을 링크 줄 맨 앞에, 웹 후보 최대 2개).
  - 안내 문장(12/1 23:20 뒤): 모든 방식에서 하나 "쿠팡에서는 딱 맞는 걸 제가 짚지 못했어요. '쿠팡에서 찾아보기' 버튼을 누르면 쿠팡 검색 화면이 열려요."(`COUPANG_LINK_FIRST_LINE` = `COUPANG_LINK_ONLY_FIRST_LINE`). 실사용에서 쿠팡 검색 버튼이 맨 앞이고 웹 후보 버튼이 "1번 11번가에서 보기"라 "첫 번째 버튼"과 "1번"이 부딪혔다. "첫 번째 버튼"·"아래 버튼"·"마지막 버튼"은 쓰지 않는다.
- 브릿지는 버튼 순서를 바꾸지 않는다(글에 주소가 나온 순서대로 앞 3개). 그래서 순서는 규칙(링크 줄 순서)으로 정한다.
- 11/26 로그 기준 시간: 쌀 소면 80초(묶기 대기 4초, 쿠팡 검색 결과까지 31초, 고르고 기록까지 25초, 답 쓰기 19초), 쿠팡 API 자체는 1초 미만. coupang_only 에서 웹 검색이 빠지면 쿠팡 후보를 못 낸 답이 50초쯤 빨라질 것으로 본다(의뢰인 추정).

### 2-7. 고르신 물건 목록 (`list_chosen` → 브릿지 listCard, 2026-12-02 의뢰인 결정)
- 왜: 12/1 부터 바로가기로 고른 것(chosen)이 쌓인다. 어르신이 보기 쉽고 누르기 쉽게 카카오 화면 요소로 보여 준다.
- 누가 만드나(설계안 B): 프로필은 MCP 만 읽고 브릿지는 에이전트의 마지막 글만 받는다. MCP 가 정해진 꼴의 글(card_text)을 만들고, 에이전트는 글자 그대로 답 전체로 쓰고(note `LIST_CHOSEN_NOTE`, SKILL 7-b, SOUL), 브릿지가 첫 줄 표식을 보고 listCard 로 바꾼다. 표식·줄 꼴은 두 곳(`mcp/shopping_tools/server.py` 의 `CHOSEN_*`, 브릿지 `CHOSEN_*`·`_CHOSEN_*`)에 있다. 바꿀 때는 둘 다 바꾼다.
- `list_chosen(client_id, start=1)`(`profiles.chosen_rows`): chosen 만 최신순 5개씩(found 제외). start 가 넘치면 마지막 쪽.
  - 같은 물건(`_same_chosen`, 2-2)이 파일에 여러 줄이면 최신 줄 하나로 보여 준다(빈 값·주소는 옛 줄에서 채움). 파일은 고치지 않는다. 헤더의 개수·total 은 합친 뒤의 수.
  - title: 브랜드·이름 · 옵션 값(이름이 브랜드로 시작하면 브랜드를 다시 붙이지 않음), 30자(`CHOSEN_TITLE_MAX`, 넘치면 "…").
  - description: 판매처 · "12월 1일" · "그때 본 값 15,900원"(값이 있을 때), 40자(`CHOSEN_DESC_MAX`). 글자 수는 문서에 없어 제안값으로 시작했다(실화면으로 맞춤).
  - 쿠팡(seller 에 쿠팡)에서 고른 것: 주소를 저장하지 않으므로(약관) 보여 줄 때마다 `coupang_partners.search_link`(검색어 = 브랜드 + 이름, 사용자가 말한 말)로 쿠팡 검색 링크를 만든다(동시에, 분당 30회 한도를 같이 씀). 못 만들면 누르면 "<이름> 쿠팡에서 다시 찾아줘". 주소 없는 옛 기록은 "<이름> 다시 찾아줘".
  - 쿠팡 링크가 하나라도 있으면 card_text 맨 첫 줄이 대가성 문구.
  - 고른 것이 없으면(프로필 없음 포함) card_text = "아직 골라 두신 물건이 없어요. 후보를 보시고 'N번으로 할게요'를 눌러 주시면 여기에 모여요."
  - 로그(stderr, 이름·주소·사용자 ID 없음): `path=list_chosen outcome=<ok|empty|no_profile> total=<n> shown=<n> coupang_link=<n> coupang_again=<n>`
- card_text 꼴:
  ```
  (쿠팡 링크가 있으면 대가성 문구)
  고르신 물건이에요. (7개 중 1~5)        ← 5개 이하면 (3개)
  1) <title>
     <description>
  …
  1번 쿠팡 검색: <link.coupang.com/a/…>   ← 웹 기록은 "N번 <판매처>: <url>"
  2번 다시 찾기: <이름> 다시 찾아줘
  더 보기: 고른 물건 6번부터             ← 더 있을 때만
  ```
- 브릿지(`chosen_list_body`): 대가성 문구·빈 줄을 빼고 첫 줄이 "고르신 물건이에요."로 시작하면 listCard. header.title "고르신 물건 (…)", items 는 title·description + `link.web`(주소) 또는 `action: message`·`messageText`(다시 찾기). "더 보기" 줄 → listCard buttons 하나(action message, label "더 보기"). 쿠팡 파트너스 링크가 있으면 대가성 문구 simpleText 를 앞에(outputs 2개). 이 답에는 바로가기를 붙이지 않는다.
  - 꼴이 하나라도 어긋나면(번호 건너뜀, 누를 곳 없는 항목, 덧붙인 말, 6개 이상, 막힌 링크) 지금처럼 글 + 버튼으로 보내고 바로가기는 붙이지 않는다. description 줄의 앞 공백이 빠진 것은 받는다.
- 카카오 문서 근거(answer_json_format): ListCard header 필수, items "최대 5개 / 케로셀형 : 최대 4개", buttons "가로 정렬 시 최대 2개, 세로 정렬 시 최대 3개". ListItem link "클릭시 작동하는 링크입니다.", action "block or message", message 는 "사용자의 발화로 messageText를 내보냅니다." 항목 title·description·header 글자 제한은 문서에 없다. Carousel 표는 listCard 를 받는다고 하고("*ListCard는 최대 5개") SkillTemplate 표는 listCard carousel 을 X 로 적어 서로 다르다(여러 장 넘기기는 쓰지 않음).
- 즉시 응답 문구가 나가는 곳: 콜백을 쓰는 경로에서 브릿지가 바로 돌려주는 `{"version": "2.0", "useCallback": true, "data": {"text": <문구>}}` 의 `data.text`(`ack_text`). 관리자센터 블록의 Callback 설정 "응답대기 메시지"는 관리자센터에 따로 적혀 있다(코드에 없음). 12/2 13:02 실화면에서는 관리자센터의 응답대기 메시지가 보이고 `data.text` 는 그대로는 보이지 않았다(6절).

### 2-8. 고르는 기준 (`preferences.priority`, 2026-12-22 의뢰인 결정)
- 왜: 12/21 아버지 시험. 쿠팡 검색 화면에서 더 나은 것을 직접 고를 수 있어 좋았고, 값이 가장 중요할 때는 답이 맞지 않았다. 어머니는 똑같은 것을 원하신다.
- 칸: `priority`("" 모름 | `same` | `price`), `priority_asked_on`(물어본 날). 옛 파일은 둘 다 "" 로 읽혀 이미 쓰시던 분도 한 번 묻는다.
- 묻기: 도구 응답의 `priority_note` 가 `ASK_PRIORITY_NEXT` 면 에이전트가 찾기 전에 `ask_priority(client_id)` 를 부른다. 도구가 평생 한 번만 ask=true 를 주고 그 순간 날짜를 채운다.
  확인 질문(chosen)·재구매("똑같은 거")·기준이 부탁에 있을 때·링크 확인·목록에서는 묻지 않는다. 답을 받으면 저장하고 `next_step`(`PRIORITY_SAVED_NEXT`)을 따른다.
- (12/22 15:20 실화면) 기준 질문·저장·쿠팡 검색 버튼 맨 앞은 됐다. "건전지 찾아줘"에 크기·개수·기준을 한 번에 물었고 바로가기만 누르자 크기를 모른 채 찾아 AA+AAA 세트가 1번으로 나갔다.
  그래서 기준 질문은 혼자 묻고, 틀리면 못 쓰는 규격(`NEED_FIRST`)이 비어 있으면 찾기 전에 묻는다. 에이전트가 그래도 섞어 물으면 브릿지가 바로가기를 붙이지 않는다(글로 모두 답하시게).
- (12/22 15:30·15:38 실화면) 기준 → 크기 순서로 따로 묻는 것은 됐다. 크기 질문 앞에 혼잣말이 나갔다: aef4ff4 "…크기를 먼저 물어야 해요.", 프롬프트로 막아 본 f1fb3f6 "건전지 크기를 먼저 물어야 한다.". f1fb3f6 은 되돌렸다.
  - 원인: 모델이 마지막 답 안에 쓴 말이다. PyPI 의 hermes-agent 0.19.0 소스(`gateway/platforms/api_server.py` `_extract_output_items`)는 응답에 마지막 답 하나만 글로 넣는다(도구 부르기 전 글은 안 들어감). VPS 의 Hermes 버전이 같은지는 확인 필요.
  - 고침: 브릿지 `strip_self_talk` 이 첫 질문·후보 줄·주소 앞의 문장 중 해라체("…한다.")와 "물어야 해요" 같은 자기 할 일 문장만 뺀다. "건전지는 크기가 틀리면 못 써요." 같은 이유 한마디는 둔다(의뢰인 뜻). 로그 `path=self_talk removed=<n>`(글 내용 없음).
- (12/22 16:12 실화면) "지난번 쌀 소면 맞으세요?" 앞에 영어 속생각("There's a chosen record for 쌀 소면, so start with …")이 나갔고, 첫 줄이 확인 질문이 아니라 바로가기도 붙지 않았다.
  - 원인: hermes-agent 0.19.0 소스를 다시 봤다. 생각(thinking)은 답과 따로 두고, 응답의 글은 마지막 답 하나뿐이다. 모델이 마지막 답 안에 글로 쓴 것이라 "마지막 답만 고르기"로는 막을 수 없다. VPS 의 Hermes 버전은 확인 필요.
  - 고침: 브릿지 `strip_english_talk` 이 답 어디에 있든 영어 문장을 뺀다. 주소·번호 줄·값 줄, 한국어 존댓말로 끝나는 문장, 상품 이름은 둔다. 영어뿐인 답은 `EMPTY_MSG`(길면 원래대로 `FAIL_MSG`). 로그 `path=self_talk removed=<n> english=<n>`.
- 브릿지: `PRIORITY_QUESTION_MARK`("싼 게 중요하세요")가 있는 답에 바로가기 "똑같은 게 중요해요"·"싼 게 중요해요". 평생 한 번뿐이라 질문형 답 보내지 않기에서 뺀다. MCP `PRIORITY_QUESTION` 과 문구를 맞춘다.
- `price`: place_rules 에 `PRICE_FIRST_NOTE`(웹 후보를 배송비 더한 값 순서로, coupang_only 는 없음)·`PRICE_COUPANG_NOTE`(쿠팡을 쓰는 분). 네이버를 앞에 두는 `NAVER_FIRST_NOTE` 는 싣지 않는다.
  coupang_search·coupang_search_link 의 `priority='price'` 에 `COUPANG_PRICE_RULES`·`COUPANG_PRICE_LINK_RULES` 가 더해진다: 로켓보다 값이 먼저, 이름에 개수가 있으면 1개 값으로 견주기, 쿠팡 검색 버튼 맨 앞.
- 바꾸기: "이번엔 싼 걸로"는 이번에만, "앞으로/항상/이제부터"나 바로가기와 같은 말은 저장.
- 로그: `path=ask_priority outcome=<ask|skip|no_profile>`.
- (12/22 15:44 실화면, 의뢰인 결정) 혼잣말 없이 "리모컨에 들어가는 가는 것(AAA), 그보다 조금 굵은 것(AA)…"으로 크기부터 물었다. 이 방식을 모든 물건에 쓴다: `NEED_FIRST` 를 물건 목록이 아니라
  판단 기준(모르고 사면 못 쓰게 되는 것)과 묻는 법(눈으로 구별되는 보기, 없으면 볼 곳·사진)으로 바꾸고, resolve_client 의 `need_note` 로 늘 싣는다. 사진 부탁(1-a·1-c)에는 질문을 더하지 않고, 어느 것을 사도 되는 물건은 바로 찾는다.
- 되돌리기: 12/22 전 코드는 이 두 칸을 모르고 다음 저장 때 notes 로 옮긴다(값은 남지만 다시 올리면 한 번 더 묻는다).

### 2-9. 쓰면서 기준 알아 가기 (`note_price_pick`, 2026-12-22 의뢰인 결정)
- 무엇: "똑같은 게 중요"이거나 아직 모르는 분이 싼 걸로 찾아 고르신 날이 60일 안에 3일이 되면, "적어 뒀어요" 답 뒤에 "요즘 싼 걸 자주 고르시네요. 앞으로 싼 것부터 볼까요?"를 붙인다.
  바로가기 "네, 싼 것부터요"·"아니요, 지금처럼요". "네"일 때만 `priority=price` 로 바꾼다. 말없이 바꾸지 않는다.
- 근거로 쓰는 것: 사용자가 그 물건을 찾으며 "싼 걸로"라고 직접 말하셨고(`record_item` 의 `asked_cheap`), 실제로 고르신 것(chosen). 둘 다일 때만 센다. 하루에 여러 번이어도 하루. 쿠팡에서 고르신 것도 셀 수 있다(상품명·값을 쓰지 않는다).
- 근거로 쓰지 않는 것: 고르신 것이 후보 중 더 싼지. 쿠팡 값은 저장할 수 없고, "쿠팡에서 골랐어요"는 무엇을 고르셨는지 모른다. 웹 후보는 값이 남지만 같은 물건을 파는 가게 여럿일 때가 많아,
  더 싼 가게를 고르신 것이 "똑같은 게 중요"와 어긋나지 않는다. 어느 후보들이 한 답에 함께 나갔는지도 기록에 없다.
- 반대 방향(싼 것 → 똑같은 것)은 바로가기 "똑같은 걸로 찾아줘"로 본다(브릿지 `QUICK_SAME`, MCP `SAME_RULE`). 쿠팡 후보를 싼 순서로 드린 답에 "더 싼 걸로" 대신 붙는다. 이번에만 `priority=same` 으로 다시 찾는다.
  - 무엇과 똑같은 것인지: 부탁에 사진·브랜드·제품 이름이 있으면 바로 찾고, 없으면 brand 나 url 이 있는 고르신 기록으로 확인하고, 그것도 없으면 "쓰시던 게 어떤 거예요? 이름을 알려 주시거나 사진을 찍어 보내 주세요."(`SAME_ASK`)라고만 묻는다. 쿠팡 기록은 "쌀 소면"처럼 이름뿐일 때가 많아 확인에 쓰지 않는다.
  - 그렇게 찾아 고르시면(`asked_same`) "앞으로도 똑같은 것부터 볼까요?"를 여쭤본다(`note_same_pick`). 싼 순서를 보고 직접 누르신 것이라 한 번이면 여쭤보고, 그 뒤 90일은 쉰다(`same_offered_on`). "네, 똑같은 것부터요"일 때만 바꾼다.
  - 싼 게 중요한 분이라도 쿠팡 후보 없이 웹 후보만 드린 답은 브릿지가 싼 순서인지 알 수 없어 "더 싼 걸로 찾아줘"가 붙는다.
  - 글로 "똑같은 거 또"라고만 하신 말은 다시 사려는 말이라 세지 않는다.
- 자주 묻지 않기: 여쭤본 순간 `price_offered_on` 을 채우고, 거절하시든 답이 없으시든 90일 동안 세지도 묻지도 않는다. 기준을 직접 정하시면 센 날을 비운다. 숫자는 `profiles.PRICE_PICK_DAYS`·`PRICE_PICK_WINDOW`·`PRICE_OFFER_QUIET`.
- 브릿지: `PRICE_OFFER_MARK`("앞으로 싼 것부터 볼까요")가 있는 답에 바로가기 두 개, 질문형 답 보내지 않기에서 뺀다. MCP `PRICE_OFFER_QUESTION`·`PRICE_OFFER_YES`·`PRICE_OFFER_NO` 와 문구를 맞춘다.
- 프로필 칸: `preferences.price_pick_dates`·`price_offered_on`. 에이전트에게는 보여 주지 않는다. `a3a98c8` 로 되돌리면 프로필은 그대로 읽히고(12/22 시험), 값이 있던 칸만 notes 한 줄("preferences.price_pick_dates: …")로 옮겨진다.
- 바로가기 "더 싼 걸로 찾아줘"(브릿지 `QUICK_CHEAPER`, MCP `CHEAPER_RULE`): 번호 붙은 후보가 있는 답의 맨 뒤. 같은 물건을 이번에만 `priority=price` 로 다시 찾고, 앞 답보다 싼 것만 낸다. 기준은 저장하지 않는다. 고르시면 asked_cheap 으로 센다.
  쿠팡 후보를 이미 싼 순서로 드린 답(`PRICE_SORTED_MARK`)에는 "똑같은 걸로 찾아줘"가 대신 붙는다. 30분 뒤에 누르면 브릿지 안내 `CHEAPER_NOTE`. 이 말은 "그때 사용자가 한 말"에 남긴다.
- 사흘 기다리지 않고 보기: `scripts/price_offer_rehearsal.py start|stop <client_id>`. 프로필 원본을 따로 두고 어제·그제 고른 것으로 만든 뒤, stop 이 원본을 그대로 되돌린다. 사용자가 VPS 에서 자기 프로필로만 돌린다.
- 로그: `path=price_pick outcome=<ask|skip>`.

### 2-10. 비쌀 때 원하는 값 묻기 (2026-12-24 의뢰인 요청)
- 왜: 아버지가 찾던 물건을 1번으로 찾고도 "좀 비싸다" 하고 접으셨다. 더 싼 곳은 효자손이 못 찾았다.
- 언제: 후보를 드린 뒤 값이 부담된다고만 하실 때, 그리고 "더 싼 걸로 찾아줘"에 "앞에서 보여 드린 것보다 싼 건 못 찾았어요."로 답할 때. "얼마쯤이면 괜찮으세요?" 하나만 묻는다.
  값을 같이 말씀하셨거나 "더 싼 거 찾아줘"라고 하셨으면 묻지 않고 바로 찾는다. 사진으로 다시 사기에는 후보 전에 이 질문을 더하지 않는다.
- 규칙: MCP `BUDGET_RULE` 을 resolve_client 의 `expensive_note` 로 늘 싣는다(기준을 아직 안 물은 분·처음 온 분도). SKILL 7-a 에도 있다.
- 바로가기: 브릿지가 만든다(`budget_labels`). 기억해 둔 마지막 후보 답(`Recall`, 메모리에만) 중 가장 낮은 값의 4분의 3쯤·절반쯤을 말하기 쉬운 값으로("15만 원 아래"·"10만 원 아래") + "그냥 더 싼 걸로".
  - 값을 모르면(재시작 뒤, 후보 줄에 값이 없음) "그냥 더 싼 걸로"만. 방금 더 싼 것을 찾아봤는데 없던 답에는 "그냥 더 싼 걸로"를 빼고(같은 답이 되풀이된다) 쿠팡 검색 버튼이 있으면 "쿠팡에서 골랐어요"를 뒤에 둔다.
- 그 값 아래로 찾기: `coupang_search(max_price_krw=…)` 가 그 값을 넘는 줄을 코드로 뺀다. 쿠팡 값은 배송비를 뺀 것이다. 웹 후보는 에이전트가 규칙대로 거른다(배송비를 더한 값).
  똑같은 것 → 없으면 "똑같은 건 그 값 아래로 못 찾았어요." + 비슷한 것 → 없으면 "그 값 아래로는 못 찾았어요."만(버튼도 없음). 브랜드 없이 종류만 말씀하셨으면 조건에 맞는 것이 "똑같은 물건"이다.
- 30분 뒤: "비싸다"나 "15만 원 아래"가 새 대화의 첫 말이면 브릿지가 앞 후보를 안내(`EXPENSIVE_NOTE`·`BUDGET_NOTE`)로 붙인다. "비싸다"는 "그때 사용자가 한 말"에 남기지 않고, 원하는 값은 남긴다.
- 저장하지 않는 것: 원하는 값(프로필·notes), 고르는 기준. 이렇게 찾아 고르시면 `asked_cheap` 으로 세어, 2-9 의 "앞으로 싼 것부터 볼까요?"로만 이어질 수 있다.
- 이번에 안 한 것: 값을 적어 뒀다가 다음 대화 때 다시 찾기, 값이 내려가면 알리기.

### 2-11. 네이버 검색 버튼 (`NAVER_BUTTON_NOTE`, 2026-12-22 의뢰인 결정)
- 왜: 11번가·스마트스토어 상품을 공식 API 로 찾을 수 없다. 네이버 쇼핑 검색 API 는 종료됐고, 11번가 Open API 는 서비스 등록 화면이
  "OpenAPI 서비스는 판매자(셀러)만 이용 가능합니다."로 막는다(12/22 의뢰인 화면). 그래서 검색 화면을 열어 직접 견주시게 한다.
- 누구: `places` 에 네이버가 있고 쇼핑 방식이 coupang_only 가 아닌 분(priority 와 상관없음). place_rules 에 실린다.
- 무엇: 새로 찾아 후보를 드리는 답과 못 찾은 답의 링크 줄 맨 아래에 `네이버쇼핑: <make_search_links 의 naver_shopping>`. 브릿지가 msearch.shopping.naver.com 주소를 "네이버에서 찾아보기" 버튼으로 만든다.
- 후보 수: 카드 버튼이 3개까지라 쿠팡 검색 버튼이 있으면 후보 1개, 없으면 최대 2개로 줄인다. 에이전트가 후보를 더 쓰면 브릿지가 앞 3개만 버튼으로 만들어 네이버 버튼이 빠진다(전과 같은 동작).
- 바로가기 "네이버에서 골랐어요"는 없다(정하지 않음).
- (12/24) main 을 합쳤다. 원하는 값 아래로 못 찾은 답(2-10)에는 이 버튼도 붙이지 않는다.
- (12/24) 주소를 네이버 통합검색의 쇼핑 탭에서 네이버 가격비교 검색(msearch.shopping.naver.com/search/all?query=)으로 바꿨다. 통합검색 쪽 결과가 변변치 않다는 의뢰인 의견. 공식 안내 문서는 찾지 못했고, 의뢰인이 맥 브라우저에서 열어 결과가 나오는 것을 확인했다.
- 확인 필요: 폰 카카오톡에서 버튼이 네이버 쇼핑 검색 화면으로 열리는지, 실제 모델이 후보 수를 지키는지.
- VPS: 브릿지·Hermes 재시작과 `~/.hermes/` 의 SKILL 사본 갱신이 필요하다(사용자가 한다).

## 3. 이번에 바뀐 프롬프트 규칙의 위치

Hermes 프로필 쪽 사본은 따로 갱신해야 한다. `~/.hermes/` 는 작업자가 건드리지 않는다.

**11/25~12/1 에 바뀐 SKILL 섹션(지금 기준으로 볼 곳)**
- "쿠팡 검색 (`coupang_search`)" 와 그 아래 "쿠팡 검색 버튼 (`coupang_search_link`)": shop_mode 별 흐름, 검색어 순서 ①②③, 거르기·로켓·가격·배송 표현, 국내 웹 후보만, 안내 문장 하나, 예시.
- 1단계 "지난 기록"·1-d: 확인 질문은 chosen 에만, found 로는 새로 찾기.
- 3-b 4·5단계·예시, 3-c, "후보 페이지 확인": 국내 후보가 있어야 "찾았다", 해외배송만이면 한 번 더, 후보 줄은 이름·옵션·가격만.
- 5단계: 고른 이유·비교를 쓰지 않음. 7단계·7-a: chosen 은 seller 필수, 바로가기로 온 말 처리. (12/4) 새 대화에서 `[브릿지 안내: 이 대화에는 앞 답이 없다. …]` 가 있으면 그것을 바로 앞 답으로 보고 기록·다시 찾기·확인 답을 한다.
- "후보를 드리는 답에서 할 일": 답을 쓰기 전에 기록, 쿠팡은 물건 하나에 한 건, 후보 줄 규칙, 쿠팡 검색 버튼 답 규칙, 결제(쇼핑 방식) 묻기.
- "링크 표기 규칙": 대가성 문구는 맨 첫 줄, `1번 쿠팡: url`, `쿠팡 검색: url`, 이모지 금지. "대화 규칙": 마지막 글 하나만 전달, 한국어로만.
- SOUL: 말투(이모지 금지, 후보 줄), 절대 규칙("지금 약 …원"), 클라이언트 프로필(쇼핑 방식, chosen 확인, 쿠팡 규칙).
- 도구 응답에 실리는 규칙(코드가 진실): `mcp/shopping_tools/server.py` 의 `COUPANG_RULES`·`COUPANG_ONLY_RULES`·`COUPANG_LINK_RULES`·`COUPANG_LINK_ONLY_RULES`·`WEB_DOMESTIC_ONLY`·`COUPANG_*_NEXT`·`CANDIDATE_LINE_RULE`·`ANSWER_NOTE`·`ASK_PAYMENT_NOTE`·`FOUND_NOTE`·`CONFIRM_NOTE`·`CHECK_CANDIDATES_NOTE`·place_rules 상수들. SKILL 과 다르면 도구 응답 쪽이 최근 결정이다.

아래 표는 11/20 까지의 변경 기록이다.

**SKILL.md** (`hermes/skills/hyojason-shopping/SKILL.md`)

| 섹션 | 바뀐 규칙 |
|---|---|
| 1. 요청 해석 | 지난 기록 확인은 `confirm_phrase` 를 그대로 쓴다. 기한은 1단계에서 뽑기만 한다 |
| 1-a. 상표·제품 이름이 안 보이는 사진 | 크기는 "종이컵만 한가요, 생수병만 한가요?"처럼 아는 물건 둘 중에 고르게. ③ 예시는 색 |
| 1-d. 확인받은 지난 물건 다시 드리기 (새 섹션) | url 이 있으면 다시 검색하지 않는다. 제품 줄 + "그때 본 가격이라 지금은 다를 수 있어요. 재고·도착일은 링크에서 확인하세요." |
| 2. 되묻기 (한 번에) | 질문 묶음은 한 번만. 기한은 사용자가 꺼냈을 때만. 예시 질문은 색 |
| 3. 검색 | 브랜드가 있으면 "브랜드 + 종류"로 넓게. 쇼핑몰 표기로 바꾸기. 크기 비유는 검색어에 넣지 않기 |
| 3-b. 웹 검색으로 후보 찾기 | 1단계의 기한 조건. 가격은 실제 판매가 |
| 3-c. 못 찾았을 때 검색어 바꿔 다시 찾기 | 최대 3번 다시 찾기 |
| 7. 기록 | `record_item` 에 url |
| 후보를 드리는 답에서 할 일 | url 기록, 가격(판매가 / 확신 없으면 단정 금지), `payment_places`, `saved=false`, `place_rules`(쿠팡·네이버), 답 맨 앞 줄 |
| 링크 표기 규칙 | 링크만 있는 답 금지(물건마다 제품·옵션·가격 줄 + "재고·도착일은 링크에서 확인하세요") |
| 대화 규칙 | 찾기 전 군말("알겠어요. 사진 속 ○○ 찾아볼게요.") 금지, 도구를 부르기 전에 글을 쓰지 않기 |
| (c79139a) description | 웹 검색 + 페이지 확인 흐름으로 |
| (c79139a) 1. 요청 해석 | confirm_phrase 세 가지, 확인 질문은 그 문장으로 시작, 비슷한 것 묶음에서 고르기/다시 찾기 |
| (c79139a) 1-a | 비슷한 것·닮은 제품은 `match="similar"` |
| (c79139a) 1-c 4·5·7 | 낼 상품 페이지를 `check_candidates` 로 확인, say 줄 + "도착일은 링크에서 확인하세요" |
| (c79139a) 3-b 5·6 | 검증 생략 → `check_candidates` 로 확인, say 줄을 후보 줄 아래에 |
| (c79139a) 후보 페이지 확인 (새 섹션) | `check_candidates` 사용법(show·say·overseas·unverified·buy_url) |
| (c79139a) 4. 검증 | 사용자가 보낸 링크(1-b)용으로 이름을 좁힘 |
| (c79139a) 후보를 드리는 답에서 할 일 | record_item 의 `match` 필수, 배송비 say 를 가격 아래에 |
| (c79139a) 대화 규칙 | 군말을 "확인 질문 앞 설명"까지, 해요체만, 내부 용어 금지 |

| (11/25) description, 1-c 3·4·7, 1-d, 3, 3-b 3 | 쿠팡이 주로 사는 곳이면 coupang_search 먼저. 웹 검색의 coupang.com 주소만 제외. 쿠팡을 찾아봤는데 없으면 검색어 줄 대신 "쿠팡에서는 못 찾았어요" |
| (11/25) 쿠팡 검색 (새 섹션) | coupang_search 사용법(status 셋, 거르기·순서·가격·배송·기록, 예시) |
| (11/25) 후보를 드리는 답에서 할 일 | 쿠팡 기록 규칙, place_rules 의 쿠팡 규칙 둘, 답 맨 앞 줄은 대가성 문구, 끝 줄 순서에서 대가성 문구 뺌 |
| (11/25) 링크 표기 규칙 | 대가성 문구는 맨 첫 줄(전에는 링크 줄 바로 위), `1번 쿠팡: url` |
| (11/25 실사용 반영) 쿠팡 검색, 1-c 7, 후보를 드리는 답에서 할 일 | 검색어 순서 ①②③·attempt·최대 3번, 브랜드 다른 표기, 옵션 나열 상품, 세 번 다 없으면 "쿠팡에서는 제가 찾는 방법으로는 못 찾았어요" |

**SOUL.md** (`hermes/SOUL.md`)

| 섹션 | 바뀐 규칙 |
|---|---|
| 네가 하는 일 | 2번: 기한은 사용자가 꺼냈을 때만 |
| 절대 규칙 | 정가 대신 실제 판매가 / 확인 못 한 사실 말하지 않기 |
| 대화 규칙 | 질문 묶음 한 번, 사진 확인 ①②③(③ 예시는 색) |
| 말투 | 결제 질문 자리, 군말 금지, 크기 비교 질문, 버튼 답에는 제품·옵션·가격 줄, 도착일은 확인한 경우에만 |
| 클라이언트 프로필 | `confirm_phrase`, 확인받은 기록의 url 먼저, `payment_places`, `saved=false`, `place_rules`(쿠팡·네이버) |
| (c79139a) 네가 하는 일 3 | 후보 페이지를 check_candidates 로 확인 |
| (c79139a) 절대 규칙 | 해외배송 줄에 check_candidates show·say, 배송비, 못 읽은 후보 문장 |
| (c79139a) 말투 | 해요체만, 군말 범위 넓힘, 내부 용어 금지 |
| (c79139a) 클라이언트 프로필 | confirm_phrase 세 가지·첫 글자부터, record_item 의 match |
| (11/25) 3번째 줄, 네가 하는 일 3, 클라이언트 프로필 place_rules | 웹 검색의 쿠팡 주소 제외, coupang_search 먼저, 쿠팡 규칙 둘 |

## 4. 테스트

```bash
cd kakao-bridge-vps && uv run --project . python -m pytest -q   # 브릿지: 137 passed
cd mcp && uv run --extra dev python -m pytest -q                # MCP: 161 passed
```
- 다른 venv 가 켜져 있으면 uv 가 `VIRTUAL_ENV ... will be ignored` 경고를 내지만 결과에는 영향이 없다.
- 프롬프트(SOUL·SKILL) 규칙은 테스트로 확인되지 않는다. 실사용으로 본다.

## 5. 작업 규칙
**하지 말 것**
- `~/.hermes/` 는 읽지도 쓰지도 않는다(Hermes 프로필 사본 갱신은 사용자가 한다).
- `.env` 는 건드리지 않는다. README 는 지시가 있기 전까지 건드리지 않는다.
- 쿠팡을 포함해 쇼핑몰에 자동 요청을 보내지 않는다. 쿠팡 파트너스 API 를 실제로 부르지 않는다(키는 저장소에 없다). 시험은 가짜 응답으로만.
- 실제 클라이언트 프로필 파일을 고치지 않는다. git 에 올리지 않는다(`clients/*` 는 `.gitignore`). 옛 프로필이 그대로 읽히게 한다.
- force push 하지 않는다. 시키지 않은 리팩토링·의존성 추가를 하지 않는다.

**진행**
- 확실하지 않거나 지시한 설계와 부딪히면 구현 전에 멈춰서 묻는다(정할 것을 선택지와 추천으로). 확인하지 못한 사실은 코드가 아니라 보고에 "확인 필요"로 적는다.
- 외부 API·서비스는 공식 문서를 직접 읽고 확인한 내용으로만 구현한다. 못 읽으면 멈추고 무엇이 필요한지 말한다(쿠팡 파트너스 문서는 자동 접근이 403 이라, 사용자가 실제 호출로 확인한 내용만 쓴다).
- 수정 전에 원인을 먼저 설명한다. 파괴적 명령은 먼저 확인한다.
- 커밋 메시지는 한국어로 쓰고, 원인과 왜 바꿨는지 적는다.
- 커밋하면 origin main 으로 push 까지 하고, 보고에 push 했는지 적는다(main 이 아니거나 origin/main 과 갈라져 있으면 push 하지 않고 멈춰서 알린다).
- 바꾼 동작은 이 문서(지금 상태·커밋 목록·해당 절·정해지지 않은 것)에 반영한다.

**보고 형식**
- 바뀐 파일, 바뀐 규칙·문구 전문(도구 응답에 실리는 문장은 글자 그대로), 지시와 다르게 한 것과 이유, 확인 필요, 테스트 결과(MCP·브릿지 passed 수), 커밋 해시와 push 여부.
- 확인을 부탁받은 항목은 근거(코드 파일·줄, 공식 문서 주소와 원문)와 함께 답한다.

## 6. 확인된 사실
- VPS 시계는 UTC 다. 날짜를 정하는 코드는 한국 시간(`Asia/Seoul`)을 쓴다(`record_item` 의 date·asked_on).
- 네이버 쇼핑 검색 API 는 2026-07-31 에 종료됐다(네이버 개발자센터 공지, 사용자가 원문 확인).
- 카카오 사진 메시지의 utterance 는 사진 주소다. 형태 로그로 확인했다: `starts_url=1 has_param_image=1`, 길이 196.
- 카카오 콜백(`callbackUrl`)은 메시지마다 1회, 최대 5분 유효하다.
- (11/25, 사용자가 시험 스크립트로 확인) 쿠팡 파트너스 검색:
  - 응답: v1 경로, HTTP 200, rCode "0". 상품 칸은 rank, productName, productPrice, isRocket, isFreeShipping, productUrl, keyword 이고, categoryName·판매자·품절·해외배송·옵션 칸은 없다.
  - 가격: productPrice 는 소수로 올 때가 있고 배송비를 뺀 값이다. 로켓·무료배송이 둘 다 아닌 상품 하나는 배송비 2,500원에 판매자가 해외 법인이었다.
  - 주소: productUrl 은 `https://link.coupang.com/re/AFFSDP?…pageKey=…&itemId=…&vendorItemId=…` 이고 카카오 인앱 브라우저에서 열린다. 같은 상품이 여러 줄로 온다(pageKey 같음, itemId 다름).
  - 검색어: "R.LUX"·"알럭스"를 더하면 결과가 나빠진다.
  - 호출 제한: 문서상 분당 50회.
- (11/25) 검색 결과가 없으면 API 가 골드박스 상품으로 채워 돌려준다(landingUrl `AFFGOLDBOX`, 정상은 `AFFSRP`). 이름 그대로 검색해도 안 나오는 상품이 있다(7088615161).
- (11/25~26, 사용자 실제 호출) deeplink: 검색과 같은 서명(POST, 쿼리 없음), 본문 `{"coupangUrls": ["https://www.coupang.com/np/search?q=<검색어>"]}`(검색어는 인코딩 없이 한글·공백 그대로) → `data[0].shortenUrl`(`https://link.coupang.com/a/…`)이 카카오 인앱 브라우저에서 쿠팡 검색 결과 화면으로 열린다. 상품 주소는 HTTP 200 rCode 400 "url convert failed".
- (11/25) 같은 pageKey 의 줄마다 productUrl 은 그 옵션 하나의 페이지로 가고 거기서 옵션을 바꿀 수 없다. 이름에 나열된 옵션이 응답에 다 오지 않는다. productImage 는 줄마다 다르다.
- (11/26) 사진 4장을 비전으로 보는 데 2분 넘게 걸렸다. 브릿지 시간 한도는 `HERMES_TIMEOUT_S = 240`(이 턴 마지막 메시지 도착부터, 합치기 대기 포함). 넘으면 `FAIL_MSG`, 로그 `outcome=hermes_timeout`.
- (11/30) Hermes 모델이 `claude-sonnet-5-5` 로 바뀌었다(옛 모델 11/30 종료). Hermes reasoning 설정에 대한 근거는 저장소 문서에 없다(건드리지 않는다).
- (12/1, 카카오 문서 answer_json_format·ai_chatbot_callback_guide) quickReplies 는 template 안 outputs 옆 칸, "10개 이하". action message 는 "사용자의 발화로 messageText를 실행"(입력과 같음). 콜백 요청 형식은 스킬 응답 형식과 같다. Button webLinkUrl 에는 길이 제한이 적혀 있지 않다.
- (12/1 22:29 실화면) 바로가기는 textCard 와 함께 입력창 위에 보인다. 확인 질문 quick=2, 후보 답 quick=4, "1번으로 할게요" → record_item status=chosen.
- (12/1 밤 실화면) VPS 는 `a3c3f6c` 기준으로 반영됐다. 23:29 답에 새 안내 문장 "'쿠팡에서 찾아보기' 버튼을 누르면…"이 나왔다.
- (12/1 밤 실화면) 쇼핑 방식 바로가기: 새 프로필에서 쇼핑 방식 질문과 바로가기 3개가 떴다. "다른 데서도"(바로가기)와 "쿠팡이랑 네이버 둘다 써"(글) 모두 저장됐다(places [쿠팡, 네이버], shop_mode coupang_plus).
- (12/1 밤 실화면, 폰 카카오톡) 바로가기 순서가 "쿠팡에서 골랐어요" → "1번으로 할게요" → … 로 카드 버튼 순서와 같게 나왔다.
- (12/1 밤 실화면) 후보 줄 규칙: 상품 이름이 가게 표기대로 나오고 두 표기를 붙이지 않았다. 이모지가 없었다.
- (12/2 13:02 실화면) 고르신 물건 목록: 콜백으로 보낸 listCard 가 보였고, 쿠팡 항목을 누르면 쿠팡 검색 화면이 열렸다. 로그 `list_chosen total=2 shown=2 coupang_link=2`, 9초. "…적어 뒀어요" 답의 바로가기 "내가 고른 물건"도 정상(quick=1).
- (12/2 실화면) 즉시 응답 문구: 관리자센터 블록의 응답대기 메시지가 화면에 나가고, 브릿지가 돌려주는 `data.text` 는 그대로는 보이지 않았다. 의뢰인이 관리자센터의 응답대기 메시지에 data 값을 넣는 방식을 시험 중이다(결과는 아직 없음).

## 7. 아직 정해지지 않은 것
- (12/22) 싼 게 중요한 분께 쿠팡 후보가 있어도 다른 가게까지 늘 찾아 견줄지(답이 늦어진다). 지금은 웹 검색을 하는 조건을 바꾸지 않았다.
- (11/27) 속도: SKILL.md 가 약 52KB 이고 SOUL 8행대로 쇼핑 요청마다 skill_view 로 읽는다. 줄이거나 나눌지 다음 작업으로 따로 정한다(의뢰인 결정).
- (11/27) 속도: record_item 을 한 번에 여러 건 받기(웹 후보 3개면 호출 3번 → 1번). 다음 작업으로 따로 정한다.
- (11/26) match 빈칸: 종류만 말한 요청(예: "쌀 소면 찾아줘")에 맞는 match 값이 없다. same 은 "찾던 그 물건(브랜드·제품명이 확인된 경우)", similar 는 "똑같은 건 못 찾았고 비슷한 것"이라 둘 다 맞지 않는데, 규칙은 "found 에는 반드시 채운다"이고 "" 는 문서상 옛 기록 뜻이다. 실사용에서는 same 이 붙었다. 손대지 않기로 했다(사용자 결정). 12/1 부터 found 로는 확인 질문을 하지 않아 영향은 줄었다.
- (12/1) 같은 물건의 기록이 판매처별로 여러 줄일 때(코드는 고르지 않는다):
  - chosen 확인 문장에는 판매처가 없어 같은 물건의 chosen 이 둘이면 글자가 똑같다. 어느 줄로 물을지·1-d 에서 어느 줄의 url 을 드릴지는 에이전트가 고른다(items 는 최신이 앞).
  - record_item(chosen)을 seller 없이 부르면 같은 물건의 줄 중 맨 앞(최신) 줄이 chosen 이 된다(시험에서 해외배송 줄이 chosen 이 됐다). 규칙은 "chosen 은 seller 필수"(SKILL 7·7-a, record_item 설명). 코드로 막을지 정하지 않았다.
- (11/26) Hermes 응답에 한 턴의 앞 글이 들어 있는지 본 뒤(`debug-hermes-shape` 로그), 사용자용 아닌 답 안전망에서 "주소가 있는 마지막 한국어 글"을 꺼내 보낼지 정한다. 지금은 FAIL_MSG.
- (11/26) 사진(비전) 확인: 사진 4장에 2분 넘게 걸려 규칙에서 뺐다(options·image 칸은 응답에 남김). 다시 쓰려면 시간 한도 안에 드는 방법(장수·순서)을 먼저 정해야 한다.
- (11/20) 후보 검증을 계속 둘지 끌지(8316893 실사용: 163초, 얻은 것 없음. 상한 8초로 줄인 뒤 다시 잰다). 5개 읽고 3개 내기(지금 `MAX_CHECK=3`). 네이버 후보 고르기를 코드로 옮기기. check_candidates 개수 로그를 파일로 남길지(아래 9).
- (12/1) profiles.confirm_phrase 의 found 문장과 `_confirm_group` 은 지금 쓰이지 않는다(지우지 않고 둠). 지울지.

## 7-a. 확인 필요 (실사용·문서로 볼 것)
- (12/24, 2-10) 실제 모델이 "좀 비싸다"에 찾지 않고 그 질문만 하는지, 값을 받으면 `max_price_krw` 를 넣고 웹 후보도 그 값 이하만 내는지, 못 찾았을 때 정한 문장만 쓰는지. 시험은 도구 응답과 브릿지까지만 확인한다.
- (12/22, 2-9) 실제 모델이 "싼 걸로"라고 하신 물건에만 `asked_cheap=true` 를 넣는지, 여쭤본 답에 "네, 싼 것부터요"를 누르시면 다시 찾지 않고 한 줄로만 답하는지. 시험은 도구 응답과 브릿지까지만 확인한다.
- (12/22, 2-9) "똑같은 걸로 찾아줘"를 누르면 실제 모델이 무엇과 똑같은지 모를 때 찾지 않고 묻는지, 사진을 받은 뒤 고르시면 `asked_same=true` 를 넣는지.
- (12/22, 2-9) "더 싼 걸로 찾아줘"를 누르면 실제 모델이 앞 답보다 싼 것만 내는지, 싼 것이 없을 때 정한 문장으로 답하는지. 카카오 화면에서 바로가기가 6개까지 늘어도 잘 보이는지.
- (12/22) 낮은 가격순으로 정렬된 쿠팡 검색 주소도 deeplink 로 바뀌고 카카오에서 그 순서로 열리는지. 확인 전이라 버튼은 정렬 없는 검색 화면이다.
- (12/22) 고르는 기준을 실제 모델이 찾기 전에 묻는지, 답을 받고 앞 부탁을 바로 찾는지, 1개 값 계산이 맞는지. 시험은 도구 응답과 브릿지까지만 확인한다.
- (12/4) 사용법 답의 "아래 '채널 메뉴'의 '고른 물건'": 카카오 채널 메뉴에 그 이름의 메뉴가 있는지, 누르면 "내가 고른 물건"처럼 목록이 나오는지는 저장소로 확인할 수 없다(관리자센터 설정). 의뢰인이 확인.
- (12/4) 관리자센터 응답대기 메시지도 "1분쯤"으로 바꿨는지(12/2 실화면에서는 그쪽 문구가 보였다, 6절).
- (12/4) 새 대화에서 브릿지 안내(C)를 받은 에이전트가 다시 찾지 않고 안내의 N번 후보를 seller 를 넣어 chosen 으로 남기는지, 쿠팡 상품 후보는 요청 글로 남기는지. 로그 `path=batch … hint=idle,last_candidates` 와 MCP `path=record_item` 로 본다.
- (12/4) 카카오 바로가기가 30분·몇 시간 뒤에도 눌리는지(문서로 확인하지 않음). 안 눌리면 C 는 사용자가 같은 말을 글로 칠 때만 쓰인다.
- (12/4) 후보 답이 되묻기 답 뒤에 나오면 "그때 사용자가 한 말"은 이 대화의 최근 4개 말이다. 사진으로 시작했으면 "(사진)"만 남아 쿠팡 기록 name 으로 쓸 말이 모자랄 수 있다.
- (12/1) 모델 교체 뒤 후보 줄 규칙의 나머지(이름·옵션·가격만, "지금 약 …원")와 쿠팡 검색 버튼 답 규칙(쿠팡 결과·"가장 싸다" 말하지 않기, 국내 웹 후보만)이 지켜지는지. 브랜드 표기 둘 금지·이모지 금지는 12/1 밤 실화면으로 확인됨(6절).
  - 12/1 실사용 근거: "유자향은 검색에 안 나왔고 무향만 보였어요"(쿠팡 검색 화면 맨 위에 로켓배송 유자향 10,390원이 있었다), "가장 싼 쪽이에요", "많이 쓰시면 3팩이 나아요", "검색 결과에 12,500원", "메구리즘 멕리듬", "🔎".
  - 12/1 21:03 실사용(63ee6ee): coupang_search 3번 → coupang_search_link → check_candidates n=1(overseas=1) → record_item, 22초. 웹 검색을 한 번만 하고 해외배송 후보 하나로 멈췄다(같은 날 20:51 에는 11번가 12,500원을 찾음).
- (12/1) "N번으로 할게요"가 seller 를 넣어 chosen 으로 남는지(12/1 22:29 에 chosen 기록은 확인됨). 쇼핑 방식 바로가기의 저장은 12/1 밤 실화면으로 확인됨(6절).
- (12/1 밤 실화면) 답에 "✗ 오사카마켓: 품절이에요." 줄이 나왔다. 이 꼴을 만드는 곳은 check_candidates 다: verdict=drop_sold_out 이면 drop_reason "품절이에요"(`server.DROP_REASONS`)를 주고, note(`CHECK_CANDIDATES_NOTE`)와 SKILL "후보 페이지 확인"이 "'✗ 쇼핑몰이름: drop_reason' 한 줄"로 쓰게 한다(SOUL "탈락한 것도 이유를 한 줄"). 이번 줄이 실제로 그 응답에서 나온 것인지(에이전트가 직접 쓴 것이 아닌지)는 그때 `path=check_candidates` 로그의 `soldout=` 값으로 확인 필요.
- (12/1 밤 실화면) 웹 후보가 12,500원 → 11,920원 순서로 나왔다(싼 것이 뒤). 웹 후보를 값으로 줄 세우는 규칙은 없다. 순서를 정하는 규칙은 SKILL 3-b 3(공식몰·공식 브랜드관 > 스마트스토어·11번가·G마켓 등 개별 상품 페이지)과 places 에 네이버가 있을 때의 `NAVER_FIRST_NOTE`(스마트스토어·브랜드스토어를 앞에)뿐이고, check_candidates 는 넘긴 순서 그대로 둔다. "싼 순서"는 쿠팡 후보(브랜드가 중요하지 않은 물건, `COUPANG_RULES`)에만 있다. 이번 두 후보가 어느 가게였는지, 네이버 규칙 때문인지는 확인 필요.
- (12/1) 쇼핑 방식을 모르는 분의 첫 답에 쿠팡 후보가 같이 나오는지, 쿠팡 후보만 드린 답에도 쇼핑 방식 질문이 붙는지(시험으로는 확인).
- 카카오 바로가기 label 글자 수 제한(문서에 없음, 지금 말은 9자 이하).
- (12/2) listCard 에서 웹 기록 항목을 누르면 상품 페이지가 열리는지, "다시 찾기" 항목·"더 보기" 버튼을 누르면 그 말이 가는지. (화면 표시와 쿠팡 항목은 13:02 확인, 6절)
- (12/2) listCard 의 title 30자·description 40자가 화면에서 어떻게 보이는지(문서에 글자 제한 없음, 잘리는 모양).
- (12/2) 즉시 응답: 관리자센터 응답대기 메시지에 data 값을 넣는 방식(의뢰인 시험 중)으로 브릿지의 문구(QUICK_ACK·"고르신 물건 모아 올게요."·"네, 잠시만요.")가 보이게 되는지. 안 되면 문구 나누기(`ack_text`)는 화면에 효과가 없다.
- (12/2) 에이전트가 card_text 를 고치지 않고 그대로 쓰는지(고치면 listCard 대신 글 + 버튼으로 나간다). 13:02 한 번은 listCard 가 됐으므로 그때는 꼴대로 썼다. 여러 번 보며 확인.
- (11/25) 쿠팡 파트너스 productUrl 실제 길이와 그 버튼이 카카오에서 열리는지(카카오 문서의 webLinkUrl 에는 길이 제한이 없다).
- (11/25) 채움 판정은 landingUrl 접두사(AFFSRP) 하나에 기댄다. 쿠팡이 주소 형식을 바꾸면 정상 결과도 empty 가 된다(로그 `outcome=filler` 가 늘면 의심).
- (11/25) 다른 표기 브랜드를 같은 브랜드로 볼지(에이전트 판단), "같은 양으로 견줘 대략 1.5배"·해외 판매 표시 판단(에이전트 판단)이 맞는지.
- (11/25) 이름에 옵션이 나열되지 않은 상품도 줄마다 다른 옵션 페이지로 가는지(그렇다면 price_varies 의 "…원부터, 옵션에 따라 달라요"도 틀린 말이 된다).
- (11/26) 브릿지가 쿠팡 검색 버튼을 경로 `/a/` 로 가린다. 나중에 상품 주소를 deeplink 로 바꾸게 되면 그것도 `/a/` 일 수 있어 "쿠팡에서 찾아보기"로 잘못 나간다(지금은 상품 주소를 deeplink 로 바꾸지 않는다).
- VPS 에서 MCP 서버가 쿠팡 키·스위치 환경 변수를 받는 경로: 저장소 기준으로는 `~/.hermes/profiles/hyojason/.env` + Hermes 프로필 config.yaml 의 `mcp_servers.hyojason_tools.env`(`hermes/config.example.yaml:24-29`). Hermes 가 `${…}` 를 프로필 .env 값으로 바꾸는지는 문서로 확인하지 못했다. 확인 명령: `tr '\0' '\n' < /proc/<MCP PID>/environ | cut -d= -f1 | grep '^COUPANG_'`.
- MCP stderr 로그(`path=coupang_search`, `path=record_item`, `path=check_candidates`)가 VPS 어디에 남는지(사용자 기록상 mcp-stderr.log 에 남는다. 아래 9).
- (11/20) 쇼핑몰별 페이지를 실제로 읽을 수 있는지(롯데온·LF몰 등), "해외직구"·"품절"이 메뉴·추천 영역 글자에 있으면 잘못 걸리는지, LF몰 해외직구·구매대행을 못 잡은 원인(아래 9).

## 8. 정해진 것
**12/1**
- 결제 질문은 쇼핑 방식 질문 하나("쿠팡에서만 사세요, 다른 데서도 사세요?")와 바로가기 3개. 결제하는 사람은 묻지 않고 사용자가 먼저 말할 때만 저장. 답은 다시 검색하지 않고 한 줄("네, 앞으로 쿠팡에서만 찾아 드릴게요." / "네, 다른 가게도 같이 볼게요." / "네, 쿠팡은 빼고 찾아 드릴게요.").
- 확인 질문은 고르신 것(chosen)에만. found 로는 묻지 않고 새로 찾는다. found 는 이미 나온 조건(브랜드·옵션)을 다시 묻지 않는 데에만 쓴다.
- record_item 합치기 조건에 판매처(둘 다 적혀 있고 다르면 다른 줄, 한쪽이 비면 합침). 코드로 쿠팡 기록을 하루 한 건으로 합치지는 않는다(규칙으로만).
- 쇼핑 방식을 모르는 분도 쿠팡을 같이 찾는다(coupang_plus 처럼). 쿠팡 검색 버튼 안내는 버튼 이름으로 한 문장. 바로가기 순서는 카드 버튼 순서와 같게.
- 이모지 금지(SOUL·SKILL 에 그전까지 없었다). 브릿지의 즉시 응답 `QUICK_ACK` 의 🐾 는 브릿지 문구라 그대로 둔다.

**11/20**
- 비슷한 것 묶음은 날짜로만 나눈다. 같은 날 다른 물건을 비슷한 것으로 또 찾아 드리면 한 묶음이 된다.
- check_candidates 는 한 요청에 2번까지. 두 번째에도 없으면 "제가 찾는 방법으로는 못 찾았어요".
- 품절 등으로 뺀 후보는 기존 규칙대로 이유 한 줄을 남긴다.
- 네이버 관찰은 check_candidates 의 개수 로그 한 줄로 한다.
- SOUL.md "절대 규칙"의 쇼핑과 무관한 입력 줄에 있는 "그건 자녀분께 직접 물어보시는 게 좋겠어요" 표현. 지금 파일에서는 38행이다.
  - SKILL 3-b 쪽은 5f4fc69 에서 "가족이나 주변 분께"로 바뀌었다.
- 배송비를 기록(items)에 남길지.
- 찾기 전 군말이 계속 나오면, Hermes 응답의 글 덩어리 개수를 로그로 남길지. 개수만 남기고 내용은 남기지 않는다.
  - 도구를 부르기 전에 쓴 글이 최종 답에 합쳐 오는지 확인하려는 것이다. 지금은 넣지 않기로 했다.

## 9. 8316893 시험에서 본 것 (원인 후보, 확인 필요)

**LF몰에서 배송비는 나왔는데 해외직구·구매대행을 못 잡은 이유 (코드상 가능한 것)**
1. 그 배송비는 페이지에서 읽은 것이 아닐 가능성이 크다. 8316893 코드에서 "재고와 배송비는 확인하지 못했어요"는 페이지 배송비가 없을 때(`fee is None`)만 나온다. 따라서 "배송비 5,500원 따로"는 에이전트가 검색 결과를 보고 따로 쓴 줄이고, 페이지는 못 읽었을(차단·JS 렌더링·15초 초과) 가능성이 크다.
2. 페이지를 못 읽으면 해외 판정 근거는 에이전트가 넘긴 title·mall 뿐이다. 거기에 "해외직구"가 없으면 규칙 판정(`gates._rule_decide`)은 `domestic_shipping` 을 "yes"로 둔다(모를 때도 "unknown"이 아니라 "yes").
3. 읽었더라도: 본문은 앞 6,000자만 본다(`_fetch_page` limit). 표시가 그 뒤에 있으면 못 본다. Jev 엔진이면 앞 4,000자만 넘긴다.
4. 읽었더라도: "해외직구"가 이미지 배지(글자 없음)나 JS 로 그려지는 영역에 있으면 정적 HTML 텍스트에 없다.
5. check_candidates 가 아예 불리지 않았을 수도 있다. 개수 로그 줄이 없었고, "재고와 배송비는 확인하지 못했어요"는 SKILL 에도 적힌 문장이라 에이전트가 직접 썼을 수 있다. 롯데온(품절 페이지)이 "확인하지 못했어요"로 나온 것도 같은 두 가능성(못 읽음 / 안 부름)이다.

**개수 로그가 어디로 가는지**
- 로그는 MCP 서버(`shopping_tools.server`)의 stderr 로 나간다. 이 서버는 Hermes 가 stdio 자식 프로세스로 띄우므로, stderr 가 journal 로 가는지·Hermes 가 따로 받는지·버려지는지는 Hermes 쪽 처리에 달렸다. 확인 필요.
- VPS 에서 볼 명령(사용자가 실행):
  ```bash
  pgrep -af shopping_tools.server                 # MCP 서버가 떠 있는지, PID
  ps -o pid,lstart,cmd -p <PID>                   # 시작 시각: git pull 뒤에 다시 떴는지(안 떴으면 옛 코드라 check_candidates 가 없다)
  ls -l /proc/<PID>/fd/2                          # stderr 가 어디로 가는지(journal 소켓 / 파일 / /dev/null / pipe)
  grep -n "def check_candidates" <REPO>/mcp/shopping_tools/server.py   # VPS 코드에 도구가 있는지
  journalctl --user -u hermes-gateway --since today | grep -c "path=check_candidates"
  grep -rn "path=check_candidates" ~/.hermes/logs 2>/dev/null | tail -5   # Hermes 가 MCP stderr 를 자기 로그에 남기는 경우
  ```
  - fd/2 가 pipe 면 Hermes 가 받는 것이다. 그때는 Hermes 로그 위치를 사용자가 확인한다.
- 위로도 안 보이면 파일 로그 안(제안, 넣지 않음):
  - 경로: `~/.local/state/hyojason/check_candidates.log`(환경변수 `HYOJASON_LOG_DIR` 로 바꿀 수 있게). `~/.hermes` 밖.
  - 내용: 지금 줄 앞에 한국 시각만 붙인다. `2026-11-20T15:04:05+09:00 path=check_candidates attempt=1 n=3 naver_rule=1 naver_hosts=0 shown=2 ok=0 unreadable=2 …` 주소·사용자 ID·상품명은 없다.
  - 크기: `RotatingFileHandler` 1MB × 3개(최대 약 4MB). 한 줄 약 150바이트라 1MB 에 약 7천 건.

