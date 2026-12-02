"""Gemini 답을 읽는 부분의 테스트. 모델은 부르지 않는다."""
from types import SimpleNamespace

import pytest

from agents.product_agent import gemini_enricher
from models.extracted_product import ExtractedProduct


@pytest.mark.parametrize("답, 기대", [
    ('{"a": 1}', '{"a": 1}'),
    ([{"type": "text", "text": '{"a": 1}'}], '{"a": 1}'),
    ([{"type": "text", "text": '{"a"'}, {"type": "text", "text": ": 1}"}], '{"a": 1}'),
    (['{"a"', ": 1}"], '{"a": 1}'),
    ([{"type": "thinking", "thinking": "{생각}"}, {"type": "text", "text": '{"a": 1}'}], '{"a": 1}'),
    ([{"type": "text", "text": None}], ""),
    ([], ""),
    ("", ""),
    (None, ""),
])
def test_답에서_글만_꺼낸다(답, 기대):
    assert gemini_enricher._answer_text(답) == 기대


def _답(content, 출처=0):
    메타 = {"grounding_metadata": {"grounding_chunks": [{}] * 출처}}
    return SimpleNamespace(content=content, response_metadata=메타)


def _모델이_답한다(monkeypatch, 검색, 정리):
    보낸 = {"검색": [], "정리": []}

    def _가짜(이름, 답들):
        남은 = iter(답들)

        def invoke(메시지):
            보낸[이름].append(메시지[0].content)
            return next(남은)

        return SimpleNamespace(invoke=invoke)

    검색_모델, 정리_모델 = _가짜("검색", 검색), _가짜("정리", 정리)
    monkeypatch.setattr(gemini_enricher, "_make_search_client", lambda _: 검색_모델)
    monkeypatch.setattr(gemini_enricher, "_make_client", lambda _: 정리_모델)
    return 보낸


_제품 = ExtractedProduct(product_name="크림", brand="LANEIGE", category={"main": "skincare"}, attributes={})
_찾음 = _답([{"type": "text", "text": "정가 33,000원"}], 출처=2)
_정리됨 = _답([{"type": "text", "text": '```json\n{"price_data": {}}\n```'}])


def test_검색한_내용을_정리_단계에_넘기고_목록_답을_읽는다(monkeypatch):
    보낸 = _모델이_답한다(monkeypatch, [_찾음], [_정리됨])
    assert gemini_enricher.enrich_product(_제품) == {"price_data": {}}
    assert "LANEIGE 크림" in 보낸["검색"][0]
    assert "정가 33,000원" in 보낸["정리"][0]


def test_검색하지_않은_답은_쓰지_않고_다시_묻는다(monkeypatch):
    보낸 = _모델이_답한다(monkeypatch, [_답("기억 속 가격"), _찾음], [_정리됨])
    assert gemini_enricher.enrich_product(_제품) == {"price_data": {}}
    assert len(보낸["검색"]) == 2
    assert "기억 속 가격" not in 보낸["정리"][0]


def test_끝내_검색하지_않으면_실패한다(monkeypatch):
    보낸 = _모델이_답한다(monkeypatch, [_답("기억 속 가격")] * 3, [])
    with pytest.raises(ValueError):
        gemini_enricher.enrich_product(_제품)
    assert 보낸["정리"] == []


def test_정리만_실패하면_검색은_다시_하지_않는다(monkeypatch):
    보낸 = _모델이_답한다(monkeypatch, [_찾음], [_답([]), _정리됨])
    assert gemini_enricher.enrich_product(_제품) == {"price_data": {}}
    assert len(보낸["검색"]) == 1
    assert len(보낸["정리"]) == 2


@pytest.mark.parametrize("shade, 기대", [(21, "블랙 쿠션 21 15g"), ("21N1", "블랙 쿠션 21N1 15g"), (None, "블랙 쿠션 15g")])
def test_검색_문장은_숫자_색상도_받는다(shade, 기대):
    from prompts.gemini_extraction import build_search_prompt

    assert 기대 in build_search_prompt("블랙 쿠션", "HERA", shade, 15, "g")


def test_저장할_때_가격을_모르는_매장은_뺀다(monkeypatch):
    from unittest.mock import MagicMock

    from agents.product_agent import product_repository

    sb = MagicMock()
    monkeypatch.setattr(product_repository, "get_supabase", lambda: sb)
    product_repository.save_enriched("p1", {"price_data": {
        "best_option": {"platform": "올리브영", "final_price": 13000},
        "options": [{"platform": "올리브영", "final_price": 13000}, {"platform": "쿠팡", "final_price": None}],
    }})
    저장 = sb.table.return_value.update.call_args.args[0]
    assert [m["storeName"] for m in 저장["stores"]] == ["올리브영"]
