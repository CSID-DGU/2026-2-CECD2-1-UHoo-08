"""점수 항목이 지켜야 할 성질.

None 은 0점이 아니다. 따질 수 없는 상품에 0점을 주면 그 상품만 부당하게
깎이고, 따지지 않는 요청에서 0점을 주면 모든 후보가 같이 깎인다.
"""
import sys
import types

import pytest

from contracts.query_spec import Budget, QuerySpec, RequestType, Target
from contracts.score import ScoreContext
from scorers.budget_fit import budget_fit
from scorers.personalization import personalization
from scorers.popularity import popularity
from scorers.price_value import price_value
from scorers.query_fit import query_fit
from scorers.review import review


def _맥락(**덮어쓰기) -> ScoreContext:
    스펙 = dict(request_type=RequestType.SEARCH)
    스펙.update(덮어쓰기.pop("spec", {}))
    return ScoreContext(job_id="j1", user_id="u1", query_spec=QuerySpec(**스펙), **덮어쓰기)


def _상품(pid="p1", **값) -> dict:
    return {"product_id": pid, "category": "base", **값}


# 예산 적합

@pytest.mark.asyncio
@pytest.mark.parametrize("가격, 기대", [
    (20000, 100),   # 상한 아래
    (30000, 100),   # 정확히 상한
    (37500, 50),    # 상한과 1.5배 사이
    (45000, 0),     # 정확히 1.5배
    (60000, 0),     # 그 위
])
async def test_예산_상한이_있으면_상한과_비교한다(가격, 기대):
    결과 = await budget_fit([_상품(price=가격)], _맥락(spec={"budget": Budget(max=30000)}))
    assert 결과["p1"] == 기대


@pytest.mark.asyncio
@pytest.mark.parametrize("가격, 기대", [
    (7000, 100),    # 중앙값의 0.7배
    (11000, 60),    # 0.7배와 1.5배 사이 (1.1배)
    (15000, 20),    # 1.5배
    (30000, 20),    # 그 위는 바닥 점수
])
async def test_예산이_없으면_카테고리_중앙값과_비교한다(가격, 기대):
    맥락 = _맥락(category_stats={"base": {"median_price": 10000}})
    결과 = await budget_fit([_상품(price=가격)], 맥락)
    assert 결과["p1"] == pytest.approx(기대)


@pytest.mark.asyncio
async def test_가격이나_비교할_기준이_없으면_예산_점수는_None이다():
    상품들 = [_상품("p1", price=None), _상품("p2", price=10000, category="lip")]
    결과 = await budget_fit(상품들, _맥락(category_stats={"base": {"median_price": 10000}}))
    assert 결과 == {"p1": None, "p2": None}


# 가격 대비 가치

@pytest.mark.asyncio
async def test_예산_안의_상품도_가격과_할인율로_점수가_갈린다():
    """예산 적합 점수는 상한 안이면 모두 100점이라, 가르는 일은 이 항목이 맡는다."""
    상품들 = [
        _상품("싼", price=24000, lowest_price=24000, original_price=24000),
        _상품("상한", price=30000, lowest_price=30000, original_price=30000),
        _상품("할인", price=30000, lowest_price=30000, original_price=60000),
    ]
    맥락 = _맥락(spec={"budget": Budget(max=30000)})
    assert set((await budget_fit(상품들, 맥락)).values()) == {100}
    결과 = await price_value(상품들, 맥락)
    assert 결과 == {"싼": 85.0, "상한": 51.0, "할인": 66.0}


@pytest.mark.asyncio
async def test_가성비_요청이면_할인율을_더_본다():
    상품들 = [
        _상품("싼", price=24000, lowest_price=24000, original_price=24000),
        _상품("할인", price=30000, lowest_price=30000, original_price=60000),
    ]
    결과 = await price_value(상품들, _맥락(spec={"budget": Budget(max=30000), "value_seeking": True}))
    assert 결과["할인"] > 결과["싼"]


@pytest.mark.asyncio
async def test_예산이_없으면_카테고리_중앙값과_견준다():
    상품들 = [
        _상품("p1", price=20000, lowest_price=20000, original_price=20000),
        _상품("p2", price=20000, lowest_price=20000, original_price=20000, category="lip"),
        _상품("p3", price=None, lowest_price=None, original_price=None),
    ]
    결과 = await price_value(상품들, _맥락(category_stats={"base": {"median_price": 20000}}))
    # 립은 중앙값이 없어 할인 점수만, p3 는 아무것도 몰라 None 이다
    assert 결과 == {"p1": 51.0, "p2": 0.0, "p3": None}


# 후기 일치

@pytest.fixture
def 후기(monkeypatch):
    """후기 검색을 가짜로 둔다. 상품별 유사도 목록을 받는다.

    값이 (유사도, 감성) 이면 감성을 함께 담고, 유사도만 있으면 감성 칸이 없는 옛 DB 응답처럼 둔다.
    """
    def 세우기(상품별: dict):
        불린: list[str] = []

        def _행(값):
            if isinstance(값, tuple):
                return {"review_id": "r", "review_text": "", "similarity": 값[0], "sentiment": 값[1]}
            return {"review_id": "r", "review_text": "", "similarity": 값}

        def match_reviews(벡터, pid, 개수):
            불린.append(pid)
            return [_행(값) for 값 in 상품별.get(pid, [])]

        모듈 = types.SimpleNamespace(match_reviews=match_reviews)
        import db
        monkeypatch.setitem(sys.modules, "db.vector_search", 모듈)
        monkeypatch.setattr(db, "vector_search", 모듈, raising=False)
        return 불린

    return 세우기


@pytest.mark.asyncio
async def test_후기_유사도_평균으로_점수를_낸다(후기):
    후기({"p1": [0.8, 0.6], "p2": [1.4]})
    결과 = await review([_상품("p1"), _상품("p2"), _상품("p3")], _맥락(intent_vector=[0.1]))
    # 1 을 넘는 유사도는 1 로 자른다. 후기가 없는 상품은 None
    assert 결과 == {"p1": pytest.approx(70), "p2": 100, "p3": None}


@pytest.mark.asyncio
async def test_감성이_분류되면_부호를_곱한_가중_평균으로_점수를_낸다(후기):
    후기({
        "긍정만": [(0.7, 1), (0.6, 1)],
        "부정만": [(0.7, -1), (0.6, -1)],
        "반반": [(0.7, 1), (0.7, -1)],
        "중립만": [(0.7, 0)],
        "예시": [(0.7, 1), (0.7, 1), (0.7, 1), (0.8, -1)],
    })
    결과 = await review([_상품(p) for p in ("긍정만", "부정만", "반반", "중립만", "예시")],
                        _맥락(intent_vector=[0.1]))
    assert 결과["긍정만"] == 100
    assert 결과["부정만"] == 0
    assert 결과["반반"] == 50
    assert 결과["중립만"] == 50
    # (2.1 - 0.8) / 2.9 = 0.448 → 72.41
    assert 결과["예시"] == pytest.approx(72.41)


@pytest.mark.asyncio
async def test_질의와_같은_말을_해도_부정_후기면_점수가_낮다(후기):
    # "정말 촉촉해요"와 "촉촉하다더니 건조해요"는 "촉촉" 질의와 똑같이 가깝다
    후기({"촉촉해요": [(0.7, 1)], "촉촉하다더니_건조": [(0.7, -1)]})
    결과 = await review([_상품("촉촉해요"), _상품("촉촉하다더니_건조")], _맥락(intent_vector=[0.1]))
    assert 결과["촉촉해요"] > 결과["촉촉하다더니_건조"]


@pytest.mark.asyncio
async def test_관련_기준보다_먼_조각은_보지_않는다(후기):
    from scorers import review as 모듈
    먼 = 모듈.관련_기준 - 0.01
    후기({"섞임": [(0.7, 1), (먼, -1)], "모두_멂": [(먼, 1), (먼, -1)]})
    결과 = await review([_상품("섞임"), _상품("모두_멂")], _맥락(intent_vector=[0.1]))
    assert 결과["섞임"] == 100
    # 이 질의에 대해 말하는 후기가 없다. 나쁜 후기(0점)와 다르다
    assert 결과["모두_멂"] is None


@pytest.mark.asyncio
async def test_일부만_분류됐으면_분류된_조각만_쓴다(후기):
    후기({"p1": [(0.7, -1), (0.9, None)]})
    결과 = await review([_상품("p1")], _맥락(intent_vector=[0.1]))
    assert 결과["p1"] == 0


@pytest.mark.asyncio
async def test_분류_전이면_예전_계산과_같다(후기):
    후기({"분류_전": [(0.8, None), (0.6, None)], "옛_DB": [0.8, 0.6]})
    결과 = await review([_상품("분류_전"), _상품("옛_DB")], _맥락(intent_vector=[0.1]))
    assert 결과 == {"분류_전": pytest.approx(70), "옛_DB": pytest.approx(70)}


@pytest.mark.asyncio
async def test_질의_벡터가_없으면_후기를_찾지_않는다(후기):
    불린 = 후기({"p1": [0.8]})
    결과 = await review([_상품("p1")], _맥락())
    assert 결과 == {"p1": None}
    assert 불린 == []


# 개인화

_특징 = {"personal_color": "웜톤", "skin_type": "복합", "skin_concern": ["모공"]}


@pytest.mark.asyncio
async def test_프로필과_맞는_비율로_점수를_낸다():
    맥락 = _맥락(user_profile={
        "personal_color": "SPRING_WARM", "skin_type": "OILY_DEHYDRATED",
        "skin_concerns": ["ACNE"],
    })
    결과 = await personalization([_상품(feature_json=_특징)], 맥락)
    # 색, 피부 타입은 맞고 고민은 다르다
    assert 결과["p1"] == pytest.approx(66.67)


@pytest.mark.asyncio
async def test_BE의_수분부족지성은_복합으로_본다():
    맥락 = _맥락(user_profile={"skin_type": "OILY_DEHYDRATED"})
    결과 = await personalization([_상품(feature_json={"skin_type": "복합"})], 맥락)
    assert 결과["p1"] == 100


@pytest.mark.parametrize("고민, 상품_고민", [
    ("SENSITIVE", "진정"), ("DEHYDRATED", "보습"), ("WRINKLE", "주름"),
    ("BRIGHTENING", "미백"), ("PORE", "모공"),
])
@pytest.mark.asyncio
async def test_BE의_피부_고민_값을_상품_고민과_비교한다(고민, 상품_고민):
    맥락 = _맥락(user_profile={"skin_concerns": [고민]})
    결과 = await personalization([_상품(feature_json={"skin_concern": [상품_고민]})], 맥락)
    assert 결과["p1"] == 100


@pytest.mark.asyncio
async def test_전체_인기_기준이면_개인화는_None이다():
    맥락 = _맥락(spec={"target": Target.POPULAR}, user_profile={"skin_type": "DRY"})
    결과 = await personalization([_상품(feature_json={"skin_type": "건성"})], 맥락)
    assert 결과 == {"p1": None}


@pytest.mark.asyncio
async def test_특징이_없거나_비교할_항목이_없으면_개인화는_None이다():
    맥락 = _맥락(user_profile={"skin_type": "DRY"})
    결과 = await personalization(
        [_상품("p1", feature_json=None), _상품("p2", feature_json={"personal_color": "웜톤"})],
        맥락,
    )
    assert 결과 == {"p1": None, "p2": None}


# 조건 일치

@pytest.mark.asyncio
async def test_질의_특징과_맞는_비율로_점수를_낸다():
    맥락 = _맥락(spec={"features": {"texture": "가벼운", "finish": "매트"}})
    상품들 = [
        _상품("p1", feature_json={"texture": "가벼운", "finish": "매트"}),
        _상품("p2", feature_json={"texture": "중간", "finish": "글로우"}),
    ]
    결과 = await query_fit(상품들, 맥락)
    # 제형이 한 칸 멀면 0.6 만 맞는다
    assert 결과 == {"p1": 100, "p2": pytest.approx(30)}


@pytest.mark.asyncio
async def test_비교할_특징이_없는_상품은_None이고_맞지_않는_상품은_0이다():
    """특징이 없는 상품을 0 으로 두면 맞지 않는 상품과 구분되지 않는다."""
    맥락 = _맥락(spec={"features": {"finish": "매트"}})
    상품들 = [
        _상품("빈", feature_json={}),
        _상품("없음", feature_json=None),
        _상품("다른_항목만", feature_json={"texture": "가벼운"}),
        _상품("불일치", feature_json={"finish": "글로우"}),
    ]
    결과 = await query_fit(상품들, 맥락)
    assert 결과 == {"빈": None, "없음": None, "다른_항목만": None, "불일치": 0}


@pytest.mark.asyncio
async def test_질의에_특징이_없으면_조건_일치는_None이다():
    결과 = await query_fit([_상품(feature_json={"texture": "가벼운"})], _맥락())
    assert 결과 == {"p1": None}


# 인기

@pytest.mark.asyncio
async def test_후기가_적은_높은_평점은_평균_쪽으로_당긴다():
    맥락 = _맥락(spec={"target": Target.POPULAR})
    상품들 = [
        _상품("적음", average_score=5.0, review_count=2),
        _상품("많음", average_score=4.6, review_count=2000),
        _상품("보통", average_score=4.0, review_count=20),
    ]
    결과 = await popularity(상품들, 맥락)
    assert 결과["많음"] > 결과["적음"]
    # 평균 4.533, (2·5 + 20·4.533)/22 = 4.576 → (4.576−1)/4
    assert 결과["적음"] == pytest.approx(89.39, abs=0.01)


@pytest.mark.asyncio
async def test_전체_인기_기준이_아니면_인기는_None이다():
    상품들 = [_상품("p1", average_score=4.5, review_count=10), _상품("p2", average_score=None)]
    assert await popularity(상품들, _맥락()) == {"p1": None, "p2": None}


@pytest.mark.asyncio
async def test_평점이_없는_상품의_인기는_0이다():
    """None 이면 인기 항목이 빠진 채 다시 나눠 평점 없는 상품이 위로 올라올 수 있다."""
    맥락 = _맥락(spec={"target": Target.POPULAR})
    상품들 = [_상품("낮음", average_score=1.0, review_count=500), _상품("없음", average_score=None)]
    결과 = await popularity(상품들, 맥락)
    assert 결과["없음"] == 0.0
    assert 결과["낮음"] >= 결과["없음"]
    # 후보 모두 평점이 없어도 0 이다
    assert await popularity([_상품("없음", average_score=None)], 맥락) == {"없음": 0.0}


@pytest.mark.asyncio
async def test_종류가_맞아도_말한_특징이_다르면_조건_일치가_낮다():
    """종류만 맞은 상품이 절반을 받으면 매트한 틴트를 찾을 때 글로우 틴트가 위로 온다."""
    맥락 = _맥락(spec={"category": "lip", "features": {"product_type": "틴트", "finish": "매트"}})
    상품들 = [
        _상품("매트", feature_json={"product_type": "틴트", "finish": "매트"}),
        _상품("세미매트", feature_json={"product_type": "틴트", "finish": "세미매트"}),
        _상품("정보_없음", feature_json={"product_type": "틴트"}),
        _상품("글로우", feature_json={"product_type": "틴트", "finish": "글로우"}),
        _상품("종류_모름", feature_json={"finish": "매트"}),
    ]
    assert await query_fit(상품들, 맥락) == {
        "매트": 100, "세미매트": 60, "정보_없음": 50, "글로우": 0, "종류_모름": 50,
    }


@pytest.mark.asyncio
async def test_특징을_두_개_말하면_가장_잘_맞는_값으로_본다():
    맥락 = _맥락(spec={"features": {"product_type": "쿠션", "finish": ["촉촉", "글로우"]}})
    상품들 = [
        _상품(마무리, feature_json={"product_type": "쿠션", "finish": 마무리})
        for 마무리 in ("촉촉", "글로우", "세미매트", "매트")
    ]
    assert await query_fit(상품들, 맥락) == {"촉촉": 100, "글로우": 100, "세미매트": 0, "매트": 0}


@pytest.mark.asyncio
async def test_상품에도_값이_여럿인_특징은_원하는_것이_들어_있는_비율이다():
    맥락 = _맥락(spec={"features": {"skin_concern": ["보습", "진정"]}})
    상품들 = [
        _상품("둘_다", feature_json={"skin_concern": ["진정", "보습", "미백"]}),
        _상품("하나", feature_json={"skin_concern": ["보습"]}),
        _상품("없음", feature_json={"skin_concern": ["주름"]}),
    ]
    assert await query_fit(상품들, 맥락) == {"둘_다": 100, "하나": 50, "없음": 0}


@pytest.mark.asyncio
async def test_제품_종류를_모르는_상품은_맞는_상품보다_조건_일치가_낮다():
    """검색 필터가 남긴 종류 모르는 상품의 순위를 낮춘다. 맞지 않는 상품보다는 높다."""
    맥락 = _맥락(spec={"category": "skincare", "features": {"product_type": "크림"}})
    상품들 = [
        _상품("맞음", feature_json={"product_type": "젤크림"}),
        _상품("모름", feature_json={}),
        _상품("여럿", feature_json={"product_type": ["미스트", "크림"]}),
        _상품("다름", feature_json={"product_type": "토너"}),
    ]
    결과 = await query_fit(상품들, 맥락)
    assert 결과 == {"맞음": 100, "모름": 50, "여럿": 100, "다름": 0}
