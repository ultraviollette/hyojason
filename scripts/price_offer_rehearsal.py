"""싼 것부터 볼지 여쭤보는 질문을 사흘 기다리지 않고 카톡에서 보기 위한 연습 스크립트(2-9절).

    cd mcp
    uv run python ../scripts/price_offer_rehearsal.py start <client_id>   # 프로필을 따로 두고 연습 상태로
    uv run python ../scripts/price_offer_rehearsal.py stop <client_id>    # 원래 프로필로 되돌리기

start: 프로필 원본을 <client_id>.yaml.rehearsal 로 복사해 두고, 기준을 "똑같은 게 중요"로, 싼 걸로 고른 날을 어제·그제로 넣는다.
stop: 원본을 되돌린다. 연습하는 동안 그 프로필에 남은 것(고른 물건, 바뀐 기준)은 모두 사라진다.
다른 분의 프로필은 건드리지 않는다. 프로필 내용은 출력하지 않는다.
"""
import argparse
import os
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("HYOJASON_CLIENTS_DIR", str(ROOT / "clients"))
sys.path.insert(0, str(ROOT / "mcp"))

from shopping_tools import profiles  # noqa: E402


def start(client_id: str) -> str:
    path = profiles._path(client_id)
    backup = path.with_name(path.name + ".rehearsal")
    if not path.exists():
        return f"프로필이 없어요: {path}"
    if backup.exists():
        return "이미 연습 중이에요. 먼저 stop 을 해 주세요."
    shutil.copy2(path, backup)
    p = profiles.get_profile(client_id)
    today = datetime.now(profiles.KST).date()
    p["preferences"].update(priority="same", price_offered_on="", same_offered_on="",
                            price_pick_dates=[(today - timedelta(days=d)).isoformat() for d in (2, 1)])
    profiles._write(p)
    return "연습을 시작했어요. 싼 걸로 찾아 하나만 고르시면 질문이 나와요."


def stop(client_id: str) -> str:
    path = profiles._path(client_id)
    backup = path.with_name(path.name + ".rehearsal")
    if not backup.exists():
        return "연습 중이 아니에요. 바꾼 것은 없어요."
    os.replace(backup, path)
    return "원래 프로필로 되돌렸어요."


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("action", choices=("start", "stop"))
    a.add_argument("client_id")
    args = a.parse_args()
    print((start if args.action == "start" else stop)(args.client_id))
