"""가격 대비 가치 계산.

예산 안 상품이 예산 적합 점수에서 모두 같은 점수라, 예산 안의 가격 차이는 이 계산이 가른다.
"""
import pytest

from rules.price_value import discount_score, price_score, score


@pytest.mark.parametrize("가격, 기대", [
    (20000, 100),   # 기준가의 80% 아래
    (24000, 100),   # 정확히 80%
    (30000, 60),    # 기준가와 같음
    (39000, 0),     # 정확히 130%
    (60000, 0),     # 그 위
])
def test_기준가_대비_가격_점수(가격, 기대):
    assert price_score(가격, 30000) == pytest.approx(기대)


@pytest.mark.parametrize("최저가, 기대", [
    (10000, 0),     # 할인 0%
    (7500, 50),     # 25%
    (5000, 100),    # 50%
    (3000, 100),    # 70%
    (12000, 0),     # 정가보다 비싸게 팔아도 할인 0% 로 본다
])
def test_할인율_점수(최저가, 기대):
    assert discount_score(최저가, 10000) == pytest.approx(기대)


def test_일반_검색은_예산보다_싼_제품이_조금_위다():
    """멘토님 예시. 예산 3만 원, A 는 35,000 → 28,000, B 는 60,000 → 30,000."""
    a = score(28000, 30000, 28000, 35000)
    b = score(30000, 30000, 30000, 60000)
    assert a == pytest.approx(68.33, abs=0.01)
    assert b == pytest.approx(66.0)
    assert a > b


def test_가성비_검색은_할인_폭이_큰_제품이_위다():
    a = score(28000, 30000, 28000, 35000, value_seeking=True)
    b = score(30000, 30000, 30000, 60000, value_seeking=True)
    assert a == pytest.approx(53.33, abs=0.01)
    assert b == pytest.approx(84.0)
    assert b > a


def test_중앙값_가격에_할인이_없으면_예전_점수와_거의_같다():
    """할인율만 보던 예전 계산은 할인 0% 에 50점이었다."""
    assert score(20000, 20000, 20000, 20000) == pytest.approx(51.0)


def test_할인율을_모르면_가격_점수만_쓴다():
    assert score(30000, 30000, 30000, None) == pytest.approx(60)


def test_기준가가_없으면_할인_점수만_쓴다():
    assert score(30000, None, 30000, 60000) == pytest.approx(100)


def test_가격도_할인율도_모르면_None이다():
    assert score(None, None, None, None) is None
    assert score(30000, None, None, 30000) is None
