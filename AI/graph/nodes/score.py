"""후보에 점수를 매겨 총점 순으로 줄 세운다.

READS:  candidates, product_meta, query_spec, user_profile, inventory, env_summary,
        weight_prior, intent_vector, history_vector, job_id, user_id
WRITES: scored, product_meta

후보는 검색 유사도 순 상위 몇 개만 채점한다. 후기 점수는 상품마다 DB 를 부르고
보정은 LLM 을 부르므로, 후보를 모두 채점하면 기다리는 시간이 후보 수만큼 늘어난다.

상품 정보는 후보를 찾은 노드가 채워 두지만, 빠진 상품이 있으면 여기서 읽어
채운다. 상품 정보가 없는 후보는 점수를 낼 수 없어 뺀다.

추천 기준(basis)은 query_spec.target 을 읽는다. 화면에서 고른 기준은 관문에서
이미 query_spec.target 에 맞춰 두었다.
"""
from __future__ import annotations

import logging

from contracts.query_spec import QuerySpec
from contracts.score import ScoreContext
from graph.state import GraphState
from services import product_meta, scoring

logger = logging.getLogger(__name__)

# 채점할 후보 수
채점_상한 = 30


async def products_for(state: GraphState, 후보들: list[dict]) -> tuple[list[dict], dict]:
    """채점에 넘길 상품(상품 정보 + product_id + similarity)과 채운 상품 정보.

    간단 채점(score_lite)도 쓴다. 상품 정보가 없는 후보는 뺀다.
    """
    메타 = await product_meta.ensure(
        state.get("product_meta") or {}, [후보["product_id"] for 후보 in 후보들],
    )
    상품들 = [
        {**메타[후보["product_id"]], "product_id": 후보["product_id"],
         "similarity": 후보.get("similarity")}
        for 후보 in 후보들 if 후보["product_id"] in 메타
    ]
    if len(상품들) < len(후보들):
        logger.warning("채점: 상품 정보가 없는 후보 %d개를 뺐다.", len(후보들) - len(상품들))
    return 상품들, 메타


def score_context(state: GraphState) -> ScoreContext:
    """점수 항목이 받는 맥락. 간단 채점(score_lite)도 쓴다."""
    return ScoreContext(
        job_id=state["job_id"],
        user_id=state["user_id"],
        query_spec=QuerySpec.model_validate(state.get("query_spec") or {}),
        user_profile=state.get("user_profile") or {},
        inventory=state.get("inventory") or [],
        env_summary=state.get("env_summary"),
        intent_vector=state.get("intent_vector") or None,
        history_vector=state.get("history_vector") or None,
    )


def 채점_대상(후보들: list[dict]) -> list[dict]:
    """유사도 순 상위 채점_상한 개.

    조건 수정 재정렬에서 새로 찾아 합친 경우, 이전 후보(source 가 rerank)를 유사도와 상관없이
    먼저 넣는다. 새 후보의 유사도가 더 높아도 이전 후보가 채점에서 빠지지 않게 하려는 것이다.

    예산 세트처럼 칸마다 따로 찾은 후보(slot_key)는 칸마다 고르게 나눠 고른다. 검색 문장이
    칸마다 달라 유사도를 칸끼리 견줄 수 없다. 전체 상위로 자르면 유사도가 낮게 나온 칸이
    통째로 빠져 그 칸을 채울 수 없다.
    """
    정렬 = sorted(
        후보들,
        key=lambda 후보: (후보.get("source") == "rerank", 후보.get("similarity") or 0.0),
        reverse=True,
    )
    칸들 = {후보.get("slot_key") for 후보 in 정렬 if 후보.get("slot_key")}
    if not 칸들:
        return 정렬[:채점_상한]
    칸마다 = max(1, 채점_상한 // len(칸들))
    고른, 센 = [], dict.fromkeys(칸들, 0)
    for 후보 in 정렬:
        칸 = 후보.get("slot_key")
        if 칸 in 센 and 센[칸] < 칸마다:
            고른.append(후보)
            센[칸] += 1
    return 고른


async def score(state: GraphState) -> dict:
    후보들 = 채점_대상(state.get("candidates") or [])
    if not 후보들:
        logger.info("score: 채점할 후보가 없다.")
        return {"scored": []}

    상품들, 메타 = await products_for(state, 후보들)
    매긴 = await scoring.score_products(
        상품들, score_context(state), state.get("weight_prior"), lite=False,
    )
    return {"scored": 매긴, "product_meta": 메타}
