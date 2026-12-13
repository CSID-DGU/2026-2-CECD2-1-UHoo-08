"""후보를 찾을 검색 문장과 그 임베딩을 만든다.

상품 임베딩은 상품 특징을 문장으로 풀어 만들었다(feature_text_builder). 질의도
같은 말투로 풀어 붙여야 가까운 상품이 잡힌다. "매트 쿠션" 보다 "매트한 마무리의
쿠션 제품" 이 상품 문장과 더 가깝다.

순서는 이렇다.
    질의 원문 + 특징 조건을 상품 문장 말투로 푼 것 + 문장으로 남은 조건 + 더할 조건

검색 문장에는 이번 질의만 담는다. 과거 맥락을 붙이면 과거가 후보 자체를 끌고 간다.
매트만 찾던 사람이 촉촉한 제품을 물으면 매트한 제품이 잡힌다. 사용자의 최근 검색은
후보를 찾은 뒤 점수 단계에서 작은 비중으로만 반영한다(history_vector).

임베딩, DB 모듈은 함수 안에서 가져온다. 최상단에서 가져오면 키와 모델 없이는 이
모듈을 불러오지도 못한다.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Iterable

from contracts.query_spec import QuerySpec, Target

logger = logging.getLogger(__name__)


def _특징_문장(spec: QuerySpec) -> str:
    """특징 조건을 상품 문장 말투로 푼다. 풀 수 없으면 빈 문자열."""
    if not spec.category or not spec.features:
        return ""
    from services.feature_text_builder import build_product_text

    try:
        return build_product_text(spec.category, spec.features).strip()
    except Exception:
        # 특징 문장은 검색을 돕는 덤이다. 못 만들어도 원문으로 찾을 수 있다.
        logger.warning("검색 문장: 특징 조건을 문장으로 풀지 못했다 %s", spec.features, exc_info=True)
        return ""


def build(spec: QuerySpec, raw_query: str | None, extra_conditions: Iterable[str] = ()) -> str:
    """검색 문장. 빈 조각과 겹치는 조각은 뺀다."""
    조각들 = [raw_query or "", _특징_문장(spec), *spec.conditions, *extra_conditions]
    return " ".join(dict.fromkeys(c.strip() for c in 조각들 if c and c.strip()))


async def embed(text: str) -> list[float]:
    from services.embedding_service import EmbeddingService

    return await asyncio.to_thread(EmbeddingService.get().embed, text)


async def query_vector(
    spec: QuerySpec,
    raw_query: str | None,
    *,
    user_id: str | None,
    extra_conditions: Iterable[str] = (),
) -> tuple[str, list[float] | None]:
    """(검색 문장, 임베딩). 검색할 말이 하나도 없으면 임베딩은 None 이다.

    user_id 는 받기만 한다. 최근 검색은 history_vector 가 따로 만들어 점수에서 쓴다.
    """
    문장 = build(spec, raw_query, extra_conditions)
    if not 문장:
        return "", None
    return 문장, await embed(문장)


async def history_vector(
    spec: QuerySpec, user_id: str | None, job_id: str | None,
) -> list[float] | None:
    """사용자의 최근 검색을 이어 붙여 한 번 임베딩한 벡터. 점수의 "최근 관심사" 항목이 쓴다.

    본인 기준이고 user_id 가 있을 때만 만든다. 다른 사람 선물용, 전체 인기 기준에서는
    요청한 사람의 취향이 결과를 흐린다. 최근 검색이 없으면 None 이다.
    후보를 찾는 데는 쓰지 않는다. 과거가 후보 자체를 끌고 가지 않게 하려는 것이다.
    """
    if spec.target is not Target.SELF or not user_id:
        return None
    from services import job_store

    문장들 = await job_store.recent_queries(user_id, exclude_job_id=job_id)
    if not 문장들:
        return None
    return await embed(" ".join(문장들))
