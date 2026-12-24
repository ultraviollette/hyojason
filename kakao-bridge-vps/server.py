"""효자손 카카오 브릿지 (VPS 상시 프로세스판)

kakao-bridge/src/index.ts (Cloudflare Worker) 의 동작을 그대로 옮긴 것.
Worker 의 waitUntil 30초 제한 때문에 Hermes 응답이 길면 콜백이 취소돼서,
같은 다리를 VPS 에서 상시 프로세스로 돌린다.

흐름
 1. 카카오가 POST /kakao/skill 로 사용자 발화(+사진)를 보낸다. 스킬 서버는 5초 안에 응답해야 한다.
 2. 즉시 { useCallback: true } 로 답한다. 이어서 온 메시지는 잠깐 기다렸다 합치고(처리 중에 온 것은 다음 한 번으로),
    백그라운드 asyncio 태스크에서 Hermes 에게 한 번 묻는다 ("메시지 합치기" 참고).
 3. Hermes 답을 마지막 메시지의 userRequest.callbackUrl 로 POST 한다 (유효 5분, 1회). 합쳐진 앞 메시지의 콜백은 짧은 안내로 닫는다.

로그는 요청당 한 줄(시각, 경로, 결과, 소요 시간). 시크릿·API 키·사용자 발화·사용자 ID·callbackUrl 은 남기지 않는다.
uvicorn access log 는 쿼리스트링(?secret=...)을 찍으므로 끈다.

실행: uv run --project <dir> python server.py   (127.0.0.1:$PORT 에만 바인딩)
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
import string
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

log = logging.getLogger("hyojason.bridge")

# 카카오 관리자센터 블록의 Callback 설정 "응답대기 메시지"와 같은 문구로 맞춘다 (둘 중 어느 쪽이 보이는지 문서에 없음).
# 12/4: "길면 2~3분" → "1분쯤"(의뢰인 결정). 관리자센터의 응답대기 메시지도 같이 바꿔야 같아진다.
QUICK_ACK = "가게 몇 군데 돌아보고 올게요. 1분쯤 걸려요.\n여쭤볼 게 있으면 먼저 물어볼게요. 다른 일 보고 계세요 🐾"
# 정해진 말에는 다른 즉시 응답을 쓴다(12/2 의뢰인 결정). 글자가 정확히 같을 때만(앞뒤 공백 무시), 사진이 있으면 QUICK_ACK.
# "새로 찾아줘"·"다른 걸로 찾아줘"와 그 밖의 말은 다시 찾으므로 QUICK_ACK 그대로.
ACK_CHOSEN_LIST = "고르신 물건 모아 올게요."   # "내가 고른 물건", "고른 물건 N번부터"
ACK_SHORT = "네, 잠시만요."                     # 바로가기로 오는 나머지 말(기록·저장·확인)
_ACK_CHOSEN_MORE = re.compile(r"^고른 물건 \d+번부터$")
_ACK_CHOOSE = re.compile(r"^\d+번으로 할게요$")
NO_CALLBACK_MSG = "지금은 답이 늦어지고 있어요. 블록에 Callback API 설정을 켜 주세요."
FAIL_MSG = "죄송해요, 지금은 찾기가 어려워요. 잠시 뒤에 다시 말씀해 주세요."
EMPTY_MSG = "답을 만들지 못했어요. 다시 한 번 말씀해 주세요."
BAD_REQUEST_MSG = "요청을 읽지 못했어요. 다시 보내 주세요."

SYNC_TIMEOUT_S = 4.5      # 콜백 없을 때 (Worker 와 동일)
HERMES_TIMEOUT_S = 240    # 콜백 경로 (Worker 와 동일)
CALLBACK_TIMEOUT_S = 10   # callbackUrl POST (Worker 는 타임아웃 없음)


@dataclass(frozen=True)
class Settings:
    hermes_api_url: str = "http://127.0.0.1:8642"
    hermes_api_key: str = ""
    kakao_bot_secret: str = ""
    hermes_model: str = ""
    port: int = 8700
    # 이어서 온 메시지를 합치는 대기 시간(초). 마지막 메시지에서 wait_more_s, 첫 메시지에서 최대 wait_max_*.
    # 사진만 온 경우는 길게 기다린다. 23e409b 실사용: 사진 뒤 글이 6초·9초·11초 뒤에 온 일이 세 번 있었고,
    # 그때마다 사진 턴을 45초쯤 돌린 뒤 버렸다(질문형 답 보내지 않기). 글로 시작한 경우는 그대로 4초/10초.
    wait_first_text_s: float = 4.0
    wait_first_photo_s: float = 12.0
    wait_more_s: float = 4.0
    wait_max_text_s: float = 10.0
    wait_max_photo_s: float = 15.0
    # 이 파일이 있으면 사진 메시지 utterance 의 "형태"만 로그에 남긴다(기본 꺼짐). 내용·주소·ID 는 남기지 않는다.
    utterance_shape_flag: str = "~/.config/hyojason/debug-utterance-shape"
    # 이 파일이 있으면 Hermes 응답의 "모양"(항목 수·종류·글 길이·한글 비율)만 로그에 남긴다(기본 꺼짐). 글 내용은 남기지 않는다.
    hermes_shape_flag: str = "~/.config/hyojason/debug-hermes-shape"

    @classmethod
    def from_env(cls, env: dict[str, str] | os._Environ = os.environ) -> "Settings":
        return cls(
            hermes_api_url=env.get("HERMES_API_URL") or cls.hermes_api_url,
            hermes_api_key=env.get("HERMES_API_KEY", ""),
            kakao_bot_secret=env.get("KAKAO_BOT_SECRET", ""),
            hermes_model=env.get("HERMES_MODEL", ""),
            port=int(env.get("PORT") or cls.port),
        )


# ---------- Hermes ----------

async def ask_hermes(s: Settings, client: httpx.AsyncClient, kakao_user_id: str, text: str,
                     image_urls: list[str], conversation: str) -> str:
    """Hermes Agent 의 OpenAI 호환 API (/v1/responses) 호출. payload 는 Worker 와 동일."""
    prefix = f"[channel=kakao user_id={kakao_user_id}]"
    content: list[dict[str, str]] = [
        {"type": "input_text", "text": f"{prefix}\n{text}" if text else f"{prefix}\n(사진만 보냄)"}
    ]
    content += [{"type": "input_image", "image_url": u} for u in image_urls]

    payload: dict[str, Any] = {
        "input": [{"role": "user", "content": content}],
        "conversation": conversation,
        "metadata": {"channel": "kakao", "channel_user_id": kakao_user_id},
    }
    if s.hermes_model:
        payload["model"] = s.hermes_model

    r = await client.post(
        f"{s.hermes_api_url.rstrip('/')}/v1/responses",
        json=payload,
        headers={"authorization": f"Bearer {s.hermes_api_key}"},
    )
    if not r.is_success:
        raise RuntimeError(f"hermes {r.status_code}")
    data = r.json()
    if Path(s.hermes_shape_flag).expanduser().exists():
        log.info(hermes_shape_line(data))
    reply, english = strip_english_talk(extract_text(data))
    reply, removed = strip_self_talk(reply)
    if removed or english:           # 문장 내용은 남기지 않는다
        log.info("path=self_talk removed=%d english=%d", removed, english)
    return reply or EMPTY_MSG


# ---------- Hermes 응답 모양 로그 (디버그, 기본 꺼짐) ----------
# 11/26 실사용: 상품 답 대신 영어 마무리 글("I apologize … The user has already received …")만 나갔다. 한 턴에 assistant 글이
# 여러 개일 때 앞 글이 응답(output_text / output[])에 들어 있는지 Hermes 문서로 확인하지 못했다. 모양만 보고 판단하려고 둔다.
_HANGUL = re.compile(r"[가-힣ㄱ-ㅣ]")
_LATIN = re.compile(r"[A-Za-z]")
_URL_ANY = re.compile(r"https?://\S+", re.I)


def hangul_ratio(text: str) -> tuple[int, int]:
    """주소를 뺀 글에서 (한글 수, 한글+영문 수). 숫자·기호·공백은 세지 않는다."""
    t = _URL_ANY.sub(" ", text or "")
    h, a = len(_HANGUL.findall(t)), len(_LATIN.findall(t))
    return h, h + a


def _part_shape(text: str) -> str:
    h, total = hangul_ratio(text)
    return f"{len(text)}:{round(100 * h / total) if total else 0}"


def hermes_shape_line(data: Any) -> str:
    """Hermes 응답의 모양: output_text 유무·길이·한글 %, output 항목 수와 종류, 항목별 글 조각(길이:한글 %). 글 내용은 없다.
    예: path=hermes_shape output_text=1 output_text_shape=412:88 items=3 types=message,function_call,message
        parts=0:412:88|2:180:3"""
    if not isinstance(data, dict):
        return "path=hermes_shape not_object=1"
    ot = data.get("output_text")
    out = data.get("output") if isinstance(data.get("output"), list) else []
    types, parts = [], []
    for i, item in enumerate(out):
        if not isinstance(item, dict):
            types.append("x")
            continue
        types.append(re.sub(r"[^\w.-]", "", str(item.get("type", "?")))[:30] or "?")
        content = item.get("content") if isinstance(item.get("content"), list) else []
        for p in content:
            if isinstance(p, dict) and isinstance(p.get("text"), str):
                parts.append(f"{i}:{_part_shape(p['text'])}")
    return ("path=hermes_shape output_text=%d output_text_shape=%s items=%d types=%s parts=%s"
            % (1 if isinstance(ot, str) else 0, _part_shape(ot) if isinstance(ot, str) else "-", len(out),
               ",".join(types) or "-", "|".join(parts) or "-"))


# ---------- 사용자용이 아닌 답 막기 ----------
# 11/26 실사용: 도구 호출 뒤 에이전트가 영어로 쓴 작업 보고가 그대로 카카오에 나갔다. 그런 글은 보내지 않고 FAIL_MSG 를 보낸다.
# 효자손 답은 항상 한국어 해요체다. 영어 상품명·브랜드(MegRhythm 등)와 주소가 섞여도 한글이 대부분이다.
NON_USER_MIN_LATIN = 40       # 주소를 뺀 영문 글자가 이만큼은 있어야 판정한다(짧은 답·주소만 있는 답은 건드리지 않는다)
NON_USER_HANGUL_MAX = 0.2     # 한글 비율(한글 / (한글+영문))이 이보다 낮으면 사용자용 답이 아니다
NON_USER_MARK_HANGUL_MAX = 0.5   # 아래 말이 있고 한글 비율이 이보다 낮아도 사용자용 답이 아니다
_NON_USER_MARKS = re.compile(
    r"(tool call|function call|the user has|the user's|user's profile|the task is|task is now complete|"
    r"i apologize|successfully completed|record_item|coupang_search|check_candidates|resolve_client)", re.I)


def is_non_user_reply(text: str) -> bool:
    h, total = hangul_ratio(text)
    latin = total - h
    if latin < NON_USER_MIN_LATIN:
        return False
    ratio = h / total
    return ratio < NON_USER_HANGUL_MAX or (ratio < NON_USER_MARK_HANGUL_MAX and bool(_NON_USER_MARKS.search(text)))


# ---------- 답 앞의 혼잣말 빼기 ----------
# 12/22 실사용: 질문 앞에 "크기를 먼저 물어야 해요."(aef4ff4), "건전지 크기를 먼저 물어야 한다."(f1fb3f6)가 나갔다. 프롬프트로는 막히지 않았다.
# Hermes 0.19.0 소스(gateway/platforms/api_server.py 의 _extract_output_items)를 보면 응답의 글은 마지막 답 하나뿐이라,
# 도구를 부르기 전의 글이 붙은 것이 아니라 모델이 마지막 답 안에 쓴 말이다. 그래서 여기서 문장 단위로 뺀다.
# 빼는 것: 첫 질문·후보 줄·주소가 나오기 전의 문장 중 (1) 해라체("…한다.")로 끝나는 것(효자손 답은 늘 해요체다),
# (2) "물어야 해요"처럼 자기 할 일을 말하는 것. "건전지는 크기가 틀리면 못 써요."처럼 사용자에게 하는 이유는 그대로 둔다.
_PLAIN_END = re.compile(r"(?<!니)다[.!]$")
_SELF_TASK = re.compile(r"(물어|물어봐|여쭤|여쭤봐|검색해|저장해|호출해|불러)야\s*(해요|돼요|되어요|하겠어요|겠어요|합니다|됩니다)[.!]$")
_SENTENCE_GAP = re.compile(r"(?<=[.!?？])[ \t]+")
_BODY_START = re.compile(r"[?？]|https?://|^\s*\d+\s*[).번]", re.I)


def strip_self_talk(text: str) -> tuple[str, int]:
    """답 앞부분의 혼잣말 문장을 뺀다. 반환: (글, 뺀 문장 수). 뺄 것이 없거나 빼면 남는 글이 없으면 원문 그대로."""
    lines, removed = (text or "").split("\n"), 0
    for i, line in enumerate(lines):
        kept, sentences = [], _SENTENCE_GAP.split(line)
        stop = False
        for j, sentence in enumerate(sentences):
            if _BODY_START.search(sentence):
                kept += sentences[j:]
                stop = True
                break
            s = sentence.strip()
            if _PLAIN_END.search(s) or _SELF_TASK.search(s):
                removed += 1
            else:
                kept.append(sentence)
        if len(kept) != len(sentences):
            lines[i] = " ".join(kept)
        if stop:
            break
    if not removed:
        return text, 0
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return (out, removed) if out else (text, 0)


# ---------- 영어로 쓴 속생각 빼기 ----------
# 12/22 16:12 실사용: "지난번 쌀 소면 맞으세요?" 앞에 "There's a chosen record for 쌀 소면, so start with the confirm phrase."가 나갔다.
# Hermes 0.19.0 소스에서 다시 확인: 생각(thinking)은 따로 두고(agent/transports/anthropic.py), 도구를 부르며 쓴 글도 응답에 넣지 않는다.
# 모델이 마지막 답의 글로 쓴 것이라 "마지막 답만 고르기"로는 막을 수 없다. 말 하나하나가 아니라 "영어 문장인지"로 본다.
# 영어 문장: 영어 문법 말(the, so, with…)이 둘 이상이고 영문이 한글보다 많거나, 한글 없이 소문자 낱말이 있고 마침표로 끝나는 것.
# 상품 이름·모델명은 문법 말이 거의 없고 마침표로 끝나지 않는다. 주소·번호 줄·값이 있는 줄, 한국어 존댓말로 끝나는 문장은 건드리지 않는다.
_EN_WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")
_EN_GRAMMAR = frozenset(
    "the a an is are was were be been to so for with and or but of in on at from by as not no yet this that these it its i i'm i'll i've "
    "let let's me my we you your he she they them his her their user user's there there's here first then now next need needs should will "
    "must can has have had already before after just since because if when which what do does did don't doesn't didn't ask asked".split())
_EN_KEEP_LINE = re.compile(r"https?://|^\s*\d+\s*[).번]|\d\s*원|·", re.I)
_KO_POLITE_END = re.compile(r"(요|죠|까|니다)[\s\"'”’)*.!?？~]*$")
_EN_GAP = re.compile(r"(?<=[.!?？])[ \t]+|(?<=[A-Za-z][.!?])(?=[가-힣])")
_EN_LEAD = re.compile(r"^([^가-힣]+:)\s*[\"'“‘]?(?=[가-힣])")


def is_english_talk(sentence: str) -> bool:
    s = sentence.strip().strip("*_>-# ")
    words = [w.replace("’", "'") for w in _EN_WORD.findall(s)]
    if _KO_POLITE_END.search(s):
        return False
    h, total = hangul_ratio(s)
    if len(words) >= 3 and total - h > h and len({w.lower() for w in words} & _EN_GRAMMAR) >= 2:
        return True
    return h == 0 and len(words) >= 2 and s[-1:] in ".!?:" and any(w[0].islower() for w in words)


def strip_english_talk(text: str) -> tuple[str, int]:
    """답 어디에 있든 영어로 쓴 설명 문장을 뺀다. 반환: (글, 뺀 문장 수).
    남는 한국어가 없으면: 긴 영어 글은 원문 그대로 두어 is_non_user_reply 가 막게 하고, 짧으면 ""(부르는 쪽이 EMPTY_MSG 를 보낸다)."""
    lines, removed = [], 0
    for line in (text or "").split("\n"):
        if _EN_KEEP_LINE.search(line) or not _LATIN.search(line):
            lines.append(line)
            continue
        kept, sentences, cut = [], _EN_GAP.split(line), 0
        for sentence in sentences:
            if is_english_talk(sentence):
                cut += 1
                continue
            lead = _EN_LEAD.match(sentence)            # "Start with the phrase: 지난번 … 맞으세요?" → 한국어만
            if lead and is_english_talk(lead.group(1)):
                cut += 1
                sentence = sentence[lead.end():].rstrip("\"'”’")
            kept.append(sentence)
        removed += cut
        lines.append(" ".join(kept) if cut else line)
    if not removed:
        return text, 0
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if not _HANGUL.search(out):
        return (text, 0) if is_non_user_reply(text) else ("", removed)
    return out, removed


def extract_text(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    if isinstance(data.get("output_text"), str):
        return data["output_text"]
    out = data.get("output")
    if isinstance(out, list):
        parts = [p["text"] for item in out if isinstance(item, dict)
                 for p in (item.get("content") if isinstance(item.get("content"), list) else [])
                 if isinstance(p, dict) and isinstance(p.get("text"), str)]
        if parts:
            return "\n".join(parts)
    choices = data.get("choices")  # chat/completions 형태 대비
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        msg = choices[0].get("message")
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            return msg["content"]
    return ""


# ---------- Kakao helpers ----------

_URL = re.compile(r"^https?://\S+", re.I)
_IMG_HINT = re.compile(r"(secure|image|media|img|photo|kakaocdn)", re.I)


def extract_image_urls(body: dict[str, Any]) -> list[str]:
    """params 전체에서 URL 처럼 생긴 값을 긁는다 (Worker 와 동일한 휴리스틱, 최대 3개)."""
    urls: dict[str, None] = {}  # 삽입 순서 유지하는 set

    def walk(v: Any, depth: int = 0) -> None:
        if depth > 5 or v is None:
            return
        if isinstance(v, str):
            if _URL.search(v) and _IMG_HINT.search(v):
                urls[v] = None
            return
        if isinstance(v, list):
            for x in v:
                walk(x, depth + 1)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x, depth + 1)

    ur = body.get("userRequest") or {}
    action = body.get("action") or {}
    walk(ur.get("params") if isinstance(ur, dict) else None)
    if isinstance(action, dict):
        walk(action.get("params"))
        walk(action.get("detailParams"))
    return list(urls)[:3]


def strip_image_utterance(text: str, images: list[str]) -> str:
    """사진 메시지의 utterance 가 params 의 이미지 주소와 같거나 그 주소를 담고 있으면 그 주소 글자를 뺀다.
    23e409b 형태 로그: 사진 메시지 utterance 는 starts_url=1, has_param_image=1 (주소 그 자체, len=196).
    그 주소가 글로 Hermes 에 가고, 사진만 온 메시지가 "글이 있는 메시지"로 잡혀 사진 대기도 쓰이지 않았다.
    params 의 주소와 겹치지 않는 글은 건드리지 않는다(사용자가 직접 붙인 링크일 수 있다)."""
    hits = [u for u in images if u and u in text]
    if not hits:
        return text
    for u in sorted(hits, key=len, reverse=True):
        text = text.replace(u, " ")
    return re.sub(r"\s+", " ", text).strip()


def split_text(s: str, n: int) -> list[str]:
    out: list[str] = []
    cur = ""
    for line in s.split("\n"):
        if len(cur + "\n" + line) > n and cur:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out or [s[:n]]


def kakao_text_body(text: str) -> dict[str, Any]:
    # simpleText 는 1000자 제한, 500자 넘으면 '전체 보기' 로 접힌다. 길면 나눈다 (최대 3개).
    chunks = split_text(text, 480)[:3]
    return {"version": "2.0", "template": {"outputs": [{"simpleText": {"text": t}} for t in chunks]}}


# ---------- 링크 → 버튼 ----------
# 카카오 스킬 응답(콜백 포함)은 textCard 의 webLink 버튼을 지원한다 (세로 최대 3개, 버튼 문구 14자,
# 단일 카드 title+description 최대 400자). quickReplies 는 message/block 만 돼서 링크에 못 쓴다.
# Hermes 표기 규칙에 기대지 않고, 답변에서 http(s) URL 을 직접 찾아 버튼으로 옮긴다.

_LINK_MD = re.compile(r"\[([^\]\n]{0,40})\]\((https?://[^\s)]+)\)")   # [라벨](url)
# 주소는 ASCII 글자까지만 본다. 도구가 주는 상품 주소는 퍼센트 인코딩된 ASCII 라서, 주소 바로 뒤에 붙은
# 한글 조사("…vendorItemId=7001에서")가 주소에 섞여 버튼 주소가 바뀌지 않게 한다.
_LINK_RAW = re.compile(r"<?(https?://[^\s<>\"'\u0080-\U0010ffff]+)>?")
_TRAIL = ".,;:!?)]}>'\"」』"
_LEFTOVER_MAX = 14   # URL 을 뺀 뒤 이 길이 이하만 남은 줄("쿠팡:", "👉 1번 사러 가기:")은 지운다
MAX_BUTTONS = 3
CARD_DESC_MAX = 380  # textCard 단일형 400자 제한에 여유
_SITES = (("coupang.com", "쿠팡"), ("naver.com", "네이버"), ("naver.me", "네이버"),
          ("11st.co.kr", "11번가"), ("gmarket.co.kr", "G마켓"), ("e-himart.co.kr", "하이마트"))


# 후보로 내면 안 되는 판매처. SKILL "후보에서 빼는 판매처" 규칙이 새도 버튼으로는 나가지 않게 막는다.
# 크라우드펀딩은 펀딩이 끝났으면 살 수 없고, 진행 중이어도 바로 살 수 있는 물건이 아니다.
BLOCKED_LINK_DOMAINS = ("wadiz.kr", "tumblbug.com")
LINKS_ONLY_BODY = "아래 버튼을 눌러 열어 보세요."   # 답에 링크만 있고 본문이 비었을 때 카드 설명 칸에 넣는 기본 문구
NO_LINK_MSG = "보내 드릴 수 있는 링크가 없어요. 사고 싶은 물건을 한 번 더 말씀해 주세요."
# 쿠팡 파트너스 대가성 문구(사용자가 정한 문장). mcp/shopping_tools/coupang_partners.py 의 DISCLOSURE 와 같아야 한다.
# 버튼으로 나가는 링크에 쿠팡 파트너스 주소가 하나라도 있으면, 이 문장을 본문 맨 첫 줄에 한 번만 둔다
# (에이전트가 빠뜨리거나 다른 자리에 써도 브릿지가 보장한다. 사용자 결정, 2026-11-25).
DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
COUPANG_PARTNERS_HOST = "link.coupang.com"


def is_coupang_partners_link(url: str) -> bool:
    try:
        host = (urlsplit(url).hostname or "").rstrip(".")
    except ValueError:
        return False
    return host == COUPANG_PARTNERS_HOST


# 쿠팡 검색 버튼(MCP coupang_search_link 의 deeplink shortenUrl, "https://link.coupang.com/a/…")은 상품이 아니라
# 쿠팡 검색 화면으로 간다. 상품 링크(coupang_search 의 productUrl)는 "/re/AFFSDP?…" 라 경로로 나뉜다(11/25 사용자 확인).
COUPANG_SEARCH_LABEL = "쿠팡에서 찾아보기"


def is_coupang_search_link(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return (parts.hostname or "").rstrip(".") == COUPANG_PARTNERS_HOST and parts.path.startswith("/a/")


# 네이버 쇼핑 검색 화면(MCP make_search_links 의 naver_shopping, "https://msearch.shopping.naver.com/search/all?query=…").
# 상품이 아니라 검색 화면이라 "보기" 대신 "찾아보기"로 쓴다(2026-12-22). MCP NAVER_BUTTON_LINE 의 버튼 이름과 같아야 한다.
NAVER_SEARCH_LABEL = "네이버에서 찾아보기"
NAVER_SEARCH_HOST = "msearch.shopping.naver.com"


def is_naver_search_link(url: str) -> bool:
    try:
        return (urlsplit(url).hostname or "").rstrip(".") == NAVER_SEARCH_HOST
    except ValueError:
        return False


def _without_disclosure(body: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", body.replace(DISCLOSURE, "")).strip()


def is_blocked_link(url: str) -> bool:
    """wadiz.kr·tumblbug.com 과 그 하위 도메인. user@host, 대문자, 끝 점에도 속지 않게 hostname 으로 본다."""
    try:
        host = (urlsplit(url).hostname or "").rstrip(".")
    except ValueError:
        return False
    return any(host == d or host.endswith("." + d) for d in BLOCKED_LINK_DOMAINS)


LABEL_MAX = 14       # 카카오 Button.label 제한 "버튼 14자(가로배열 2개 8자)". 세로 배치를 쓰므로 14자. 공백 포함해 센다
# 링크 줄 맨 앞의 후보 번호: "1번 하이마트:", "👉 2번 사러 가기:", "3) 11번가:", "1. 공식몰:". "11번가"의 "11번"은 아니다.
_CANDIDATE_NO = re.compile(r"^[^\w]*([1-9])\s*(?:번(?!가)|[).])\s*(.*)$", re.S)
_LABEL_TAIL = "에서 보기"
_NOT_A_SITE = re.compile(r"(사러|보기|링크|열기|여기|클릭|바로\s*가기|\d+\s*번)")
_HOST_PREFIX = re.compile(r"^(www|m|mobile|shop|store|mall)\.")
_HOST_SUFFIX = re.compile(r"\.(co\.kr|or\.kr|com|kr|net|co|shop|store|io)$")


def _host(url: str) -> str:
    return re.sub(r"^https?://", "", url).split("/", 1)[0].split("?", 1)[0].split(":", 1)[0].lower()


def _known_site(url: str) -> str | None:
    host = _host(url)
    return next((name for dom, name in _SITES if host == dom or host.endswith("." + dom)), None)


def _host_name(url: str) -> str:
    """모르는 도메인에서 사이트 이름을 뽑는다. shop.espoir.co.kr → espoir"""
    host = _HOST_SUFFIX.sub("", _host(url))
    while _HOST_PREFIX.match(host):
        host = _HOST_PREFIX.sub("", host, count=1)
    return host.rsplit(".", 1)[-1] or "링크"


def _site_hint(text: str) -> str | None:
    """링크 줄의 앞부분("에스쁘아 공식몰: URL")이 사이트 이름처럼 보이면 쓴다. 안내 문구("1번 사러 가기")는 버린다."""
    hint = text.strip().strip(":：-→👉·• ").strip()
    if 1 <= len(hint) <= 10 and not _NOT_A_SITE.search(hint) and re.search(r"\w", hint):
        return hint
    return None


def site_name(url: str, hint: str | None = None) -> str:
    """버튼에 쓸 사이트 이름: 아는 쇼핑몰 > 링크 줄에 적힌 이름 > 도메인에서 뽑은 이름."""
    return _known_site(url) or (hint and _site_hint(hint)) or _host_name(url)


def candidate_number(hint: str | None) -> tuple[int | None, str | None]:
    """링크 줄 앞부분에서 후보 번호를 읽는다. (번호, 번호를 뺀 나머지). 번호가 없으면 (None, hint)."""
    if not hint:
        return None, hint
    m = _CANDIDATE_NO.match(hint)
    return (int(m.group(1)), m.group(2).strip() or None) if m else (None, hint)


def split_links(text: str) -> tuple[str, list[tuple[str, str | None]]]:
    """본문에서 URL 을 빼고 (본문, [(url, 그 줄에 적힌 글)…]) 을 돌려준다. URL 순서 유지, 중복 제거."""
    links: list[tuple[str, str | None]] = []

    lines = []
    for line in text.split("\n"):
        found: list[tuple[str, str | None]] = []
        stripped = _LINK_MD.sub(lambda m: found.append((m.group(2), m.group(1))) or "", line)
        stripped = _LINK_RAW.sub(lambda m: found.append((m.group(1), None)) or "", stripped)
        if found:  # 링크가 있던 줄
            rest = stripped.strip().rstrip(":：-→👉 ").strip()
            for url, md_label in found:
                url = url.rstrip(_TRAIL)
                hint = md_label if md_label is not None else (rest if len(found) == 1 else None)
                if url not in [u for u, _ in links]:
                    links.append((url, hint))
            if len(re.sub(r"[\W_]", "", rest)) == 0 or len(rest) <= _LEFTOVER_MAX:
                continue
            stripped = rest
        lines.append(stripped.rstrip())
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return body, links


def _fit(name: str, prefix: str = "", suffix: str = "") -> str:
    room = LABEL_MAX - len(prefix) - len(_LABEL_TAIL) - len(suffix)
    return f"{prefix}{name[:max(room, 1)]}{_LABEL_TAIL}{suffix}"


def link_buttons(links: list[tuple[str, str | None]]) -> list[dict[str, str]]:
    """버튼 이름표 = "<후보 번호>번 <사이트>에서 보기".
    후보 번호는 링크 줄에 적힌 번호(SKILL: "1번 하이마트: URL")만 쓴다. 번호가 없는 링크에는 번호를 지어내지 않는다
    (예전에는 같은 쇼핑몰 안의 순번을 "1번/2번"으로 붙여 후보 번호처럼 보였다). 이름표가 겹치면 뒤에 " 2"를 붙인다."""
    buttons, seen = [], []
    for url, hint in links[:MAX_BUTTONS]:
        number, rest = candidate_number(hint)
        prefix = f"{number}번 " if number else ""
        if is_coupang_search_link(url):   # 상품이 아니라 쿠팡 검색 화면: "쿠팡에서 찾아보기"
            name = COUPANG_SEARCH_LABEL
        elif is_naver_search_link(url):
            name = NAVER_SEARCH_LABEL
        else:
            name = site_name(url, rest)
        key = (prefix, name)
        suffix = f" {seen.count(key) + 1}" if key in seen else ""
        seen.append(key)
        label = (f"{prefix}{name}{suffix}"[:LABEL_MAX] if name in (COUPANG_SEARCH_LABEL, NAVER_SEARCH_LABEL)
                 else _fit(name, prefix, suffix))
        buttons.append({"action": "webLink", "label": label, "webLinkUrl": url})
    return buttons


# ---------- 바로가기 버튼(quickReplies, 2026-12-01 의뢰인 결정) ----------
# 사용자는 무엇을 골랐는지 글로 알려 주지 않아 chosen 기록이 쌓이지 않았다. 한 번 눌러서 알려 줄 수 있게 한다.
# 카카오 문서(answer_json_format): template.quickReplies 는 outputs 와 나란한 칸, 10개 이하. action "message" 는
# "사용자의 발화로 messageText를 실행"(직접 입력과 같다). 콜백 요청 형식은 스킬 응답 형식과 같다(ai_chatbot_callback_guide).
# label 글자 수 제한은 문서에 없다(확인 필요). 버튼 이름 제한(14자)보다 짧게 쓴다.
QUICK_CHOOSE = "{n}번으로 할게요"
QUICK_OTHER = "다른 걸로 찾아줘"
# 누르면 같은 물건을 이번에만 더 싼 것부터 다시 찾는다(12/22 의뢰인 결정). 이미 싼 순서로 드린 답(PRICE_SORTED_MARK)에는 대신 QUICK_SAME 을 붙인다.
# 요청에 뜻을 더하는 말이라 _BUTTON_WORDS 에 넣지 않는다: 30분 뒤 "N번으로 할게요"를 누르셔도 싼 걸 찾으셨다는 것이 안내에 남는다.
QUICK_CHEAPER = "더 싼 걸로 찾아줘"
# 싼 순서로 드린 답에서 누르면 이번에만 똑같은 것 기준으로 다시 찾는다(12/22 의뢰인 결정). "앞으로 똑같은 걸로"라고 말하지 않고도 돌아갈 길이다.
QUICK_SAME = "똑같은 걸로 찾아줘"
PRICE_SORTED_MARK = "쿠팡 검색 화면에서 다른 것도 비교"   # MCP server.PRICE_LINK_LINE 의 일부
QUICK_COUPANG_CHOSEN = "쿠팡에서 골랐어요"
# 비쌀 때 원하는 값 묻기(12/24 의뢰인 요청). "얼마쯤이면 괜찮으세요?" 답에 보여 드린 값보다 낮은 값 두 개와 "그냥 더 싼 걸로"를 붙인다.
# 값은 에이전트에게 맡기지 않고, 기억해 둔 마지막 후보 답(Recall, 메모리에만)의 값으로 만든다. 둘 다 요청에 뜻을 더하는 말이라 _BUTTON_WORDS 에 넣지 않는다.
QUICK_JUST_CHEAPER = "그냥 더 싼 걸로"
BUDGET_QUESTION_MARK = "얼마쯤이면 괜찮으세요"       # MCP server.BUDGET_QUESTION
CHEAPER_NONE_MARK = "보다 싼 건 못 찾았어요"         # MCP server.CHEAPER_RULE. 방금 더 싼 것을 찾아본 답
_SHOWN_PRICE = re.compile(r"약\s*(\d[\d,]*)\s*원")
_ANY_PRICE = re.compile(r"(\d[\d,]*)\s*원")
# 바로가기 "15만 원 아래"와, 같은 꼴로 직접 치신 말("10만원 이하요")
_BUDGET_ANSWER = re.compile(r"^\d[\d,]*\s*(만|천)?\s*원?\s*(아래|이하|까지|쯤|정도)(로|요|이요|면 돼요|면 좋겠어요)?[\s.!~]*$")
# 값이 부담된다는 말이 전부인 글("비싸다", "좀 비싸네", "1번은 너무 비싼 것 같아"). 뒤에 다른 부탁이 이어지면("비싸지 않은 걸로") 아니다.
_EXPENSIVE = re.compile(r"^(?:(?!안\s)\S+\s+){0,3}(?:비싸|비싼|비쌈|비쌉|부담)(?!지|도|면)\S*(?:\s*(?:것|거|듯)\s*(?:같|하|해)\S*)?[\s.!~…ㅠㅜ]*$")
QUICK_YES = "네, 그거요"
QUICK_NEW = "새로 찾아줘"
# 쇼핑 방식 질문("쿠팡에서만 사세요, 다른 데서도 사세요?")이 붙은 답의 바로가기(12/1 의뢰인 결정). 이 답에는 "N번으로 할게요"를 붙이지 않는다.
QUICK_SHOP_MODES = ("쿠팡에서만", "다른 데서도", "쿠팡 안 써요")
# 고르는 기준 질문("똑같은 게 중요하세요, 싼 게 중요하세요?")의 바로가기(12/22 의뢰인 결정). 누르면 그 기준으로 바로 찾으므로 즉시 응답은 QUICK_ACK.
QUICK_PRIORITIES = ("똑같은 게 중요해요", "싼 게 중요해요")
# 싼 걸 자주 고르신 분께 여쭤보는 질문("… 앞으로 싼 것부터 볼까요?")의 바로가기(12/22 의뢰인 결정). MCP server.PRICE_OFFER_YES·NO 와 같다.
QUICK_PRICE_OFFER = ("네, 싼 것부터요", "아니요, 지금처럼요")
# "똑같은 걸로 찾아줘"로 찾아 고르신 분께 여쭤보는 질문("… 앞으로도 똑같은 것부터 볼까요?")의 바로가기. MCP server.SAME_OFFER_YES·PRICE_OFFER_NO 와 같다.
QUICK_SAME_OFFER = ("네, 똑같은 것부터요", "아니요, 지금처럼요")
QUICK_MAX = 10
QUICK_LABEL_MAX = 14
# MCP profiles.confirm_phrase 의 예/아니오 꼴: "지난번 ○○ 맞으세요?"(chosen), "지난번에 찾아 드렸던 ○○ 말씀이세요?"(found+same).
# "…그걸로 보실래요, 다시 찾아볼까요?"(비슷한 것)는 "네, 그거요"가 맞지 않아 붙이지 않는다.
_CONFIRM_Q = re.compile(r"^지난번.*(말씀이세요|맞으세요)\s*[?？]$")
# 고른 것을 적어 둔 한 줄(SKILL 7-a: "네, N번으로 적어 뒀어요. …" / "네, 쿠팡에서 고르신 걸로 적어 뒀어요.")에
# 바로가기 "내가 고른 물건" 하나를 붙인다. 누르면 고르신 물건 목록이 나온다(12/2 의뢰인 결정).
QUICK_MY_CHOSEN = "내가 고른 물건"
_RECORDED = re.compile(r"^네, .*적어 뒀어요")


def _quick(label: str) -> dict[str, str]:
    return {"action": "message", "label": label[:QUICK_LABEL_MAX], "messageText": label}


def shown_price(line: str) -> int:
    """후보 줄("이름 · 옵션 · 지금 약 9,900원(1개에 약 990원)")의 값. 없으면 0."""
    m = _SHOWN_PRICE.search(line) or _ANY_PRICE.search(line)
    return int(m.group(1).replace(",", "")) if m else 0


def budget_labels(price: int) -> list[str]:
    """보여 드린 값의 4분의 3쯤과 절반쯤을 말하기 쉬운 값으로. 200,000 → "15만 원 아래", "10만 원 아래"."""
    labels: list[str] = []
    for want in (price * 3 // 4, price // 2):
        if want < 100:                                   # 너무 작은 값은 보기로 드리지 않는다
            continue
        step = 10 ** (len(str(want)) - 1) // 2           # 5만·5천·5백 원 단위
        v = (want + step // 2) // step * step
        text = f"{v // 10000}만 원 아래" if v % 10000 == 0 else f"{v:,}원 아래"
        if v < price and text not in labels:
            labels.append(text)
    return labels


def quick_replies_for(text: str, price: int = 0) -> list[dict[str, str]]:
    """답 내용을 보고 바로가기 버튼을 정한다. 에이전트 글은 바꾸지 않는다.
    - 번호 붙은 상품 버튼이 있는 답: 버튼에 붙는 후보 번호마다 "N번으로 할게요" + "다른 걸로 찾아줘" + "더 싼 걸로 찾아줘"
      (맨 뒤에 두어 원래 있던 바로가기의 자리를 바꾸지 않는다. 이미 싼 순서로 드린 답에는 "더 싼 걸로" 대신 "똑같은 걸로 찾아줘")
    - "쿠팡에서 찾아보기"(쿠팡 검색 버튼)가 있는 답: "쿠팡에서 골랐어요"를 맨 앞에 더한다(카드 버튼 순서와 같게)
    - 확인 질문 답(첫 줄이 confirm_phrase 의 예/아니오 꼴, 링크 없음): "네, 그거요", "새로 찾아줘"
    - 쇼핑 방식 질문이 붙은 답: "쿠팡에서만", "다른 데서도", "쿠팡 안 써요"만(후보 바로가기는 붙이지 않는다)
    - 고르는 기준 질문만 있는 답: "똑같은 게 중요해요", "싼 게 중요해요"만. 다른 질문이 섞였으면 붙이지 않는다
      (12/22 실사용: 바로가기만 누르셔서 건전지 크기를 답하지 못하셨다. 글로 모두 답하시게 한다)
    - "적어 뒀어요" 뒤에 싼 것부터 볼지 여쭤본 답: "네, 싼 것부터요", "아니요, 지금처럼요"만
    - 똑같은 것부터 볼지 여쭤본 답: "네, 똑같은 것부터요", "아니요, 지금처럼요"만
    - 원하는 값을 여쭤본 답("얼마쯤이면 괜찮으세요?", 번호 붙은 후보 없음): price(마지막으로 보여 드린 값 중 가장 낮은 것)보다 낮은 값 두 개 +
      "그냥 더 싼 걸로". 방금 더 싼 것을 찾아봤는데 없던 답에는 "그냥 더 싼 걸로"를 붙이지 않는다(같은 답이 되풀이된다)
    - 그 밖의 답: 붙이지 않는다"""
    if PRIORITY_QUESTION_MARK in text:
        alone = text.count("?") + text.count("？") == 1
        return [_quick(x) for x in QUICK_PRIORITIES] if alone else []
    if PRICE_OFFER_MARK in text:
        return [_quick(x) for x in QUICK_PRICE_OFFER]
    if SAME_OFFER_MARK in text:
        return [_quick(x) for x in QUICK_SAME_OFFER]
    if PAYMENT_QUESTION_MARK in text:
        return [_quick(x) for x in QUICK_SHOP_MODES]
    body, links = split_links(text)
    links = [link for link in links if not is_blocked_link(link[0])][:MAX_BUTTONS]   # 실제로 버튼이 되는 링크
    if BUDGET_QUESTION_MARK in text and not any(candidate_number(h)[0] for _, h in links):
        labels = budget_labels(price) + ([] if CHEAPER_NONE_MARK in text else [QUICK_JUST_CHEAPER])
        if any(is_coupang_search_link(u) for u, _ in links):
            labels.append(QUICK_COUPANG_CHOSEN)
        return [_quick(x) for x in labels]
    if not links:
        first = (body or "").strip().split("\n", 1)[0].strip()
        if _RECORDED.match(first):   # "N번으로 할게요"·"쿠팡에서 골랐어요"에 답한 한 줄: 모아 보기로 들어오는 길
            return [_quick(QUICK_MY_CHOSEN)]
        return [_quick(QUICK_YES), _quick(QUICK_NEW)] if _CONFIRM_Q.match(first) else []
    numbers = sorted({n for n in (candidate_number(h)[0] for _, h in links) if n})
    search = any(is_coupang_search_link(u) for u, _ in links)
    # 순서는 카드 버튼 순서와 같게(12/1 23:20): 쿠팡 검색 버튼이 맨 앞이므로 "쿠팡에서 골랐어요"를 맨 앞에
    labels = ([QUICK_COUPANG_CHOSEN] if search else []) + [QUICK_CHOOSE.format(n=n) for n in numbers]
    if numbers:
        labels.append(QUICK_OTHER)
        labels.append(QUICK_SAME if PRICE_SORTED_MARK in text else QUICK_CHEAPER)
    return [_quick(x) for x in labels[:QUICK_MAX]]


def ack_text(text: str, has_images: bool = False) -> str:
    """즉시 응답(useCallback 응답의 data.text) 문구."""
    t = (text or "").strip()
    if has_images:
        return QUICK_ACK
    if t == QUICK_MY_CHOSEN or _ACK_CHOSEN_MORE.match(t):
        return ACK_CHOSEN_LIST
    if _ACK_CHOOSE.match(t) or t in (QUICK_COUPANG_CHOSEN, *QUICK_SHOP_MODES, QUICK_YES, *QUICK_PRICE_OFFER, *QUICK_SAME_OFFER) or _EXPENSIVE.match(t):
        return ACK_SHORT
    return QUICK_ACK


def _with_quick(reply: dict[str, Any], text: str, price: int = 0) -> dict[str, Any]:
    quick = quick_replies_for(text, price)
    if quick:
        reply["template"]["quickReplies"] = quick
    return reply


# ---------- 고르신 물건 목록 → listCard (2026-12-02 의뢰인 결정) ----------
# MCP list_chosen 이 정해진 꼴의 글(card_text)을 주고, 에이전트가 그대로 답으로 쓴다. 첫 줄 표식을 보고 listCard 로 바꾼다.
# 표식·줄 꼴은 mcp/shopping_tools/server.py 의 CHOSEN_LIST_MARK·CHOSEN_MORE_LINE·CHOSEN_AGAIN_LINE 과 같아야 한다.
# 카카오 문서(answer_json_format) ListCard: header 필수, items "최대 5개", buttons "세로 정렬 시 최대 3개".
# ListItem: link("클릭시 작동하는 링크"), action "block or message", message 는 "사용자의 발화로 messageText를 내보냅니다".
# 항목 title·description 글자 제한은 문서에 없다(MCP 가 30·40자로 자른다. 실화면으로 맞춘다).
# 꼴을 읽지 못하면 지금처럼 글 + 버튼으로 보내되 바로가기는 붙이지 않는다.
CHOSEN_LIST_MARK = "고르신 물건이에요."
CHOSEN_HEADER = "고르신 물건"
CHOSEN_MORE_LABEL = "더 보기"
CHOSEN_LIST_MAX = 5
_CHOSEN_TITLE = re.compile(r"^(\d+)\) (.+)$")
_CHOSEN_LINK = re.compile(r"^(\d+)번 [^:\n]+: (https?://\S+)$")
_CHOSEN_AGAIN = re.compile(r"^(\d+)번 다시 찾기: (.+)$")
_CHOSEN_MORE = re.compile(r"^더 보기: (.+)$")


def _chosen_lines(text: str) -> list[str]:
    """대가성 문구와 빈 줄을 뺀 줄들(앞 공백은 남긴다)."""
    return [x.rstrip() for x in (text or "").strip().split("\n") if x.strip() and x.strip() != DISCLOSURE]


def is_chosen_list(text: str) -> bool:
    lines = _chosen_lines(text)
    return bool(lines) and lines[0].strip().startswith(CHOSEN_LIST_MARK)


def chosen_list_body(text: str) -> dict[str, Any] | None:
    """고르신 물건 글 → listCard 응답. 꼴이 하나라도 어긋나면 None."""
    lines = _chosen_lines(text)
    if not lines or not lines[0].strip().startswith(CHOSEN_LIST_MARK):
        return None
    header = f"{CHOSEN_HEADER} {lines[0].strip()[len(CHOSEN_LIST_MARK):].strip()}".strip()
    items: list[dict[str, Any]] = []
    more = ""
    for raw in lines[1:]:
        line = raw.strip()
        if m := _CHOSEN_TITLE.match(line):
            if int(m.group(1)) != len(items) + 1:
                return None
            items.append({"title": m.group(2).strip()})
        elif m := _CHOSEN_AGAIN.match(line):
            n = int(m.group(1))
            if not 1 <= n <= len(items) or "link" in items[n - 1] or "action" in items[n - 1]:
                return None
            items[n - 1].update({"action": "message", "messageText": m.group(2).strip()})
        elif m := _CHOSEN_LINK.match(line):
            n, url = int(m.group(1)), m.group(2).rstrip(_TRAIL)
            if (not 1 <= n <= len(items) or "link" in items[n - 1] or "action" in items[n - 1]
                    or is_blocked_link(url)):
                return None
            items[n - 1]["link"] = {"web": url}
        elif m := _CHOSEN_MORE.match(line):
            more = m.group(1).strip()
        elif items and "description" not in items[-1] and "link" not in items[-1] and "action" not in items[-1]:
            items[-1]["description"] = line   # 항목 바로 아래 줄(앞 공백이 빠져도 받는다)
        else:
            return None
    if not 1 <= len(items) <= CHOSEN_LIST_MAX or any("link" not in x and "action" not in x for x in items):
        return None
    card: dict[str, Any] = {"header": {"title": header}, "items": items}
    if more:
        card["buttons"] = [{"action": "message", "label": CHOSEN_MORE_LABEL, "messageText": more}]
    outputs: list[dict[str, Any]] = []
    if any(is_coupang_partners_link(x["link"]["web"]) for x in items if "link" in x):
        outputs.append({"simpleText": {"text": DISCLOSURE}})   # 쿠팡 파트너스 링크가 있으면 대가성 문구가 맨 앞
    outputs.append({"listCard": card})
    return {"version": "2.0", "template": {"outputs": outputs}}


def kakao_reply_body(text: str, price: int = 0) -> dict[str, Any]:
    """Hermes 답변 → 카카오 응답. 링크가 없으면 simpleText 그대로, 있으면 본문은 글로, 링크는 버튼으로.
    답 내용에 맞는 바로가기 버튼(quickReplies)을 template 에 붙인다.
    고르신 물건 목록(첫 줄 표식)은 listCard 로 보내고 바로가기를 붙이지 않는다(읽지 못하면 글 + 버튼, 바로가기 없음)."""
    if is_chosen_list(text):
        return chosen_list_body(text) or _kakao_reply_outputs(text)
    return _with_quick(_kakao_reply_outputs(text), text, price)


def _kakao_reply_outputs(text: str) -> dict[str, Any]:
    body, links = split_links(text)
    if not links:
        return kakao_text_body(text)
    links = [link for link in links if not is_blocked_link(link[0])]  # 막힌 링크는 버튼 칸도 차지하지 않는다
    if not links:  # 막힌 링크만 있었다: 원문을 보내면 URL 이 글자로 새므로, URL 을 뺀 본문만 보낸다
        return kakao_text_body(body or NO_LINK_MSG)
    if any(is_coupang_partners_link(u) for u, _ in links[:MAX_BUTTONS]):   # 실제로 버튼이 되는 링크 기준
        body = f"{DISCLOSURE}\n\n{_without_disclosure(body) or LINKS_ONLY_BODY}"
    # 400자를 넘으면 나눈다. 말풍선은 최대 3개라 넘치면 가운데 조각이 빠지고, 카드 설명은 끝이 잘린다. 첫 줄은 항상 남는다.
    chunks = split_text(body, CARD_DESC_MAX) if body else []
    *head, last = chunks or [LINKS_ONLY_BODY]
    outputs: list[dict[str, Any]] = [{"simpleText": {"text": t}} for t in head[:2]]  # 말풍선 최대 3개
    outputs.append({"textCard": {"description": last[:CARD_DESC_MAX], "buttons": link_buttons(links),
                                 "buttonLayout": "vertical"}})
    return {"version": "2.0", "template": {"outputs": outputs}}


# ---------- 사용자별 순서 보장 ----------

class UserLocks:
    """같은 사용자의 요청을 도착 순서대로 하나씩 Hermes 에 보낸다.

    사진과 글을 연달아 보내면 두 요청이 같은 conversation 으로 동시에 Hermes 에 가서,
    뒤 메시지가 앞 메시지의 결과를 모른 채 답했다. asyncio.Lock 은 대기 순서(FIFO)를 지킨다.
    아무도 쓰지 않는 사용자의 락은 지워서 메모리가 쌓이지 않게 한다.
    """

    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = {}
        self._refs: dict[str, int] = {}

    @asynccontextmanager
    async def hold(self, key: str):
        lock = self._locks.setdefault(key, asyncio.Lock())
        self._refs[key] = self._refs.get(key, 0) + 1
        try:
            async with lock:
                yield
        finally:
            self._refs[key] -= 1
            if self._refs[key] == 0:
                del self._refs[key], self._locks[key]

    def __len__(self) -> int:
        return len(self._locks)


# ---------- 대화 세션 ----------

SESSION_IDLE_S = 30 * 60
RESET_MSG = "네, 처음부터 다시 할게요. 필요한 물건을 말씀하시거나 사진을 보내 주세요."
_RESET_WORDS = {"처음부터", "새로시작"}
_RESET_NOISE = re.compile(r"[\s.!~?…]+")


def is_reset(text: str) -> bool:
    """'처음부터', '새로 시작' (띄어쓰기·끝 문장부호 무시)."""
    return _RESET_NOISE.sub("", text) in _RESET_WORDS


# ---------- 사용법 질문 (2026-12-04 의뢰인 결정) ----------
# "처음부터"처럼 Hermes 를 부르지 않고 정해진 글로 바로 답한다(콜백 없이 스킬 응답으로). 세션은 건드리지 않는다:
# 30분 시계(Conversations)·마지막 후보 기억(Recall)·대기 중인 메시지 모두 그대로 둔다.
# 쿠팡 링크가 없으므로 대가성 문구를 붙이지 않고, 바로가기(quickReplies)도 붙이지 않는다.
HOWTO_MSG = ("효자손 쓰는 법이에요 🐾\n\n"
             "· 다 쓴 물건은 사진을 찍어 보내 주세요. 상표나 이름이 보이게 찍으면 더 정확해요.\n"
             "· 사진이 없으면 말로 알려 주세요. \"겨울 실내 슬리퍼 235\"처럼 크기나 색을 같이 말해 주시면 좋아요.\n"
             "· 찾는 데 1분쯤 걸려요. 결제는 보내 드린 버튼을 눌러 직접 하시면 돼요. 결제는 제가 하지 않아요.\n"
             "· 고른 물건은 아래 '채널 메뉴'의 '고른 물건'에서 다시 볼 수 있어요.")
_HOWTO_WORDS = {"어떻게 쓰는 거야", "사용법", "사용 방법", "어떻게 써", "어떻게 써요"}
_HOWTO_EDGE = re.compile(r"^[\s?？.]+|[\s?？.]+$")


def is_howto(text: str) -> bool:
    """앞뒤 공백·물음표·마침표만 무시하고 글 전체가 사용법 말과 같을 때. 가운데 띄어쓰기는 그대로 본다."""
    return _HOWTO_EDGE.sub("", text) in _HOWTO_WORDS


class Conversations:
    """사용자별 Hermes conversation ID.

    예전에는 conversation 을 kakao-<사용자ID> 로 고정해 첫 대화부터 영원히 이어 썼고, 효자손이
    옛 스킬 규칙·옛 링크·옛 판정을 기억으로 재사용했다. 마지막 메시지로부터 30분이 지났거나
    '처음부터'를 받으면 새 ID(kakao-<사용자ID>-<시작시각>-<난수>)로 바꾼다. 프로필은 MCP clients/ 에 따로 있다.

    상태는 메모리에만 있다. 브릿지가 재시작되면 모든 사용자가 새 대화로 시작한다(옛 대화로 돌아가지 않는다).
    """

    def __init__(self, now: Callable[[], float] = time.time, idle_s: float = SESSION_IDLE_S) -> None:
        self._now, self._idle = now, idle_s
        self._s: dict[str, tuple[str, float]] = {}   # user_id -> (conversation, 마지막 메시지 시각)

    def _new_id(self, user_id: str, t: float) -> str:
        return f"kakao-{user_id}-{int(t)}-{uuid.uuid4().hex[:6]}"

    def current(self, user_id: str) -> tuple[str, bool, float | None]:
        """메시지 도착 시 호출. (conversation, 새로 시작했는지, 비운 시간)
        비운 시간: 30분이 지나 새 대화가 됐을 때만 마지막 메시지로부터 지난 초. 처음 온 사람·재시작 뒤·이어지는 대화는 None."""
        t = self._now()
        cur = self._s.get(user_id)
        new = cur is None or t - cur[1] >= self._idle
        gap = t - cur[1] if cur is not None and new else None
        conv = self._new_id(user_id, t) if new else cur[0]
        self._s[user_id] = (conv, t)
        if len(self._s) > 500:  # 30분 넘게 조용한 사용자는 어차피 새 대화라 지운다
            self._s = {u: v for u, v in self._s.items() if t - v[1] < self._idle}
        return conv, new, gap

    def reset(self, user_id: str) -> str:
        t = self._now()
        conv = self._new_id(user_id, t)
        self._s[user_id] = (conv, t)
        return conv


# ---------- 사진 메시지 utterance 형태 로그 (디버그, 기본 꺼짐) ----------
# 카카오 문서에 일반 사진을 보냈을 때 utterance 에 무엇이 오는지 적혀 있지 않다(실사용 로그: 사진 메시지 text_len=195).
# 형식을 추측해 지우지 않고, 형태만 보고 판단하려고 둔다. 표시 파일이 있을 때만, 사진이 있는 메시지만 남긴다.
_SHAPE_MAX = 200
_ASCII_PUNCT = set(string.punctuation)


def utterance_shape(text: str) -> str:
    """글자를 지우고 모양만 남긴다: 한글→가, 영문→a, 다른 글자→x, 숫자→9, 공백→_, ASCII 기호는 그대로."""
    out = []
    for ch in text[:_SHAPE_MAX]:
        if "가" <= ch <= "힣" or "ㄱ" <= ch <= "ㅣ":
            out.append("가")
        elif ch.isascii() and ch.isalpha():
            out.append("a")
        elif ch.isdigit():
            out.append("9")
        elif ch.isspace():
            out.append("_")
        elif ch in _ASCII_PUNCT:
            out.append(ch)
        else:
            out.append("x")
    return "".join(out)


def utterance_shape_line(seq: int, text: str, images: list[str]) -> str:
    return ("path=utterance_shape seq=%d len=%d starts_url=%d has_param_image=%d json=%d shape=%s"
            % (seq, len(text), 1 if re.match(r"\s*https?://", text, re.I) else 0,
               1 if any(u and u in text for u in images) else 0,
               1 if text.lstrip().startswith(("{", "[")) else 0, utterance_shape(text)))


# ---------- 메시지 합치기 ----------
# 실사용 로그: 사진 뒤의 글은 11~31초 뒤에 와서, 늘 사진 턴(약 53초)을 처리하는 도중에 도착했다.
# 메시지마다 따로 답하니 봇의 답이 한 박자 전 메시지에 대한 답이 되어 "한 칸씩 밀려" 보였다.
#  (가) 첫 메시지 뒤 잠깐 기다렸다가 그 사이 온 메시지를 한 요청으로 합친다.
#  (나) 처리 중에 온 메시지는 끊지 않고 모아서 다음 한 번으로 보낸다.
#  (다) 처리 중 새 메시지가 있고, 돌아온 답이 질문형이면(주소 없음 + 물음표 + 결제 질문 아님) 보내지 않고
#       다음 턴에 "전달되지 않았다"는 브릿지 안내를 붙여 합쳐 보낸다. 이때 답을 보내지 않은 턴의 메시지
#       (사진 포함)도 다음 턴에 다시 넣는다. Hermes 가 앞 턴의 사진을 다시 보는지 확인되지 않아서다.
# 카카오 콜백은 메시지마다 1회라, 합쳐진 앞 메시지의 콜백은 짧은 안내로 닫는다.

CLOSE_MSG = "이어서 보내 주신 것까지 같이 볼게요."
RESET_DROP_MSG = "앞에 보내 주신 건 접어 두고 처음부터 할게요."
BRIDGE_NOTE = ("[브릿지 안내: 직전 당신의 답은 사용자에게 전달되지 않았다. 사용자는 그 답을 보지 못한 채 "
               "아래 메시지를 보냈다. 아래 메시지까지 반영해 다시 판단하라.]")
# SKILL·MCP(server.PAYMENT_QUESTION)의 결제(쇼핑 방식) 질문 문구. 이 답은 보내지 않기 대상에서 뺀다.
# 2026-11-27 문구 변경: "주로 어디서 사세요(쿠팡, 네이버 등)?" → "쿠팡에서만 사세요, 다른 데서도 사세요? …"
# 12/1: 결제하는 사람 질문을 빼고 "쿠팡에서만 사세요, 다른 데서도 사세요?" 하나로. 표시는 그대로.
PAYMENT_QUESTION_MARK = "쿠팡에서만 사세요"
# MCP server.PRIORITY_QUESTION(고르는 기준 질문) 문구. 평생 한 번만 묻는 질문이라 이 답도 보내지 않기 대상에서 뺀다.
PRIORITY_QUESTION_MARK = "싼 게 중요하세요"
# MCP server.PRICE_OFFER_QUESTION 문구. 여쭤본 날이 이미 적혀 한동안 다시 묻지 않으므로 이 답도 보낸다.
PRICE_OFFER_MARK = "앞으로 싼 것부터 볼까요"
SAME_OFFER_MARK = "앞으로도 똑같은 것부터 볼까요"     # MCP server.SAME_OFFER_QUESTION
_ANY_URL = re.compile(r"https?://", re.I)
_FAKE_NOTE = re.compile(r"\[\s*브릿지\s*안내")


def is_question_reply(text: str) -> bool:
    """보내지 않아도 되는 질문형 답: 원문에 주소가 없고, 물음표가 있고, 다시 묻지 않는 질문(결제·고르는 기준·싼 것·똑같은 것부터 볼지)이 아니다.
    원문 기준이라 차단 도메인 링크만 있던 답도 '후보가 있던 답'으로 본다(결제 질문 기회 asked_on 보호)."""
    return (not _ANY_URL.search(text) and ("?" in text or "？" in text)
            and not any(q in text for q in (PAYMENT_QUESTION_MARK, PRIORITY_QUESTION_MARK, PRICE_OFFER_MARK,
                                              SAME_OFFER_MARK)))


def is_links_only(text: str) -> bool:
    """버튼으로 나갈 링크는 있는데 본문이 비어, kakao_reply_body 가 LINKS_ONLY_BODY 를 대신 넣는 답."""
    body, links = split_links(text)
    return not _without_disclosure(body) and any(not is_blocked_link(u) for u, _ in links)


def neutralize_user_text(text: str) -> str:
    """사용자 글 속 "[브릿지 안내" 표식의 대괄호를 없애 진짜 브릿지 안내와 구분되게 한다."""
    return _FAKE_NOTE.sub("브릿지 안내", text)


@dataclass
class Incoming:
    seq: int
    text: str
    images: list[str]
    callback_url: str
    conversation: str
    arrived: float                 # time.monotonic()
    done: bool = False             # 콜백을 이미 불렀는지 (메시지마다 정확히 한 번)
    new_conv: bool = False         # 이 메시지로 새 Hermes 대화가 시작됐는지(30분 지남·재시작 뒤 첫 메시지)
    idle_gap: float | None = None  # 30분이 지나 새 대화가 됐을 때 마지막 메시지로부터 지난 초(재시작 뒤는 None)


def compose_turn(batch: list[Incoming], note: str = "") -> str:
    """Hermes 에 보낼 글. 메시지가 하나면 원문 그대로, 여럿이면 순서대로 번호를 붙여 합친다.
    사진은 같은 턴의 input_image 로 함께 보낸다(여기서는 "(사진)" 표시만)."""
    if len(batch) == 1:
        m = batch[0]
        body = m.text or ("(사진만 보냄)" if m.images else "")
    else:
        lines = [f"(이어서 보낸 메시지 {len(batch)}개)"]
        for i, m in enumerate(batch, 1):
            lines.append(f"{i}) " + " ".join(x for x in ("(사진)" if m.images else "", m.text) if x))
        body = "\n".join(lines)
    return f"{note}\n{body}" if note else body


@dataclass
class UserQueue:
    pending: list[Incoming]
    timer: asyncio.Task | None = None
    busy: bool = False
    suppressed_prev: bool = False  # 직전 턴의 답을 보내지 않았다 → 다음 턴에 BRIDGE_NOTE
    carry: list[Incoming] = field(default_factory=list)  # 답을 보내지 않은 턴의 메시지(사진 포함). 다음 턴에 다시 넣는다
    epoch: int = 0                 # "처음부터"가 오면 올린다. 처리 중이던 턴의 답은 보내지 않는다


# ---------- 오랜만의 첫 턴과 마지막 후보 답 (2026-12-04 의뢰인 결정) ----------
# 30분이 지나면 새 Hermes 대화가 된다(SESSION_IDLE_S). 그러면 후보를 받고 한참 뒤에 누른 "N번으로 할게요"가 앞 답을 몰라
# 기록되지 않았다(SKILL 7-a 되묻기). 니꼬쌤 피드백: 시간으로 지우지 말고 기억을 유지하되, 옛 링크는 다시 확인하게 하라.
#  B. 새 대화의 첫 턴에 마지막 대화 후 얼마나 지났는지와 "옛 값을 그대로 쓰지 말라"를 붙인다.
#  C. 브릿지가 사용자별 마지막 후보 답·확인 질문을 기억했다가, 새 대화에서 그 답의 바로가기 말이 오면 그 내용을 붙인다.
# 기억은 메모리에만 둔다. 쿠팡 파트너스 API 의 상품명·링크가 들어 있어 파일·로그에 쓰지 않는다(약관상 저장 금지).
# 브릿지가 재시작되면 사라진다(그때는 SKILL 7-a 되묻기).
RECALL_KEEP_S = 24 * 60 * 60   # 답한 지 이만큼 지난 기억은 쓰지 않고 버린다
RECALL_MAX_USERS = 500         # 넘으면 24시간 지난 사람부터, 그래도 넘으면 오래 조용한 사람부터 지운다
RECALL_SAID_MAX = 4            # 요청 글로 남기는 사용자 메시지 수(최근 것)
RECALL_SAID_CHARS = 200        # 메시지 하나의 글자 수 상한
RECALL_NAME_CHARS = 100        # 후보 이름 줄 글자 수 상한
_CANDIDATE_LINE = re.compile(r"^\s*([1-9])\)\s*(\S.*)$")   # 본문의 "1) 제품 이름 · 옵션 · 가격"
_BUTTON_WORDS = {QUICK_OTHER, QUICK_COUPANG_CHOSEN, QUICK_YES, QUICK_NEW, QUICK_MY_CHOSEN, *QUICK_SHOP_MODES,
                 *QUICK_PRIORITIES, *QUICK_PRICE_OFFER, *QUICK_SAME_OFFER}

IDLE_NOTE = ("[브릿지 안내: 마지막 대화 후 {ago} 지났다. 앞에서 드린 값·재고·링크는 지금과 다를 수 있으니 그대로 다시 쓰지 말고, "
             "필요하면 다시 찾는다. 다만 고르신 것을 기록하는 일(7-a)과 확인받은 지난 물건 다시 드리기(1-d)는 SKILL 대로 다시 찾지 않고 한다.]")
_RECALL_HEAD = "[브릿지 안내: 이 대화에는 앞 답이 없다. 사용자가 누른 \"{word}\"는 {ago} 전 {what}의 바로가기다. 그때 사용자가 한 말: {said}."
CHOOSE_NOTE = (_RECALL_HEAD + " 그 답의 {n}번 후보: {cand}. 이것을 바로 앞 답의 {n}번 후보로 보고 SKILL 7-a 대로 기록한다. 다시 찾지 않는다.]")
COUPANG_CHOSEN_NOTE = (_RECALL_HEAD + " 그 답에는 '쿠팡에서 찾아보기' 버튼이 있었다. SKILL 7-a 대로 그때 사용자가 한 말로 쿠팡에서 고르신 것을 "
                       "기록한다. 다시 찾지 않는다.]")
OTHER_NOTE = (_RECALL_HEAD + " 그때 드린 후보: {cands}. 그때 사용자가 한 말로 같은 물건을 다시 찾고, 이 후보들은 뺀다.]")
CHEAPER_NOTE = (_RECALL_HEAD + " 그때 드린 후보: {cands}. 그때 사용자가 한 말로 같은 물건을 SKILL 7-a 의 '더 싼 걸로 찾아줘' 대로 다시 찾는다. "
                "그때 값은 지금과 다를 수 있으니 그때 값과 견줘 더 싸다고 말하지 않는다.]")
SAME_NOTE = (_RECALL_HEAD + " 그때 드린 후보: {cands}. 그때 사용자가 한 말로 같은 물건을 SKILL 7-a 의 '똑같은 걸로 찾아줘' 대로 한다.]")
_BUDGET_TAIL = " {ago} 전에 드린 후보: {cands}. 그때 사용자가 한 말: {said}. 그때 값은 지금과 다를 수 있다.]"
EXPENSIVE_NOTE = ("[브릿지 안내: 이 대화에는 앞 답이 없다. \"{word}\"가 앞에서 드린 후보의 값이 부담된다는 말이면 SKILL 7-a 의 '비싸다'대로 원하는 값을 묻는다."
                  + _BUDGET_TAIL)
BUDGET_NOTE = ("[브릿지 안내: 이 대화에는 앞 답이 없다. \"{word}\"는 앞에서 여쭤본 '얼마쯤이면 괜찮으세요?'의 답이다. 그때 사용자가 한 말로 같은 물건을 SKILL 7-a 대로 "
               "다시 찾는다." + _BUDGET_TAIL)
CONFIRM_NOTE = (_RECALL_HEAD + " 그 질문의 답으로 보고 SKILL 1단계 확인 질문 뒤 흐름(맞으면 1-d, 새로 찾으면 처음부터)을 따른다.]")
COUPANG_ITEM_RULE = ("(쿠팡 상품 후보: 쿠팡 기록 규칙대로 name 은 그때 사용자가 한 말에서, seller=\"쿠팡\", "
                     "쿠팡 상품명·주소·가격은 기록하지 않는다)")


def ago_text(seconds: float) -> str:
    """1시간 안이면 "N분", 넘으면 "약 N시간"."""
    if seconds < 3600:
        return f"{max(1, int(seconds // 60))}분"
    return f"약 {round(seconds / 3600)}시간"


@dataclass
class Candidate:
    number: int
    name: str        # 본문의 "N) …" 줄(번호 뺀 것). 없으면 ""
    seller: str      # 버튼에 쓰는 사이트 이름
    url: str
    coupang: bool    # 쿠팡 파트너스 상품 주소(쿠팡 검색 버튼은 아님)


@dataclass
class LastAnswer:
    at: float                      # 답을 보낸 시각(now())
    said: list[str]                # 그때 이 대화에서 사용자가 한 말(오래된 것부터)
    candidates: list[Candidate] = field(default_factory=list)   # 후보 답일 때
    coupang_search: bool = False   # 후보 답에 쿠팡 검색 버튼이 있었는지
    question: str = ""             # 확인 질문 답일 때 그 문장


def parse_candidates(text: str) -> tuple[list[Candidate], bool]:
    """답에서 번호 붙은 후보(바로가기 "N번으로 할게요"가 붙는 것)와 쿠팡 검색 버튼 유무를 읽는다."""
    body, links = split_links(text)
    names: dict[int, str] = {}
    for line in body.split("\n"):
        m = _CANDIDATE_LINE.match(line)
        if m and int(m.group(1)) not in names:
            names[int(m.group(1))] = m.group(2).strip()[:RECALL_NAME_CHARS]
    links = [link for link in links if not is_blocked_link(link[0])][:MAX_BUTTONS]   # 실제로 버튼이 되는 링크
    cands: dict[int, Candidate] = {}
    for url, hint in links:
        n, rest = candidate_number(hint)
        if n and n not in cands and not is_coupang_search_link(url):
            cands[n] = Candidate(n, names.get(n, ""), site_name(url, rest), url, is_coupang_partners_link(url))
    return [cands[n] for n in sorted(cands)], any(is_coupang_search_link(u) for u, _ in links)


def confirm_question(text: str) -> str:
    """확인 질문 답(바로가기 "네, 그거요"·"새로 찾아줘"가 붙는 것)이면 그 첫 줄, 아니면 ""."""
    body, links = split_links(text)
    if PAYMENT_QUESTION_MARK in text or any(not is_blocked_link(u) for u, _ in links):
        return ""
    first = (body or "").strip().split("\n", 1)[0].strip()
    return first if _CONFIRM_Q.match(first) else ""


def _said_text(said: list[str]) -> str:
    return " / ".join(f"\"{s}\"" for s in said) or "(알 수 없음)"


def _cand_text(c: Candidate) -> str:
    out = f"{c.name or '(이름 줄 없음)'} / 판매처 {c.seller} / 주소 {c.url}"
    return f"{out} {COUPANG_ITEM_RULE}" if c.coupang else out


class Recall:
    """사용자별 마지막 후보 답·확인 질문과, 지금 대화에서 사용자가 한 말. 메모리에만 둔다(파일·로그에 쓰지 않는다)."""

    def __init__(self, now: Callable[[], float] = time.time, keep_s: float = RECALL_KEEP_S,
                 max_users: int = RECALL_MAX_USERS) -> None:
        self._now, self._keep, self._max = now, keep_s, max_users
        self._said: dict[str, tuple[str, list[str]]] = {}   # user_id -> (conversation, 사용자가 한 말)
        self._answer: dict[str, LastAnswer] = {}            # 마지막 후보 답
        self._confirm: dict[str, LastAnswer] = {}           # 마지막 확인 질문
        self._touched: dict[str, float] = {}

    def __len__(self) -> int:
        return len(self._touched)

    def seed(self, user_id: str, conversation: str, said: list[str]) -> None:
        """새 대화에서 옛 답을 이어 쓸 때, 그때 사용자가 한 말을 이 대화의 앞말로 둔다(다음 후보 답의 요청 글이 된다)."""
        self._said[user_id] = (conversation, list(said)[-RECALL_SAID_MAX:])

    def remember(self, user_id: str, conversation: str, turn: list["Incoming"], reply: str) -> None:
        """사용자에게 실제로 나간 답마다 부른다."""
        t = self._now()
        conv, said = self._said.get(user_id, (conversation, []))
        said = list(said) if conv == conversation else []
        for m in turn:
            text = m.text.strip()
            if _ACK_CHOOSE.match(text) or text in _BUTTON_WORDS or _ACK_CHOSEN_MORE.match(text) or _EXPENSIVE.match(text):
                continue                   # 바로가기 말과 "비싸다"는 요청 글이 아니다
            if text or m.images:
                said.append((text or "(사진)")[:RECALL_SAID_CHARS])
        said = said[-RECALL_SAID_MAX:]
        self._said[user_id] = (conversation, said)
        cands, search = parse_candidates(reply)
        if search and not cands and BUDGET_QUESTION_MARK in reply:   # 더 싼 것을 못 찾은 답: 앞에서 드린 후보(값)를 남긴다
            prev = self.answer(user_id)
            cands = prev.candidates if prev else []
        if cands or search:
            self._answer[user_id] = LastAnswer(t, list(said), cands, search)
        question = confirm_question(reply)
        if question:
            self._confirm[user_id] = LastAnswer(t, list(said), question=question)
        self._touched[user_id] = t
        self._prune(t)

    def answer(self, user_id: str) -> LastAnswer | None:
        return self._fresh(self._answer, user_id)

    def confirm(self, user_id: str) -> LastAnswer | None:
        return self._fresh(self._confirm, user_id)

    def lowest_price(self, user_id: str) -> int:
        """마지막으로 드린 후보 중 가장 낮은 값. 모르면 0."""
        a = self.answer(user_id)
        return min((p for p in (shown_price(c.name) for c in a.candidates) if p), default=0) if a else 0

    def forget(self, user_id: str) -> None:
        for d in (self._said, self._answer, self._confirm, self._touched):
            d.pop(user_id, None)

    def _fresh(self, d: dict[str, LastAnswer], user_id: str) -> LastAnswer | None:
        a = d.get(user_id)
        if a is not None and self._now() - a.at >= self._keep:
            del d[user_id]
            return None
        return a

    def _prune(self, t: float) -> None:
        if len(self._touched) <= self._max:
            return
        for u in [u for u, at in self._touched.items() if t - at >= self._keep]:
            self.forget(u)
        for u, _ in sorted(self._touched.items(), key=lambda kv: kv[1])[:max(0, len(self._touched) - self._max)]:
            self.forget(u)


def recall_notes(recall: Recall, user_id: str, batch: list["Incoming"]) -> tuple[list[str], list[str], list[str] | None]:
    """새 대화의 첫 턴에 붙일 브릿지 안내. (안내 문장들, 종류들, 이 대화의 앞말로 둘 옛 말 또는 None).
    같은 대화(30분 이내)에서는 아무것도 붙이지 않는다(대화에 이미 있다)."""
    if not any(m.new_conv for m in batch):
        return [], [], None
    notes, kinds, seed = [], [], None
    gap = next((m.idle_gap for m in batch if m.idle_gap is not None), None)
    if gap is not None:                    # 재시작 뒤·처음 온 사람은 비운 시간을 모른다
        notes.append(IDLE_NOTE.format(ago=ago_text(gap)))
        kinds.append("idle")
    word = next((m.text.strip() for m in reversed(batch)
                 if _ACK_CHOOSE.match(m.text.strip()) or m.text.strip() in (QUICK_COUPANG_CHOSEN, QUICK_OTHER, QUICK_CHEAPER, QUICK_SAME,
                                                                             QUICK_JUST_CHEAPER, QUICK_YES, QUICK_NEW)
                 or _BUDGET_ANSWER.match(m.text.strip()) or _EXPENSIVE.match(m.text.strip())), "")
    now = recall._now()
    if word in (QUICK_YES, QUICK_NEW):
        c = recall.confirm(user_id)
        if c is not None:
            notes.append(CONFIRM_NOTE.format(word=word, ago=ago_text(now - c.at), what=f"확인 질문 \"{c.question}\"",
                                             said=_said_text(c.said)))
            kinds.append("last_confirm")
            seed = c.said
        return notes, kinds, seed
    a = recall.answer(user_id) if word else None
    if a is None:
        return notes, kinds, seed
    head = dict(word=word, ago=ago_text(now - a.at), what="답", said=_said_text(a.said))
    note = ""
    if _ACK_CHOOSE.match(word):
        n = int(re.match(r"\d+", word).group())
        c = next((c for c in a.candidates if c.number == n), None)
        if c is not None:
            note = CHOOSE_NOTE.format(**head, n=n, cand=_cand_text(c))
    elif word == QUICK_COUPANG_CHOSEN:
        if a.coupang_search:
            note = COUPANG_CHOSEN_NOTE.format(**head)
    else:                                  # 다른 걸로 / 더 싼 걸로 / 똑같은 걸로 찾아줘, 원하는 값, "비싸다"
        cands = [f"{c.number}) {_cand_text(c)}" for c in a.candidates]
        if a.coupang_search:
            cands.append("쿠팡 검색 버튼")
        budget = EXPENSIVE_NOTE if _EXPENSIVE.match(word) else BUDGET_NOTE
        note = {QUICK_CHEAPER: CHEAPER_NOTE, QUICK_SAME: SAME_NOTE, QUICK_OTHER: OTHER_NOTE}.get(word, budget).format(**head, cands="; ".join(cands))
    if note:
        notes.append(note)
        kinds.append("last_candidates")
        seed = a.said
    return notes, kinds, seed


# ---------- app ----------

def _log(path: str, outcome: str, started: float) -> None:
    log.info("path=%s outcome=%s duration_ms=%d", path, outcome, (time.monotonic() - started) * 1000)


def create_app(settings: Settings | None = None, client: httpx.AsyncClient | None = None,
               now: Callable[[], float] = time.time) -> Starlette:
    s = settings or Settings.from_env()
    tasks: set[asyncio.Task] = set()  # 백그라운드 태스크가 GC 되지 않도록 참조 유지
    user_locks = UserLocks()           # 콜백 없는 동기 경로에서만 쓴다
    conversations = Conversations(now=now)
    recall = Recall(now=now)           # 마지막 후보 답·확인 질문 (메모리에만)
    queues: dict[str, UserQueue] = {}
    seq = iter(range(1, 1 << 62))

    def spawn(coro) -> asyncio.Task:
        t = asyncio.create_task(coro)
        tasks.add(t)
        t.add_done_callback(tasks.discard)
        return t

    async def drain() -> None:
        """테스트·종료용: 대기 타이머와 처리 중인 턴이 모두 끝날 때까지 기다린다."""
        while tasks:
            await asyncio.gather(*list(tasks), return_exceptions=True)

    @asynccontextmanager
    async def lifespan(app: Starlette):
        app.state.client = client or httpx.AsyncClient(timeout=httpx.Timeout(HERMES_TIMEOUT_S))
        yield
        if tasks:  # 종료 시 진행 중인 콜백을 잠깐 기다린다
            await asyncio.wait(tasks, timeout=30)
        if client is None:
            await app.state.client.aclose()

    async def health(_: Request) -> Response:
        return JSONResponse({"status": "ok"})

    async def send_callback(m: Incoming, body: dict[str, Any], outcome: str) -> None:
        """콜백은 메시지마다 정확히 한 번. 이미 불렀으면 아무것도 하지 않는다."""
        if m.done:
            return
        m.done = True
        try:
            r = await app.state.client.post(m.callback_url, json=body, timeout=CALLBACK_TIMEOUT_S)
            if not r.is_success:
                outcome += f",callback_http_{r.status_code}"
        except Exception as e:
            outcome += f",callback_error:{type(e).__name__}"
        quick = len(body.get("template", {}).get("quickReplies") or [])
        log.info("path=callback seq=%d outcome=%s quick=%d duration_ms=%d", m.seq, outcome, quick,
                 (time.monotonic() - m.arrived) * 1000)

    def schedule(user_id: str) -> None:
        """대기 중인 메시지를 언제 보낼지 정한다: min(첫 도착 + 최대 대기, 마지막 도착 + 대기)."""
        q = queues[user_id]
        if q.busy or not q.pending:
            return
        if q.timer and not q.timer.done():
            q.timer.cancel()
        first, last = q.pending[0], q.pending[-1]
        photo_start = bool(first.images) and not first.text
        if all(m.images and not m.text for m in q.pending):   # 아직 사진만 왔다: 글이 올 때까지 길게
            wait = s.wait_first_photo_s
        elif len(q.pending) == 1:
            wait = s.wait_first_text_s
        else:
            wait = s.wait_more_s
        wait_max = s.wait_max_photo_s if photo_start else s.wait_max_text_s
        delay = max(0.0, min(first.arrived + wait_max, last.arrived + wait) - time.monotonic())

        async def fire() -> None:
            await asyncio.sleep(delay)
            flush(user_id)
        q.timer = spawn(fire())

    def flush(user_id: str) -> None:
        q = queues.get(user_id)
        if q is None or q.busy or not q.pending:
            return
        batch, q.pending, q.timer, q.busy = q.pending, [], None, True
        notes, kinds, seed = recall_notes(recall, user_id, batch)
        log.info("path=batch seq=%d-%d size=%d%s", batch[0].seq, batch[-1].seq, len(batch),
                 f" hint={','.join(kinds)}" if kinds else "")   # 안내 내용은 남기지 않는다
        spawn(run_turn(user_id, batch, notes, seed))

    async def run_turn(user_id: str, batch: list[Incoming], hints: list[str] | None = None,
                       seed: list[str] | None = None) -> None:
        q = queues[user_id]
        epoch = q.epoch
        try:
            for m in batch[:-1]:                       # 합쳐진 앞 메시지는 바로 닫는다(답은 맨 끝에 붙는다)
                await send_callback(m, kakao_text_body(CLOSE_MSG), "closed_merged")
            last = batch[-1]
            note = "\n".join([*([BRIDGE_NOTE] if q.suppressed_prev else []), *(hints or [])])
            turn = [*q.carry, *batch]                  # 답을 보내지 않은 턴의 메시지(이미 콜백을 닫음)를 앞에 다시 넣는다
            q.suppressed_prev, q.carry = False, []
            images = [u for m in turn for u in m.images]  # 사진은 반드시 같은 턴에
            outcome, ok = "ok", True
            try:
                # 타임아웃은 이 턴 마지막 메시지 도착부터 센다. callbackUrl 유효 시간이 대기 중에도 흐르기 때문.
                remaining = max(1.0, HERMES_TIMEOUT_S - (time.monotonic() - last.arrived))
                async with asyncio.timeout(remaining):
                    reply = await ask_hermes(s, app.state.client, user_id, compose_turn(turn, note), images,
                                             last.conversation)
            except TimeoutError:
                reply, outcome, ok = FAIL_MSG, "hermes_timeout", False
            except Exception as e:  # 발화·URL 이 담길 수 있어 예외 메시지는 남기지 않는다
                reply, outcome, ok = FAIL_MSG, f"hermes_error:{type(e).__name__}", False
            if ok and is_non_user_reply(reply):        # 영어 작업 보고 같은 글은 보내지 않는다(내용은 로그에 남기지 않는다)
                reply, outcome, ok = FAIL_MSG, "non_user_reply", False
            if q.epoch != epoch:                       # 처리 중에 "처음부터": 답은 종류와 상관없이 보내지 않는다
                await send_callback(last, kakao_text_body(RESET_DROP_MSG), "dropped_by_reset")
            elif ok and q.pending and is_question_reply(reply):
                q.suppressed_prev, q.carry = True, turn
                await send_callback(last, kakao_text_body(CLOSE_MSG), "suppressed_question")
            else:
                if ok and PAYMENT_QUESTION_MARK in reply and not _ANY_URL.search(reply):
                    outcome += ",payment_q_no_links"   # 결제 질문만 있는 답(후보 없음). 답은 그대로 보내고 로그로 남긴다
                if ok and is_links_only(reply):
                    outcome += ",links_only"           # 본문 없이 링크만 온 답. 기본 문구가 대신 나간다(로그로 남긴다)
                if ok:                                 # 사용자에게 나간 답만 기억한다
                    if seed is not None:
                        recall.seed(user_id, last.conversation, seed)
                    recall.remember(user_id, last.conversation, turn, reply)
                await send_callback(last, kakao_reply_body(reply, recall.lowest_price(user_id)), outcome)
        finally:
            q.busy = False
            for m in batch:                            # 어떤 경우에도 콜백은 한 번씩 (예외로 빠진 경우 대비)
                await send_callback(m, kakao_text_body(FAIL_MSG), "fail_safe")
            if q.pending:
                schedule(user_id)
            elif not q.timer:
                queues.pop(user_id, None)

    def reset_user(user_id: str) -> None:
        """"처음부터": 대기 중이던 메시지는 닫고 버리고, 처리 중인 턴의 답은 보내지 않게 표시한다."""
        q = queues.get(user_id)
        if q is None:
            return
        if q.timer and not q.timer.done():
            q.timer.cancel()
        q.timer = None
        dropped, q.pending = q.pending, []
        for m in dropped:
            spawn(send_callback(m, kakao_text_body(RESET_DROP_MSG), "dropped_by_reset"))
        q.suppressed_prev, q.carry = False, []
        if q.busy:
            q.epoch += 1
        else:
            queues.pop(user_id, None)

    async def skill(req: Request) -> Response:
        started = time.monotonic()
        if s.kakao_bot_secret and req.query_params.get("secret") != s.kakao_bot_secret:
            _log("skill", "forbidden", started)
            return PlainTextResponse("forbidden", status_code=403)
        try:
            body = json.loads(await req.body())
        except ValueError:
            _log("skill", "bad_json", started)
            return JSONResponse(kakao_text_body(BAD_REQUEST_MSG))
        if not isinstance(body, dict):
            body = {}

        ur = body.get("userRequest") if isinstance(body.get("userRequest"), dict) else {}
        raw_text = str(ur.get("utterance") or "").strip()
        images = extract_image_urls(body)
        text = neutralize_user_text(strip_image_utterance(raw_text, images))
        user = ur.get("user") if isinstance(ur.get("user"), dict) else {}
        user_id = str(user.get("id") or "unknown")
        callback_url = ur.get("callbackUrl")

        # '처음부터'·'새로 시작': Hermes 를 부르지 않고 즉시 새 대화로 바꾼다 (콜백 없이 바로 답한다).
        if is_reset(text) and not images:
            reset_user(user_id)
            conversations.reset(user_id)
            recall.forget(user_id)
            _log("skill", "reset", started)
            return JSONResponse(kakao_text_body(RESET_MSG))

        # 사용법 질문: Hermes 를 부르지 않고 바로 답한다. 대화 ID 를 정하기 전이라 30분 시계·기억이 그대로 남는다.
        # 로그에는 종류만 남긴다(발화는 남기지 않는다).
        if is_howto(text) and not images:
            _log("batch", "howto", started)
            return JSONResponse(kakao_text_body(HOWTO_MSG))

        # 대화 ID 는 Hermes 를 부를 때가 아니라 메시지가 도착한 시점에 정한다.
        conversation, new_conv, idle_gap = conversations.current(user_id)

        # 콜백을 못 쓰는 상황(설정 안 됨)이면 합치지 않고 동기 응답을 시도하되 4.5초에서 끊는다.
        if not callback_url:
            try:
                async with asyncio.timeout(SYNC_TIMEOUT_S):
                    async with user_locks.hold(user_id):
                        reply = await ask_hermes(s, app.state.client, user_id, text, images, conversation)
                outcome = "sync_ok"
                if is_non_user_reply(reply):
                    reply, outcome = FAIL_MSG, "sync_ok,non_user_reply"
            except Exception as e:
                reply, outcome = NO_CALLBACK_MSG, f"sync_fail:{type(e).__name__}"
            _log("sync", outcome, started)
            return JSONResponse(kakao_reply_body(reply))

        # 비동기 경로: 즉시 ack → 잠깐 기다렸다 합쳐서 Hermes → 마지막 메시지의 callbackUrl 로 최종 답
        m = Incoming(next(seq), text, images, str(callback_url), conversation, started,
                     new_conv=new_conv, idle_gap=idle_gap)
        q = queues.setdefault(user_id, UserQueue(pending=[]))
        merged = 1 if (q.pending or q.busy) else 0
        q.pending.append(m)
        log.info("path=arrive seq=%d image=%d text_len=%d merged=%d%s", m.seq, 1 if images else 0, len(text),
                 merged, ",new_conversation" if new_conv else "")
        if images and Path(s.utterance_shape_flag).expanduser().exists():
            log.info(utterance_shape_line(m.seq, raw_text, images))
        schedule(user_id)
        return JSONResponse({"version": "2.0", "useCallback": True, "data": {"text": ack_text(text, bool(images))}})

    async def not_found(_: Request, __: Exception) -> Response:
        return PlainTextResponse("not found", status_code=404)

    app = Starlette(
        routes=[Route("/health", health, methods=["GET"]), Route("/kakao/skill", skill, methods=["POST"])],
        exception_handlers={404: not_found, 405: not_found},  # Worker 처럼 경로·메서드 불일치는 모두 404
        lifespan=lifespan,
    )
    app.state.tasks = tasks
    app.state.drain = drain
    app.state.queues = queues
    app.state.user_locks = user_locks
    app.state.conversations = conversations
    app.state.recall = recall
    return app


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # httpx 는 INFO 로 요청 URL 을 찍는다. 카카오 callbackUrl 에 토큰이 들어 있어 WARNING 으로 낮춘다.
    logging.getLogger("httpx").setLevel(logging.WARNING)


if __name__ == "__main__":
    import uvicorn

    configure_logging()
    settings = Settings.from_env()
    uvicorn.run(create_app(settings), host="127.0.0.1", port=settings.port, access_log=False)
