"""모델의 답으로 만든 상품을 본다. 모델은 부르지 않는다."""
import json
from types import SimpleNamespace

import pytest

from agents.input_agent import image_parser, nfc_parser, text_parser

_답 = json.dumps({
    "product_name": "젤", "brand": "ANESSA", "detected_objects": ["SPF50+"],
    "official_name": "지어낸 이름", "official_url": "https://evil.com", "image_url": "https://evil.com/1.jpg",
})


@pytest.fixture(autouse=True)
def 모델(monkeypatch):
    for 파서 in (image_parser, text_parser, nfc_parser):
        monkeypatch.setattr(파서, "_client", SimpleNamespace(invoke=lambda _: SimpleNamespace(content=_답)))


@pytest.mark.parametrize("읽기", [lambda: image_parser.parse_image(b"x"), lambda: text_parser.parse_text("젤")])
def test_모델이_적은_정식_이름과_주소는_쓰지_않는다(읽기):
    상품 = 읽기()
    assert (상품.official_name, 상품.official_url, 상품.image_url) == (None, None, None)
    assert (상품.product_name, 상품.brand, 상품.detected_objects) == ("젤", "ANESSA", ["SPF50+"])


def test_NFC_는_페이지에서_읽은_값을_쓴다(monkeypatch):
    주소 = "https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo=A000000250429"
    monkeypatch.setattr(nfc_parser, "_scrape_oliveyoung", lambda _: {"title": "아넷사 젤", "label": "", "image_url": "https://og/1.jpg"})
    상품 = nfc_parser.parse_nfc_url(주소)
    assert (상품.official_name, 상품.official_url, 상품.image_url) == ("아넷사 젤", 주소, "https://og/1.jpg")
