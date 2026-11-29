"""환경 적합 점수. DB 없이 돈다."""
import pytest

from contracts.query_spec import QuerySpec
from contracts.score import ScoreContext
from rules.score_weights import decide
from scorers.env_fit import BASE, env_fit, score_one

보습 = {"key": "MOISTURE", "label": "보습 크림", "category": "skincare",
       "features": {"product_type": "크림"}, "reason_text": "날이 추워 피부가 건조해지기 쉬워요"}
진정 = {"key": "SOOTHING", "label": "진정 토너", "category": "skincare",
       "features": {"product_type": "토너"}, "reason_text": "미세먼지 나쁜 날이 많았어요"}
자외선 = {"key": "UV_PROTECT", "label": "자외선 차단", "category": "sun", "features": {},
        "reason_text": "자외선이 강한 날이 많았어요"}


def _상품(pid, category, product_type):
    return {"product_id": pid, "category": category, "feature_json": {"product_type": product_type}}


def _ctx(needs, use_env=True):
    return ScoreContext(job_id="j1", user_id="u1", query_spec=QuerySpec(request_type="SEARCH", use_env=use_env),
                        env_summary={"needs": needs} if needs is not None else None)


def test_기능을_채우면_100_못_채우면_기본점이다():
    assert score_one(_상품("c", "skincare", "크림"), [보습]) == 100
    assert score_one(_상품("t", "skincare", "토너"), [보습]) == BASE


def test_같은_카테고리의_기능만_견주고_일부만_채우면_그_사이다():
    needs = [보습, 진정, 자외선]
    # 스킨케어 기능 둘 중 하나(보습 크림)만 채운다. 자외선 차단은 견주지 않는다
    assert score_one(_상품("c", "skincare", "크림"), needs) == BASE + (100 - BASE) / 2
    assert score_one(_상품("s", "sun", "선스틱"), needs) == 100


def test_견줄_기능이_없으면_따지지_않는다():
    """겨울에 선크림을 찾으면 자외선 차단이 필요한 날씨가 아니다. 0점이 아니라 None 이다."""
    assert score_one(_상품("s", "sun", "선크림"), [보습]) is None


@pytest.mark.asyncio
async def test_환경_요약이_없거나_필요한_기능이_없으면_모두_None():
    상품들 = [_상품("c", "skincare", "크림")]
    assert await env_fit(상품들, _ctx(None)) == {"c": None}
    assert await env_fit(상품들, _ctx([])) == {"c": None}


@pytest.mark.asyncio
async def test_상품마다_점수를_낸다():
    상품들 = [_상품("c", "skincare", "크림"), _상품("t", "skincare", "토너"), _상품("s", "sun", "선크림")]
    assert await env_fit(상품들, _ctx([보습])) == {"c": 100, "t": BASE, "s": None}


def test_환경을_묻는_질의에서만_가중치가_켜진다():
    active = {"env_fit", "personalization", "budget_fit"}
    assert decide(None, QuerySpec(request_type="SEARCH", use_env=True), "SELF", active)["env_fit"] > 0
    assert decide(None, QuerySpec(request_type="SEARCH", use_env=False), "SELF", active)["env_fit"] == 0
