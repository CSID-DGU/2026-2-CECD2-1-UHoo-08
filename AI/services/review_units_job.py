"""리뷰 조각을 의미 단위로 다시 나누고, 단위마다 감성을 채워 다시 적재한다.

규칙으로 나눈 조각(services/review_chunker)은 300자 이하 리뷰를 통째로 둔다. 그러면
"촉촉하게 발리지만 커버력은 아쉽다" 같은 조각이 감성 하나로 정리돼, "커버력 좋은"
질의에서 이 조각이 뽑혀 오히려 점수를 올린다. 한 가지 측면에 대한 한 가지 평가마다
나누면 질의와 가까운 단위만 뽑히고 그 단위의 감성이 쓰인다.

흐름 (상품 하나씩):
감성이 비어 있는 조각을 읽는다 → 조각을 묶어 모델(LLMRole.BATCH)에 단위를 묻는다 →
답을 확인한다 → 단위 글을 임베딩한다 → 옛 조각을 단위 행으로 바꾼다(source 그대로, 감성 채움).

- 단위 글이 원문에 없거나, 너무 짧거나, 감성이 -1, 0, 1 이 아닌 단위는 쓰지 않는다.
- 그런 단위가 하나라도 있거나 답에서 빠진 조각은 바꾸지 않는다. 남은 단위로만 바꾸면
  버린 단위의 내용("거품이 부드럽고")이 DB 에서 사라지기 때문이다. 감성이 비어 있는 채로 남아
  다음 실행에서 다시 대상이 된다. 계속 나뉘지 않는 조각은
  scripts.classify_review_sentiment 가 통째로 감성만 채운다.
- 묶음이 통째로 실패하면(호출 오류, JSON 아님) 한 번만 다시 묻는다.
- 바꾸기는 상품 하나 단위의 한 트랜잭션이다(044 의 DB 함수). 한 상품이 실패해도 그 상품은
  처음 상태 그대로이고, 다른 상품은 계속한다.

상품 보강(agents/product_agent/product_repository.py)과 scripts/fill_product_types.py 는
지금처럼 규칙으로 나눈 조각을 감성이 빈 채로 넣는다. 이 작업을 다시 돌리면 그 조각만
의미 단위로 바뀐다.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Optional

from prompts.review_units import REVIEW_UNITS_SYSTEM
from services import review_sentiment_store

logger = logging.getLogger(__name__)

# 모델에 한 번에 묻는 조각 수. 답이 조각보다 길어서 감성 분류(40개)보다 작게 잡는다
묶음_크기 = 10
# 한 상품 안에서 동시에 보내는 호출 수
동시_호출 = 4
# 묶음이 통째로 실패했을 때 다시 묻는 횟수
재시도 = 1
# 이보다 짧은 단위는 쓰지 않는다. "헹굼이 깔끔함"(7자) 같은 짧은 평가는 남기고
# "좋아요"(3자)처럼 측면이 없는 말은 거른다. 단위는 한 가지 평가라 통째 리뷰 기준(10자)보다 짧다
최소_단위_글자 = 5
# 단위 앞에 붙여도 되는 원문의 앞말 길이 상한(공백, 부호를 뺀 글자 수). "파운데이션이" 정도
앞말_상한 = 10
# 앞말을 뺀 나머지가 이보다 짧으면 원문에서 왔다고 보지 않는다
핵심_최소_글자 = 5

# 계획을 보여 줄 때 모아 두는 예시 조각 수. 전체 실행에서 원문을 모두 들고 있지 않게 한다
보여줄_예시_수 = 10

허용_값 = (-1, 0, 1)
_값_이름 = {1: "positive", 0: "neutral", -1: "negative"}
_글자_아님 = re.compile(r"[\W_]+")
# 절 맨 앞에 와도 그 절의 내용으로 보지 않는 접속어. 단위 앞에서 빼도 된다(프롬프트)
절_앞_접속어 = ("그런데", "근데", "그러나", "하지만", "그치만", "다만", "그리고", "그래도", "대신", "또한")
# 절을 끊는 곳: 문장 부호, 그리고 부호 없이 띄어 쓴 접속어 앞
_절_경계 = re.compile(r"[.,!?;~…\n]+|\s+(?=(?:" + "|".join(절_앞_접속어) + r")\s)")


def 글자만(글: str) -> str:
    """공백과 문장 부호를 뺀 글. 원문 비교에 쓴다. 예: "촉촉해요, 정말!" → "촉촉해요정말"."""
    return _글자_아님.sub("", 글)


def 절_머리들(원문: str) -> list[str]:
    """원문을 문장 부호와 접속어 앞에서 끊은 절들을 공백과 부호를 빼고 돌려준다. 앞말을 붙인 단위를 확인할 때 쓴다.

    예: "파운데이션이 밀착력은 좋아요. 그런데 오후가 되면 무너져요."
        → ["파운데이션이밀착력은좋아요", "그런데오후가되면무너져요"]
    """
    return [글 for 글 in (글자만(절) for 절 in _절_경계.split(원문)) if 글]


def _절_머리인가(글: str, 머리들: list[str]) -> bool:
    """글이 어떤 절의 맨 앞(접속어 하나는 건너뛰고)에서 시작하는지."""
    return any(
        머리.startswith(글) or any(머리.startswith(접속어 + 글) for 접속어 in 절_앞_접속어)
        for 머리 in 머리들
    )


def 원문에_있나(단위: str, 원문: str) -> bool:
    """단위 글이 원문에서 옮긴 것인지.

    공백과 부호를 빼고 원문에 그대로 들어 있으면 참이다. 아니면 앞에서 앞말_상한 글자까지
    떼어 보고, 뗀 앞말과 나머지가 둘 다 원문의 절 맨 앞에서 시작할 때만 참이다.
    원문에 있는 주어를 붙인 단위("파운데이션이 오후가 되면 무너져요")를 받아들이기 위해서다.

    둘 다 절 맨 앞이어야 하는 이유: 원문이 "커버력은 좋지만 지속력은 너무 아쉬워요" 이면
    "커버력은"과 "너무 아쉬워요"가 각각 원문에 있어 "커버력은 너무 아쉬워요"를 만들 수 있다.
    "너무 아쉬워요"는 절 중간("지속력은" 뒤)이라 받지 않는다. 이 단위는 원문 그대로인
    "지속력은 너무 아쉬워요"여야 한다.
    """
    단위_글, 원문_글 = 글자만(단위), 글자만(원문)
    if not 단위_글:
        return False
    if 단위_글 in 원문_글:
        return True
    머리들 = 절_머리들(원문)
    for 뗄 in range(1, min(앞말_상한, len(단위_글)) + 1):
        앞말, 핵심 = 단위_글[:뗄], 단위_글[뗄:]
        if len(핵심) >= 핵심_최소_글자 and _절_머리인가(앞말, 머리들) and _절_머리인가(핵심, 머리들):
            return True
    return False


def 단위_확인(단위: Any, 원문: str) -> Optional[dict[str, Any]]:
    """단위 하나를 확인해 쓸 수 있으면 {"text", "sentiment"} 로, 아니면 None."""
    if not isinstance(단위, dict):
        return None
    글, 값 = 단위.get("text"), 단위.get("sentiment")
    if not isinstance(글, str) or len(글.strip()) < 최소_단위_글자:
        return None
    # True 와 False 는 1, 0 과 같게 비교되지만 모델이 값을 잘못 준 것이라 버린다
    if not isinstance(값, int) or isinstance(값, bool) or 값 not in 허용_값:
        return None
    if not 원문에_있나(글, 원문):
        return None
    return {"text": 글.strip(), "sentiment": 값}


def parse_units(답: Any, 묶음: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """모델 답에서 단위가 모두 쓸 수 있는 조각만 {조각 id: 단위들} 로 모은다.

    단위가 하나라도 쓸 수 없으면 그 조각은 빠진다(바꾸지 않고 통째로 둔다). 남은 단위로만
    바꾸면 버린 단위의 내용이 사라진다. 같은 글의 단위는 한 번만 둔다.
    예: 묶음 [a, b] 이고 답 {"1": [쓸 수 있는 단위 둘], "2": [쓸 수 있는 단위, {"text": "좋아", ...}]}
    이면 {a: [단위 둘]}. b 는 "좋아"가 너무 짧아 통째로 남는다.
    """
    if not isinstance(답, dict):
        return {}
    나뉜: dict[str, list[dict[str, Any]]] = {}
    for i, 조각 in enumerate(묶음, start=1):
        단위들 = 답.get(str(i))
        if not isinstance(단위들, list):
            continue
        확인들 = [단위_확인(단위, 조각["review_text"]) for 단위 in 단위들]
        if not 확인들 or any(확인 is None for 확인 in 확인들):
            continue
        쓸: list[dict[str, Any]] = []
        본_글: set[str] = set()
        for 확인 in 확인들:
            if 확인["text"] not in 본_글:
                본_글.add(확인["text"])
                쓸.append(확인)
        나뉜[조각["id"]] = 쓸
    return 나뉜


def build_user_message(묶음: list[dict[str, Any]]) -> str:
    """묶음의 조각에 1부터 번호를 붙여 보낸다. 답은 같은 번호로 받는다."""
    return json.dumps(
        [{"no": str(i), "text": r["review_text"]} for i, r in enumerate(묶음, start=1)],
        ensure_ascii=False,
    )


async def split_batch(묶음: list[dict[str, Any]], llm) -> dict[str, list[dict[str, Any]]]:
    """묶음 하나를 묻는다. 통째로 실패하면 재시도 횟수만큼 다시 묻고, 그래도 안 되면 빈 결과."""
    for 차례 in range(재시도 + 1):
        try:
            답 = await llm.chat_json(system=REVIEW_UNITS_SYSTEM, user=build_user_message(묶음))
        except Exception:
            logger.warning("의미 단위 나누기 호출 실패 (%d번째, 조각 %d개)", 차례 + 1, len(묶음), exc_info=True)
            continue
        if isinstance(답, dict):
            return parse_units(답, 묶음)
        logger.warning("의미 단위 나누기 답이 JSON 객체가 아님 (%d번째)", 차례 + 1)
    return {}


def 새_행들(조각들: list[dict[str, Any]], 나뉜: dict[str, list[dict[str, Any]]],
          벡터들: list[list[float]]) -> list[dict[str, Any]]:
    """나뉜 단위마다 적재할 행을 만든다. 벡터는 단위가 나온 순서와 같아야 한다."""
    행들: list[dict[str, Any]] = []
    벡터 = iter(벡터들)
    for 조각 in 조각들:
        for 단위 in 나뉜.get(조각["id"], []):
            행들.append({
                "product_id": 조각["product_id"],
                "review_text": 단위["text"],
                "embedding": next(벡터),
                "source": 조각["source"],
                "sentiment": 단위["sentiment"],
            })
    return 행들


@dataclass
class 결과:
    """한 번 실행한 결과. 쓰지 않는 실행(계획만)에서도 같은 모양이다."""

    stats: Counter = field(default_factory=Counter)
    # (원문 조각, 나뉜 단위들). 계획만 볼 때 보여줄_예시_수까지 모은다
    samples: list[tuple[str, list[dict[str, Any]]]] = field(default_factory=list)


def _임베딩(글들: list[str]) -> list[list[float]]:
    from services.embedding_service import EmbeddingService

    return EmbeddingService.get().embed_batch(글들)


async def _한_상품(pid: str, llm, apply: bool) -> 결과:
    """상품 하나를 처리한 결과. 실패하면 예외를 내고, 부르는 쪽은 이 결과를 합치지 않는다."""
    나온 = 결과()
    조각들 = await asyncio.to_thread(review_sentiment_store.fetch_unclassified_of_product, pid)
    문 = asyncio.Semaphore(동시_호출)

    async def _묶음(묶음):
        async with 문:
            return await split_batch(묶음, llm)

    묶음들 = [조각들[i:i + 묶음_크기] for i in range(0, len(조각들), 묶음_크기)]
    나뉜: dict[str, list[dict[str, Any]]] = {}
    for 부분 in await asyncio.gather(*(_묶음(b) for b in 묶음들)):
        나뉜.update(부분)

    단위_수 = sum(len(v) for v in 나뉜.values())
    나온.stats["chunks"] += len(조각들)
    나온.stats["chunks_split"] += len(나뉜)
    나온.stats["chunks_left"] += len(조각들) - len(나뉜)
    나온.stats["units"] += 단위_수
    for 조각 in 조각들:
        if 조각["id"] in 나뉜:
            for 단위 in 나뉜[조각["id"]]:
                나온.stats[_값_이름[단위["sentiment"]]] += 1
            if not apply and len(나온.samples) < 보여줄_예시_수:
                나온.samples.append((조각["review_text"], 나뉜[조각["id"]]))

    if not apply or not 나뉜:
        return 나온
    순서대로 = [조각 for 조각 in 조각들 if 조각["id"] in 나뉜]
    글들 = [단위["text"] for 조각 in 순서대로 for 단위 in 나뉜[조각["id"]]]
    벡터들 = await asyncio.to_thread(_임베딩, 글들)
    행들 = 새_행들(순서대로, 나뉜, 벡터들)
    나온.stats["rows_inserted"] += await asyncio.to_thread(
        review_sentiment_store.replace_chunks, [조각["id"] for 조각 in 순서대로], 행들,
    )
    return 나온


async def run(
    *,
    llm=None,
    apply: bool = False,
    limit: Optional[int] = None,
    product_id: Optional[str] = None,
) -> 결과:
    """감성이 비어 있는 조각이 있는 상품을 하나씩 처리한다. apply=False 면 쓰지 않는다.

    limit 은 처리할 상품 수다. 계획만 볼 때도 모델은 부른다(어떻게 나뉘는지 보여 주려고).
    임베딩은 쓸 때만 한다.

    stats 키: products(처리한 상품), products_failed(실패한 상품), chunks(읽은 조각),
    chunks_split(단위로 나뉜 조각), chunks_left(그대로 남은 조각), units(새 단위),
    positive, neutral, negative(단위 감성), rows_inserted(실제로 넣은 행)
    """
    if llm is None:
        from services.llm import LLMRole, get_llm

        llm = get_llm(LLMRole.BATCH)

    if product_id:
        상품들 = [product_id]
    else:
        상품들 = await asyncio.to_thread(review_sentiment_store.products_with_unclassified)
    if limit is not None:
        상품들 = 상품들[:limit]

    나온 = 결과()
    for pid in 상품들:
        try:
            상품_결과 = await _한_상품(pid, llm, apply)
        except Exception:
            # 바꾸기는 상품 하나 단위라 이 상품은 처음 상태 그대로다. 다음 상품은 계속한다
            logger.exception("의미 단위 다시 적재 실패 product=%s", pid)
            나온.stats["products_failed"] += 1
            continue
        나온.stats.update(상품_결과.stats)
        나온.samples.extend(상품_결과.samples[:보여줄_예시_수 - len(나온.samples)])
        나온.stats["products"] += 1
        logger.info("의미 단위 진행: %s", dict(나온.stats))
    return 나온
