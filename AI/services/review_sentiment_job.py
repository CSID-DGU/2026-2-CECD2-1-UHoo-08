"""리뷰 조각 감성 일괄 분류. 감성이 비어 있는 조각을 통째로 모델에 물어 채운다.

조각의 감성은 먼저 services/review_units_job 이 조각을 의미 단위로 나누면서 채운다.
이 작업은 그 뒤에도 나뉘지 않아 감성이 비어 있는 조각을 맡는다.

흐름: 비어 있는 조각을 id 순으로 한 쪽(500개)씩 읽는다 → 40개씩 묶어 한 번에 묻는다
(동시에 4묶음) → 답을 확인해 맞는 값만 저장한다.

- 번호가 빠졌거나 값이 -1, 0, 1 이 아닌 조각은 저장하지 않는다. 비어 있는 채로 남아
  다음 실행에서 다시 묻는다.
- 한 묶음이 통째로 실패하면(호출 오류, JSON 아님) 한 번만 다시 묻는다.
- 저장이 실패해도 다른 묶음은 계속한다.

새로 적재한 조각은 감성이 비어 있는 채로 들어온다. 먼저 의미 단위 나누기
(scripts.split_review_units)를 돌리고, 그래도 남은 조각만 이 작업으로 채운다.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Optional

from prompts.review_sentiment import REVIEW_SENTIMENT_SYSTEM
from services import review_sentiment_store

logger = logging.getLogger(__name__)

# 한 번에 DB 에서 읽는 조각 수
한_쪽 = 500
# 모델에 한 번에 묻는 조각 수. 많을수록 호출이 줄지만 답에서 빠지는 번호가 는다
묶음_크기 = 40
# 동시에 보내는 호출 수
동시_호출 = 4
# 묶음이 통째로 실패했을 때 다시 묻는 횟수
재시도 = 1

# 미리 보기에서 모아 두는 예시 수. 전체 실행에서 원문을 모두 들고 있지 않게 한다
보여줄_예시_수 = 20

허용_값 = (-1, 0, 1)
_값_이름 = {1: "positive", 0: "neutral", -1: "negative"}


@dataclass
class 결과:
    """한 번 실행한 결과. 저장하지 않는 실행(미리 보기)에서도 같은 모양이다."""

    stats: Counter = field(default_factory=Counter)
    # (조각 글, 분류 값). 미리 보기에서만 보여줄_예시_수까지 모은다
    samples: list[tuple[str, int]] = field(default_factory=list)


def 묶기(rows: list[dict[str, Any]], 크기: int = 묶음_크기) -> list[list[dict[str, Any]]]:
    """조각 목록을 크기만큼씩 나눈다. 마지막 묶음은 더 작을 수 있다."""
    return [rows[i:i + 크기] for i in range(0, len(rows), 크기)]


def build_user_message(묶음: list[dict[str, Any]]) -> str:
    """묶음의 조각에 1부터 번호를 붙여 보낸다. 답은 같은 번호로 받는다."""
    return json.dumps(
        [{"no": str(i), "text": r["review_text"]} for i, r in enumerate(묶음, start=1)],
        ensure_ascii=False,
    )


def parse_sentiments(답: Any, 묶음: list[dict[str, Any]]) -> dict[str, int]:
    """모델 답에서 쓸 수 있는 값만 골라 {조각 id: 감성} 으로 돌려준다.

    예: 묶음이 [a, b, c] 이고 답이 {"1": 1, "2": 5, "4": 0} 이면 {a: 1}.
    2번은 범위 밖, 3번은 빠졌고, 4번은 묶음에 없는 번호라 버린다.
    True 와 False 는 파이썬에서 1, 0 과 같게 비교되지만 모델이 값을 잘못 준 것이라 버린다.
    """
    if not isinstance(답, dict):
        return {}
    쓸_값: dict[str, int] = {}
    for i, r in enumerate(묶음, start=1):
        값 = 답.get(str(i))
        if isinstance(값, int) and not isinstance(값, bool) and 값 in 허용_값:
            쓸_값[r["id"]] = 값
    return 쓸_값


async def classify_batch(묶음: list[dict[str, Any]], llm) -> dict[str, int]:
    """묶음 하나를 묻는다. 통째로 실패하면 재시도 횟수만큼 다시 묻고, 그래도 안 되면 빈 결과."""
    for 차례 in range(재시도 + 1):
        try:
            답 = await llm.chat_json(system=REVIEW_SENTIMENT_SYSTEM, user=build_user_message(묶음))
        except Exception:
            logger.warning("감성 분류 호출 실패 (%d번째, 조각 %d개)", 차례 + 1, len(묶음), exc_info=True)
            continue
        if isinstance(답, dict):
            return parse_sentiments(답, 묶음)
        logger.warning("감성 분류 답이 JSON 객체가 아님 (%d번째)", 차례 + 1)
    return {}


async def run(
    *,
    llm=None,
    write: bool = True,
    limit: Optional[int] = None,
    product_id: Optional[str] = None,
) -> 결과:
    """감성이 비어 있는 조각을 분류한다. write=False 면 저장하지 않고 결과만 모은다.

    stats 키: asked(물은 조각), classified(값을 받은 조각), positive, neutral, negative,
    left_null(비어 있는 채로 남은 조각. 값을 못 받았거나 저장에 실패한 조각), saved(저장된 행),
    write_failed(저장 실패 조각)
    """
    if llm is None:
        from services.llm import LLMRole, get_llm

        llm = get_llm(LLMRole.BATCH)

    나온 = 결과()
    문 = asyncio.Semaphore(동시_호출)

    async def _한_묶음(묶음: list[dict[str, Any]]) -> None:
        async with 문:
            값들 = await classify_batch(묶음, llm)
        나온.stats["asked"] += len(묶음)
        나온.stats["classified"] += len(값들)
        나온.stats["left_null"] += len(묶음) - len(값들)
        글 = {r["id"]: r["review_text"] for r in 묶음}
        for 아이디, 값 in 값들.items():
            나온.stats[_값_이름[값]] += 1
            if not write and len(나온.samples) < 보여줄_예시_수:
                나온.samples.append((글[아이디], 값))
        if not write or not 값들:
            return
        try:
            # 기다린 뒤에 더한다. += 오른쪽에 await 를 두면 기다리기 전의 값에 더해,
            # 동시에 끝난 다른 묶음의 수를 덮어쓴다
            저장된 = await asyncio.to_thread(review_sentiment_store.save, 값들)
            나온.stats["saved"] += 저장된
        except Exception:
            # 저장하지 못한 조각은 비어 있는 채로 남아 다음 실행에서 다시 대상이 된다
            logger.exception("감성 저장 실패 (조각 %d개)", len(값들))
            나온.stats["write_failed"] += len(값들)
            나온.stats["left_null"] += len(값들)

    마지막_id: Optional[str] = None
    남은 = limit
    while 남은 is None or 남은 > 0:
        읽을_수 = 한_쪽 if 남은 is None else min(한_쪽, 남은)
        rows = await asyncio.to_thread(review_sentiment_store.fetch_unclassified, 마지막_id, 읽을_수, product_id)
        if not rows:
            break
        마지막_id = rows[-1]["id"]
        await asyncio.gather(*(_한_묶음(b) for b in 묶기(rows)))
        logger.info("감성 분류 진행: %s", dict(나온.stats))
        if 남은 is not None:
            남은 -= len(rows)
        if len(rows) < 읽을_수:
            break
    return 나온
