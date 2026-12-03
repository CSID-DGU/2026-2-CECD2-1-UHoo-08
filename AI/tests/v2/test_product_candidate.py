"""크롤러가 찾은 상품의 중복과 값 검사."""
import pytest

from rules.product_candidate import check_candidate, clean_ingredients, clean_name, find_duplicate, same_product

_허용값 = {"finish": ("매트", "쉬머", "글리터")}
_키들 = ["product_type", "finish", "waterproof"]


def _상품(brand, name):
    return {"brand": brand, "name": name}


def _후보(**바꿀):
    return {
        "name": "킬래쉬 마스카라", "brand": "Clio", "original_price": 18000,
        "average_score": 4.7, "review_count": 120, "review_summary": "번지지 않는다",
        "skin_type_satisfaction": None, "price_options": [{"platform": "올리브영", "final_price": 15000}],
        "feature_json": {"product_type": "마스카라", "finish": "매트", "waterproof": True},
        **바꿀,
    }


def _검사(**바꿀):
    return check_candidate(_후보(**바꿀), "eye", "마스카라", _허용값, _키들)


@pytest.mark.parametrize("a, b", [
    ("토코보 코튼 소프트 선스틱", "코튼 소프트 선스틱 19g"),
    ("헤라 블랙 쿠션 파운데이션 기획 (15g+15g)", "블랙 쿠션 파운데이션"),
    ("블러 피니쉬 선 쿠션 SPF50+ PA++++13g 2종 (단품/리필 기획)", "토코보 블러 피니쉬 선쿠션"),
    ("맑은 어성초 진정 수분 선크림 50ml 1+1 기획", "구달 맑은 어성초 진정 수분 선크림"),
    ("워터뱅크 크림 (건성용) 50ml 기획", "[한정] 워터뱅크 크림 (건성용)"),
    ("조선 미녀 맑은쌀 선크림", "맑은쌀 선크림 50ml"),
    ("B 수딩 크림", "수딩 크림"),
])
def test_구성과_브랜드_표기만_다르면_같은_상품이다(a, b):
    assert same_product(_상품("B", a), _상품("b", b))


@pytest.mark.parametrize("a, b", [
    (_상품("A", "수딩 크림"), _상품("B", "수딩 크림")),
    (_상품("B", "블랙 쿠션"), _상품("B", "화이트 쿠션")),
    (_상품("B", "1025 독도 로션"), _상품("B", "1025 독도 토너")),
    (_상품("B", "(50ml)"), _상품("B", "[기획]")),
    (_상품("B", "워터뱅크 크림 (건성용)"), _상품("B", "워터뱅크 크림 (지성용)")),
    (_상품("B", "워터뱅크 크림 (건성용)"), _상품("B", "워터뱅크 크림")),
    (_상품("B", "인텐시브 수딩 크림"), _상품("B", "수딩 크림")),
])
def test_다른_상품은_같다고_하지_않는다(a, b):
    assert not same_product(a, b)


def test_이미_있는_상품을_찾는다():
    있는 = _상품("DR.G", "그린 마일드 업 선 플러스")
    assert find_duplicate(_상품("Dr.G", "닥터지 그린 마일드 업 선 플러스 50ml"), [있는]) is 있는
    assert find_duplicate(_상품("DR.G", "레드 블레미쉬 선"), [있는]) is None


def test_맞는_상품은_브랜드를_대문자로_바꿔_남긴다():
    상품, 까닭 = _검사()
    assert 까닭 is None
    assert 상품["brand"] == "CLIO"
    assert 상품["feature_json"] == {"product_type": "마스카라", "finish": "매트", "waterproof": True}


@pytest.mark.parametrize("바꿀, 까닭", [
    ({"name": " "}, "이름이나 브랜드"),
    ({"brand": "N/A"}, "브랜드를 모름"),
    ({"feature_json": None}, "특징 없음"),
    ({"feature_json": {"product_type": "아이라이너"}}, "찾는 종류가 아님"),
    ({"feature_json": {"product_type": None}}, "종류 모름"),
    ({"original_price": None}, "정가"),
    ({"original_price": 0}, "정가"),
    ({"original_price": "18000"}, "정가"),
    ({"price_options": []}, "판매가"),
    ({"price_options": [{"platform": "쿠팡", "final_price": 1500}]}, "판매가"),
])
def test_쓸_수_없는_상품은_까닭과_함께_버린다(바꿀, 까닭):
    상품, 버린_까닭 = _검사(**바꿀)
    assert 상품 is None and 까닭 in 버린_까닭


def test_범위를_벗어난_값은_비운다():
    상품, _ = _검사(
        average_score=48, review_count=-1, review_summary="",
        skin_type_satisfaction={"skinType": "복합", "satisfactionPercent": 140},
    )
    for 키 in ("average_score", "review_count", "review_summary", "skin_type_satisfaction"):
        assert 상품[키] is None


def test_평점_0은_모르는_값으로_본다():
    assert _검사(average_score=0)[0]["average_score"] is None


def test_허용값이나_스키마에_없는_특징은_뺀다():
    특징 = {"product_type": "마스카라", "finish": "촉촉", "coverage": "높음", "waterproof": False}
    상품, _ = _검사(feature_json=특징)
    assert 상품["feature_json"] == {"product_type": "마스카라", "waterproof": False}


def test_정가와_너무_다른_판매가는_뺀다():
    상품, _ = _검사(price_options=[
        {"platform": "올리브영", "final_price": 15000},
        {"platform": "쿠팡", "final_price": 1500},
        {"platform": "네이버쇼핑", "price": None},
    ])
    assert [옵션["platform"] for 옵션 in 상품["price_options"]] == ["올리브영"]


def test_성분은_특징_밖에서_받아_특징에_넣는다():
    상품, _ = _검사(key_ingredient=["판테놀", " ", "판테놀", "비오틴"])
    assert 상품["feature_json"]["key_ingredient"] == ["판테놀", "비오틴"]


@pytest.mark.parametrize("이름, 남은", [
    ("클리오 킬 래쉬 수퍼프루프 마스카라 (1호 롱컬링 / 기획세트)", "클리오 킬 래쉬 수퍼프루프 마스카라"),
    ("에뛰드 컬 픽스 마스카라 (블랙 / 1+1 기획)", "에뛰드 컬 픽스 마스카라"),
    ("[2026 어워즈 기획] 클렌징 오일 200ml 더블 기획", "클렌징 오일"),
    ("워터뱅크 크림 (건성용)", "워터뱅크 크림 (건성용)"),
    ("1025 독도 클렌저", "1025 독도 클렌저"),
])
def test_상품명에서_호수와_구성_표기를_뺀다(이름, 남은):
    assert clean_name(이름) == 남은
    assert _검사(name=이름)[0]["name"] == 남은


def test_브랜드_표기가_달라도_긴_이름이_같으면_같은_상품이다():
    이름 = "루미르 라이트 온 아이즈 섀도우 팔레트"
    assert same_product(_상품("LUMIR", 이름), _상품("LUMMIR", 이름))


@pytest.mark.parametrize("이름, 까닭", [
    ("맑은 어성초 진정 수분 톤업 선크림", "선케어"),
    ("브라이트닝 업 선 플러스", "선케어"),
    ("도브 바디 스크럽", "얼굴에"),
])
def test_다른_쓰임의_상품은_버린다(이름, 까닭):
    assert 까닭 in _검사(name=이름)[1]


def test_선케어_카테고리의_선_제품은_버리지_않는다():
    상품, _ = check_candidate(
        _후보(name="워터 선젤 선크림", feature_json={"product_type": "선젤"}), "sun", "선젤", {}, ["product_type"])
    assert 상품


def test_정가보다_비싼_판매가는_뺀다():
    assert "판매가" in _검사(price_options=[{"platform": "올리브영", "final_price": 18100}])[1]


def test_가격을_뒤에서_찾을_때는_가격이_없어도_남긴다():
    상품, _ = check_candidate(
        _후보(original_price=None, price_options=None), "eye", "마스카라", _허용값, _키들, need_price=False)
    assert 상품["original_price"] is None


def test_구성_표기뿐인_이름은_버린다():
    assert "구성 표기" in _검사(name="(1+1 기획)")[1]


def test_성분_이름이_아닌_설명은_뺀다():
    값 = ["정제수", "판테놀", "주름 개선 기능성 성분", "자외선 차단 성분(SPF 35 / PA++)"]
    assert clean_ingredients(값) == ["판테놀"]
    assert clean_ingredients(["미백 성분"]) is None
    assert len(clean_ingredients([f"성분{i}" for i in range(20)])) == 10


def test_설명뿐인_성분은_특징에_남기지_않는다():
    특징 = {"product_type": "마스카라", "key_ingredient": ["미백 성분"]}
    상품, _ = check_candidate(_후보(feature_json=특징), "eye", "마스카라", {}, ["product_type", "key_ingredient"])
    assert "key_ingredient" not in 상품["feature_json"]
