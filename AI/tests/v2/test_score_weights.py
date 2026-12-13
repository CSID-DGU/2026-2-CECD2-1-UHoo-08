"""가중치 결정이 지켜야 할 성질.

피드백으로 쌓인 선호가 요청 때문에 사라지면 안 되고, 불러오지 못한 항목에
가중치가 남으면 안 된다.
"""
import pytest

from contracts.query_spec import QuerySpec, RequestType
from rules.score_weights import DEFAULT_WEIGHTS, decide, 이력_가중치
from services import preference_apply

_모두 = {
    "budget_fit", "price_value", "review", "personalization",
    "env_fit", "value_signal", "query_fit", "popularity", "history",
}
# B, C 항목이 아직 없을 때
_A만 = _모두 - {"env_fit", "value_signal"}


def _스펙(**값) -> QuerySpec:
    return QuerySpec(request_type=RequestType.SEARCH, **값)


def test_선호_가중치가_없으면_기본_가중치에서_시작한다():
    """본인 기준이면 최근 관심사만 켜진다."""
    기대 = {**DEFAULT_WEIGHTS, "history": 이력_가중치}
    assert decide(None, _스펙(), "SELF", _모두) == 기대
    assert decide({}, _스펙(), "SELF", _모두) == 기대


@pytest.mark.parametrize("기준, 기대", [("SELF", 0.05), ("OTHER", 0.0), ("POPULAR", 0.0)])
def test_최근_관심사는_본인_기준일_때만_켠다(기준, 기대):
    assert 이력_가중치 == 0.05
    assert decide(None, _스펙(), 기준, _모두)["history"] == 기대


@pytest.mark.parametrize("기준", ["SELF", "OTHER"])
def test_최근_관심사는_선호_가중치를_읽지_않는다(기준):
    """피드백으로 학습하는 항목이 아니다. 약하게 넣기로 한 값이 커지면 안 된다."""
    결과 = decide({**DEFAULT_WEIGHTS, "history": 0.9}, _스펙(), 기준, _모두)
    assert 결과["history"] == (이력_가중치 if 기준 == "SELF" else 0.0)


def test_피드백에서_쓰는_기본_가중치와_같다():
    assert preference_apply.기본_가중치 is DEFAULT_WEIGHTS


def test_선호_가중치가_그대로_살아_있다():
    선호 = {**DEFAULT_WEIGHTS, "review": 0.4, "price_value": 0.1}
    결과 = decide(선호, _스펙(), "SELF", _모두)
    assert 결과["review"] == 0.4
    assert 결과["price_value"] == 0.1


def test_점수_항목이_아닌_값은_버린다():
    결과 = decide({"review": 0.3, "모름": 0.9, "similarity": 0.5, "budget_fit": "높음"},
                 _스펙(), "SELF", _모두)
    assert set(결과) == _모두
    assert 결과["review"] == 0.3
    assert 결과["budget_fit"] == 0.0


@pytest.mark.parametrize("특징, 기대", [
    ({"product_type": "크림"}, 0.3),
    ({"product_type": "크림", "texture": None}, 0.3),
    ({"product_type": "크림", "texture": "가벼운"}, 0.5),
    ({"texture": "가벼운"}, 0.5),
])
def test_조건_일치는_종류만_말했을_때보다_특징을_말했을_때_크다(특징, 기대):
    assert decide(None, _스펙(features=특징), "SELF", _모두)["query_fit"] == 기대


@pytest.mark.parametrize("선호값, 기대", [(0.0, 0.5), (0.8, 0.8)])
def test_특징_조건은_조건_일치_가중치를_최소값까지_올린다(선호값, 기대):
    결과 = decide({**DEFAULT_WEIGHTS, "query_fit": 선호값},
                 _스펙(features={"texture": "가벼운"}), "SELF", _모두)
    assert 결과["query_fit"] == 기대


@pytest.mark.parametrize("선호값, 기대", [(0.0, 0.25), (0.4, 0.4)])
def test_환경_요청은_환경_가중치를_최소값까지_올린다(선호값, 기대):
    결과 = decide({**DEFAULT_WEIGHTS, "env_fit": 선호값}, _스펙(use_env=True), "SELF", _모두)
    assert 결과["env_fit"] == 기대


@pytest.mark.parametrize("선호값, 기대", [(0.0, 0.3), (0.5, 0.5)])
def test_가성비_요청은_가성비_가중치를_최소값까지_올린다(선호값, 기대):
    결과 = decide({**DEFAULT_WEIGHTS, "value_signal": 선호값},
                 _스펙(value_seeking=True), "SELF", _모두)
    assert 결과["value_signal"] == 기대


def test_가성비_요청이_아니면_피드백으로_올라간_가성비가_남는다():
    결과 = decide({**DEFAULT_WEIGHTS, "value_signal": 0.15}, _스펙(), "SELF", _모두)
    assert 결과["value_signal"] == 0.15


def test_전체_인기_기준이면_개인화를_끄고_인기를_켠다():
    결과 = decide({**DEFAULT_WEIGHTS, "personalization": 0.6}, _스펙(), "POPULAR", _모두)
    assert 결과["personalization"] == 0.0
    assert 결과["popularity"] == 0.35


def test_전체_인기_기준이어도_피드백으로_올라간_인기_가중치는_남는다():
    결과 = decide({**DEFAULT_WEIGHTS, "popularity": 0.5}, _스펙(), "POPULAR", _모두)
    assert 결과["popularity"] == 0.5


def test_불러오지_못한_항목은_0이다():
    결과 = decide(None, _스펙(use_env=True, value_seeking=True), "SELF", _A만)
    assert 결과["env_fit"] == 0.0
    assert 결과["value_signal"] == 0.0
    assert 결과["budget_fit"] == 0.25


def test_플래그를_함께_켜도_서로_덮지_않는다():
    결과 = decide(None, _스펙(features={"finish": "매트"}, use_env=True, value_seeking=True),
                 "POPULAR", _모두)
    assert 결과 == {
        "budget_fit": 0.25, "price_value": 0.25, "review": 0.25, "personalization": 0.0,
        "env_fit": 0.25, "value_signal": 0.3, "query_fit": 0.5, "popularity": 0.35,
        "history": 0.0,
    }


def test_0에서_1_사이로_자른다():
    결과 = decide({"review": 1.7, "budget_fit": -0.2}, _스펙(), "SELF", _모두)
    assert 결과["review"] == 1.0
    assert 결과["budget_fit"] == 0.0
