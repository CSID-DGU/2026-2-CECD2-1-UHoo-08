"""질의로 추천 후보를 찾는다.

READS:  scenario, raw_query, query_spec, job_id, user_id, user_profile, env_summary,
        env_conditions, budget_plan, refine_mode, brand_restored, candidates, product_meta
WRITES: candidates, product_meta, intent_vector, history_vector, budget_overflow,
        brand_fallback, refine_fallback, query_spec

경로와 상태를 보고 찾는 방법을 고른다.

    기본      질의 문장을 임베딩해 상품 임베딩과 가까운 것을 찾는다
    환경      기본과 같다. 요즘 환경에 필요한 기능을 검색 문장에 더한다(거르지는 않는다)
    재정렬    조건 수정에서 이전 후보를 다시 줄 세울 때다. 새로 찾지 않고 바뀐 질의로
              임베딩만 다시 만든 뒤 필터를 다시 건다. 브랜드로 찾은 이전 후보가 다 빠지면
              기본으로 새로 찾는다. 남은 후보가 모자라면 새로 찾아 합친다(아래)
    칸별      예산 세트다. 칸마다 따로 찾는다. 칸 가격 상한은 걸지 않는다(조합은 Bundle 이 정한다)
    홈        홈 환경 추천이다. 보유 제품이 덮지 못한 기능마다 찾는다

찾은 뒤에는 질의 조건(제품 종류, 예산, 제외 성분)을 어긴 후보를 거른다(rules/retrieve_filter.py).
거르려면 가격과 특징이 필요해서 상품 정보를 여기서 읽고, 뒤 단계가 다시 읽지 않게 상태에 남긴다.

조건 수정 재정렬에서 거르고 남은 후보가 재검색_기준보다 적으면, 바뀐 질의로 새로 찾아
이전 후보와 합친다. 예산을 낮추거나 제외 성분을 더하면 이전 후보 40개 안에서만 거르게 되어,
4개만 남아도 그 4개로 결과를 만들기 때문이다. 새 후보도 같은 조건(종류, 예산, 제외 성분)으로
거른다. 합칠 때 이전 후보는 유사도에 이전_후보_가산을 더한 값으로 줄 세워 앞에 둔다. 가산은
이 정렬에만 쓰고 유사도 값은 바꾸지 않는다. 유사도는 스냅샷에 남아 다음 조건 수정이 다시 쓰므로,
바꿔 두면 조건 수정을 거듭할 때마다 가산이 쌓인다.
새로 찾아 합쳤으면 refine_fallback 을 참으로 남긴다. 이 보완은 예산 밖 상품으로 채우기보다
먼저 돈다. 예산 안의 새 후보가 있으면 예산 밖 상품보다 그쪽이 낫다.

조건 수정에서 예산 상한을 지키는 후보가 모자라면 예산 밖 상품으로 채운다. "더 저렴하게"를
거듭하면 상한이 상품 마스터의 가장 싼 가격보다 낮아져 결과가 비기 때문이다. 종류와 제외
성분은 그대로 지키고, 상한을 넘는 것 중 가장 저렴한 순으로 넣는다. 채운 후보에는
over_budget 을 달고, 무엇을 얼마나 채웠는지 budget_overflow 에 남긴다. 화면 안내는 Compose 가 쓴다.

브랜드를 말한 질의는 그 브랜드 상품만 남긴다. 가까운 순 상위만 찾으면 그 브랜드 상품이
몇 개 안 들어오므로 넓게 찾은 뒤 거른다. 그 브랜드에 조건에 맞는 상품이 하나도 없으면
브랜드를 빼고 다시 찾는다. 조건 수정에서 예산 상한 때문에만 다 빠진 것이면 브랜드를 지키고
예산 밖 상품으로 채운다. 뺀 브랜드는 brand_fallback 에 남기고, query_spec 에서도 지운다.
조건 칩과 결과가 어긋나지 않게 하려는 것이다. 화면 안내는 Compose 가 쓴다. 다음 조건 수정은
뺀 브랜드를 되살려 그 브랜드부터 다시 찾는다(refine).

intent_vector 는 리뷰 점수가 쓴다. 칸별, 홈에서는 질의 전체를 임베딩한 것 하나를 쓴다.

history_vector 는 사용자의 최근 검색을 임베딩한 것으로, 점수의 "최근 관심사" 항목이 쓴다.
후보를 찾는 데는 쓰지 않는다. 기본과 재정렬에서 검색 벡터와 함께 만든다. 조건 수정 전후의
점수 항목이 같아야 순위 변화가 조건 때문인지 알 수 있어서 재정렬도 만든다. 칸별, 홈은
쓰지 않는다(None).

임베딩, DB 모듈은 함수 안에서 가져온다.
"""
from __future__ import annotations

import asyncio
import importlib
import logging
from typing import Any

from contracts.query_spec import QuerySpec, RequestType
from graph.state import GraphState
from rules import retrieve_filter
from services import product_meta, search_text

logger = logging.getLogger(__name__)

# 한 번에 찾는 수와 거른 뒤 남기는 수
기본_검색_수 = 60
기본_남길_수 = 40
칸_검색_수 = 20
칸_남길_수 = 15
홈_검색_수 = 15
# 조건 수정에서 예산을 지킨 후보가 이보다 적으면 예산 밖 상품으로 이 수까지 채운다.
# 결과 카드 10장에 보유 제품, 충돌 제품이 빠질 여유를 더한 값이다
채울_수 = 15
# 채울 때 찾는 수. 가까운 상품이 예산 안에 없어 채우는 것이라 넓게 찾는다
채울_검색_수 = 200
# 브랜드로 좁힐 때 찾는 수. 한 브랜드의 상품은 적어서 상품 마스터 전체를 볼 만큼 넓게 찾는다
브랜드_검색_수 = 400
# 조건 수정 재정렬에서 거르고 남은 후보가 이보다 적으면 새로 찾아 합친다. 결과 카드 수와 같다
재검색_기준 = 10
# 새로 찾아 합칠 때 이전 후보를 줄 세우며 유사도에 더하는 값. 유사도 값 자체는 바꾸지 않는다
이전_후보_가산 = 0.05

_홈_경로 = "HOME_ENV"
_조건_수정_경로 = "S7_REFINE"
_재정렬_모드 = "RERANK"

_성분_모듈 = "services.ingredient_store"


def _스펙(state: GraphState) -> QuerySpec:
    """홈 추천처럼 질의가 없는 경로는 조건 탐색으로 본다."""
    return QuerySpec.model_validate(
        {"request_type": RequestType.SEARCH.value, **(state.get("query_spec") or {})}
    )


async def _찾기(
    벡터: list[float], category: str | None, 개수: int, 제외: list[str] | None = None,
) -> list[dict]:
    from db.vector_search import match_products

    return await asyncio.to_thread(match_products, 벡터, category, 개수, 제외)


def _후보(찾은: list[dict], source: str, **더: Any) -> list[dict]:
    return [
        {"product_id": m["product_id"], "source": source, "similarity": m.get("similarity"), **더}
        for m in 찾은
    ]


async def _성분(상품_ids: list[str], spec: QuerySpec) -> dict[str, list[str]] | None:
    """제외 성분 조건이 있을 때만 읽는다. 성분 부품(B)이 아직 없으면 None."""
    if not spec.exclude_ingredients:
        return {}
    try:
        모듈 = importlib.import_module(_성분_모듈)
    except ModuleNotFoundError as e:
        if e.name != _성분_모듈:
            raise
        logger.warning("retrieve: 성분 부품이 아직 없다. 제외 성분 조건을 건너뛴다.")
        return None
    return await 모듈.load_product_ingredients(상품_ids)


async def _거르기(
    후보들: list[dict], 메타: dict, spec: QuerySpec, 남길_수: int,
) -> tuple[list[dict], dict]:
    상품_ids = list(dict.fromkeys(후보["product_id"] for 후보 in 후보들))
    메타 = await product_meta.ensure(메타, 상품_ids)
    성분 = await _성분(상품_ids, spec)
    return retrieve_filter.apply(후보들, 메타, spec, ingredients=성분, limit=남길_수), 메타


def _환경_조건(state: GraphState, spec: QuerySpec) -> list[str]:
    if not spec.use_env:
        return []
    필요들 = (state.get("env_summary") or {}).get("needs") or []
    return [조건 for 필요 in 필요들 for 조건 in 필요.get("conditions") or []]


async def _예산_밖_채우기(
    state: GraphState, spec: QuerySpec, 벡터: list[float] | None, 후보들: list[dict], 메타: dict,
) -> tuple[list[dict], dict, dict | None]:
    """조건 수정에서 예산을 지킨 후보가 모자라면 예산 밖에서 가장 저렴한 순으로 채운다.

    (후보, 상품 정보, 채운 기록)을 돌려준다. 채우지 않았으면 기록은 None 이다.
    """
    상한 = spec.budget.max
    if (
        state.get("scenario") != _조건_수정_경로 or 상한 is None or 벡터 is None
        or len(후보들) >= 채울_수
    ):
        return 후보들, 메타, None

    있는 = [후보["product_id"] for 후보 in 후보들]
    찾은 = await _찾기(벡터, spec.category, 브랜드_검색_수 if spec.brand else 채울_검색_수, 있는)
    예산_없이 = spec.model_copy(update={"budget": spec.budget.model_copy(update={"max": None})})
    새로 = [후보 for 후보 in _후보(찾은, "retrieve") if 후보["product_id"] not in set(있는)]
    더, 메타 = await _거르기(새로, 메타, 예산_없이, 채울_검색_수)

    def 가격(후보: dict) -> int | None:
        return (메타.get(후보["product_id"]) or {}).get("price")

    # 가격을 모르는 상품은 얼마나 넘는지 알 수 없어 넣지 않는다
    안 = [후보 for 후보 in 더 if 가격(후보) is not None and 가격(후보) <= 상한]
    밖 = sorted((후보 for 후보 in 더 if (가격(후보) or 0) > 상한), key=가격)
    후보들 = [*후보들, *안][:기본_남길_수]
    채운 = [{**후보, "over_budget": True} for 후보 in 밖[: max(0, 채울_수 - len(후보들))]]
    if not 채운:
        return 후보들, 메타, None
    logger.info("retrieve: 예산 %d원을 지킨 후보가 %d개뿐이라 예산 밖 %d개로 채운다.",
                상한, len(후보들), len(채운))
    기록 = {"budget_max": 상한, "within": len(후보들), "filled": len(채운)}
    return [*후보들, *채운], 메타, 기록


async def _모자라면_다시_찾기(
    spec: QuerySpec, 벡터: list[float] | None, 후보들: list[dict], 메타: dict,
) -> tuple[list[dict], dict, bool]:
    """재정렬에서 남은 후보가 모자라면 바뀐 질의로 새로 찾아 합친다.

    (후보, 상품 정보, 새로 찾았는가)를 돌려준다. 새 후보 중 이전에 없던 것만 더하고, 이전 후보는
    유사도에 이전_후보_가산을 더한 값으로 줄 세워 기본_남길_수 개까지 남긴다. 유사도 값은 바꾸지 않는다.
    """
    if 벡터 is None or len(후보들) >= 재검색_기준:
        return 후보들, 메타, False
    있는 = {후보["product_id"] for 후보 in 후보들}
    찾은 = await _찾기(벡터, spec.category, 브랜드_검색_수 if spec.brand else 기본_검색_수)
    새로, 메타 = await _거르기(
        [후보 for 후보 in _후보(찾은, "retrieve") if 후보["product_id"] not in 있는],
        메타, spec, 기본_남길_수,
    )
    이전_ids = {후보["product_id"] for 후보 in 후보들}

    # 가산은 이번 정렬에만 쓴다. 유사도에 더해 두면 스냅샷에 남아 조건 수정마다 쌓인다
    def 순서(후보: dict) -> float:
        가산 = 이전_후보_가산 if 후보["product_id"] in 이전_ids else 0.0
        return (후보.get("similarity") or 0.0) + 가산

    합친 = sorted([*후보들, *새로], key=순서, reverse=True)
    logger.info("retrieve: 재정렬 뒤 후보가 %d개뿐이라 새로 찾아 %d개를 더한다.", len(후보들), len(새로))
    return 합친[:기본_남길_수], 메타, True


async def _예산만_걸렸나(
    state: GraphState, spec: QuerySpec, 후보들: list[dict], 메타: dict,
) -> bool:
    """조건 수정에서 그 브랜드 상품은 있는데 예산 상한 때문에 다 빠진 것인지.

    이때는 브랜드를 빼지 않는다. "헤라 쿠션" 에서 "더 저렴하게" 를 누르면 상한이 헤라의
    가장 싼 쿠션보다 낮아진다. 브랜드를 지키고 예산 밖 상품으로 채우는 쪽이 사용자가 고른
    범위에 맞다. 예산 말고 다른 조건(종류, 제외 성분)을 어긴 상품은 세지 않는다. 가격을
    모르는 상품도 예산 밖으로 채울 수 없어 세지 않는다.

    이전 검색에서 뺀 브랜드를 되살린 것이면 예외를 두지 않는다. 사용자가 보던 것은 예산 안의
    다른 브랜드 상품이라, 예산을 넘는 그 브랜드 상품으로 바꾸면 안 된다.
    """
    if (
        state.get("scenario") != _조건_수정_경로 or spec.budget.max is None
        or state.get("brand_restored")
    ):
        return False
    예산_없이 = spec.model_copy(update={"budget": spec.budget.model_copy(update={"max": None})})
    남은, 메타 = await _거르기(후보들, 메타, 예산_없이, len(후보들))
    return any((메타.get(후보["product_id"]) or {}).get("price") is not None for 후보 in 남은)


def _브랜드_빼기(spec: QuerySpec) -> tuple[QuerySpec, dict]:
    """브랜드 조건을 뺀 질의와, 상태에 남길 값."""
    logger.info("retrieve: 브랜드 %s 에 조건에 맞는 상품이 없어 브랜드 없이 찾는다.", spec.brand)
    뺀 = spec.model_copy(update={"brand": None})
    return 뺀, {"brand_fallback": spec.brand, "query_spec": 뺀.model_dump(mode="json")}


async def _두_벡터(
    state: GraphState, spec: QuerySpec, extra_conditions: list[str] | None = None,
) -> tuple[list[float] | None, list[float] | None]:
    """(검색 벡터, 이력 벡터). 둘을 동시에 만든다. 검색할 말이 없으면 둘 다 만들지 않는다."""
    if not search_text.build(spec, state.get("raw_query"), extra_conditions or []):
        return None, None
    (_, 벡터), 이력 = await asyncio.gather(
        search_text.query_vector(
            spec, state.get("raw_query"),
            user_id=state.get("user_id"), extra_conditions=extra_conditions or [],
        ),
        search_text.history_vector(spec, state.get("user_id"), state.get("job_id")),
    )
    return 벡터, 이력


async def _기본(state: GraphState, spec: QuerySpec) -> dict:
    벡터, 이력 = await _두_벡터(state, spec, _환경_조건(state, spec))
    if 벡터 is None:
        logger.warning("retrieve: 검색할 말이 없다. 후보 없이 넘긴다.")
        return {"candidates": [], "intent_vector": None, "history_vector": None}
    메타 = state.get("product_meta") or {}
    뺀: dict = {}
    if spec.brand:
        찾은 = await _찾기(벡터, spec.category, 브랜드_검색_수)
        후보들, 메타 = await _거르기(_후보(찾은, "retrieve"), 메타, spec, 기본_남길_수)
        if not 후보들 and not await _예산만_걸렸나(state, spec, _후보(찾은, "retrieve"), 메타):
            spec, 뺀 = _브랜드_빼기(spec)
    if not spec.brand:
        찾은 = await _찾기(벡터, spec.category, 기본_검색_수)
        후보들, 메타 = await _거르기(_후보(찾은, "retrieve"), 메타, spec, 기본_남길_수)
    후보들, 메타, 채운 = await _예산_밖_채우기(state, spec, 벡터, 후보들, 메타)
    return {"candidates": 후보들, "product_meta": 메타, "intent_vector": 벡터,
            "history_vector": 이력, "budget_overflow": 채운, **뺀}


async def _재정렬(state: GraphState, spec: QuerySpec) -> dict:
    벡터, 이력 = await _두_벡터(state, spec)
    # 이전에 예산 밖으로 채운 표시는 지운다. 이번 상한으로 다시 판단한다
    이전 = [
        {**{k: v for k, v in 후보.items() if k != "over_budget"}, "source": "rerank"}
        for 후보 in state.get("candidates") or []
    ]
    후보들, 메타 = await _거르기(이전, state.get("product_meta") or {}, spec, 기본_남길_수)
    if spec.brand and not 후보들 and not await _예산만_걸렸나(state, spec, 이전, 메타):
        # 이전 후보는 그 브랜드 상품뿐이라 브랜드를 빼고 다시 걸러도 빈다. 새로 찾는다.
        # 이전 후보에 없던 그 브랜드 상품이 있을 수 있어 브랜드부터 찾는다
        return await _기본(state, spec)
    후보들, 메타, 다시_찾음 = await _모자라면_다시_찾기(spec, 벡터, 후보들, 메타)
    후보들, 메타, 채운 = await _예산_밖_채우기(state, spec, 벡터, 후보들, 메타)
    return {"candidates": 후보들, "product_meta": 메타, "intent_vector": 벡터,
            "history_vector": 이력, "budget_overflow": 채운, "refine_fallback": 다시_찾음}


async def _칸별(state: GraphState, spec: QuerySpec, 칸들: list[dict]) -> dict:
    _, 벡터 = await search_text.query_vector(
        spec, state.get("raw_query"), user_id=state.get("user_id"),
    )
    메타 = state.get("product_meta") or {}
    후보들: list[dict] = []
    for 칸 in 칸들:
        종류 = 칸.get("product_type")
        이름 = " ".join(w for w in (칸.get("label"), 종류) if w)
        # 질의 전체의 카테고리, 특징은 칸마다 다르므로 빼고 칸의 값으로 찾는다
        칸_스펙 = spec.model_copy(update={
            "category": 칸.get("category"),
            "features": {"product_type": 종류} if 종류 else {},
        })
        문장 = search_text.build(칸_스펙.model_copy(update={"features": {}}), 이름)
        if not 문장:
            continue
        찾은 = await _찾기(await search_text.embed(문장), 칸.get("category"), 칸_검색_수)
        칸_후보, 메타 = await _거르기(
            _후보(찾은, "retrieve", slot_key=칸.get("slot_key")), 메타, 칸_스펙, 칸_남길_수,
        )
        후보들.extend(칸_후보)
    return {"candidates": 후보들, "product_meta": 메타, "intent_vector": 벡터,
            "history_vector": None}


async def _홈(state: GraphState, spec: QuerySpec) -> dict:
    덮이지_않은 = {
        조건["key"] for 조건 in state.get("env_conditions") or [] if not 조건.get("covered")
    }
    필요들 = [
        필요 for 필요 in (state.get("env_summary") or {}).get("needs") or []
        if 필요.get("key") in 덮이지_않은
    ]
    if not 필요들:
        return {"candidates": [], "intent_vector": None, "history_vector": None}

    메타 = state.get("product_meta") or {}
    후보들: list[dict] = []
    본: dict[str, dict] = {}
    for 필요 in 필요들:
        필요_스펙 = QuerySpec(
            request_type=RequestType.SEARCH,
            category=필요.get("category"),
            features=필요.get("features") or {},
            conditions=필요.get("conditions") or [],
            exclude_ingredients=spec.exclude_ingredients,
        )
        문장 = search_text.build(필요_스펙, None)
        if not 문장:
            continue
        찾은 = await _찾기(await search_text.embed(문장), 필요.get("category"), 홈_검색_수)
        필요_후보, 메타 = await _거르기(
            _후보(찾은, f"env:{필요['key']}"), 메타, 필요_스펙, 홈_검색_수,
        )
        # 상품은 후보에 한 번만 넣고, 그 상품을 찾은 기능은 모두 env_keys 에 남긴다.
        # 먼저 찾은 기능만 남기면 나중 기능의 카드가 비거나 줄어든다.
        for 후보 in 필요_후보:
            있던 = 본.get(후보["product_id"])
            if 있던 is None:
                본[후보["product_id"]] = 후보 = {**후보, "env_keys": [필요["key"]]}
                후보들.append(후보)
            elif 필요["key"] not in 있던["env_keys"]:
                있던["env_keys"].append(필요["key"])

    이름들 = " ".join(필요.get("label") or 필요["key"] for 필요 in 필요들)
    return {"candidates": 후보들, "product_meta": 메타,
            "intent_vector": await search_text.embed(이름들), "history_vector": None}


async def retrieve(state: GraphState) -> dict:
    spec = _스펙(state)
    시나리오 = state.get("scenario")

    if 시나리오 == _홈_경로:
        return await _홈(state, spec)
    if state.get("budget_plan"):
        return await _칸별(state, spec, state["budget_plan"])
    if (
        시나리오 == _조건_수정_경로
        and state.get("refine_mode") == _재정렬_모드
        and state.get("candidates")
    ):
        return await _재정렬(state, spec)
    return await _기본(state, spec)
