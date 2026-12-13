"""사진으로 찾은 제품의 이미지를 본다. 찍은 사진을 상품 이미지로 쓰지 않는다. 모델과 DB 는 부르지 않는다."""
import base64
from unittest.mock import MagicMock

import pytest
from fastapi import BackgroundTasks

import agents.product_agent as product_agent
from api.internal import recognize_router
from models.extracted_product import ExtractedProduct

_찍은_사진 = base64.b64encode(b"photo").decode()


@pytest.fixture
def 찾은_이미지(monkeypatch):
    부른 = []
    monkeypatch.setattr(product_agent, "_REPO_AVAILABLE", True)
    monkeypatch.setattr(product_agent, "is_stale", lambda _: False)
    monkeypatch.setattr(
        product_agent, "enrich_product",
        lambda *_, **__: {"official_name": "크림", "image_url": "https://shop/보강.jpg",
                          "product_features": {"product_type": "크림"}},
    )
    monkeypatch.setattr(product_agent, "save_new_product", lambda _: "새 제품")
    monkeypatch.setattr(product_agent, "save_enriched", lambda *_: None)
    monkeypatch.setattr(
        product_agent, "ensure_product_image",
        lambda pid, brand, name, hint_url=None: 부른.append((pid, hint_url)),
    )
    return 부른


def _인식(monkeypatch, 종류, 있던_제품, 이미지=None):
    """(응답, 응답 뒤로 미룬 일). 라우터가 저장소를 쓰면 실패한다."""
    제품 = ExtractedProduct(product_name="크림", brand="LANEIGE", category={"main": "skincare"}, image_url=이미지)
    monkeypatch.setattr(product_agent, "find_existing", lambda _: 있던_제품 and {"name": "크림", "brand": "LANEIGE", **있던_제품})
    monkeypatch.setattr(recognize_router.input_agent, "run", lambda *_: 제품)
    supabase = MagicMock()
    monkeypatch.setattr(recognize_router, "get_supabase", lambda: supabase, raising=False)
    뒤로 = BackgroundTasks()
    응답 = recognize_router.recognize(recognize_router.RecognizeRequest(type=종류, data=_찍은_사진), 뒤로)
    assert supabase.mock_calls == []
    return 응답, 뒤로.tasks


def _응답한_뒤(뒤로):
    for 일 in 뒤로:
        일.func(*일.args, **일.kwargs)


@pytest.mark.parametrize("종류, 이미지", [("IMAGE", None), ("NFC", "https://shop/og.jpg")])
def test_이미_있는_이미지는_바꾸지_않는다(monkeypatch, 찾은_이미지, 종류, 이미지):
    응답, 뒤로 = _인식(monkeypatch, 종류, {"product_id": "p1", "image_url": "https://ours/p1.jpg"}, 이미지)
    assert 응답.productId == "p1"
    assert 뒤로 == [] and 찾은_이미지 == []


def test_이미지가_비어_있으면_응답한_뒤에_판매_페이지에서_채운다(monkeypatch, 찾은_이미지):
    _, 뒤로 = _인식(monkeypatch, "IMAGE", {"product_id": "p1", "image_url": None})
    assert 찾은_이미지 == []
    _응답한_뒤(뒤로)
    assert 찾은_이미지 == [("p1", None)]


@pytest.mark.parametrize("종류, 이미지, 쓴_주소", [
    ("IMAGE", None, None),
    ("NFC", "https://shop/og.jpg", "https://shop/og.jpg"),
])
def test_새_제품은_응답한_뒤에_판매_페이지의_이미지를_쓴다(monkeypatch, 찾은_이미지, 종류, 이미지, 쓴_주소):
    응답, 뒤로 = _인식(monkeypatch, 종류, None, 이미지)
    assert 응답.productId == "새 제품" and 찾은_이미지 == []
    _응답한_뒤(뒤로)
    assert 찾은_이미지 == [("새 제품", 쓴_주소)]


def test_이미지를_찾지_못해도_인식은_성공한다(monkeypatch, 찾은_이미지):
    def 실패(*_, **__):
        raise RuntimeError("검색 실패")

    monkeypatch.setattr(product_agent, "ensure_product_image", 실패)
    응답, 뒤로 = _인식(monkeypatch, "IMAGE", None)
    _응답한_뒤(뒤로)
    assert 응답.productId == "새 제품"
