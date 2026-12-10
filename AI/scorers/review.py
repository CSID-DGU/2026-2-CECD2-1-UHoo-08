"""후기 일치. 질의와 관련된 후기가 좋게 말하는지 나쁘게 말하는지.

상품마다 질의 벡터와 가장 가까운 후기 조각 몇 개를 가져와, 관련 기준을 넘는 조각만 본다.
조각마다 미리 분류해 둔 감성(1 긍정, 0 중립, -1 부정)을 부호로 쓴다.

    부호_합 = Σ(감성 × 유사도)        ← 분류된 관련 조각만
    유사도_합 = Σ(유사도)              ← 중립(0)은 여기에만 들어가 점수를 50 쪽으로 묽힌다
    raw = 부호_합 / 유사도_합           ← -1 ~ 1
    점수 = 50 + 50 × raw               ← 전부 부정 0점, 반반 50점, 전부 긍정 100점

예: 긍정 0.7, 0.7, 0.7 과 부정 0.8 → raw = (2.1 − 0.8) / 2.9 = 0.45 → 72.4점.
부정 조각은 질의와 가까울수록(유사도가 클수록) 점수를 더 깎는다.

질의와 가깝기만 하면 점수를 올리던 예전 방식은 "촉촉하다더니 건조해요" 같은 후기도
"촉촉" 질의에 점수를 줬다. 부호를 곱하면 이런 후기가 점수를 깎는다.

- 질의 벡터가 없거나 후기가 없는 상품은 None 이다.
- 감성이 하나도 분류되지 않은 상품(일괄 분류 전)은 예전 계산(유사도 평균 × 100)으로 돈다.
- 분류된 조각은 있는데 관련 기준을 넘는 분류된 조각이 없으면 None 이다. 이 질의에 대해
  말하는 후기가 없다는 뜻이고, 0점(나쁜 후기)과 다르다.

상품마다 DB 를 한 번씩 부르므로 동시에 부르는 수를 묶어 둔다. 후보가 30개일 때
한꺼번에 부르면 DB 연결이 모자란다.

DB 모듈은 함수 안에서 가져온다. 최상단에서 가져오면 키 없이는 이 모듈을
불러오지도 못한다.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from contracts.score import ScoreContext

logger = logging.getLogger(__name__)

# 상품 하나에서 비교할 후기 수
비교_후기_수 = 10
# 동시에 부르는 DB 조회 수
동시_조회_상한 = 8
# 이 유사도 이상인 조각만 질의와 관련된 후기로 본다.
# 실측(2026-12-10, 상품 10개 × 질의 5개 "촉촉한", "매트한", "자극 없는", "커버력 좋은", "향이 좋은",
# 상위 10개 유사도 500개): 사분위 0.468 / 0.525 / 0.573, 1위 중앙값 0.637, 10위 중앙값 0.435.
# 0.45 면 80% 가 남고 각 상품의 아래쪽 꼬리만 빠진다. 0.5 면 "자극 없는"(중앙값 0.408)에서
# 대부분의 상품이 None 이 된다.
관련_기준 = 0.45


def 감성_점수(후기들: list[dict[str, Any]]) -> float | None:
    """관련된 분류 조각의 부호 × 유사도 가중 평균을 0~100 으로. 쓸 조각이 없으면 None."""
    관련_분류 = [
        h for h in 후기들
        if h["similarity"] >= 관련_기준 and h.get("sentiment") is not None
    ]
    if not 관련_분류:
        return None
    부호_합 = sum(h["sentiment"] * h["similarity"] for h in 관련_분류)
    유사도_합 = sum(h["similarity"] for h in 관련_분류)
    raw = 부호_합 / 유사도_합
    return round(50 + 50 * raw, 2)


def 유사도_평균_점수(후기들: list[dict[str, Any]]) -> float:
    """감성을 모를 때의 예전 계산. 가까운 후기 유사도 평균 × 100."""
    평균 = sum(h["similarity"] for h in 후기들) / len(후기들)
    return round(max(0.0, min(1.0, 평균)) * 100, 2)


def 분류_전인가(후기들: list[dict[str, Any]]) -> bool:
    """가져온 조각 중 감성이 분류된 것이 하나도 없으면 참."""
    return all(h.get("sentiment") is None for h in 후기들)


async def review(products: list[dict[str, Any]], ctx: ScoreContext) -> dict[str, float | None]:
    if not ctx.intent_vector:
        return {p["product_id"]: None for p in products}

    from db.vector_search import match_reviews

    문 = asyncio.Semaphore(동시_조회_상한)
    예전_계산_상품: list[str] = []

    async def _한_상품(pid: str) -> float | None:
        async with 문:
            후기들 = await asyncio.to_thread(match_reviews, ctx.intent_vector, pid, 비교_후기_수)
        if not 후기들:
            return None
        if 분류_전인가(후기들):
            예전_계산_상품.append(pid)
            return 유사도_평균_점수(후기들)
        return 감성_점수(후기들)

    아이디 = [p["product_id"] for p in products]
    점수들 = await asyncio.gather(*(_한_상품(pid) for pid in 아이디))
    if 예전_계산_상품:
        logger.warning("후기 감성이 분류되지 않은 상품 %d개는 유사도 평균으로 계산했다", len(예전_계산_상품))
    return dict(zip(아이디, 점수들))
