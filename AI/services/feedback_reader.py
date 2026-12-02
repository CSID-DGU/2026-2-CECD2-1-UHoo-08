"""별로예요 피드백에 직접 쓴 글을 이유로 옮긴다.

LLM 은 정해 둔 이유 중에서 고르기만 한다. 변화량을 LLM 이 정하지 않으므로, 글에
무엇을 적든 이유를 고른 것보다 크게 움직이지 않는다.

config, LLM SDK 는 함수 안에서 import 한다. 키 없이 테스트할 수 있어야 한다.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable

from prompts.feedback_reason import FEEDBACK_REASON_SYSTEM

logger = logging.getLogger(__name__)

# 요청 한 번에 답을 기다리는 최대 시간(초). SDK 기본값(10분)에 맡기지 않는다.
# 전체 상한이 아니다. SDK 가 두 번까지 다시 보내므로 모두 늦으면 30초 남짓 걸린다.
# 배경 작업이라 기다리는 사람이 없고, 실패하면 글을 다시 읽지 않아 재시도를 막지 않는다.
LLM_TIMEOUT_S = 10.0


async def read_reasons(comment: str | None, allowed: Iterable[str], llm: Any = None) -> list[str]:
    """글에 적힌 이유를 allowed 순서로 돌려준다. 해당하는 이유가 없으면 빈 목록.

    글이 없으면 LLM 을 부르지 않는다. 호출이 실패하거나 답을 쓸 수 없어도 빈 목록이다.
    글 때문에 사용자가 고른 이유까지 반영되지 않으면 안 된다.
    """
    if not comment or not comment.strip():
        return []
    try:
        if llm is None:
            from services.llm import LLMRole, get_llm

            llm = get_llm(LLMRole.FEEDBACK)
        답 = await llm.chat_json(
            system=FEEDBACK_REASON_SYSTEM,
            user=f"[사용자가 쓴 글]\n{comment.strip()}",
            timeout=LLM_TIMEOUT_S,
        )
    except Exception:
        # 글 내용은 로그에 남기지 않는다.
        logger.exception("직접 쓴 이유를 읽지 못했다")
        return []

    고른_것 = 답.get("reasons") if isinstance(답, dict) else None
    if not isinstance(고른_것, list):
        logger.warning("직접 쓴 이유의 답을 쓸 수 없다")
        return []
    return [이유 for 이유 in allowed if 이유 in 고른_것]
