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
