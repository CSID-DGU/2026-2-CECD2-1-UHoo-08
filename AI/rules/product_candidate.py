"""크롤러가 찾은 상품을 상품 마스터에 넣어도 되는지 본다.

    중복    용량, 기획 세트, 브랜드 표기만 다른 상품은 같은 상품으로 본다
    값      찾는 종류가 아니거나 정가, 판매가를 모르면 버린다. 범위를 벗어난 값은 비운다

DB, LLM 없이 받은 값만으로 판단한다.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from rules import brand_names
from rules.product_types import product_types

_최소_가격, _최대_가격 = 1_000, 500_000
# 정가의 이 배수보다 싼 판매가는 다른 구성(샘플, 낱장)의 가격으로 본다
_판매가_하한 = 0.3
# 브랜드 표기가 달라도 이름이 이만큼 길고 같으면 같은 상품으로 본다
_긴_이름 = 10
# 그 카테고리에 넣지 않을 상품의 이름에 있는 말
_선케어_이름 = re.compile(r"선\s?(크림|스크린|스틱|쿠션|세럼|로션)|썬|업\s선(\s|$)", re.IGNORECASE)
_성분_아님 = re.compile(r"성분(\s*\(.*\))?$|기능성|^정제수$")
# 전성분을 그대로 적은 상품이 있어 앞에서부터 자른다
_성분_수 = 10
_모르는_브랜드 = ("n/a", "na", "none", "null", "unknown", "-", "모름", "확인 못 함")
_몸_이름 = re.compile(r"바디|헤어|스크럽 워시")
_피부타입 = ("건성", "지성", "복합", "민감")

_구성_표기 = re.compile(
    r"spf\s*\d+\+?|pa\++"
    r"|\d+(\.\d+)?\s*(ml|g|매|개입|입|종|ea|colors?)(?![a-z가-힣])"
    r"|\d+\s*\+\s*\d+"
    r"|(?<![가-힣])(단품|본품|리필|더블|트리플|기획|세트|한정|증정)(?![가-힣])",
    re.IGNORECASE,
)


# 호수, 용량, 세트 구성을 적은 괄호. "(건성용)" 처럼 제품을 나누는 괄호는 남긴다
_구성_괄호 = re.compile(r"[\[(][^\])]*(?:\d|기획|세트|단품|본품|리필|증정|택)[^\])]*[\])]")
_끝_구성 = re.compile(
    r"\s+(?:\d+(?:\.\d+)?\s*(?:ml|g|매|개입|입|종|colors?)|\d+\s*\+\s*\d+|단품|본품|더블|트리플|기획|세트|한정)$",
    re.IGNORECASE,
)


def clean_name(이름: str) -> str:
    """호수, 용량, 기획 세트 표기를 뺀 상품명."""
    글 = " ".join(_구성_괄호.sub(" ", 이름).split())
    while (줄인 := _끝_구성.sub("", 글)) != 글:
        글 = 줄인
    return 글


def _남기기(글: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", 글.casefold())


def _브랜드_단어(단어: str, brand: str) -> bool:
    """상품명 앞의 단어가 브랜드인지. 이름표에 있거나 브랜드 칸의 값과 같으면 브랜드다."""
    return brand_names.canonical(단어) is not None or (
        bool(_남기기(단어)) and _남기기(단어) == _남기기(brand)
    )


def _이름_열쇠들(이름: str, brand: str) -> tuple[str, str]:
    """이름 전체의 열쇠와, 앞의 브랜드를 뺀 열쇠. 상품명 앞에 브랜드를 붙이기도 하고 빼기도 한다.

    브랜드가 아닌 첫 단어는 남긴다. "인텐시브 수딩 크림" 과 "수딩 크림" 은 다른 상품이다.
    "(건성용)" 처럼 제품을 나누는 괄호의 말도 열쇠에 남긴다.
    """
    단어들 = _구성_표기.sub(" ", _구성_괄호.sub(" ", 이름)).split()
    # 브랜드를 띄어 쓰기도 한다("조선 미녀", "ROUND LAB")
    뺄_수 = next((수 for 수 in (3, 2, 1) if 수 <= len(단어들)
                 and _브랜드_단어("".join(단어들[:수]), brand)), 0)
    return _남기기("".join(단어들)), _남기기("".join(단어들[뺄_수:]))


def same_product(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """구성 표기와 앞에 붙은 브랜드를 뺀 이름이 같은지. 브랜드가 다르면 긴 이름이 그대로 같아야 한다."""
    a_전체, a_뺀 = _이름_열쇠들(a.get("name") or "", a.get("brand") or "")
    b_전체, b_뺀 = _이름_열쇠들(b.get("name") or "", b.get("brand") or "")
    if not a_전체 or not b_전체:
        return False
    if _남기기(a.get("brand") or "") != _남기기(b.get("brand") or ""):
        return a_전체 == b_전체 and len(a_전체) >= _긴_이름
    return a_전체 == b_전체 or (bool(a_뺀) and a_뺀 == b_뺀)


def find_duplicate(candidate: dict[str, Any], known: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    """이미 있는 상품 가운데 같은 상품. 없으면 None."""
    return next((상품 for 상품 in known if same_product(candidate, 상품)), None)


def _수(값: Any, 최소: float, 최대: float) -> float | int | None:
    if isinstance(값, bool) or not isinstance(값, (int, float)):
        return None
    return 값 if 최소 <= 값 <= 최대 else None


def _가격(값: Any) -> int | None:
    수 = _수(값, _최소_가격, _최대_가격)
    return int(수) if 수 is not None else None


def _판매처(옵션들: Any, 정가: int) -> list[dict[str, Any]]:
    남은 = []
    for 옵션 in 옵션들 if isinstance(옵션들, list) else []:
        if not isinstance(옵션, dict) or not 옵션.get("platform"):
            continue
        가격 = _가격(옵션.get("final_price") or 옵션.get("price"))
        if 가격 and 정가 * _판매가_하한 <= 가격 <= 정가:
            남은.append({**옵션, "final_price": 가격})
    return 남은


def _만족도(값: Any) -> dict[str, Any] | None:
    if not isinstance(값, dict) or 값.get("skinType") not in _피부타입:
        return None
    퍼센트 = _수(값.get("satisfactionPercent"), 0, 100)
    return {"skinType": 값["skinType"], "satisfactionPercent": 퍼센트} if 퍼센트 is not None else None


def clean_list(값: Any) -> list[str] | None:
    """빈 값과 겹치는 값을 뺀 글자 목록. 남는 것이 없으면 None."""
    if not isinstance(값, list):
        return None
    이름들 = [하나.strip() for 하나 in 값 if isinstance(하나, str) and 하나.strip()]
    return list(dict.fromkeys(이름들)) or None


def _특징(특징: dict[str, Any], 허용값: dict[str, tuple[str, ...]], 키들: Iterable[str]) -> dict[str, Any]:
    """스키마에 있는 키만 남긴다. 허용값이 정해진 키에 다른 값이 오면 뺀다."""
    결과 = {}
    for 키 in 키들:
        값 = 특징.get(키)
        if isinstance(값, list):
            값 = clean_list(값)
        if 값 is None or (키 in 허용값 and 값 not in 허용값[키]):
            continue
        결과[키] = 값
    return 결과


def clean_ingredients(값: Any) -> list[str] | None:
    """성분 이름만 남긴 목록. "주름 개선 기능성 성분" 처럼 이름이 아닌 설명과 정제수는 뺀다."""
    이름들 = [이름 for 이름 in clean_list(값) or [] if not _성분_아님.search(이름)]
    return 이름들[:_성분_수] or None


def check_candidate(
    raw: dict[str, Any],
    category: str,
    product_type: str,
    choices: dict[str, tuple[str, ...]],
    keys: Iterable[str],
    need_price: bool = True,
) -> tuple[dict[str, Any] | None, str | None]:
    """(다듬은 상품, None) 또는 (None, 버린 까닭).

    choices 는 특징 키마다 쓸 수 있는 값, keys 는 그 카테고리의 특징 키다.
    가격을 뒤에서 다시 찾을 때는 need_price 를 False 로 주어 가격이 없어도 남긴다.
    """
    이름, 브랜드 = (raw.get(키) for 키 in ("name", "brand"))
    if not all(isinstance(값, str) and 값.strip() for 값 in (이름, 브랜드)):
        return None, "이름이나 브랜드 없음"
    if 브랜드.strip().casefold() in _모르는_브랜드:
        return None, "브랜드를 모름"
    이름 = clean_name(이름)
    if not 이름:
        return None, "구성 표기뿐인 이름"
    if category != "sun" and _선케어_이름.search(이름):
        return None, "선케어 상품"
    if _몸_이름.search(이름):
        return None, "얼굴에 쓰는 상품이 아님"
    특징 = raw.get("feature_json")
    if not isinstance(특징, dict):
        return None, "특징 없음"
    종류들 = product_types(특징, category)
    if product_type not in 종류들:
        return None, f"찾는 종류가 아님 ({', '.join(종류들) or '종류 모름'})"
    정가 = _가격(raw.get("original_price"))
    if 정가 is None and need_price:
        return None, "정가를 확인하지 못함"
    # 판매가를 숫자로 읽는 화면이 있어, 하나도 모르면 넣지 않는다
    판매처 = _판매처(raw.get("price_options"), 정가) if 정가 else []
    if not 판매처 and need_price:
        return None, "판매가를 확인하지 못함"

    다듬은_특징 = _특징(특징, choices, [키 for 키 in keys if 키 != "product_type"])
    다듬은_특징.pop("key_ingredient", None)
    다듬은_특징["product_type"] = 종류들[0] if len(종류들) == 1 else 종류들
    성분 = clean_ingredients(raw.get("key_ingredient")) or clean_ingredients(특징.get("key_ingredient"))
    if 성분:
        다듬은_특징["key_ingredient"] = 성분
    리뷰_수 = _수(raw.get("review_count"), 0, 10_000_000)
    요약 = raw.get("review_summary")
    return {
        "name": 이름,
        "brand": 브랜드.strip().upper(),
        "category": category,
        "original_price": 정가,
        "price_options": 판매처,
        "average_score": _수(raw.get("average_score"), 0.1, 5),
        "review_count": int(리뷰_수) if 리뷰_수 is not None else None,
        "review_summary": 요약.strip() if isinstance(요약, str) and 요약.strip() else None,
        "skin_type_satisfaction": _만족도(raw.get("skin_type_satisfaction")),
        "image_url": raw.get("image_url"),
        "feature_json": 다듬은_특징,
    }, None
