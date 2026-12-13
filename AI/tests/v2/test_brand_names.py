"""질의에서 브랜드를 찾는 규칙이 지켜야 할 성질.

상품 마스터의 브랜드 칸은 영문이고 사용자는 한글로 쓴다. 잘못 찾으면 엉뚱한 브랜드로
좁혀지고, 못 찾으면 브랜드가 버려진다.
"""
import pytest

from rules import brand_names as 브랜드


@pytest.mark.parametrize("질의, 기대", [
    ("닥터지 크림 중 촉촉한 거", "DR.G"),
    ("닥터지에서 나온 선크림", "DR.G"),
    ("라운드랩 토너 추천", "ROUND LAB"),
    ("Dr.G 수딩 크림", "DR.G"),
    ("round lab 토너", "ROUND LAB"),
    ("rom&nd 틴트", "ROM&ND"),
    ("맥 립스틱", "MAC"),
    ("맥에서 나온 립스틱 추천", "MAC"),  # 한 글자 이름에도 조사가 붙는다
    ("퓌의 틴트", "FWEE"),
    ("닥터지크림 추천", "DR.G"),         # 제품 종류를 붙여 쓴다
    ("헤라쿠션이랑 비슷한 거", "HERA"),
    ("라네즈제품 중에 촉촉한 거", "LANEIGE"),
    ("롬앤꺼 틴트", "ROM&ND"),
    ("입생로랑뷰티 립스틱", "YSL"),
    ("바이오힐보 크림", "BIOHEAL BOH"),
    ("식물나라 선크림", "PLANTNARA"),
])
def test_한글과_영문_이름을_같은_브랜드로_찾는다(질의, 기대):
    assert 브랜드.find(질의) == 기대


@pytest.mark.parametrize("질의", [
    "촉촉한 수분크림", "3만원 이하 쿠션", "", None,
    "맥주 효모 샴푸",       # 한 글자 이름 뒤에는 조사만 붙을 수 있다
    "맥문동 크림",
    "머지않아 여행 가는데 쓸 틴트 추천",  # 이름으로 시작하는 다른 말
    "루나틱한 색의 립스틱",
    "SPF50 선크림",         # 영문은 낱말 전체가 브랜드 이름이어야 한다
    "I love 촉촉한 크림 추천해줘",  # 낱말을 붙인 "ILOVE" 는 정식 표기가 아니다
])
def test_브랜드가_없는_질의에서는_찾지_않는다(질의):
    assert 브랜드.find(질의) is None


def test_낱말_가운데에_든_이름은_찾지_않는다():
    assert 브랜드.find("새로나온헤라") is None
    assert 브랜드.find("헤라 쿠션") == "HERA"


def test_상품의_브랜드_표기가_달라도_같은_브랜드로_본다():
    assert 브랜드.same("DR.G", "DR.G")
    assert 브랜드.same("Dr. G", "DR.G")
    assert 브랜드.same("SHINGMULNARA", "PLANTNARA")
    assert not 브랜드.same("HERA", "DR.G")
    assert not 브랜드.same(None, "DR.G")


def test_화면에는_한글_이름을_보인다():
    assert 브랜드.label("DR.G") == "닥터지"
    assert 브랜드.label("표에 없는 브랜드") == "표에 없는 브랜드"


def test_한글_이름은_한_브랜드만_가리킨다():
    이름들 = [이름 for 이름들 in 브랜드.BRANDS.values() for 이름 in 이름들]
    assert len(이름들) == len(set(이름들))


@pytest.mark.parametrize("질의, 기대", [
    ("투쿨포스쿨 쉐이딩 추천", "TOO COOL FOR SCHOOL"),
    ("비플레인 선크림", "BEPLAIN"),
    ("데이지크 섀도우 팔레트", "DASIQUE"),
    ("미장센 헤어 세럼", "MISE EN SCENE"),
    ("메이블린뉴욕 마스카라", "MAYBELLINE NEW YORK"),
    ("I'm from 토너", "I'M FROM"),
])
def test_상품_마스터에_있던_브랜드를_한글과_영문으로_찾는다(질의, 기대):
    assert 브랜드.find(질의) == 기대


def test_네_낱말로_된_영문_이름도_찾는다():
    assert 브랜드.find("too cool for school 쉐이딩") == "TOO COOL FOR SCHOOL"
    assert 브랜드.find("toocoolforschool 쉐이딩") == "TOO COOL FOR SCHOOL"


def test_한_낱말_영문_이름은_붙여_쓴_것만_찾는다():
    assert 브랜드.find("ILOVE 크림") == "ILOVE"
    assert 브랜드.find("I love 크림") is None



def test_기호_자리에서_띄어_쓴_영문_이름도_찾는다():
    assert 브랜드.find("dr g 진정 크림") == "DR.G"


def test_브랜드_칸이_한글인_브랜드도_찾는다():
    assert 브랜드.find("포트레 스킨 틴트") == "포트레"
    assert 브랜드.same("포트레", "포트레")
