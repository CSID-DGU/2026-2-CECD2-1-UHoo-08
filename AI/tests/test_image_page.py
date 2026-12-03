"""상품 이미지를 가져올 페이지를 고르는 규칙을 본다. 네트워크는 쓰지 않는다."""
from types import SimpleNamespace

import pytest

from rules.image_page import is_product_image, is_product_page
from services import product_image

_젤 = "아넷사 브라이트닝 UV 선스크린 젤 NA"
_세럼 = "미쟝센 퍼펙트 세럼"
_쿠션 = "라네즈 네오 쿠션 더 매트"


@pytest.mark.parametrize("제목, 이름, 브랜드, 맞음", [
    ("시세이도 아넷사 브라이트닝 UV 선스크린 젤 톤 업 SPF50+", _젤, "ANESSA", True),
    ("[Oliveyoung][기획] 아넷사 브라이트닝 UV 선스크린 젤 NA 90g", _젤, "ANESSA", True),
    ("[미쟝센]퍼펙트 세럼 | 아모레몰", _세럼, "MISE EN SCENE", True),
    ("네오 쿠션 더 매트 | 라네즈 한국", _쿠션, "LANEIGE", True),
    ("퍼펙트 스타일링 세럼 | 미쟝센 한국", _세럼, "MISE EN SCENE", False),
    ("[라네즈]New 네오쿠션 더 매트 리필 | 아모레몰", _쿠션, "LANEIGE", False),
    ("라네즈 네오 쿠션 더 매트 후기", _쿠션, "LANEIGE", False),
    ("아넷사 퍼펙트 UV 선스크린 스킨케어 젤", _젤, "ANESSA", False),
    ("신세계몰", _젤, "ANESSA", False),
    ("퍼펙트 세럼 - 다른 브랜드", _세럼, "MISE EN SCENE", False),
    ("", _젤, "ANESSA", False),
    ("아무 제목", "", "ANESSA", False),
    ("퍼펙트 스타일링 세럼 | 미쟝센 한국", "퍼펙트 세럼", "MISE EN SCENE", False),
    ("네오 쿠션 더 매트 | 라네즈 한국", "네오 쿠션 더 매트", "LANEIGE", True),
    ("LANEIGE 네오쿠션 더 매트", _쿠션, "LANEIGE", True),
    ("네오 쿠션 더 글로우 매트 | 라네즈", "네오 쿠션 매트", "LANEIGE", False),
    ("네오 쿠션 더 매트 | 다른 브랜드", "네오 쿠션 더 매트", "LANEIGE", False),
    ("라네즈 한국", "라네즈", "LANEIGE", False),
])
def test_제목이_그_상품인지_본다(제목, 이름, 브랜드, 맞음):
    assert is_product_page(제목, "https://shop.com/product/1", 이름, 브랜드) is 맞음


@pytest.mark.parametrize("주소", [
    "https://search.11st.co.kr/MW/search?q=1",
    "https://www.laneige.com/category/58/",
    "https://www.youtube.com/watch?v=1",
])
def test_상품_페이지가_아닌_주소는_쓰지_않는다(주소):
    assert not is_product_page(_쿠션, 주소, _쿠션, "LANEIGE")


@pytest.mark.parametrize("주소, 맞음", [
    ("https://sui.ssgcdn.com/ui/open-graph-meta/shinsegaemall.png", False),
    ("https://i.ytimg.com/vi/1/maxresdefault.jpg", False),
    ("https://c.m.011st.com/MW/img/common/og_1200627.png", False),
    ("https://int.miseenscene.com/files/share-image.png", False),
    ("https://m.jpcosme.co.kr/web/product/big/202602/ed57.png", True),
])
def test_공용_이미지는_쓰지_않는다(주소, 맞음):
    assert is_product_image(주소) is 맞음


@pytest.mark.parametrize("제목, 이미지", [
    ("[미쟝센]퍼펙트 세럼", "https://shop.com/1.jpg"),
    ("퍼펙트 스타일링 세럼 | 미쟝센", None),
])
def test_그_상품의_페이지에서만_이미지를_읽는다(monkeypatch, 제목, 이미지):
    글 = f'<meta property="og:title" content="{제목}"><meta property="og:image" content="/1.jpg">'
    답 = SimpleNamespace(status_code=200, url="https://shop.com/product/1", content=글.encode())
    monkeypatch.setattr(product_image, "_scraper", SimpleNamespace(get=lambda *_, **__: 답))
    assert product_image._image_url_from_page("https://u", _세럼, "MISE EN SCENE") == 이미지
