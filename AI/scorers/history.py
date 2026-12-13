"""최근 관심사. 후보 상품이 사용자의 최근 검색과 얼마나 가까운지.

후보는 이번 질의로만 찾는다. 과거 검색은 후보를 끌고 가지 않고, 여기서 작은 비중의
점수로만 반영한다. 순위를 뒤집기보다 비슷한 후보 사이의 순서를 정하는 정도다.

최근 검색을 이어 붙인 임베딩(history_vector)과 상품 특징 벡터의 코사인 유사도를 구한 뒤,
이번 후보 안에서 가장 낮은 것을 0, 가장 높은 것을 100 으로 편다. 유사도 절댓값은 좁은
범위에 몰려 있어 그대로 쓰면 후보끼리 차이가 나지 않는다. 모두 같으면 50 이다.

최근 검색이 없으면(본인 기준이 아니거나 검색 기록이 없음) 모두 None 이다. 특징 벡터가
아직 없는 상품도 None 이다.

DB 모듈은 함수 안에서 가져온다.
"""
from __future__ import annotations

import asyncio
import math
from typing import Any

from contracts.score import ScoreContext


def 코사인(가: list[float], 나: list[float]) -> float | None:
    """두 벡터의 코사인 유사도. 길이가 다르거나 0 벡터면 None."""
    if len(가) != len(나):
        return None
    크기 = math.sqrt(sum(x * x for x in 가)) * math.sqrt(sum(y * y for y in 나))
    if 크기 == 0:
        return None
    return sum(x * y for x, y in zip(가, 나)) / 크기


def 펴기(유사도: dict[str, float | None]) -> dict[str, float | None]:
    """후보 안에서 최소를 0, 최대를 100 으로 편다. None 은 그대로 둔다. 모두 같으면 50."""
    값들 = [v for v in 유사도.values() if v is not None]
    if not 값들:
        return dict(유사도)
    낮음, 높음 = min(값들), max(값들)
    return {
        pid: None if v is None
        else 50.0 if 높음 == 낮음
        else round((v - 낮음) / (높음 - 낮음) * 100, 2)
        for pid, v in 유사도.items()
    }


async def history(products: list[dict[str, Any]], ctx: ScoreContext) -> dict[str, float | None]:
    ids = [p["product_id"] for p in products]
    if not ctx.history_vector or not ids:
        return {pid: None for pid in ids}
    from db.vector_search import get_product_vectors

    벡터들 = await asyncio.to_thread(get_product_vectors, ids)
    유사도 = {
        pid: 코사인(ctx.history_vector, 벡터들[pid]) if pid in 벡터들 else None
        for pid in ids
    }
    return 펴기(유사도)
