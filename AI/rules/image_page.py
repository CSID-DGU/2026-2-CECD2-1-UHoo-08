"""상품 이미지를 가져올 페이지와 이미지 주소가 그 상품의 것인지 본다.

검색이 인용한 페이지에는 브랜드관, 검색 결과, 영상, 이름이 비슷한 다른 상품이 섞여 있다.
페이지 제목에 상품명이 이어져 나오고, 대표 이미지가 공용 이미지가 아닐 때만 쓴다.

    제목    상품명이 띄어쓰기만 다르게 이어져 있어야 한다
            "퍼펙트 스타일링 세럼" 은 "퍼펙트 세럼" 이 아니다
    브랜드  표에 있는 브랜드는 제목 어디에 어떤 표기로 있어도 된다. 상품명에 없어도 제목에는 있어야 한다
            표에 없으면 상품명의 어디까지가 브랜드인지 몰라, 상품명 전체가 이어져 있어야 한다
    구성    리필, 미니, 후기처럼 상품명에 없는 말이 제목에 있으면 쓰지 않는다

DB, 네트워크 없이 받은 값만으로 판단한다.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from rules.brand_names import BRANDS, canonical

# 상품명 끝의 판 표시("젤 NA", "밀크 A"). 판매처마다 빼고 적기도 한다
_판_표시 = re.compile(r"\s+[A-Za-z]{1,2}$")
_다른_구성 = ("리필", "미니", "샘플", "리뷰", "후기", "review", "swatch")
_상품이_아닌_주소 = ("/search", "/category/", "/brand")
_상품이_아닌_호스트 = ("youtube.", "youtu.be", "search.")
# 쇼핑몰과 브랜드의 공용 이미지, 영상의 썸네일
_공용_이미지 = (
    "logo", "sprite", "placeholder", "noimage", "no_image", "default_",
    "open-graph", "og_img", "/og_", "share-image", "share_image", "/img/common/", "ytimg.com",
)


def _다듬기(글: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", 글.casefold())


def _브랜드_표기(brand: str | None) -> list[str]:
    표의_브랜드 = canonical(brand)
    if 표의_브랜드 is None:
        return []
    return sorted({_다듬기(표기) for 표기 in (표의_브랜드, *BRANDS[표의_브랜드])}, key=len, reverse=True)


def is_product_page(title: str, url: str, name: str, brand: str | None = None) -> bool:
    """제목과 주소가 그 상품의 페이지인지."""
    주소 = urlparse(url.lower())
    if any(말 in 주소.path for 말 in _상품이_아닌_주소):
        return False
    if any(말 in (주소.hostname or "") for 말 in _상품이_아닌_호스트):
        return False
    if any(말 in title.casefold() and 말 not in name.casefold() for 말 in _다른_구성):
        return False

    제목, 이름 = _다듬기(title), _다듬기(_판_표시.sub("", name.strip()))
    표기들 = _브랜드_표기(brand)
    if 표기들:
        if not any(표기 in 제목 for 표기 in 표기들):
            return False
        이름 = next((이름.removeprefix(표기) for 표기 in 표기들 if 이름.startswith(표기)), 이름)
    return bool(이름) and 이름 in 제목


def is_product_image(url: str) -> bool:
    return not any(말 in url.lower() for 말 in _공용_이미지)
