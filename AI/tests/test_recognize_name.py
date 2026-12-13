"""사진으로 찾은 제품의 이름을 본다. 포장의 글자를 상품명으로 저장하지 않는다. 모델과 DB 는 부르지 않는다."""
import json
from types import SimpleNamespace

import httpx
import pytest

import agents.product_agent as product_agent
from agents.input_agent import nfc_parser
from agents.product_agent import gemini_enricher, product_repository
from models.extracted_product import ExtractedProduct
from services import oliveyoung_page

_목록 = [
    {"id": "젤", "name": "아넷사 브라이트닝 UV 선스크린 젤 NA", "brand": "ANESSA"},
    {"id": "밀크", "name": "아넷사 퍼펙트 UV 선스크린 스킨케어 밀크 A", "brand": "ANESSA"},
    {"id": "쿠션", "name": "라네즈 네오 쿠션 매트", "brand": "LANEIGE"},
]


def _상품(**값):
    return ExtractedProduct(**{"product_name": "Tone Up", "brand": "ANESSA", "category": {"main": "sun"}, **값})


@pytest.fixture
def 목록(monkeypatch):
    monkeypatch.setattr(product_repository, "find_by_name_brand", lambda *_: None)
    monkeypatch.setattr(product_repository, "list_products_meta", lambda: _목록)
    monkeypatch.setattr(product_repository, "find_by_id", lambda pid: {"product_id": pid})


@pytest.mark.parametrize("값, 찾은", [
    ({"official_name": "아넷사 브라이트닝 UV 선스크린 젤 NA 90g 기획"}, "젤"),
    ({"product_name": "NEO CUSHION MATTE", "product_name_ko": "네오 쿠션 매트", "brand": "LANEIGE"}, "쿠션"),
    ({"product_name": "NEO CUSHION MATTE", "product_name_ko": "네오 쿠숀 매트", "brand": "LANEIGE", "brand_ko": "라네즈"}, "쿠션"),
    ({}, None),                                                                        # Tone Up 만으로는 모른다
    ({"product_name_ko": "퍼펙트 UV 선스크린 스킨케어 젤"}, None),                       # 같은 브랜드의 다른 상품
    ({"product_name_ko": "네오 쿠션 매트", "brand": "HERA"}, None),                      # 다른 브랜드
])
def test_이미_있는_상품을_찾는다(목록, 값, 찾은):
    결과 = product_repository.find_existing(_상품(**값))
    assert (결과 or {}).get("product_id") == 찾은


def test_비슷한_상품이_여럿이면_정하지_않는다(목록, monkeypatch):
    둘 = [{**_목록[2], "id": "a"}, {**_목록[2], "id": "b", "name": "라네즈 네오 쿠션 매트"}]
    monkeypatch.setattr(product_repository, "list_products_meta", lambda: 둘)
    상품 = _상품(product_name="x", product_name_ko="네오 쿠숀 매트", brand="LANEIGE", brand_ko="라네즈")
    assert product_repository.find_existing(상품) is None


_특징 = {"product_type": "선젤"}


@pytest.fixture
def 저장한(monkeypatch):
    저장한 = []
    monkeypatch.setattr(product_agent, "_REPO_AVAILABLE", True)
    monkeypatch.setattr(product_agent, "find_existing", lambda _: None)
    monkeypatch.setattr(product_agent, "is_stale", lambda _: False)
    monkeypatch.setattr(product_agent, "save_new_product", lambda 값: 저장한.append(값) or "새 제품")
    monkeypatch.setattr(product_agent, "save_enriched", lambda *_: None)
    monkeypatch.setattr(product_agent, "_embed_and_save", lambda *_: None)
    monkeypatch.setattr(product_agent, "ensure_product_image", lambda *_, **__: None)
    return 저장한


def test_새_상품은_정식_상품명으로_저장한다(monkeypatch, 저장한):
    답 = {"official_name": "[톤업/증정기획] 아넷사 브라이트닝 UV 선스크린 젤 NA 90g 기획 (+15g*2ea)", "product_features": _특징}
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: 답)
    응답 = product_agent.run(_상품())
    assert 저장한[0]["name"] == 응답.name == "아넷사 브라이트닝 UV 선스크린 젤 NA"
    assert 응답.productId == "새 제품"


def test_정식_상품명을_확인하지_못하면_저장하지_않는다(monkeypatch, 저장한):
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: {})
    assert product_agent.run(_상품()).productId is None
    assert 저장한 == []


@pytest.mark.parametrize("특징", [None, {}, {"product_type": None, "fragrance_free": False}, {"product_type": "헤어세럼"}])
def test_제품_종류를_정하지_못한_새_상품은_저장하지_않는다(monkeypatch, 저장한, 특징):
    """헤어 세럼처럼 화장품이 아닌 상품이 스킨케어 추천에 섞이지 않게 한다."""
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: {"official_name": "퍼펙트 세럼", "product_features": 특징})
    assert product_agent.run(_상품()).productId is None
    assert 저장한 == []


def test_경계에_걸쳐_종류가_둘인_상품도_저장한다(monkeypatch, 저장한):
    답 = {"official_name": "립세럼", "product_features": {"product_type": ["립세럼", "틴트"]}}
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: 답)
    assert product_agent.run(_상품(category={"main": "lip"})).productId == "새 제품"


@pytest.mark.parametrize("값", [{"product_name": None}, {"product_name": " "}, {"brand": None}])
def test_이름이나_브랜드를_읽지_못하면_검색하지_않는다(monkeypatch, 저장한, 값):
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: pytest.fail("검색했다"))
    assert product_agent.run(_상품(**값)).productId is None
    assert 저장한 == []


def test_정식_상품명이_이미_있으면_그_상품을_돌려준다(monkeypatch, 저장한):
    있던 = {"product_id": "젤", "name": "아넷사 젤", "brand": "ANESSA", "category": "sun", "image_url": "u"}
    monkeypatch.setattr(product_agent, "find_existing", lambda p: 있던 if p.official_name else None)
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: {"official_name": "아넷사 젤"})
    응답 = product_agent.run(_상품())
    assert (응답.productId, 응답.name) == ("젤", "아넷사 젤")
    assert 저장한 == []


def test_NFC_로_확인한_이름은_다시_찾지_않는다(monkeypatch, 저장한):
    물은 = []
    monkeypatch.setattr(product_agent, "enrich_product", lambda _, need_official_name: 물은.append(need_official_name) or {"product_features": _특징})
    product_agent.run(_상품(official_name="아넷사 젤"))
    assert 물은 == [False] and 저장한[0]["name"] == "아넷사 젤"


@pytest.mark.parametrize("주소, 이름", [
    ("https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo=A000000250429", "아넷사 젤"),
    ("https://www.oliveyoung.co.kr/store/goods", None),
    ("https://www.oliveyoung.co.kr/store/display/getBrandShopDetail.do?onlBrndCd=A000124", None),
    ("https://oliveyoung.co.kr.evil.com/goods?goodsNo=A000000250429", None),
])
def test_올리브영_상품_페이지의_제목만_정식_상품명이다(monkeypatch, 주소, 이름):
    monkeypatch.setattr(nfc_parser, "_scrape_oliveyoung", lambda _: {"title": "아넷사 젤", "label": "", "image_url": ""})
    답 = SimpleNamespace(content=json.dumps({"product_name": "젤", "brand": "ANESSA"}))
    monkeypatch.setattr(nfc_parser, "_client", SimpleNamespace(invoke=lambda _: 답))
    assert nfc_parser.parse_nfc_url(주소).official_name == 이름


@pytest.mark.parametrize("글, 도메인, 페이지들, 이름", [
    ("올리브영 상품명: 아넷사 젤\n가격", "oliveyoung.co.kr", [], "아넷사 젤"),
    ("**올리브영 상품명:** [기획] 아넷사 젤 90g", "www.oliveyoung.co.kr", ["아넷사 젤"], "아넷사 젤"),
    ("올리브영 상품명: 아넷사 스킨케어 젤", "oliveyoung.co.kr", ["아넷사 젤"], None),
    ("올리브영 상품명: 확인 못 함", "oliveyoung.co.kr", [], None),
    ("올리브영 상품명: 아넷사 젤", "danawa.com", [], None),
    ("가격만 있다", "oliveyoung.co.kr", [], None),
])
def test_올리브영_페이지와_같은_이름만_쓴다(monkeypatch, 글, 도메인, 페이지들, 이름):
    monkeypatch.setattr(gemini_enricher, "page_names", lambda _: 페이지들)
    assert gemini_enricher._official_name(글, [(도메인, "https://u")]) == 이름


@pytest.mark.parametrize("제목, 이름", [
    ("[Oliveyoung][톤업/증정기획] 아넷사 젤 NA 90g 기획 (+15g*2ea)", "아넷사 젤 NA"),
    ("[No.1헤어세럼] 미쟝센 퍼펙트 세럼 80mL (오리지널/슈퍼리치)", "미쟝센 퍼펙트 세럼"),
    ("아넷사 젤 | 올리브영", "아넷사 젤"),
    ("", ""),
])
def test_페이지_제목을_상품명으로_다듬는다(제목, 이름):
    assert oliveyoung_page.product_name(제목) == 이름


_검색 = "https://search/redirect"
_페이지 = "https://m.oliveyoung.co.kr/snsBridge.do?sndType=goods"


@pytest.mark.parametrize("거친_주소들, 상태, 이름들", [
    ([_페이지], 200, ["아넷사 젤"]),
    (["https://oliveyoung.co.kr/a", "/b", _페이지], 200, ["아넷사 젤"]),
    ([_페이지], 403, []),
    (["https://www.oliveyoung.co.kr/store/display/brand"], 200, []),
    ([_페이지] * 4, 200, []),                                    # 너무 여러 번 넘긴다
])
def test_열린_상품_페이지의_이름만_읽는다(monkeypatch, 거친_주소들, 상태, 이름들):
    부른 = []

    def 열기(주소, follow_redirects, **_):
        assert follow_redirects is False
        부른.append(주소)
        다음 = 거친_주소들[len(부른) - 1] if len(부른) <= len(거친_주소들) else None
        return SimpleNamespace(
            status_code=302 if 다음 else 상태, url=httpx.URL(주소),
            headers={"location": 다음} if 다음 else {},
            content='<meta property="og:title" content="[Oliveyoung]아넷사 젤 90g">'.encode(),
        )

    monkeypatch.setattr(oliveyoung_page.httpx, "get", 열기)
    assert oliveyoung_page.page_names([("oliveyoung.co.kr", _검색), ("danawa.com", "https://v")]) == 이름들


@pytest.mark.parametrize("다음", [
    "https://evil.com/goods",
    "http://127.0.0.1/goods",
    "http://www.oliveyoung.co.kr/goods",
    "https://oliveyoung.co.kr.evil.com/goods",
    "https://[goods",
])
def test_올리브영_밖으로_나가는_주소는_따라가지_않는다(monkeypatch, 다음):
    부른 = []

    def 열기(주소, **_):
        부른.append(주소)
        return SimpleNamespace(status_code=302, url=httpx.URL(주소), headers={"location": 다음}, content=b"")

    monkeypatch.setattr(oliveyoung_page.httpx, "get", 열기)
    assert oliveyoung_page.page_names([("oliveyoung.co.kr", _검색)]) == []
    assert 부른 == [_검색]


def test_브랜드의_악센트를_떼고_저장한다(monkeypatch, 저장한):
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: {"official_name": "퍼펙트 세럼", "product_features": _특징})
    product_agent.run(_상품(brand="Mise en Scène"))
    assert 저장한[0]["brand"] == "MISE EN SCENE"


@pytest.mark.parametrize("브랜드", ["라네즈", "ROM&ND"])
def test_악센트가_없는_브랜드는_그대로다(브랜드):
    assert product_agent._브랜드(브랜드) == 브랜드


def test_새_상품의_이미지를_응답_뒤로_미룬다(monkeypatch, 저장한):
    monkeypatch.setattr(product_agent, "enrich_product", lambda *_, **__: {"official_name": "아넷사 젤", "product_features": _특징})
    미룬 = []
    product_agent.run(_상품(), later=lambda 함수, *_: 미룬.append(함수))
    assert product_agent._fill_image in 미룬


@pytest.mark.parametrize("답들, 이름, 검색_수", [
    (["올리브영 상품명: 젤"], "젤", 1),
    (["올리브영 상품명: 확인 못 함", "올리브영 상품명: 젤"], "젤", 2),
    (["올리브영 상품명: 확인 못 함"] * 3, None, 2),
])
def test_이름을_확인하지_못하면_한_번만_더_찾는다(monkeypatch, 답들, 이름, 검색_수):
    부른 = []

    def 검색(프롬프트, _):
        부른.append(프롬프트)
        return 답들[len(부른) - 1], [("oliveyoung.co.kr", "")]

    정리 = SimpleNamespace(invoke=lambda _: SimpleNamespace(content="{}"))
    monkeypatch.setattr(gemini_enricher, "_search", 검색)
    monkeypatch.setattr(gemini_enricher, "_make_client", lambda _: 정리)
    결과 = gemini_enricher.enrich_product(_상품(detected_objects=["BRIGHTENING UV"]), need_official_name=True)
    assert 결과.get("official_name") == 이름
    assert len(부른) == 검색_수 and "BRIGHTENING UV" in 부른[0]


@pytest.mark.parametrize("글자들, 쓴_글", [
    (["Tone Up", "SPF50+"], "Tone Up, SPF50+"),
    ([str(번호) for 번호 in range(30)], ", ".join(str(번호) for 번호 in range(20))),
    (["가" * 500, "나"], "가" * 300),
    ([" ", ""], "Tone Up"),
    ([], "Tone Up"),
])
def test_검색에는_포장_글자의_앞부분만_쓴다(글자들, 쓴_글):
    assert gemini_enricher._package_text(_상품(detected_objects=글자들)) == 쓴_글
