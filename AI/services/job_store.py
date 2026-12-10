"""추천 job 의 상태 스냅샷을 남기고 다시 꺼낸다.

되묻는 동안 job 은 멈춰 있다. 답이 왔을 때 이어 돌리려면 멈춘 시점의 값이
남아 있어야 한다. 원래 질의가 무엇이었는지, 무엇을 물었는지, 몇 번 물었는지를
모르면 답만 가지고는 아무것도 할 수 없다.

최근 검색(recent_queries)도 여기서 읽는다. 점수의 "최근 관심사" 항목이 쓴다.

조건 수정(S7)도 같은 자리를 쓴다. 직전 job 의 후보와 조건을 꺼내 쓰면 같은
검색을 처음부터 다시 하지 않아도 된다.

무엇을 담을지는 부르는 쪽이 정한다. 되묻기는 경로를 돌기 전이라 담을 것이
적고, 조건 수정은 후보까지 담는다. 여기서 한 벌로 정해 두면 둘 중 하나는
필요 없는 것을 지고 다니거나 필요한 것을 잃는다.

DB 모듈은 함수 안에서 가져온다. 최상단에서 가져오면 키 없이는 이 모듈을
불러오지도 못한다.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger(__name__)

_TABLE = "recommendation_jobs"

# 이어 돌리기에 읽는 컬럼
기본_컬럼 = "id, user_id, status, state_snapshot"


async def save_snapshot(job_id: str, snapshot: dict[str, Any]) -> None:
    """멈춘 시점의 값을 남긴다.

    JSON 으로 옮길 수 있는 값만 담는다. datetime 같은 것을 넣으면 저장할 때
    터지는데, 그 시점은 이미 사용자가 답을 보낸 뒤라 되돌릴 수 없다.
    """
    import asyncio

    from db.supabase_client import get_supabase

    def _쓰기() -> None:
        get_supabase().table(_TABLE).update(
            {"state_snapshot": snapshot}
        ).eq("id", job_id).execute()

    await asyncio.to_thread(_쓰기)


async def load_job(job_id: str, columns: str = 기본_컬럼) -> dict[str, Any] | None:
    """job 하나를 읽는다. 없으면 None.

    columns 는 읽을 컬럼이다. 조건 수정은 이전 job 의 결과, 질의 해석, 고른 선택지까지 읽는다.
    """
    import asyncio

    from db.supabase_client import get_supabase

    def _읽기() -> list[dict]:
        return (
            get_supabase().table(_TABLE)
            .select(columns)
            .eq("id", job_id)
            .limit(1)
            .execute()
        ).data or []

    행 = await asyncio.to_thread(_읽기)
    if not 행:
        logger.warning("job %s 를 찾지 못했다", job_id)
        return None
    return 행[0]


# 최근 검색을 고르려고 읽는 행 수. 같은 문장이 연달아 있어도 limit 개를 채울 만큼
최근_읽을_행 = 20


async def recent_queries(
    user_id: str,
    *,
    exclude_job_id: str | None = None,
    limit: int = 3,
    days: int = 30,
) -> list[str]:
    """이 사용자가 최근 days 일 안에 본인 기준으로 검색한 문장, 최근 것부터 limit 개.

    완료된 조건 탐색(S2_SEARCH) 중 본인 기준(SELF)만 읽는다. 다른 사람 선물용 검색은
    내 취향이 아니다. 지금 돌고 있는 job 은 빼고, 같은 문장은 한 번만 센다.
    읽지 못하면 빈 목록이다. 이력은 점수의 덤이라 추천을 실패로 만들지 않는다.
    """
    import asyncio

    기한 = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    def _읽기() -> list[dict]:
        from db.supabase_client import get_supabase

        return (
            get_supabase().table(_TABLE)
            .select("id, raw_query")
            .eq("user_id", user_id)
            .eq("status", "COMPLETED")
            .eq("scenario", "S2_SEARCH")
            .eq("basis", "SELF")
            .gte("created_at", 기한)
            .order("created_at", desc=True)
            .limit(최근_읽을_행)
            .execute()
        ).data or []

    try:
        행들 = await asyncio.to_thread(_읽기)
    except Exception:
        logger.warning("최근 검색을 읽지 못했다. 이력 없이 간다 user=%s", user_id, exc_info=True)
        return []

    문장들: list[str] = []
    for 행 in 행들:
        문장 = (행.get("raw_query") or "").strip()
        if not 문장 or 행.get("id") == exclude_job_id or 문장 in 문장들:
            continue
        문장들.append(문장)
        if len(문장들) >= limit:
            break
    return 문장들
