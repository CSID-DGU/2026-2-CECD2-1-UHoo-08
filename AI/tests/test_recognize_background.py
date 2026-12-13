"""사진 인식이 임베딩을 기다리지 않는지, 모델을 한 번만 불러오는지 본다. 모델과 DB 는 부르지 않는다."""
import threading
import time
from unittest.mock import MagicMock

import pytest
from fastapi import BackgroundTasks

import agents.product_agent as product_agent
from agents.product_agent import product_repository
from api.internal import recognize_router
from models.extracted_product import ExtractedProduct
from services import embedding_service

_제품 = ExtractedProduct(product_name="크림", brand="LANEIGE", category={"main": "skincare"}, attributes={})
_보강 = {"official_name": "크림", "product_features": {"product_type": "크림", "texture": "진한"}, "review_data": {"summary": "촉촉해요"}}


@pytest.fixture
def 한_일(monkeypatch):
    한_일 = []
    monkeypatch.setattr(product_agent, "_REPO_AVAILABLE", True)
    monkeypatch.setattr(product_agent, "is_stale", lambda _: True)
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: _보강)
    monkeypatch.setattr(product_agent, "save_new_product", lambda _: "새 제품")
    monkeypatch.setattr(product_agent, "ensure_product_image", lambda *_, **__: None)
    monkeypatch.setattr(product_agent, "_embed_and_save", lambda pid, *_: 한_일.append(("제품", pid)))
    monkeypatch.setattr(product_repository, "get_supabase", MagicMock())
    monkeypatch.setattr(product_repository, "_save_review_embeddings", lambda pid, _: 한_일.append(("후기", pid)))
    return 한_일


@pytest.mark.parametrize("있던_제품, 아이디", [({"product_id": "p1", "name": "크림", "brand": "LANEIGE"}, "p1"), (None, "새 제품")])
def test_인식은_임베딩을_응답_뒤로_미룬다(monkeypatch, 한_일, 있던_제품, 아이디):
    monkeypatch.setattr(product_agent, "find_existing", lambda _: 있던_제품)
    monkeypatch.setattr(recognize_router.input_agent, "run", lambda *_: _제품)
    뒤로 = BackgroundTasks()
    응답 = recognize_router.recognize(recognize_router.RecognizeRequest(type="TEXT", data="크림"), 뒤로)
    assert 응답.productId == 아이디
    assert 한_일 == []
    for 일 in 뒤로.tasks:
        일.func(*일.args, **일.kwargs)
    assert 한_일 == [("후기", 아이디), ("제품", 아이디)]


@pytest.mark.parametrize("있던_제품, 아이디", [({"product_id": "p1", "name": "크림", "brand": "LANEIGE"}, "p1"), (None, "새 제품")])
def test_미루지_않으면_바로_임베딩한다(monkeypatch, 한_일, 있던_제품, 아이디):
    monkeypatch.setattr(product_agent, "find_existing", lambda _: 있던_제품)
    product_agent.run(_제품)
    assert 한_일 == [("후기", 아이디), ("제품", 아이디)]


def test_요청이_겹쳐도_모델을_한_번만_불러온다(monkeypatch):
    불러온 = []

    def 느린_모델(*_, **__):
        불러온.append(1)
        time.sleep(0.1)
        return MagicMock()

    monkeypatch.setattr(embedding_service, "BGEM3FlagModel", 느린_모델)
    서비스 = object.__new__(embedding_service.EmbeddingService)
    서비스._model = None
    일꾼 = [threading.Thread(target=서비스._load) for _ in range(5)]
    for 하나 in 일꾼:
        하나.start()
    for 하나 in 일꾼:
        하나.join()
    assert len(불러온) == 1


def test_처음_동시에_꺼내도_같은_것을_받는다():
    class 느린_생성:
        def __new__(cls):
            time.sleep(0.1)
            return object.__new__(cls)

    class 서비스(embedding_service.EmbeddingService, 느린_생성):
        _instance = None

    받은 = []
    일꾼 = [threading.Thread(target=lambda: 받은.append(서비스.get())) for _ in range(5)]
    for 하나 in 일꾼:
        하나.start()
    for 하나 in 일꾼:
        하나.join()
    assert len(받은) == 5
    assert len({id(하나) for 하나 in 받은}) == 1
