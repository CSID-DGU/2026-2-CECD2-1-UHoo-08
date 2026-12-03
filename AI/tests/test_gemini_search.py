"""검색 출처가 있는 답만 쓰는지 본다. 모델과 DB 는 부르지 않는다."""
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

import pytest

from services import gemini_search, product_crawler, review_collector


def _답(text, 출처=0):
    return NS(text=text, candidates=[NS(grounding_metadata=NS(grounding_chunks=[1] * 출처))])


def _모델(*답들):
    client = MagicMock()
    client.models.generate_content.side_effect = list(답들)
    return client


def _보낸(client, 순번):
    return client.models.generate_content.call_args_list[순번].kwargs


def test_검색_출처가_없으면_다시_묻는다():
    client = _모델(_답("기억"), _답("찾음", 출처=1))
    assert gemini_search.search_text(client, "질문") == "찾음"


@pytest.mark.parametrize("답", [
    _답("기억"),
    _답("", 출처=1),
    _답(None, 출처=1),
    NS(text="기억", candidates=[]),
    NS(text="기억", candidates=[NS(grounding_metadata=None)]),
])
def test_끝내_출처가_있는_답이_없으면_실패한다(답):
    client = _모델(답, 답, 답)
    with pytest.raises(gemini_search.NoSearchSource):
        gemini_search.search_text(client, "질문")


def test_검색에만_검색_도구를_붙인다():
    client = _모델(_답("찾음", 출처=1), _답("{}"))
    gemini_search.organize(client, "형식", gemini_search.search_text(client, "질문"), "규칙")
    assert _보낸(client, 0)["config"].tools
    assert not _보낸(client, 1)["config"].tools
    assert "찾음" in _보낸(client, 1)["contents"]


def test_크롤러는_출처가_없으면_저장하지_않는다():
    client = _모델(*[_답('{"products": [{"name": "지어낸 제품"}]}')] * 3)
    with patch.object(product_crawler, "genai") as genai, patch.object(product_crawler, "get_supabase") as sb:
        genai.Client.return_value = client
        with pytest.raises(gemini_search.NoSearchSource):
            product_crawler.crawl_and_seed("lip", 1)
    sb.assert_not_called()


def test_크롤러는_검색한_내용을_정리해_저장한다(monkeypatch):
    client = _모델(
        _답("롬앤 틴트 13,000원", 출처=2),
        _답('{"products": [{"name": "틴트", "brand": "ROMAND", "feature_json": {"a": 1}}]}'),
    )
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    monkeypatch.setattr(product_crawler, "_upsert_product", lambda *_: "p1")
    저장 = MagicMock()
    monkeypatch.setattr(product_crawler, "_upsert_product_data", 저장)
    assert product_crawler.crawl_and_seed("lip", 1)["saved"] == 1
    저장.assert_called_once()
    assert "롬앤 틴트 13,000원" in _보낸(client, 1)["contents"]


def test_후기_수집은_출처가_없으면_저장하지_않고_오류로_남긴다():
    client = _모델(*[_답('{"reviews": [{"content": "지어낸 후기"}]}')] * 3)
    with patch.object(review_collector, "genai") as genai, patch.object(review_collector, "get_supabase") as sb:
        genai.Client.return_value = client
        결과 = review_collector._collect_for_product({"brand": "B", "name": "N", "product_id": "p1"}, 8)
    assert 결과["status"] == "error"
    sb.assert_not_called()


def test_후기_수집은_출처가_있는_후기를_저장한다():
    client = _모델(_답("촉촉하다는 후기", 출처=1), _답('{"reviews": [{"content": "촉촉해요", "rating": null}]}'))
    with patch.object(review_collector, "genai") as genai, patch.object(review_collector, "get_supabase") as sb:
        genai.Client.return_value = client
        결과 = review_collector._collect_for_product({"brand": "B", "name": "N", "product_id": "p1"}, 8)
    assert 결과["saved"] == 1
    sb.return_value.table.assert_called_once_with("reviews")


def test_검색과_정리_호출에_기다리는_시간을_정한다():
    client = _모델(_답("찾음", 출처=1), _답("{}"))
    gemini_search.organize(client, "형식", gemini_search.search_text(client, "질문"), "규칙")
    for 순번 in (0, 1):
        assert _보낸(client, 순번)["config"].http_options.timeout == gemini_search._기다림_ms


def test_시간을_넘긴_후기_수집은_오류로_남는다():
    client = _모델(TimeoutError("시간 초과"))
    with patch.object(review_collector, "genai") as genai, patch.object(review_collector, "get_supabase"):
        genai.Client.return_value = client
        결과 = review_collector._collect_for_product({"brand": "B", "name": "N", "product_id": "p1"}, 8)
    assert 결과["status"] == "error"


def test_가격을_모르는_매장은_최저가에서_뺀다():
    매장들 = product_crawler._build_stores([
        {"platform": "올리브영", "price": 13000, "final_price": 13000},
        {"platform": "쿠팡", "price": None, "final_price": None},
    ])
    assert [(m["storeName"], m["isLowest"]) for m in 매장들] == [("올리브영", True)]
    assert product_crawler._build_stores([{"platform": "쿠팡", "price": None}]) == []


def test_가격을_아는_매장의_최저가_표시는_그대로다():
    매장들 = product_crawler._build_stores([
        {"platform": "올리브영", "final_price": 13000}, {"platform": "쿠팡", "price": 12000},
    ])
    assert [m["isLowest"] for m in 매장들] == [False, True]


_마스카라 = (
    '{"products": [{"name": "킬래쉬 마스카라", "brand": "CLIO", "original_price": 18000,'
    ' "price_options": [{"platform": "올리브영", "final_price": 15000}],'
    ' "feature_json": {"product_type": "마스카라", "finish": "매트"}},'
    ' {"name": "새 마스카라", "brand": "ETUDE", "original_price": 12000,'
    ' "price_options": [{"platform": "올리브영", "final_price": 11000}],'
    ' "feature_json": {"product_type": "마스카라", "finish": "촉촉"}}]}'
)


def test_종류별로_찾은_상품은_저장하지_않고_중복을_뺀다(monkeypatch):
    client = _모델(_답("마스카라 글", 출처=1), _답(_마스카라), _답("자세한 글", 출처=1), _답('{"products": []}'))
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    있는 = {"brand": "CLIO", "name": "클리오 킬래쉬 마스카라 7g", "feature_json": {"product_type": "마스카라"}}
    with patch.object(product_crawler, "get_supabase") as sb:
        결과 = product_crawler.find_by_type("eye", "마스카라", 5, [있는])
    sb.assert_not_called()
    assert [(p["name"], p["feature_json"]) for p in 결과["products"]] == [
        ("새 마스카라", {"product_type": "마스카라"}),
    ]
    assert "이미 있음" in 결과["dropped"][0]["reason"]
    assert "킬래쉬 마스카라" in _보낸(client, 0)["contents"]
    assert "마스카라 글" in _보낸(client, 1)["contents"]


def test_그_카테고리에_없는_종류는_찾지_않는다():
    with pytest.raises(ValueError):
        product_crawler.find_by_type("eye", "틴트", 5, [])


def test_특징_스키마에서_허용값과_키를_읽는다():
    for 카테고리 in product_crawler.CATEGORY_TYPES:
        허용값, 키들 = product_crawler._feature_rules(카테고리)
        assert "product_type" in 키들 and "product_type" not in 허용값
    assert product_crawler._feature_rules("eye")[0]["finish"] == ("매트", "쉬머", "글리터")


def test_자세히_찾은_가격과_평점으로_바꾼다(monkeypatch):
    자세히 = (
        '{"products": [{"original_price": 13000, "average_score": 4.7, "review_count": null,'
        ' "price_options": [{"platform": "쿠팡", "final_price": 9900}], "name": "다른 이름"}]}'
    )
    client = _모델(_답("글", 출처=1), _답(_마스카라), _답("글", 출처=1), _답(자세히))
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    있는 = {"brand": "CLIO", "name": "킬래쉬 마스카라", "feature_json": {}}
    [상품] = product_crawler.find_by_type("eye", "마스카라", 5, [있는])["products"]
    assert (상품["name"], 상품["original_price"], 상품["average_score"]) == ("새 마스카라", 13000, 4.7)
    assert [옵션["platform"] for 옵션 in 상품["price_options"]] == ["쿠팡"]


def test_자세히_찾지_못하면_앞에서_찾은_값을_쓴다():
    client = _모델(*[_답("기억")] * 3)
    assert product_crawler._look_up(client, {"brand": "B", "name": "N"}) == {}


def test_자세히_찾은_값이_어긋나면_버린다(monkeypatch):
    자세히 = '{"products": [{"original_price": 90000}]}'
    client = _모델(_답("글", 출처=1), _답(_마스카라), _답("글", 출처=1), _답(자세히))
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    있는 = {"brand": "CLIO", "name": "킬래쉬 마스카라", "feature_json": {}}
    결과 = product_crawler.find_by_type("eye", "마스카라", 5, [있는])
    assert not 결과["products"] and "판매가" in 결과["dropped"][-1]["reason"]


def test_앞에서_가격을_못_찾아도_자세히_찾은_가격으로_채운다(monkeypatch):
    목록 = '{"products": [{"name": "새 마스카라", "brand": "ETUDE", "feature_json": {"product_type": "마스카라"}}]}'
    자세히 = '{"products": [{"original_price": 13000, "price_options": [{"platform": "쿠팡", "final_price": 9900}]}]}'
    client = _모델(_답("글", 출처=1), _답(목록), _답("글", 출처=1), _답(자세히))
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    [상품] = product_crawler.find_by_type("eye", "마스카라", 5, [])["products"]
    assert 상품["original_price"] == 13000


def test_상품마다_성분을_다시_찾는다(monkeypatch):
    client = _모델(_답("글", 출처=1), _답('{"products": [{"key_ingredient": ["판테놀", " "]}]}'))
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    assert product_crawler.find_ingredients([{"brand": "B", "name": "N"}]) == [["판테놀"]]


@pytest.mark.parametrize("자세히, 남은", [
    ('"review_count": 0', {"review_count": 0}),
    ('"review_count": null', {}),
    ('"review_count": false', {}),
    # 0 이 올 수 없는 값은 모르는 값이다. 앞에서 찾은 값을 지우지 않는다
    ('"average_score": 0, "original_price": 0, "price_options": [], "key_ingredient": []', {}),
])
def test_자세히_찾은_값에서_리뷰_수_0은_남기고_모르는_값은_뺀다(자세히, 남은):
    client = _모델(_답("글", 출처=1), _답('{"products": [{%s}]}' % 자세히))
    assert product_crawler._look_up(client, {"brand": "B", "name": "N"}) == 남은


def test_자세히_찾은_리뷰_수_0으로_바꾼다(monkeypatch):
    목록 = _마스카라.replace('"original_price"', '"review_count": 120, "original_price"')
    client = _모델(_답("글", 출처=1), _답(목록), _답("글", 출처=1), _답('{"products": [{"review_count": 0}]}'))
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    있는 = {"brand": "CLIO", "name": "킬래쉬 마스카라", "feature_json": {}}
    [상품] = product_crawler.find_by_type("eye", "마스카라", 5, [있는])["products"]
    assert 상품["review_count"] == 0


def test_상품이_아닌_항목은_빼고_나머지_상품을_이어서_본다(monkeypatch):
    목록 = _마스카라.replace('{"products": [', '{"products": [null, "글", [], ')
    client = _모델(_답("글", 출처=1), _답(목록), *[_답("기억")] * 6)
    monkeypatch.setattr(product_crawler, "genai", NS(Client=lambda **_: client))
    결과 = product_crawler.find_by_type("eye", "마스카라", 1, [])
    assert [p["name"] for p in 결과["products"]] == ["킬래쉬 마스카라"]


@pytest.mark.parametrize("답", [
    '{"products": null}', '{"products": {"name": "가"}}', '{"products": "없음"}', "{}", "[]", "null",
])
def test_상품_목록이_아닌_답은_상품이_없는_것으로_본다(답):
    assert product_crawler._parse_response(답) == []


def test_JSON_이_아닌_답은_실패로_알린다():
    with pytest.raises(ValueError):
        product_crawler._parse_response("찾지 못했습니다")
