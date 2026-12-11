"""결과 카드 한 줄 요약의 규칙 문장과 형식 검사.

FE 는 **…** 를 굵게 그린다. 짝이 안 맞거나 다른 마크다운이 섞이면 별표가 그대로 보인다.
"""
import pytest

from contracts.result import ResultItem
from rules.guard_rules import fallback_summary, valid_summary


def _항목(key, score, weight):
    return {"key": key, "label": key, "score": score, "weight": weight}


def test_가중치와_점수를_곱한_값이_큰_두_항목을_굵게_쓴다():
    """점수만 보면 가중치가 낮은 예산 적합(100점)이 앞선다. 카드 순위를 정한 항목을 쓴다."""
    항목들 = [_항목("budget_fit", 100, 0.1), _항목("personalization", 80, 0.3), _항목("review", 90, 0.2)]
    assert fallback_summary(항목들) == "**내 피부 적합**과 **후기 일치**가 높아요"


@pytest.mark.parametrize("항목들, 기대", [
    # 앞 이름에 받침이 없으면 "와", 끝 이름에 받침이 있으면 "이"
    ([_항목("price_value", 70, 0.3), _항목("budget_fit", 60, 0.3)], "**가격 대비 가치**와 **예산 적합**이 높아요"),
    ([_항목("review", 70, 0.3), _항목("value_signal", 60, 0.3)], "**후기 일치**와 **가성비**가 높아요"),
    ([_항목("query_fit", 90, 0.3)], "**조건 일치**가 높아요"),
    ([_항목("env_fit", 90, 0.3)], "**환경 적합**이 높아요"),
])
def test_조사는_받침에_맞춰_고른다(항목들, 기대):
    assert fallback_summary(항목들) == 기대


@pytest.mark.parametrize("항목들", [
    [],
    None,
    [_항목("review", 90, 0)],          # 총점에 섞이지 않은 항목
    [{"key": "review", "label": "후기", "score": None, "weight": 0.3}],
])
def test_쓸_항목이_없으면_None이다(항목들):
    assert fallback_summary(항목들) is None


def test_규칙_요약은_형식_검사를_통과한다():
    항목들 = [_항목(키, 90, 0.2) for 키 in ("price_value", "personalization")]
    assert valid_summary(fallback_summary(항목들))


@pytest.mark.parametrize("문장", [
    "**촉촉함**과 **가성비**가 돋보이는 수분크림이에요",
    "**촉촉함**이 오래가요",
    "**보습**, **진정**, **가성비**를 다 챙긴 크림이에요",
])
def test_맞는_요약(문장):
    assert valid_summary(문장)


@pytest.mark.parametrize("문장", [
    None,
    "",
    "강조 없이 쓴 요약이에요",                                    # 강조 0개
    "**촉촉함과 가성비가 좋아요",                                 # 별표 짝이 안 맞음
    "**보습**, **진정**, **가성비**, **향**까지 좋아요",          # 강조 4개
    "**  **이 좋아요",                                            # 빈 강조
    "**열세 글자가 넘는 아주 긴 강조**예요",                       # 강조 하나가 12자 초과
    "**촉촉함**" + "가" * 48,                                      # 별표를 뺀 길이 51자
    "**촉촉함**이 *오래* 가요",                                    # 별표 하나짜리 기울임
    "**촉촉함**이 `오래` 가요",
    "# **촉촉함**이 좋아요",
    "**촉촉함**이\n좋아요",
    "**촉\r촉함**이 좋아요",                                       # 강조 안의 줄 구분 문자
    "**촉\u2028촉함**이 좋아요",
    "**촉촉함**이\u2029좋아요",
    "- **촉촉함**이 좋아요",                                      # 목록 표기로 시작
    "+ **촉촉함**이 좋아요",
    "1. **촉촉함**이 좋아요",
    "2) **촉촉함**이 좋아요",
    123,
])
def test_틀린_요약(문장):
    assert not valid_summary(문장)


def test_문장_안의_하이픈은_막지_않는다():
    assert valid_summary("**저자극**이라 민감-건성 피부에 좋아요")
    assert valid_summary("**SPF50+** 자외선 차단이 좋아요")


def test_별표를_뺀_길이_50자까지는_통과한다():
    assert valid_summary("**촉촉함**" + "가" * 47)


def test_결과_카드의_요약은_없어도_된다():
    카드 = ResultItem(product_id="p1", name="크림", brand="B", total_score=80)
    assert 카드.summary is None
    assert ResultItem(product_id="p1", name="크림", brand="B", total_score=80,
                      summary="**촉촉함**이 좋아요").model_dump(by_alias=True)["summary"] == "**촉촉함**이 좋아요"
