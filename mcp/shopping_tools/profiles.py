"""클라이언트 프로필 저장소 (YAML 파일 1개 = 클라이언트 1명).

실제 프로필은 HYOJASON_CLIENTS_DIR 아래에 있고 git 에 올리지 않는다.

스키마는 코드로 강제한다 (clients/_example.yaml 과 같은 구조). 예전에는 에이전트가 자유 형식 dict 를 저장해
저장할 때마다 키를 지어냈고(name, shipping.default_region, channel_user_id …), resolve 가 실패했다.
- 파일 이름 규칙: <채널>-<사용자ID의 sha256 앞 16자>.yaml  (client_id 와 같다)
- 채널 사용자 ID 는 channels.<채널>_user_id 에 둔다 (telegram 은 telegram_chat_id).
- 읽을 때는 옛 형식도 standardize() 로 표준 형식으로 바꿔 읽는다. 파일을 고치려면 migrate_profiles 를 쓴다.
- items: 찾아 드린(found)·고르신(chosen) 물건. record_item 도구만 쓰고, 칸·개수(최근 50건)를 코드로 강제한다.
  실제 결제 여부는 알 수 없으므로 기록하지 않는다. url(상품 페이지 주소)은 선택 칸이고, 옛 기록에는 없다("").
  match(same | similar)는 찾던 물건 그대로인지 비슷한 것인지다. 옛 기록에는 없다("" 모름).
  쿠팡 파트너스 주소(link.coupang.com)는 거절한다(약관상 저장 금지). 쿠팡 기록은 사용자가 말한 것 + seller=쿠팡 + 날짜뿐이다.
- payment: 주로 사는 곳(places, 여러 곳. 옛 형식 place 한 줄도 읽는다)과 결제하는 사람(by: "" 모름 | self | family), 결제 방식을 물어본 날(asked_on),
  쇼핑 방식(shop_mode: coupang_only 쿠팡만 | coupang_plus 쿠팡과 다른 가게도 | no_coupang 쿠팡 안 씀 | "" 아직 안 고름).
  shop_mode 가 비어 있으면 places 로 판정한다(effective_shop_mode). 판정 값은 파일에 쓰지 않는다.
  결제 질문은 평생 한 번만: record_item(found) 이 정하고 asked_on 을 채운다(스킬 글에 맡기지 않음).
  다른 사람에게 연락하는 칸은 없다.
- preferences.priority: 고르는 기준(same 똑같은 게 중요 | price 싼 게 중요 | "" 모름)과 물어본 날(priority_asked_on).
  평생 한 번만 묻는다: ask_priority 가 정하고 priority_asked_on 을 채운다. 사용자가 말하면 언제든 바꾼다.
  price_pick_dates(싼 걸로 찾아 달라고 하시고 실제로 고르신 날)·price_offered_on(싼 것부터 볼지 여쭤본 날)은 note_price_pick 만,
  same_offered_on(똑같은 것부터 볼지 여쭤본 날)은 note_same_pick 만 쓴다.
- history: 예전 log_recommendation 의 자유 형식 기록. 읽기만 하고 더 쓰지 않는다.
"""
from __future__ import annotations

import copy
import hashlib
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

CLIENTS_DIR = Path(os.environ.get("HYOJASON_CLIENTS_DIR", "./clients")).resolve()
_SAFE = re.compile(r"[^a-zA-Z0-9_-]")
CHANNELS = ("kakao", "telegram")
KST = ZoneInfo("Asia/Seoul")

ITEM_STATUSES = ("found", "chosen")      # found: 찾아 드림, chosen: 고르심
# found 가 찾던 그 물건인지. same: 같은 물건으로 찾아 드림, similar: "똑같은 건 못 찾았고 비슷한 것"으로 드림,
# "": 모름(이 칸이 생기기 전 옛 기록). 모르면 같은 물건이라고 묻지 않는다(confirm_phrase).
ITEM_MATCHES = ("same", "similar", "")
PAYMENT_BY = ("self", "family")          # self: 본인, family: 다른 가족
# 쇼핑 방식(의뢰인 결정, 2026-11-27). 쿠팡을 주로 쓰는지는 추측하지 않고 결제 질문에서 직접 고르게 한다.
SHOP_MODES = ("coupang_only", "coupang_plus", "no_coupang")
# 고르는 기준(의뢰인 결정, 2026-12-22). 12/21 아버지 시험: 어머니는 똑같은 것을, 아버지는 더 싼 것을 원하셨다.
PRIORITIES = ("same", "price")
# 쓰면서 기준 알아 가기(2026-12-22 의뢰인 결정): 말없이 바꾸지 않고 여쭤본다. 근거는 사용자가 하신 말("싼 걸로")과 고르신 일뿐이다.
# 후보끼리 값을 견줘 짐작하지 않는다: 쿠팡 값은 저장할 수 없고(약관), 같은 물건을 더 싼 가게에서 고르신 것은
# "똑같은 게 중요"와 어긋나지 않는다. 하루에 여러 번 고르셔도 하루로 센다.
PRICE_PICK_DAYS = 3                      # 이만큼의 서로 다른 날에 싼 걸로 찾아 고르셨으면 여쭤본다
PRICE_PICK_WINDOW = 60                   # 최근 며칠 안의 일만 센다
PRICE_OFFER_QUIET = 90                   # 여쭤본 뒤(거절하셨든 답이 없으셨든) 다시 여쭙지 않는 날 수
MAX_ITEMS = 50                           # 넘으면 오래된 found 부터 지우고 chosen 은 끝까지 남긴다
RECENT_FOUND_IN_VIEW = 10                # resolve_client 에는 chosen 전부 + 최근 found 10건만
MAX_TEXT = 80
MAX_OPTIONS = 6
MAX_PLACE = 20                           # 가게 하나의 이름 길이
MAX_PLACES = 5
MAX_URL = 500
# 후보로 내면 안 되는 판매처(크라우드펀딩). 카카오 브릿지 BLOCKED_LINK_DOMAINS 와 같은 목록이다.
BLOCKED_ITEM_DOMAINS = ("wadiz.kr", "tumblbug.com")
_COUPANG = re.compile(r"(쿠팡|coupang)", re.I)
_NAVER = re.compile(r"(네이버|naver|스마트스토어|smartstore)", re.I)


# ---------- 표준 스키마 ----------

def empty_profile() -> dict[str, Any]:
    return {
        "client_id": "",
        "display_name": "",
        "language": "ko",
        "tone": "elder-polite",
        "channels": {"kakao_user_id": "", "telegram_chat_id": ""},
        "body": {"top_size": "", "bottom_size": "", "shoe_size_mm": "", "height_cm": "", "notes": ""},
        "preferences": {"likes": [], "dislikes": [], "brands_ok": [], "brands_avoid": [], "price_sensitivity": "medium",
                        "priority": "", "priority_asked_on": "", "price_pick_dates": [], "price_offered_on": "",
                        "same_offered_on": ""},
        "shopping_rules": {"default_deadline_days": None, "allow_overseas_when_no_deadline": True,
                           "max_candidates": 3},
        "delivery": {"region": ""},
        "payment": {"places": [], "by": "", "asked_on": "", "shop_mode": ""},
        "notes": [],
        "items": [],
        "history": [],
        "updated_at": "",
    }


def channel_key(channel: str) -> str:
    return "telegram_chat_id" if channel == "telegram" else f"{channel}_user_id"


def client_id_for(channel: str, channel_user_id: str) -> str:
    """파일 이름·client_id 규칙. 채널 사용자 ID 원문은 파일 이름에 쓰지 않는다."""
    digest = hashlib.sha256(str(channel_user_id).encode("utf-8")).hexdigest()[:16]
    return f"{_SAFE.sub('-', channel)}-{digest}"


def _path(client_id: str) -> Path:
    return CLIENTS_DIR / f"{_SAFE.sub('-', client_id)[:80]}.yaml"


def _as_list(v: Any) -> list[str]:
    if v is None or v == "":
        return []
    if isinstance(v, (list, tuple, set)):
        return [str(x) for x in v if x not in (None, "")]
    if isinstance(v, str):
        return [x.strip() for x in re.split(r"[,/·]", v) if x.strip()]
    return [str(v)]


def _str(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ", ".join(str(x) for x in v if x not in (None, ""))
    return str(v)


def _day(v: str) -> date | None:
    try:
        return datetime.strptime(v, "%Y-%m-%d").date()
    except ValueError:
        return None


def _merge_list(a: list[str], b: list[str]) -> list[str]:
    return list(dict.fromkeys([*a, *b]))


def standardize(raw: dict[str, Any], stem: str = "") -> tuple[dict[str, Any], list[str]]:
    """옛 형식(에이전트가 지어낸 키 포함)을 표준 형식으로 바꾼다.
    반환: (표준 프로필, 표준 자리로 옮기지 못해 notes 로 보낸 원래 키 목록). 값은 버리지 않는다."""
    raw = copy.deepcopy(dict(raw or {}))  # 안쪽 dict 에서 값을 꺼내므로 호출한 쪽 데이터를 건드리지 않게
    p = empty_profile()
    leftovers: list[str] = []

    def note(key: str, value: Any) -> None:
        if value not in (None, "", [], {}):
            p["notes"].append(f"{key}: {_str(value) if not isinstance(value, dict) else value}")
            leftovers.append(key)

    p["client_id"] = _str(raw.pop("client_id", "")) or stem
    for k in ("display_name", "name", "호칭", "nickname"):
        if k in raw:
            v = _str(raw.pop(k))
            if v and not p["display_name"]:
                p["display_name"] = v
            elif v and v != p["display_name"]:  # 다른 이름 키가 또 있으면 버리지 않고 메모로
                note(k, v)
    for k in ("language", "tone"):
        if raw.get(k):
            p[k] = _str(raw.pop(k))

    # 채널
    ch = raw.pop("channels", None)
    top_channel = raw.pop("channel", None)
    if isinstance(top_channel, dict):            # channel 을 dict 로 쓴 경우
        ch = {**(top_channel or {}), **(ch or {})}
        top_channel = None
    if isinstance(ch, dict):
        for k, v in ch.items():
            if v not in (None, ""):
                p["channels"][k if k.endswith(("_user_id", "_chat_id")) else channel_key(k)] = _str(v)
    top_id = raw.pop("channel_user_id", None)
    if top_id:
        p["channels"][channel_key(_str(top_channel) or "kakao")] = _str(top_id)
    for k in ("kakao_user_id", "telegram_chat_id"):
        if raw.get(k):
            p["channels"][k] = _str(raw.pop(k))

    # 몸·사이즈
    body = raw.pop("body", None) or {}
    meas = raw.pop("measurements", None) or {}
    src = {**(meas if isinstance(meas, dict) else {}), **(body if isinstance(body, dict) else {})}
    size_keys = {"top_size": ("top_size", "size_top", "clothing_size", "상의"),
                 "bottom_size": ("bottom_size", "size_bottom", "pants_size", "하의"),
                 "shoe_size_mm": ("shoe_size_mm", "shoe_size", "신발"),
                 "height_cm": ("height_cm", "height", "키")}
    for std, keys in size_keys.items():
        for k in keys:
            for container in (src, raw):
                if container.get(k) not in (None, "", []) and not p["body"][std]:
                    p["body"][std] = _str(container.pop(k))
    if src.get("notes"):
        p["body"]["notes"] = _str(src.pop("notes"))
    for k, v in src.items():
        note(f"body.{k}", v)

    # 선호
    prefs = raw.pop("preferences", None)
    if isinstance(prefs, dict):
        for k in ("likes", "dislikes", "brands_ok", "brands_avoid"):
            p["preferences"][k] = _as_list(prefs.pop(k, None))
        if prefs.get("price_sensitivity"):
            p["preferences"]["price_sensitivity"] = _str(prefs.pop("price_sensitivity"))
        priority = _str(prefs.pop("priority", "")).strip()
        if priority in PRIORITIES:
            p["preferences"]["priority"] = priority
        elif priority:
            note("preferences.priority", priority)
        p["preferences"]["priority_asked_on"] = _str(prefs.pop("priority_asked_on", "")).strip()
        p["preferences"]["price_pick_dates"] = [d for d in _as_list(prefs.pop("price_pick_dates", None)) if _day(d)]
        for k in ("price_offered_on", "same_offered_on"):
            offered = _str(prefs.pop(k, "")).strip()
            p["preferences"][k] = offered if _day(offered) else ""
        for k, v in prefs.items():
            note(f"preferences.{k}", v)
    elif prefs:
        p["preferences"]["likes"] = _as_list(prefs)
    for k in ("avoid", "dislikes"):
        if k in raw:
            p["preferences"]["dislikes"] = _merge_list(p["preferences"]["dislikes"], _as_list(raw.pop(k)))
    if "likes" in raw:
        p["preferences"]["likes"] = _merge_list(p["preferences"]["likes"], _as_list(raw.pop("likes")))

    # 쇼핑 규칙
    rules = raw.pop("shopping_rules", None)
    if isinstance(rules, dict):
        # 옛 결제 칸: delegate 만 payment.by=family 로 옮긴다. 옛 기본값 self 는 실제로 물어서 받은 답인지
        # 알 수 없어 옮기지 않는다. 연락처는 비어 있으면 버리고, 값이 있으면 notes 로 남긴다.
        old_payment = _str(rules.pop("payment", "")).strip()
        if old_payment == "delegate":
            p["payment"]["by"] = "family"
        elif old_payment not in ("", "self"):
            note("shopping_rules.payment", old_payment)
        contact = rules.pop("payment_delegate_contact", None)
        if _str(contact).strip():
            note("shopping_rules.payment_delegate_contact", contact)
        for k, v in rules.items():
            if k in p["shopping_rules"]:
                p["shopping_rules"][k] = v
            else:
                note(f"shopping_rules.{k}", v)

    # 배송 지역 (정확한 주소는 저장하지 않는 원칙: 지역만 옮기고 나머지는 메모)
    for container_key in ("delivery", "shipping", "shipping_address", "address"):
        c = raw.pop(container_key, None)
        if isinstance(c, dict):
            for k in ("region", "default_region", "city", "area"):
                if c.get(k) and not p["delivery"]["region"]:
                    p["delivery"]["region"] = _str(c.pop(k))
            for k, v in c.items():
                note(f"{container_key}.{k}", v)
        elif c and not p["delivery"]["region"]:
            p["delivery"]["region"] = _str(c)
    for k in ("region", "delivery_region", "city"):
        if raw.get(k) and not p["delivery"]["region"]:
            p["delivery"]["region"] = _str(raw.pop(k))

    pay = raw.pop("payment", None)
    if isinstance(pay, dict):
        # 옛 형식 place: "쿠팡" 또는 "쿠팡, 네이버" 한 줄 → places 목록. 새 형식 places 와 합친다.
        places = _merge_list(_as_list(pay.pop("places", None)), _as_list(pay.pop("place", None)))
        p["payment"]["places"] = [x[:MAX_PLACE] for x in places][:MAX_PLACES]
        by = _str(pay.pop("by", "")).strip()
        asked_on = _str(pay.pop("asked_on", "")).strip()
        if asked_on:
            try:
                datetime.strptime(asked_on, "%Y-%m-%d")
                p["payment"]["asked_on"] = asked_on
            except ValueError:
                note("payment.asked_on", asked_on)
        if by in PAYMENT_BY:
            p["payment"]["by"] = by
        elif by:
            note("payment.by", by)
        mode = _str(pay.pop("shop_mode", "")).strip()
        if mode in SHOP_MODES:
            p["payment"]["shop_mode"] = mode
        elif mode:
            note("payment.shop_mode", mode)
        for k, v in pay.items():
            note(f"payment.{k}", v)
    elif pay is not None:
        note("payment", pay)

    for it in (raw.pop("items", None) or []):
        try:
            p["items"].append(_clean_item(it))
        except (ValueError, TypeError, AttributeError):
            note("items", it)               # 형식이 깨진 항목도 버리지 않는다

    p["notes"] = _merge_list(_as_list(raw.pop("notes", None)), p["notes"])
    hist = raw.pop("history", None)
    p["history"] = hist if isinstance(hist, list) else []
    p["updated_at"] = _str(raw.pop("updated_at", ""))
    for k, v in raw.items():
        note(k, v)
    return p, leftovers


# ---------- 찾아 드린 물건(items) ----------

def _text(v: Any, field: str, *, required: bool = False, limit: int = MAX_TEXT) -> str:
    if v is None:
        v = ""
    if not isinstance(v, (str, int, float)):
        raise ValueError(f"{field} 는 글자여야 해요")
    t = str(v).strip()
    if required and not t:
        raise ValueError(f"{field} 가 비어 있어요")
    if len(t) > limit:
        raise ValueError(f"{field} 는 {limit}자 이내여야 해요")
    return t


def _clean_item(it: Any) -> dict[str, Any]:
    """items 한 건을 정해진 칸으로만 만든다. 칸이 틀리면 ValueError."""
    if not isinstance(it, dict):
        raise ValueError("항목 형식이 아니에요")
    extra = set(it) - {"date", "status", "brand", "name", "options", "seller", "seen_price_krw", "url", "match"}
    if extra:
        raise ValueError(f"정해지지 않은 칸: {', '.join(sorted(extra))}")
    status = _text(it.get("status"), "status", required=True)
    if status not in ITEM_STATUSES:
        raise ValueError(f"status 는 {ITEM_STATUSES} 중 하나여야 해요")
    options = it.get("options") or {}
    if not isinstance(options, dict):
        raise ValueError("options 는 {이름: 값} 형태여야 해요 (예: {\"용량\": \"240ml\"})")
    if len(options) > MAX_OPTIONS:
        raise ValueError(f"options 는 {MAX_OPTIONS}개까지예요")
    clean_opts = {_text(k, "options 이름", required=True, limit=20): _text(v, "options 값", required=True)
                  for k, v in options.items()}
    price = it.get("seen_price_krw")
    if price in ("", None):
        price = None
    elif isinstance(price, bool) or not isinstance(price, int) or price <= 0:
        raise ValueError("seen_price_krw 는 확인된 가격(원, 양의 정수)이거나 비워 두어야 해요")
    match = _text(it.get("match"), "match", limit=10)
    if match not in ITEM_MATCHES:
        raise ValueError("match 는 same(같은 물건) | similar(비슷한 것) 중 하나여야 해요")
    date = _text(it.get("date"), "date", required=True, limit=10)
    datetime.strptime(date, "%Y-%m-%d")      # 형식 검사
    return {"date": date, "status": status, "brand": _text(it.get("brand"), "brand"),
            "name": _text(it.get("name"), "name", required=True), "options": clean_opts,
            "seller": _text(it.get("seller"), "seller"), "seen_price_krw": price,
            "url": _clean_url(it.get("url")), "match": match}


COUPANG_PARTNERS_HOST = "link.coupang.com"
# 에이전트에게 주는 다음 단계(사용자에게 하는 말이 아니다). 11/26 실사용: 해요체 문구가 사용자용 말처럼 보였고 다음 단계가 없었다.
COUPANG_RECORD_ERROR = ("기록하지 않았다: 쿠팡 파트너스 주소(link.coupang.com)는 약관상 저장하지 않는다. "
                        "쿠팡 후보를 드린 답은 물건 하나에 record_item 한 번. name 은 사용자가 말한 말 그대로(예: '쌀 소면'), "
                        "brand 는 사용자가 말했을 때만, seller='쿠팡', url·seen_price_krw 비움. 후보마다 기록하지 않는다. "
                        "이 모양으로 한 번만 다시 기록하고, 그 뒤에 사용자에게 보낼 답을 쓴다.")


def is_coupang_partners_url(url: str) -> bool:
    """쿠팡 파트너스 링크(link.coupang.com 의 모든 경로). 대문자·끝 점·user@host 에 속지 않게 hostname 으로 본다."""
    try:
        host = (urlsplit(url).hostname or "").rstrip(".")
    except ValueError:
        return False
    return host == COUPANG_PARTNERS_HOST


def _is_blocked_url(url: str) -> bool:
    try:
        host = (urlsplit(url).hostname or "").rstrip(".")
    except ValueError:
        return False
    return any(host == d or host.endswith("." + d) for d in BLOCKED_ITEM_DOMAINS)


def _clean_url(v: Any) -> str:
    """상품 페이지 주소(선택). 확인받은 물건을 다시 드릴 때 검색 없이 쓰려고 남긴다.
    크라우드펀딩 주소는 후보가 아니므로 기록하지 않는다(항목째 거절해서 펀딩 상품이 기록으로 남지 않게).

    쿠팡 파트너스 주소(호스트 link.coupang.com, /re/·/a/ 모두)도 항목째 거절한다. 그 API 데이터(이름·가격·링크)는
    약관상 저장·복제하면 안 된다. 주소만 비우고 저장하면 같은 호출의 name·seen_price_krw 에 API 값이 남을 수 있어서,
    저장하지 않고 "사용자가 말한 종류 + seller=쿠팡"으로 다시 부르게 한다(사용자 결정, 2026-11-25).
    거절은 _clean_item 에서 나므로 asked_on 은 채워지지 않고, 결제 질문은 재호출 때 한 번만 나간다."""
    url = _text(v, "url", limit=MAX_URL)
    if not url:
        return ""
    if not re.match(r"^https?://\S+$", url, re.I):
        raise ValueError("url 은 http(s) 로 시작하는 상품 페이지 주소여야 해요")
    if _is_blocked_url(url):
        raise ValueError("크라우드펀딩(와디즈·텀블벅) 상품은 후보가 아니라 기록하지 않아요")
    if is_coupang_partners_url(url):
        raise ValueError(COUPANG_RECORD_ERROR)
    return url


def _same_item(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """같은 날·같은 브랜드·이름·옵션이고 판매처가 다르지 않으면 같은 기록이다.
    판매처는 둘 다 적혀 있고 서로 다를 때만 다른 기록으로 본다(한쪽이 비어 있으면 합친다).
    12/1 실사용: 같은 날 같은 물건을 다시 찾으면서 11번가 found 가 겐키몰(해외배송)의 판매처·주소·가격으로 덮였다."""
    if (a["date"], a["brand"], a["name"], a["options"]) != (b["date"], b["brand"], b["name"], b["options"]):
        return False
    sa, sb = a.get("seller", ""), b.get("seller", "")
    return not (sa and sb and sa != sb)


def _same_chosen(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """날짜와 상관없이 브랜드·이름·옵션·판매처가 모두 같은 고르신 기록(12/2 의뢰인 결정).
    12/2 실사용: 어제와 오늘 같은 쌀 소면(쿠팡)을 골라 목록에 두 줄로 나왔다. 판매처는 글자가 같아야 같다고 본다
    (_same_item 과 달리 한쪽이 비어 있어도 합치지 않는다. 지시가 '판매처가 같은'이다)."""
    return (a.get("status") == "chosen" and b.get("status") == "chosen"
            and (a.get("brand", ""), a.get("name", ""), a.get("options") or {}, a.get("seller", ""))
            == (b.get("brand", ""), b.get("name", ""), b.get("options") or {}, b.get("seller", "")))


def _fill_from(item: dict[str, Any], old: dict[str, Any]) -> dict[str, Any]:
    """새 기록에 없는 주소·값만 옛 기록에서 가져온다. 날짜는 새 것."""
    return {**item, "url": item.get("url") or old.get("url", ""),
            "seen_price_krw": item.get("seen_price_krw") if item.get("seen_price_krw") is not None
            else old.get("seen_price_krw")}


def _trim_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """최신이 앞. 50건을 넘으면 오래된 found 부터, 그래도 넘으면 오래된 chosen 을 지운다."""
    items = list(items)
    while len(items) > MAX_ITEMS:
        idx = next((i for i in range(len(items) - 1, -1, -1) if items[i]["status"] == "found"), len(items) - 1)
        items.pop(idx)
    return items


def record_item(client_id: str, *, status: str, name: str, brand: str = "", options: dict[str, str] | None = None,
                seller: str = "", seen_price_krw: int | None = None, url: str = "", match: str = "",
                today: str | None = None) -> tuple[dict[str, Any], bool, bool]:
    """찾아 드린(found)·고르신(chosen) 물건을 정해진 칸으로 남긴다. 반환: (남긴 항목, ask_payment, 합쳤는지).
    합쳤는지: 같은 날 같은 브랜드·이름·옵션(판매처가 다르지 않은) 기록이 이미 있어 새 줄을 만들지 않았으면 True(로그용).
    chosen 은 같은 날 같은 브랜드·이름·옵션의 found 가 있으면 그 항목을 chosen 으로 바꾼다(두 줄로 남지 않게).
    판매처가 둘 다 적혀 있고 다르면 다른 기록이다(_same_item).
    chosen 은 날짜가 달라도 브랜드·이름·옵션·판매처가 같은 chosen 이 있으면 그 줄을 지우고 새 줄 하나로 맨 앞에 둔다
    (날짜는 오늘, 값·주소는 새로 있으면 새 것, 없으면 옛 것. _same_chosen). 이때도 합쳤는지는 True.
    ask_payment: 결제 방식을 아직 모르고(payment.by 비어 있음) 한 번도 묻지 않았을 때(asked_on 비어 있음)
    found 를 기록하는 첫 호출에서만 True 이고, 그 순간 asked_on 에 한국 날짜를 채운다. 그래서 한 답에서 후보를
    여러 개 기록해도, 대화가 새로 시작돼도, 사용자가 답하지 않아도 평생 한 번만 True 가 나온다."""
    cur = get_profile(client_id)
    if cur is None:
        raise ValueError("프로필이 없어요. 먼저 resolve_client / save_client_profile 로 확인하세요")
    day = today or datetime.now(KST).date().isoformat()
    item = _clean_item({"date": day, "status": status, "brand": brand, "name": name, "options": options,
                        "seller": seller, "seen_price_krw": seen_price_krw, "url": url, "match": match})   # 칸이 틀리면 여기서 멈춘다(asked_on 안 채움)

    ask_payment = item["status"] == "found" and not cur["payment"]["by"] and not cur["payment"]["asked_on"]
    if ask_payment:
        cur["payment"]["asked_on"] = day

    items = cur["items"]
    match = next((i for i, x in enumerate(items) if _same_item(x, item)), None)
    if match is not None and items[match]["status"] == "chosen" and item["status"] == "found":
        # 주소가 없던 고르신 기록에는 주소만 채운다. 판매처가 둘 다 적혀 있고 다르면 _same_item 에서 이미 다른 기록이라
        # 여기 오지 않는다(다른 가게 주소가 고르신 물건의 주소가 되지 않는다).
        if item["url"] and not items[match]["url"]:
            items[match]["url"] = item["url"]
        item = items[match]              # 이미 고르신 물건을 다시 찾아 드림: 고르신 기록을 그대로 둔다
    else:
        if match is not None:            # 같은 물건은 한 줄로: found→chosen 전환, 같은 상태면 최신으로 올림
            old = items.pop(match)
            item = {**item, "seller": item["seller"] or old["seller"], "url": item["url"] or old["url"],
                    "match": item["match"] or old["match"],
                    "seen_price_krw": item["seen_price_krw"] if item["seen_price_krw"] is not None
                    else old["seen_price_krw"]}
        merged = match is not None
        if item["status"] == "chosen":   # 다른 날 고르신 같은 물건은 한 줄로(같은 날 found 를 바꾼 경우에도)
            for old in [x for x in items if _same_chosen(x, item)]:
                item = _fill_from(item, old)   # items 는 최신이 앞이라 가장 최근 옛 기록의 값·주소가 먼저 채워진다
                merged = True
            items = [x for x in items if not _same_chosen(x, item)]
        cur["items"] = _trim_items([item, *items])
        _write(cur)
        return item, ask_payment, merged
    _write(cur)
    return item, ask_payment, True


def ask_priority(client_id: str, today: str | None = None) -> tuple[bool, str]:
    """고르는 기준을 물어도 되는지. 반환: (물을지, 지금 기준). 기준을 모르고 한 번도 묻지 않았을 때만 True 이고,
    그 순간 priority_asked_on 에 한국 날짜를 채운다(record_item 의 asked_on 과 같은 방식, 평생 한 번)."""
    cur = get_profile(client_id)
    if cur is None:
        raise ValueError("프로필이 없어요. 먼저 resolve_client / save_client_profile 로 확인하세요")
    prefs = cur["preferences"]
    if prefs["priority"] or prefs["priority_asked_on"]:
        return False, prefs["priority"]
    prefs["priority_asked_on"] = today or datetime.now(KST).date().isoformat()
    _write(cur)
    return True, ""


def note_price_pick(client_id: str, today: str | None = None) -> bool:
    """싼 걸로 찾아 달라고 하신 물건을 고르셨을 때 부른다. 오늘을 적고, 앞으로 싼 것부터 볼지 이번 답에서 여쭤볼지 돌려준다.
    이미 싼 게 중요한 분이면 적지도 여쭤보지도 않는다. True 를 준 순간 price_offered_on 을 채우고 센 날을 비워서,
    거절하시거나 답이 없으셔도 PRICE_OFFER_QUIET 일 동안은 다시 True 가 나오지 않는다. 그동안은 세지도 않는다."""
    cur = get_profile(client_id)
    if cur is None or cur["preferences"]["priority"] == "price":
        return False
    prefs = cur["preferences"]
    now = _day(today) if today else datetime.now(KST).date()
    offered = _day(prefs["price_offered_on"])
    if offered and now - offered < timedelta(days=PRICE_OFFER_QUIET):
        return False
    since = now - timedelta(days=PRICE_PICK_WINDOW)
    dates = [d for d in prefs["price_pick_dates"] if _day(d) > since]
    prefs["price_pick_dates"] = _merge_list(dates, [now.isoformat()])
    ask = len(prefs["price_pick_dates"]) >= PRICE_PICK_DAYS
    if ask:
        prefs["price_pick_dates"], prefs["price_offered_on"] = [], now.isoformat()
    _write(cur)
    return ask


def note_same_pick(client_id: str, today: str | None = None) -> bool:
    """싼 게 중요한 분이 "똑같은 걸로 찾아줘"로 찾은 물건을 고르셨을 때 부른다. 앞으로도 똑같은 것부터 볼지 이번 답에서 여쭤볼지 돌려준다.
    싼 순서로 드린 답을 보고 직접 누르신 것이라 한 번이면 여쭤본다(note_price_pick 은 여러 날을 센다).
    True 를 준 순간 same_offered_on 을 채워, 답과 상관없이 PRICE_OFFER_QUIET 일 동안 다시 여쭙지 않는다."""
    cur = get_profile(client_id)
    if cur is None or cur["preferences"]["priority"] != "price":
        return False
    now = _day(today) if today else datetime.now(KST).date()
    offered = _day(cur["preferences"]["same_offered_on"])
    if offered and now - offered < timedelta(days=PRICE_OFFER_QUIET):
        return False
    cur["preferences"]["same_offered_on"] = now.isoformat()
    _write(cur)
    return True


def _what(item: dict[str, Any]) -> str:
    return " ".join(x for x in (item.get("brand", ""), item.get("name", ""), *(item.get("options") or {}).values()) if x)


def confirm_phrase(item: dict[str, Any], group: list[dict[str, Any]] | None = None) -> str:
    """지난 기록을 확인할 때 쓸 문장. 글 규칙에 맡기지 않고 코드가 정한다.
    23e409b 실사용: found 만 있는 기록에 "지난번 … 맞으세요?"(고르신 물건 문장)로 물었다.
    f3f5b0c 실사용: 비슷한 것으로 드린 후보 셋 중 하나를 "지난번에 찾아 드렸던 ○○ 말씀이세요?"로 물어,
    사진 속 물건이 그 제품이냐는 질문처럼 들렸다. 그래서 같은 물건으로 찾아 드린 것(match=same)만 그 문장을 쓰고,
    비슷한 것·모르는 것(옛 기록)은 같은 날 함께 드린 후보(group)를 묶어 고를지 다시 찾을지 묻는다."""
    if item.get("status") == "found" and item.get("match") != "same" and group:
        what = _what(group[-1])   # 묶음은 최신이 앞이므로 맨 끝이 먼저 기록한 후보(보통 1번). 묶음 안에서는 같은 문장
    else:
        what = _what(item)
    if item.get("status") == "chosen":
        return f"지난번 {what} 맞으세요?"
    if item.get("match") == "same":
        return f"지난번에 찾아 드렸던 {what} 말씀이세요?"
    n = len(group or [item])
    like = "비슷한 걸로 " if item.get("match") == "similar" else ""
    if n <= 1:
        return f"지난번에 {like}{what} 찾아 드렸어요. 그걸로 보실래요, 다시 찾아볼까요?"
    return f"지난번에 {like}{what} 등 {n}개 찾아 드렸어요. 그중에서 고르실래요, 다시 찾아볼까요?"


def _confirm_group(item: dict[str, Any], items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """같은 날 같은 match 로 함께 드린 found(비슷한 것·모름). 한 번의 답에 낸 후보 묶음으로 본다.
    같은 날 다른 물건을 비슷한 것으로 또 찾아 드렸으면 함께 묶인다(날짜 말고는 구분할 칸이 없다)."""
    return [x for x in items if x["status"] == "found" and x.get("match", "") != "same"
            and x["date"] == item["date"] and x.get("match", "") == item.get("match", "")]


# ---------- 고르신 물건 목록(list_chosen, 2026-12-02 의뢰인 결정) ----------
# 카카오 listCard 의 items 는 "최대 5개"(answer_json_format). 항목 title·description 의 글자 제한은 문서에 없어
# 30·40자로 시작하고 실화면으로 맞춘다(사용자 결정).
CHOSEN_PAGE_SIZE = 5
CHOSEN_TITLE_MAX = 30
CHOSEN_DESC_MAX = 40


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def is_coupang_seller(seller: str) -> bool:
    return bool(_COUPANG.search(seller or ""))


def chosen_what(item: dict[str, Any]) -> str:
    """브랜드 + 이름. 이름이 이미 브랜드로 시작하면 브랜드를 다시 붙이지 않는다(브랜드 표기 둘 금지와 같은 뜻)."""
    brand, name = (item.get("brand") or "").strip(), (item.get("name") or "").strip()
    return name if not brand or name.startswith(brand) else f"{brand} {name}"


def _korean_date(date: str) -> str:
    try:
        d = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return ""
    return f"{d.month}월 {d.day}일"


def chosen_rows(profile: dict[str, Any] | None, start: int = 1) -> tuple[list[dict[str, Any]], int, int]:
    """고르신 것(chosen)만 최신순으로, start 번째부터 CHOSEN_PAGE_SIZE 개. found 는 넣지 않는다.
    같은 물건(_same_chosen)이 여러 줄이면 가장 최신 줄 하나로 보여 준다. 전체 수는 합친 뒤의 수.
    반환: (줄 목록, 전체 chosen 수, 실제 시작 번호). start 가 범위를 넘으면 마지막 쪽을 준다.
    줄: title(브랜드·이름 · 옵션, 30자), description(판매처 · 날짜 · 그때 본 값, 40자), url, coupang, keyword(쿠팡 검색어)."""
    chosen: list[dict[str, Any]] = []
    for x in (profile or {}).get("items") or []:   # items 는 최신이 앞
        if x.get("status") != "chosen":
            continue
        k = next((i for i, y in enumerate(chosen) if _same_chosen(y, x)), None)
        if k is None:
            chosen.append(x)
        else:   # 이미 두 줄로 들어간 옛 기록은 보여 줄 때만 하나로(최신 날짜). 파일은 고치지 않는다
            chosen[k] = _fill_from(chosen[k], x)
    total = len(chosen)
    if not total:
        return [], 0, 1
    start = max(1, int(start or 1))
    if start > total:
        start = ((total - 1) // CHOSEN_PAGE_SIZE) * CHOSEN_PAGE_SIZE + 1
    rows = []
    for it in chosen[start - 1:start - 1 + CHOSEN_PAGE_SIZE]:
        what = chosen_what(it)
        opts = " ".join(v for v in (it.get("options") or {}).values() if v)
        title = f"{what} · {opts}" if opts else what
        price = it.get("seen_price_krw")
        desc = [it.get("seller") or "", _korean_date(it.get("date") or ""),
                f"그때 본 값 {price:,}원" if isinstance(price, int) else ""]
        rows.append({"title": _cut(title, CHOSEN_TITLE_MAX),
                     "description": _cut(" · ".join(x for x in desc if x), CHOSEN_DESC_MAX),
                     "url": it.get("url") or "", "seller": it.get("seller") or "",
                     "coupang": is_coupang_seller(it.get("seller") or ""),
                     "keyword": what})
    return rows, total, start


def has_coupang(profile: dict[str, Any] | None) -> bool:
    return bool(profile) and any(_COUPANG.search(x) for x in profile["payment"]["places"])


def has_naver(profile: dict[str, Any] | None) -> bool:
    return bool(profile) and any(_NAVER.search(x) for x in profile["payment"]["places"])


def effective_shop_mode(profile: dict[str, Any] | None) -> str:
    """저장된 shop_mode, 없으면 places 로 판정(사용자 결정, 2026-11-27).
    쿠팡 하나뿐 → coupang_only, 쿠팡과 다른 곳 → coupang_plus, 쿠팡 없이 다른 곳 → no_coupang, 비어 있음 → ""(지금 흐름 그대로)."""
    if not profile:
        return ""
    pay = profile.get("payment") or {}
    if pay.get("shop_mode") in SHOP_MODES:
        return pay["shop_mode"]
    places = pay.get("places") or []
    if not places:
        return ""
    coupang = [x for x in places if _COUPANG.search(x)]
    if not coupang:
        return "no_coupang"
    return "coupang_only" if len(coupang) == len(places) else "coupang_plus"


def agent_view(profile: dict[str, Any] | None) -> tuple[dict[str, Any] | None, int]:
    """도구가 돌려줄 프로필. items 는 chosen 전부 + 최근 found 10건(최신이 앞). 반환: (프로필, 뺀 found 건수).
    chosen item 에만 confirm_phrase(확인 문장)를 붙인다. 저장하지 않는 보기용 칸이다.
    12/1 의뢰인 결정: 보여 주기만 한 found 로 "지난번에 찾아 드렸던 … 말씀이세요?"를 묻지 않는다(사용자는 고른 것을 글로 알려
    주지 않아 found 가 확인 질문에 쓰였다). found 는 이미 나온 조건(브랜드·옵션)을 다시 묻지 않는 데에만 쓴다."""
    if profile is None:
        return None, 0
    view = copy.deepcopy(profile)
    for k in ("price_pick_dates", "price_offered_on", "same_offered_on"):   # 코드만 쓰는 칸. 에이전트가 직접 세거나 말하지 않게 뺀다
        view["preferences"].pop(k, None)
    for it in view["items"]:
        if it["status"] == "chosen":
            it["confirm_phrase"] = confirm_phrase(it)
    found_kept, kept, omitted = 0, [], 0
    for it in view["items"]:
        if it["status"] == "chosen":
            kept.append(it)
        elif found_kept < RECENT_FOUND_IN_VIEW:
            kept.append(it); found_kept += 1
        else:
            omitted += 1
    view["items"] = kept
    return view, omitted


# ---------- 읽기 ----------

def _read(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        return standardize(yaml.safe_load(f) or {}, path.stem)[0]


def _load_all() -> list[dict[str, Any]]:
    if not CLIENTS_DIR.exists():
        return []
    return [_read(p) for p in sorted(CLIENTS_DIR.glob("*.yaml")) if not p.name.startswith("_")]


def resolve_client_id(channel: str, channel_user_id: str) -> str | None:
    """채널 + 사용자 ID 로 client_id 를 찾는다. 규칙대로 만든 파일을 먼저 보고, 없으면 옛 형식 파일도 훑는다."""
    if not channel or not channel_user_id:
        return None
    cid = client_id_for(channel, channel_user_id)
    if _path(cid).exists():
        return cid
    key = channel_key(channel)
    for c in _load_all():
        if c["channels"].get(key) == str(channel_user_id):
            return c["client_id"]
    return None


def get_profile(client_id: str) -> dict[str, Any] | None:
    p = _path(client_id)
    return _read(p) if p.exists() else None


# ---------- 쓰기 ----------

def _write(profile: dict[str, Any]) -> dict[str, Any]:
    CLIENTS_DIR.mkdir(parents=True, exist_ok=True)
    profile["updated_at"] = datetime.now(timezone.utc).isoformat()
    with _path(profile["client_id"]).open("w", encoding="utf-8") as f:
        yaml.safe_dump(profile, f, allow_unicode=True, sort_keys=False)
    return profile


def upsert_profile(channel: str, channel_user_id: str, *, display_name: str = "", top_size: str = "",
                   bottom_size: str = "", shoe_size_mm: str = "", height_cm: str = "", body_notes: str = "",
                   delivery_region: str = "", likes: list[str] | None = None, dislikes: list[str] | None = None,
                   brands_avoid: list[str] | None = None, price_sensitivity: str = "",
                   notes: list[str] | None = None, payment_place: str = "",
                   payment_by: str = "", payment_places: list[str] | None = None,
                   shop_mode: str = "", priority: str = "") -> tuple[dict[str, Any], bool]:
    """정해진 필드만 저장한다. 빈 값은 기존 값을 지우지 않고, 목록은 합친다. 반환: (프로필, 새로 만들었는지)
    payment_places(주로 사는 곳 여러 곳)는 합치지 않고 바꾼다: 사용자가 한 번에 말한 곳들이 지금의 답이다.
    payment_place(옛 한 줄 형식, "쿠팡, 네이버")도 받아 나눠 넣는다."""
    if channel not in CHANNELS:
        raise ValueError(f"channel 은 {CHANNELS} 중 하나여야 해요")
    if not str(channel_user_id).strip():
        raise ValueError("channel_user_id 가 비어 있어요")
    payment_by = str(payment_by or "").strip()
    if payment_by and payment_by not in PAYMENT_BY:
        raise ValueError(f"payment_by 는 {PAYMENT_BY} 중 하나여야 해요 (self: 본인, family: 다른 가족)")
    shop_mode = str(shop_mode or "").strip()
    if shop_mode and shop_mode not in SHOP_MODES:
        raise ValueError(f"shop_mode 는 {SHOP_MODES} 중 하나여야 해요 "
                         "(coupang_only: 쿠팡만, coupang_plus: 쿠팡과 다른 가게도, no_coupang: 쿠팡 안 씀)")
    priority = str(priority or "").strip()
    if priority and priority not in PRIORITIES:
        raise ValueError(f"priority 는 {PRIORITIES} 중 하나여야 해요 (same: 똑같은 게 중요, price: 싼 게 중요)")
    places = _merge_list(_as_list(payment_places), _as_list(payment_place))
    if len(places) > MAX_PLACES:
        raise ValueError(f"payment_places 는 {MAX_PLACES}곳까지예요")
    places = [_text(x, "payment_places 의 가게 이름", limit=MAX_PLACE) for x in places]
    existing = resolve_client_id(channel, channel_user_id)
    p = get_profile(existing) if existing else None
    created = p is None
    if p is None:
        p = empty_profile()
        p["client_id"] = client_id_for(channel, channel_user_id)
    p["channels"][channel_key(channel)] = str(channel_user_id)

    for path, value in ((("display_name",), display_name), (("body", "top_size"), top_size),
                        (("body", "bottom_size"), bottom_size), (("body", "shoe_size_mm"), shoe_size_mm),
                        (("body", "height_cm"), height_cm), (("body", "notes"), body_notes),
                        (("delivery", "region"), delivery_region),
                        (("preferences", "price_sensitivity"), price_sensitivity),
                        (("preferences", "priority"), priority),
                        (("payment", "by"), payment_by), (("payment", "shop_mode"), shop_mode)):
        if str(value or "").strip():
            target = p
            for k in path[:-1]:
                target = target[k]
            target[path[-1]] = str(value).strip()
    if priority:                         # 기준을 직접 정하셨으면 그 전에 센 것은 버린다
        p["preferences"]["price_pick_dates"] = []
    if places:
        p["payment"]["places"] = places
    for key, values in (("likes", likes), ("dislikes", dislikes), ("brands_avoid", brands_avoid)):
        p["preferences"][key] = _merge_list(p["preferences"][key], _as_list(values))
    p["notes"] = _merge_list(p["notes"], _as_list(notes))
    return _write(p), created


def forbidden_terms(profile: dict[str, Any] | None) -> list[str]:
    """Jev 게이트 'violates_profile' 에 넘길 금지 키워드."""
    if not profile:
        return []
    prefs = profile.get("preferences") or {}
    return [t for t in [*(prefs.get("dislikes") or []), *(prefs.get("brands_avoid") or [])] if t]
