"""구매 주소를 찾고 저장하는 부분을 본다. 모델, DB, 네트워크는 쓰지 않는다."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

import agents.product_agent as product_agent
from agents.product_agent import product_repository
from models.extracted_product import ExtractedProduct
from services import oliveyoung_page

_상품 = "https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo=A000000250429"


@pytest.mark.parametrize("주소, 기대", [
    (_상품 + "&utm=1", _상품),
    ("https://m.oliveyoung.co.kr/m/goods/getGoodsDetail.do?goodsNo=A000000250429", _상품),
    ("https://m.oliveyoung.co.kr/m/common/snsBridge.do?sndType=goods&sndVal=A000000250429", _상품),
    ("https://www.oliveyoung.co.kr/store/display/getBrandShopDetail.do?onlBrndCd=A000124", None),
    ("https://oliveyoung.co.kr.evil.com/?goodsNo=A000000250429", None),
    ("javascript:alert(1)", None),
    ("", None),
])
def test_올리브영_상품_주소만_쓴다(주소, 기대):
    assert oliveyoung_page.goods_url(주소) == 기대


@pytest.mark.parametrize("닿는_주소들, 기대", [
    ([_상품], _상품),
    ([_상품, _상품 + "&a=1", "https://www.oliveyoung.co.kr/brand"], _상품),
    ([_상품, _상품.replace("250429", "255147")], None),
    (["https://www.oliveyoung.co.kr/brand"], None),
    ([_상품, None], None),
    ([_상품] * 4, None),
    ([], None),
])
def test_인용한_상품이_하나일_때만_쓴다(monkeypatch, 닿는_주소들, 기대):
    def 열기(uri, follow_redirects, **_):
        assert follow_redirects is False
        주소 = 닿는_주소들[int(uri)]
        if 주소 is None:
            raise httpx.ConnectTimeout("늦음")
        return SimpleNamespace(headers={"location": 주소})

    monkeypatch.setattr(oliveyoung_page.httpx, "get", 열기)
    출처 = [("oliveyoung.co.kr", str(번호)) for 번호 in range(len(닿는_주소들))] + [("danawa.com", "99")]
    assert oliveyoung_page.cited_goods_url(출처) == 기대


@pytest.mark.parametrize("찾은_주소, 저장된_주소, 기대", [
    (_상품, None, _상품),
    (None, "https://old", "https://old"),
    (_상품, "https://old", _상품),
    (None, None, None),
])
def test_구매_주소를_판매처와_함께_저장한다(monkeypatch, 찾은_주소, 저장된_주소, 기대):
    sb = MagicMock()
    있던 = [{"storeName": "올리브영", "purchaseUrl": 저장된_주소}]
    sb.table().select().eq().limit().execute.return_value.data = [{"stores": 있던}]
    monkeypatch.setattr(product_repository, "get_supabase", lambda: sb)
    product_repository.save_enriched("p1", {"oliveyoung_url": 찾은_주소, "price_data": {"options": [
        {"platform": "올리브영", "final_price": 13000}, {"platform": "쿠팡", "final_price": 12000},
    ]}})
    올리브영, 쿠팡 = sb.table().update.call_args.args[0]["stores"]
    assert 올리브영.get("purchaseUrl") == 기대
    assert "purchaseUrl" not in 쿠팡


def test_NFC_로_읽은_상품_주소를_저장한다(monkeypatch):
    저장한 = []
    monkeypatch.setattr(product_agent, "save_enriched", lambda _, 값, __: 저장한.append(값))
    product_agent._save_enrichment("p1", ExtractedProduct(official_url=_상품), {}, None)
    assert 저장한 == [{"oliveyoung_url": _상품}]


@pytest.mark.parametrize("저장된, 저장할", [
    ([{"storeName": "올리브영", "price": 1}, {"storeName": "쿠팡", "price": 2}],
     [{"storeName": "올리브영", "price": 1, "purchaseUrl": _상품}, {"storeName": "쿠팡", "price": 2}]),
    ([{"storeName": "올리브영", "price": 1, "purchaseUrl": _상품}], None),
    ([{"storeName": "쿠팡", "price": 2}], None),
    (None, None),
])
def test_구매_주소만_더하고_가격과_갱신_시각은_그대로_둔다(monkeypatch, 저장된, 저장할):
    sb = MagicMock()
    sb.table().select().eq().limit().execute.return_value.data = [{"stores": 저장된}]
    monkeypatch.setattr(product_repository, "get_supabase", lambda: sb)
    product_repository.save_oliveyoung_url("p1", _상품)
    if 저장할 is None:
        sb.table().update.assert_not_called()
    else:
        sb.table().update.assert_called_once_with({"stores": 저장할})


@pytest.mark.parametrize("값, 보강, 처음부터_있다, 주소", [
    ({"official_url": _상품}, {}, True, _상품),
    ({}, {"official_name": "아넷사 젤", "oliveyoung_url": _상품}, False, _상품),
    ({}, {}, True, None),
])
def test_최신_상품이어도_확인한_구매_주소는_저장한다(monkeypatch, 값, 보강, 처음부터_있다, 주소):
    있던 = {"product_id": "p1", "name": "아넷사 젤", "brand": "ANESSA", "category": "sun", "image_url": "u"}
    저장한 = []
    monkeypatch.setattr(product_agent, "_REPO_AVAILABLE", True)
    monkeypatch.setattr(product_agent, "find_existing", lambda p: 있던 if 처음부터_있다 or p.official_name else None)
    monkeypatch.setattr(product_agent, "is_stale", lambda _: False)
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: 보강)
    monkeypatch.setattr(product_agent, "save_enriched", lambda *_: pytest.fail("가격을 다시 저장했다"))
    monkeypatch.setattr(product_agent, "save_oliveyoung_url", lambda *인자: 저장한.append(인자))
    product_agent.run(ExtractedProduct(product_name="Tone Up", brand="ANESSA", **값))
    assert 저장한 == ([("p1", 주소)] if 주소 else [])
