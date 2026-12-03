"""올리브영 상품 페이지의 제목을 읽고 상품명으로 다듬는다.

검색 모델이 적은 상품명은 페이지의 제목과 조금 다를 때가 있다. 검색이 인용한 페이지를
열어 견준다. 자동 접근을 막은 페이지는 열지 않은 것으로 본다.
"""
from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from rules.product_candidate import clean_name

# 사진으로 찾기는 BE 가 30초만 기다린다. 열어 볼 페이지와 시간을 짧게 둔다
_MAX_PAGES = 3
_TIMEOUT_S = 3

_LEADING_TAGS = re.compile(r"^\s*(\[[^\]]*\]\s*)+")
# "(오리지널/슈퍼리치)" 처럼 고를 수 있는 옵션을 늘어놓은 괄호
_OPTIONS = re.compile(r"\s*\([^)]*/[^)]*\)\s*$")


def is_oliveyoung(host: str) -> bool:
    host = host.lower()
    return host == "oliveyoung.co.kr" or host.endswith(".oliveyoung.co.kr")


def product_name(title: str) -> str:
    """앞의 홍보 태그, 용량, 기획 구성을 뺀 상품명."""
    title = re.sub(r"\s*\|\s*올리브영.*$", "", title)
    return clean_name(_OPTIONS.sub("", _LEADING_TAGS.sub("", title)))


def page_names(sources: list[tuple[str, str]]) -> list[str]:
    """인용한 (도메인, 주소) 가운데 열린 올리브영 상품 페이지의 상품명. 하나도 열지 못하면 빈 목록."""
    names: list[str] = []
    uris = list(dict.fromkeys(uri for host, uri in sources if uri and is_oliveyoung(host)))
    for uri in uris[:_MAX_PAGES]:
        try:
            response = httpx.get(uri, timeout=_TIMEOUT_S, follow_redirects=True)
        except httpx.HTTPError:
            continue
        # 인용 주소는 검색의 리다이렉터라 실제로 닿은 주소를 본다
        if response.status_code != 200 or not is_oliveyoung(response.url.host):
            continue
        tag = BeautifulSoup(response.content, "html.parser").find("meta", property="og:title")
        name = product_name((tag.get("content") or "") if tag else "")
        # 상품 페이지가 아닌 목록, 브랜드관의 제목은 쓰지 않는다
        if name and "goods" in str(response.url):
            names.append(name)
    return names
