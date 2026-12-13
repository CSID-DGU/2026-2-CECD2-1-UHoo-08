"""마스터 상품명 영문 변환 일괄 작업. 영문 제품명이 비어 있는 상품을 모델에 물어 채운다.

사진 인식은 포장에서 읽은 영문 이름을 이 값과 견준다(rules/name_matching.py).

흐름: 비어 있는 상품을 product_id 순으로 한 쪽(500개)씩 읽는다 → 30개씩 묶어 한 번에 묻는다
(동시에 4묶음) → 답을 확인해 맞는 값만 저장한다.

- 번호가 빠졌거나, 영문, 숫자, 공백, & ' - . + % 밖의 글자가 있거나, 비었거나, 80자를 넘는
  답은 저장하지 않는다. 비어 있는 채로 남아 다음 실행에서 다시 묻는다.
- 한 묶음이 통째로 실패하면(호출 오류, JSON 아님) 한 번만 다시 묻는다.
- 저장이 실패해도 다른 묶음은 계속한다.

새로 들어온 상품은 영문 제품명이 비어 있다. 이 작업을 다시 돌리면 그 상품만 채운다.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Optional

from prompts.product_name_en import PRODUCT_NAME_EN_SYSTEM
from services import product_store

logger = logging.getLogger(__name__)

# 한 번에 DB 에서 읽는 상품 수
한_쪽 = 500
# 모델에 한 번에 묻는 상품 수
묶음_크기 = 30
# 동시에 보내는 호출 수
동시_호출 = 4
# 묶음이 통째로 실패했을 때 다시 묻는 횟수
재시도 = 1

# 영문 제품명의 최대 길이. 이보다 길면 기획 문구나 설명까지 옮긴 것으로 본다
최대_길이 = 80
# 미리 보기에서 모아 두는 예시 수. 전체 실행에서 이름을 모두 들고 있지 않게 한다
보여줄_예시_수 = 20

_쓸_글자 = re.compile(r"[A-Z0-9 &'\-.+%]+")
# 상표 기호. 포장에 작게 붙어 있을 뿐 이름이 아니라 떼고 받는다
_상표_기호 = re.compile("[™®©]")


@dataclass
class 결과:
    """한 번 실행한 결과. 저장하지 않는 실행(미리 보기)에서도 같은 모양이다."""

    stats: Counter = field(default_factory=Counter)
    # (브랜드, 한글 이름, 영문 제품명). 미리 보기에서만 보여줄_예시_수까지 모은다
    samples: list[tuple[str, str, str]] = field(default_factory=list)


def 묶기(rows: list[dict[str, Any]], 크기: int = 묶음_크기) -> list[list[dict[str, Any]]]:
    """상품 목록을 크기만큼씩 나눈다. 마지막 묶음은 더 작을 수 있다."""
    return [rows[i:i + 크기] for i in range(0, len(rows), 크기)]


def build_user_message(묶음: list[dict[str, Any]]) -> str:
    """묶음의 상품에 1부터 번호를 붙여 보낸다. 답은 같은 번호로 받는다."""
    return json.dumps(
        [{"no": str(i), "brand": r.get("brand") or "", "name": r.get("name") or ""}
         for i, r in enumerate(묶음, start=1)],
        ensure_ascii=False,
    )


def clean_name(값: Any) -> Optional[str]:
    """답 하나를 저장할 모양으로 다듬는다. 쓸 수 없으면 None.

    상표 기호(™ ® ©)와 앞뒤 공백을 떼고, 공백을 하나로 줄이고, 대문자로 바꾼다. 그 뒤에 한글처럼 쓸 수 없는
    글자가 남았거나, 비었거나, 너무 길면 버린다.
    """
    if not isinstance(값, str):
        return None
    이름 = " ".join(_상표_기호.sub("", 값).split()).upper()
    if not 이름 or len(이름) > 최대_길이 or not _쓸_글자.fullmatch(이름):
        return None
    return 이름


def parse_names(답: Any, 묶음: list[dict[str, Any]]) -> dict[str, str]:
    """모델 답에서 쓸 수 있는 값만 골라 {상품 id: 영문 제품명} 으로 돌려준다.

    예: 묶음이 [a, b, c] 이고 답이 {"1": "neo cushion", "2": "네오 쿠션", "4": "X"} 이면
    {a: "NEO CUSHION"}. 2번은 한글이 섞였고, 3번은 빠졌고, 4번은 묶음에 없는 번호라 버린다.
    """
    if not isinstance(답, dict):
        return {}
    쓸_값: dict[str, str] = {}
    for i, r in enumerate(묶음, start=1):
        이름 = clean_name(답.get(str(i)))
        if 이름:
            쓸_값[r["product_id"]] = 이름
    return 쓸_값


async def translate_batch(묶음: list[dict[str, Any]], llm) -> dict[str, str]:
    """묶음 하나를 묻는다. 통째로 실패하면 재시도 횟수만큼 다시 묻고, 그래도 안 되면 빈 결과."""
    for 차례 in range(재시도 + 1):
        try:
            답 = await llm.chat_json(system=PRODUCT_NAME_EN_SYSTEM, user=build_user_message(묶음))
        except Exception:
            logger.warning("영문 제품명 호출 실패 (%d번째, 상품 %d개)", 차례 + 1, len(묶음), exc_info=True)
            continue
        if isinstance(답, dict):
            return parse_names(답, 묶음)
        logger.warning("영문 제품명 답이 JSON 객체가 아님 (%d번째)", 차례 + 1)
    return {}


async def run(
    *,
    llm=None,
    write: bool = True,
    limit: Optional[int] = None,
    brand: Optional[str] = None,
) -> 결과:
    """영문 제품명이 비어 있는 상품을 바꾼다. write=False 면 저장하지 않고 결과만 모은다.

    stats 키: asked(물은 상품), translated(값을 받은 상품), left_null(비어 있는 채로 남은 상품.
    값을 못 받았거나 저장에 실패한 상품), saved(저장된 행), write_failed(저장 실패 상품)
    """
    if llm is None:
        from services.llm import LLMRole, get_llm

        llm = get_llm(LLMRole.BATCH)

    나온 = 결과()
    문 = asyncio.Semaphore(동시_호출)

    async def _한_묶음(묶음: list[dict[str, Any]]) -> None:
        async with 문:
            값들 = await translate_batch(묶음, llm)
        나온.stats["asked"] += len(묶음)
        나온.stats["translated"] += len(값들)
        나온.stats["left_null"] += len(묶음) - len(값들)
        if not write:
            상품 = {r["product_id"]: r for r in 묶음}
            for 아이디, 이름 in 값들.items():
                if len(나온.samples) >= 보여줄_예시_수:
                    break
                나온.samples.append((상품[아이디].get("brand") or "", 상품[아이디].get("name") or "", 이름))
            return
        if not 값들:
            return
        try:
            # 기다린 뒤에 더한다. += 오른쪽에 await 를 두면 기다리기 전의 값에 더해,
            # 동시에 끝난 다른 묶음의 수를 덮어쓴다
            저장된 = await asyncio.to_thread(product_store.set_name_en, 값들)
            나온.stats["saved"] += 저장된
        except Exception:
            # 저장하지 못한 상품은 비어 있는 채로 남아 다음 실행에서 다시 대상이 된다
            logger.exception("영문 제품명 저장 실패 (상품 %d개)", len(값들))
            나온.stats["write_failed"] += len(값들)
            나온.stats["left_null"] += len(값들)

    마지막_id: Optional[str] = None
    남은 = limit
    while 남은 is None or 남은 > 0:
        읽을_수 = 한_쪽 if 남은 is None else min(한_쪽, 남은)
        rows = await asyncio.to_thread(product_store.fetch_without_name_en, 마지막_id, 읽을_수, brand)
        if not rows:
            break
        마지막_id = rows[-1]["product_id"]
        await asyncio.gather(*(_한_묶음(b) for b in 묶기(rows)))
        logger.info("영문 제품명 진행: %s", dict(나온.stats))
        if 남은 is not None:
            남은 -= len(rows)
        if len(rows) < 읽을_수:
            break
    return 나온
