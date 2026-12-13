"""화면에 나가는 문장에 쓰면 안 되는 표현을 찾는다.

화장품은 의약품이 아니다. 질환을 진단하거나 치료한다는 말, 효과를 보장하는 말은
광고 심의에 걸리고 사용자를 속이게 된다. 추천 이유는 LLM 이 쓰므로 프롬프트로 막아도
가끔 새어 나온다. 결과를 내보내기 직전에 한 번 더 본다.

걸린 이유 문장은 점수가 높은 두 항목으로 만든 규칙 문장으로 바꾼다. 규칙 문장은
점수 항목 이름만 쓰므로 금지 표현이 들어갈 수 없다.
"""
from __future__ import annotations

import re
from typing import Any

from contracts.score import SCORE_LABELS

# 질환 이름. "~에 좋아요", "~ 개선", "~ 증상 완화" 처럼 효과를 말할 때만 걸린다.
# "여드름 피부 사용자가 많이 써요" 처럼 피부 상태를 말하는 문장은 걸리지 않는다.
_질환 = r"(아토피|여드름|건선|습진|지루성\s*피부염|피부염|주사비|안면홍조증|백반증|탈모)"
_질환_효과 = (
    r"(좋|효과|개선|낫|나아|없애|잡아|완화|줄여|줄이|줄어|예방|억제|진정|호전|가라앉|사라)"
)

금지_표현: tuple[re.Pattern[str], ...] = tuple(re.compile(p) for p in (
    r"치료", r"완치", r"처방", r"진단", r"의학적", r"약효",
    r"효과\s*(를|가)?\s*보장", r"보장\s*해", r"100\s*%",
    r"무조건", r"절대", r"부작용\s*(이|은|도)?\s*없",
    r"피부과\s*전문의",
    _질환 + r"\s*(증상|흉터|자국)?\s*(에|을|를|이|가|도)?\s*" + _질환_효과,
))


def has_forbidden(문장: str | None) -> bool:
    if not 문장:
        return False
    return any(p.search(문장) for p in 금지_표현)


def fallback_reason(breakdown: list[dict[str, Any]]) -> str | None:
    """점수가 높은 두 항목으로 만든 이유 문장. 항목이 없으면 None."""
    항목들 = sorted(breakdown or [], key=lambda 항목: 항목["score"], reverse=True)[:2]
    if not 항목들:
        return None
    이름들 = ", ".join(SCORE_LABELS.get(항목["key"], 항목["label"]) for 항목 in 항목들)
    return f"{이름들} 점수가 높아요"


# 한 줄 요약의 모양. FE 가 **…** 를 굵게 그린다
요약_최대_글자 = 50
강조_최대_개수 = 3
강조_최대_글자 = 12
# 굵게 말고 다른 마크다운으로 읽힐 수 있는 글자와 줄을 나누는 글자. 줄이 나뉘면 FE 가
# 강조 구간을 찾지 못해 별표가 그대로 보인다
_다른_표기 = re.compile(r"[*_`#\[\]~>|\n\r\v\f\x85\u2028\u2029]")
# 문장 맨 앞의 목록 표기("- ", "+ ", "1. ", "1) "). 문장 안의 하이픈은 막지 않는다
_목록_표기 = re.compile(r"^\s*(?:[-+]|\d+[.)])\s")


def _받침(글: str) -> bool:
    """마지막 글자에 받침이 있는지. 한글이 아니면 없다고 본다."""
    끝 = 글.strip()[-1:] if 글.strip() else ""
    return bool(끝) and "가" <= 끝 <= "힣" and (ord(끝) - 0xAC00) % 28 != 0


def fallback_summary(breakdown: list[dict[str, Any]]) -> str | None:
    """가중치와 점수를 곱한 값이 큰 두 항목을 굵게 쓴 요약. 항목이 없으면 None.

    "**내 피부 적합**과 **후기 일치**가 높아요". 조사는 받침에 맞춰 고른다.
    """
    항목들 = sorted(
        (항목 for 항목 in breakdown or []
         if 항목.get("score") is not None and (항목.get("weight") or 0) > 0),
        key=lambda 항목: 항목["score"] * 항목["weight"], reverse=True,
    )[:2]
    if not 항목들:
        return None
    이름들 = [SCORE_LABELS.get(항목["key"], 항목.get("label") or 항목["key"]) for 항목 in 항목들]
    끝 = 이름들[-1]
    끝_조사 = "이" if _받침(끝) else "가"
    if len(이름들) == 1:
        return f"**{끝}**{끝_조사} 높아요"
    앞 = 이름들[0]
    return f"**{앞}**{'과' if _받침(앞) else '와'} **{끝}**{끝_조사} 높아요"


def valid_summary(문장: Any) -> bool:
    """FE 가 그대로 그릴 수 있는 요약인지.

    별표 두 개가 짝을 이루고, 강조가 1~3개이고, 빈 강조가 없고, 강조 하나가 12자 이내이고,
    별표를 뺀 길이가 50자 이내이고, 굵게 말고 다른 마크다운과 줄을 나누는 글자가 없고,
    목록 표기로 시작하지 않아야 한다.
    """
    if not isinstance(문장, str) or not 문장.strip():
        return False
    조각들 = 문장.split("**")
    # 짝이 맞으면 조각 수가 홀수다. 홀수 번째 조각이 강조다
    if len(조각들) % 2 == 0:
        return False
    강조들 = 조각들[1::2]
    if not 1 <= len(강조들) <= 강조_최대_개수:
        return False
    if any(not 강조.strip() or len(강조) > 강조_최대_글자 for 강조 in 강조들):
        return False
    별표_뺀 = "".join(조각들)
    if len(별표_뺀) > 요약_최대_글자:
        return False
    return not _다른_표기.search(별표_뺀) and not _목록_표기.match(별표_뺀)
