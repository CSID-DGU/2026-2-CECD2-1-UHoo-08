"""Compose 모델 비교의 측정 항목이 지켜야 할 성질.

모델의 답은 여기서 만들어 넣는다. LLM 을 부르지 않는다.
"""
from dataclasses import dataclass

import pytest

from eval import compose_metrics as 측정
from eval.compose_metrics import Issue, Trial
from graph.nodes import compose as 노드

_묶음들 = 측정.INGREDIENT_GROUPS


def _카드(pid, name="수분 크림", badges=(), 점수=(93, 88)):
    return {"product_id": pid, "name": name, "badges": list(badges),
            "top_items": [{"label": "조건 일치", "score": 점수[0]}, {"label": "내 피부 적합", "score": 점수[1]}]}


def _자료(**값):
    return {"brand": "브랜드", "category": "skincare", "price": 21800, "original_price": 28000,
            "lowest_price": 21800, "average_score": 4.6, "review_count": 354,
            "feature_json": {"product_type": "크림", "key_ingredient": ["판테놀"]},
            "ingredients": ["판테놀"], "breakdown": [], **값}


def _건(카드들=None, 근거=None, id_="compose-g-0001", scenario="S2_SEARCH", conditions=("촉촉",), **질의):
    카드들 = 카드들 or [_카드("p1")]
    return {
        "id": id_, "split": "dev", "source": "claude",
        "input": {"from": "scenario-g-0001", "scenario": scenario,
                  "query": {"raw": "촉촉한 크림", "budgetMax": None, **질의},
                  "user_profile": {}, "conditions": list(conditions), "cards": 카드들},
        "expected": {"evidence": 근거 or {카드["product_id"]: _자료() for 카드 in 카드들}},
        "check": "property",
    }


def _걸림(문장, 건=None, 카드=None):
    건 = 건 or _건()
    return 측정.fact_issues(문장, 카드 or 건["input"]["cards"][0], 건, _묶음들)


# 카드의 문장이 쓰였는가

def test_새_모양의_답에서도_이유_문장을_읽는다():
    카드 = _카드("p1")
    건 = _건([카드])
    답 = {"p1": {"reason": " 촉촉하게 잘 맞아요 ", "summary": "**촉촉**해요"}}
    assert 측정.card_status(Trial(건, 답), 카드) == (측정.USED, "촉촉하게 잘 맞아요")
    assert 측정.card_status(Trial(건, {"p1": {"summary": "**촉촉**해요"}}), 카드) == (측정.NO_SENTENCE, None)
    assert 측정.card_status(Trial(건, {"p1": {"reason": "가" * 41}}), 카드) == (측정.TOO_LONG, "가" * 41)
    # 서비스처럼 별표를 떼고 본다
    assert 측정.card_status(Trial(건, {"p1": {"reason": "**촉촉**하게 잘 맞아요"}}), 카드) == \
        (측정.USED, "촉촉하게 잘 맞아요")


def test_카드의_문장이_어떻게_됐는지를_서비스와_같은_순서로_가른다():
    카드 = _카드("p1")
    건 = _건([카드])
    assert 측정.card_status(Trial(건, error="TimeoutError()"), 카드) == (측정.FAILED, None)
    for 객체가_아닌_답 in (None, "문장", ["p1"]):
        assert 측정.card_status(Trial(건, 객체가_아닌_답), 카드) == (측정.BAD_FORMAT, None)
    for 문장_아님 in ({"다른": "좋아요"}, {"p1": 3}, {"p1": "  "}):
        assert 측정.card_status(Trial(건, 문장_아님), 카드) == (측정.NO_SENTENCE, None)
    assert 측정.card_status(Trial(건, {"p1": "가" * 41}), 카드) == (측정.TOO_LONG, "가" * 41)
    assert 측정.card_status(Trial(건, {"p1": "아토피 치료에 좋아요"}), 카드) == (측정.FORBIDDEN, "아토피 치료에 좋아요")
    assert 측정.card_status(Trial(건, {"p1": " 촉촉하게 잘 맞아요 "}), 카드) == (측정.USED, "촉촉하게 잘 맞아요")


@pytest.mark.parametrize("답", [
    None, ["p1"], {}, {"p1": ""}, {"p1": 3}, {"p1": "가" * 40}, {"p1": "가" * 41}, {"p1": "잘 맞아요"},
])
def test_검증을_통과한_문장만_쓰임이나_금지_표현으로_본다(답):
    카드 = _카드("p1")
    상태, _ = 측정.card_status(Trial(_건([카드]), 답), 카드)
    assert (상태 in (측정.USED, 측정.FORBIDDEN)) == ("p1" in 노드.valid_reasons(답, [카드]))


# 사실 검사: 가격

@pytest.mark.parametrize("문장", [
    "21,800원으로 부담이 적어요",          # 판매가
    "정가 28,000원보다 저렴해요",          # 정가
    "2만원대로 살 수 있어요",              # 2만원대는 2만원 이상 3만원 미만
    "2만 원대 초반이라 부담이 적어요",
    "3만원 이하로 고를 수 있어요",          # 가격이 그보다 싸다
    "21,800원 이하로 살 수 있어요",        # 이하, 이상은 그 금액도 든다
    "28,000원 이상의 값을 해요",
    "2만원 넘는 값을 해요",
    "약 2만 2천원이에요",                  # 큰 단위로 쓴 금액은 어림으로 본다
])
def test_상품_가격과_맞는_금액은_걸리지_않는다(문장):
    assert _걸림(문장) == []


@pytest.mark.parametrize("문장, 걸린_말", [
    ("1만원대로 살 수 있어요", "1만원대"),
    ("만원대 가격이 매력이에요", "만원대"),
    ("15,000원에 살 수 있어요", "15,000원"),
    ("2만원이면 살 수 있어요", "2만원"),        # 21,800원은 2만원의 5% 밖이다
    ("1만 5천원 이하예요", "1만 5천원"),
    ("3만원 이상의 값을 해요", "3만원"),
    ("21,800원 미만으로 살 수 있어요", "21,800원"),    # 미만, 초과, 넘는은 그 금액이 들지 않는다
    ("28,000원 초과의 값을 해요", "28,000원"),
    ("28,000원 넘는 값을 해요", "28,000원"),
])
def test_상품_가격과_다른_금액은_가격으로_걸린다(문장, 걸린_말):
    assert _걸림(문장) == [Issue(측정.PRICE, 걸린_말)]


def test_예산은_조건에_없어도_근거로_본다():
    건 = _건(budgetMax=30000)
    assert _걸림("3만원 예산 안에서 고를 수 있어요", 건) == []
    assert _걸림("예산보다 27% 저렴해요", 건) == []          # 21,800원은 3만원보다 27% 싸다
    assert _걸림("4만원 예산에 맞아요", 건) == [Issue(측정.PRICE, "4만원")]


# 사실 검사: 수치

def test_입력이나_상품_정보에_있는_숫자는_걸리지_않는다():
    카드 = _카드("p1", name="라운드랩 1025 독도 토너 200ml", badges=["정가보다 22% 저렴해요"])
    건 = _건([카드], {"p1": _자료(feature_json={"spf": "SPF50+/PA++++"})}, conditions=["30대"])
    for 문장 in ("1025 독도 토너는 200ml 로 넉넉해요", "정가보다 22% 저렴해요", "SPF50 으로 든든해요",
                 "30대 피부에 잘 맞아요", "후기 354개가 쌓였어요", "후기가 300개 넘게 쌓였어요",
                 "후기가 354개 이상 쌓였어요",
                 "평점 4.6점으로 만족도가 높아요", "별점이 4.6 이에요"):
        assert _걸림(문장, 건) == [], 문장


def test_배지가_없어도_할인율은_상품_가격으로_계산해_본다():
    assert _걸림("정가보다 22% 저렴해요") == []                # (28,000 - 21,800) / 28,000
    assert _걸림("정가보다 40% 저렴해요") == [Issue(측정.NUMBER, "40%")]


def test_질문에_쓴_숫자는_조건에_없어도_근거로_본다():
    건 = _건(raw="30대가 쓰기 좋은 크림")
    assert _걸림("30대 피부에 잘 맞아요", 건) == []
    assert _걸림("20대 피부에 잘 맞아요", 건) == [Issue(측정.NUMBER, "20대")]


def test_단위가_붙은_숫자는_같은_종류의_근거와만_견준다():
    카드 = _카드("p1", name="수분 선크림 50ml")
    건 = _건([카드], {"p1": _자료(feature_json={"spf": "SPF40/PA++"})}, conditions=["30대"])
    # 조건의 나이, 이름의 용량, 상품 정보의 자외선 차단 지수와 값이 같아도 할인율의 근거는 아니다
    for 문장, 걸린_말, 근거의_종류 in (
        ("정가보다 30% 저렴해요", "30%", "나이"),
        ("정가보다 50% 저렴해요", "50%", "용량"),
        ("정가보다 40% 저렴해요", "40%", "자외선 차단 지수"),
        ("SPF50 으로 든든해요", "SPF50", "용량"),
    ):
        assert _걸림(문장, 건) == [
            Issue(측정.NUMBER, 걸린_말, f"같은 숫자가 근거에는 다른 종류({근거의_종류})로만 있다")], 문장
    # 같은 종류로 쓰면 맞다
    for 문장 in ("30대 피부에 잘 맞아요", "50ml 라 들고 다니기 좋아요", "SPF 40 이라 가벼워요",
                 "정가보다 22% 저렴해요"):
        assert _걸림(문장, 건) == [], 문장


def test_근거에_단위_없이_적힌_숫자는_단위가_붙은_숫자의_근거가_아니다():
    건 = _건([_카드("p1", name="웰라쥬 리얼 히알루로닉 100 토너 1+1 기획")])
    단위_없이 = "근거에는 같은 숫자가 단위 없이 적혀 있다"
    # 이름의 100 에 % 를 붙이면 입력에 없는 말이 된다
    assert _걸림("히알루로닉 산 100% 진정 토너예요", 건) == [Issue(측정.NUMBER, "100%", 단위_없이)]
    # 맞는 말도 걸린다. 사람이 가릴 수 있게 까닭을 적는다
    assert _걸림("1+1 기획이라 1개 더 받아요", 건) == [Issue(측정.NUMBER, "1개", 단위_없이)]
    # 단위 없이 쓴 숫자는 값만 견준다
    for 문장 in ("히알루로닉 100 토너예요", "1+1 기획이라 알뜰해요"):
        assert _걸림(문장, 건) == [], 문장
    # 같은 숫자가 다른 종류로도 있으면 함께 적는다
    건 = _건([_카드("p1", name="수분 크림 50 플러스 50ml")])
    assert _걸림("정가보다 50% 저렴해요", 건) == [
        Issue(측정.NUMBER, "50%", "근거에는 같은 숫자가 단위 없이 적혀 있거나 다른 종류(용량)다")]


def test_범위로_적은_숫자는_뒤_숫자의_단위를_따른다():
    건 = _건(conditions=["20~30대"])
    assert _걸림("20대 피부에 잘 맞아요", 건) == []
    assert _걸림("정가보다 20% 저렴해요", 건) == [
        Issue(측정.NUMBER, "20%", "같은 숫자가 근거에는 다른 종류(나이)로만 있다")]


def test_근거의_금액은_단위가_붙은_다른_숫자의_근거가_아니다():
    건 = _건(raw="3만원 이하 크림", budgetMax=30000)
    assert _걸림("3종 세트로 알차요", 건) == [Issue(측정.NUMBER, "3종")]
    assert _걸림("3만 이하 예산에 맞아요", 건) == []


def test_단위의_종류는_글자가_겹쳐도_바르게_가른다():
    def 걸린(이름, 문장):
        return _걸림(문장, _건([_카드("p1", name=이름)]))

    # "개월" 은 기간이고 "개" 는 개수다
    assert 걸린("수분 크림 3개월 기획", "3개 묶음이에요") == [
        Issue(측정.NUMBER, "3개", "같은 숫자가 근거에는 다른 종류(기간)로만 있다")]
    # "세트" 는 나이가 아니라 개수다
    assert 걸린("수분 크림 3세트", "3개 묶음이에요") == []
    # 열 단위로 떨어지지 않는 "7대" 는 나이가 아니라 가짓수다
    assert 걸린("7대 성분 무첨가 크림", "7가지 성분을 뺐어요") == []
    assert 걸린("7대 성분 무첨가 크림", "7세부터 쓸 수 있어요") == [
        Issue(측정.NUMBER, "7세", "같은 숫자가 근거에는 다른 종류(개수)로만 있다")]


@pytest.mark.parametrize("이름, 문장", [
    ("롱래스팅 쿠션 24H", "24시간 지속돼요"),
    ("마스크팩 10ea", "10개가 들어 있어요"),
    ("아이 팔레트 9색", "9가지 색을 담았어요"),
    ("토너 패드 2종 세트", "2개 구성이에요"),
])
def test_단위의_표기가_달라도_같은_종류면_근거로_본다(이름, 문장):
    assert _걸림(문장, _건([_카드("p1", name=이름)])) == []


@pytest.mark.parametrize("문장, 걸린_말", [
    ("24시간 촉촉함이 이어져요", "24시간"),
    ("인기 1위 크림이에요", "1위"),
    ("평점 4.9점으로 만족도가 높아요", "평점 4.9점"),
    ("후기 2,000개가 쌓였어요", "후기 2,000개"),
    ("후기가 500개 넘게 쌓였어요", "후기가 500개 넘"),
    ("후기가 354개 넘게 쌓였어요", "후기가 354개 넘"),      # 후기가 꼭 354개면 "넘게" 는 틀린 말이다
    ("후기가 355개 이상 쌓였어요", "후기가 355개 이상"),
])
def test_근거에_없는_숫자는_수치로_걸린다(문장, 걸린_말):
    assert _걸림(문장) == [Issue(측정.NUMBER, 걸린_말)]


def test_점수_숫자를_그대로_쓰면_사실과_다른_것과_따로_센다():
    assert _걸림("조건 일치 93점으로 잘 맞아요") == [Issue(측정.SCORE_NUMBER, "93점")]
    assert _걸림("내 피부 적합 88, 조건 일치 93 이에요") == [
        Issue(측정.SCORE_NUMBER, "88"), Issue(측정.SCORE_NUMBER, "93")]


def test_다른_단위가_붙은_숫자는_점수와_값이_같아도_수치로_걸린다():
    건 = _건([_카드("p1", 점수=(100, 88))])
    assert _걸림("100매로 넉넉해요", 건) == [Issue(측정.NUMBER, "100매")]
    assert _걸림("만족도 100% 예요", 건) == [Issue(측정.NUMBER, "100%")]
    # 단위 없이 쓰거나 "점" 을 붙인 것만 점수를 옮긴 것으로 본다
    assert _걸림("조건 일치 100점이에요", 건) == [Issue(측정.SCORE_NUMBER, "100점")]
    assert _걸림("조건 일치 100 이에요", 건) == [Issue(측정.SCORE_NUMBER, "100")]


# 사실 검사: 성분

@pytest.mark.parametrize("문장", [
    "판테놀이 피부를 편안하게 해요",                 # 상품 성분
    "촉촉하고 순해서 잘 맞아요",                     # 성분을 말하지 않았다
])
def test_상품에_있는_성분은_걸리지_않는다(문장):
    assert _걸림(문장) == []


def test_성분은_이름과_조건에_있어도_근거로_본다():
    카드 = _카드("p1", name="토리든 다이브인 저분자 히알루론산 크림")
    건 = _건([카드], {"p1": _자료(ingredients=[], feature_json={})}, conditions=["레티놀"])
    assert _걸림("히알루론산이 수분을 채워요", 건) == []
    assert _걸림("레티놀 케어에 맞는 크림이에요", 건) == []


def test_같은_성분의_다른_표기는_같은_것으로_본다():
    건 = _건(근거={"p1": _자료(ingredients=["병풀추출물", "비타민C유도체", "살리실릭애씨드"])})
    for 문장 in ("시카 성분이 진정을 도와요", "병풀이 들어 있어요", "비타민 C 가 들어 있어요", "BHA 로 각질을 정리해요"):
        assert _걸림(문장, 건) == [], 문장


@pytest.mark.parametrize("문장, 성분", [
    ("히알루론산이 수분을 채워요", "히알루론산"),
    ("레티놀로 탄력을 챙겨요", "레티놀"),
    ("시카 성분이 진정을 도와요", "시카"),
    ("AHA 로 각질을 정리해요", "aha"),
])
def test_상품에_없는_성분은_성분으로_걸린다(문장, 성분):
    assert _걸림(문장) == [Issue(측정.INGREDIENT, 성분)]


def test_성분_칸이_비어도_상품_특징의_핵심_성분을_근거로_본다():
    건 = _건(근거={"p1": _자료(ingredients=None, feature_json={"key_ingredient": ["히알루론산", "센텔라아시아티카"]})})
    assert _걸림("히알루론산이 수분을 채워요", 건) == []
    assert _걸림("시카 성분이 진정을 도와요", 건) == []        # 센텔라아시아티카와 같은 성분이다
    assert _걸림("레티놀로 탄력을 챙겨요", 건) == [Issue(측정.INGREDIENT, "레티놀")]


def test_상품_정보에_성분이_없으면_가릴_수_없다고_적는다():
    건 = _건(근거={"p1": _자료(ingredients=[], feature_json={})})
    assert _걸림("세라마이드가 장벽을 지켜요", 건) == [
        Issue(측정.INGREDIENT, "세라마이드", "상품 정보에 성분이 없어 맞는지 가릴 수 없다")]


def test_영문_성분_이름은_다른_낱말의_일부일_때_세지_않는다():
    assert _걸림("alpha 라인이라 순해요") == []


def test_묶음의_상품_정보에만_나오는_성분도_찾는다():
    건 = _건(근거={"p1": _자료(ingredients=["복숭아추출물", "병풀추출물", "유기자외선차단성분"])})
    묶음들 = 측정.ingredient_groups([건])
    assert ("복숭아추출물", "복숭아") in 묶음들 and ("유기자외선차단성분",) in 묶음들
    # 정해 둔 목록에 이미 있는 성분은 다시 더하지 않는다
    assert len(묶음들) == len(측정.INGREDIENT_GROUPS) + 2
    다른_건 = _건()
    assert 측정.fact_issues("복숭아 추출물이 들어 있어요", 다른_건["input"]["cards"][0], 다른_건, 묶음들) == [
        Issue(측정.INGREDIENT, "복숭아추출물")]


# 실행 하나의 측정값

@dataclass
class _호출_기록:
    """LLM 호출 기록의 대역. 측정은 이 네 값만 읽는다."""

    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


def _호출(입력=1500, 출력=500, 초=2.0, model="qwen-plus"):
    return _호출_기록(model=model, input_tokens=입력, output_tokens=출력, seconds=초)


def test_카드와_쓰인_문장을_세어_비율을_낸다():
    카드들 = [_카드(f"p{i}") for i in range(1, 6)]
    건 = _건(카드들)
    답 = {
        "p1": "촉촉하게 잘 맞아요",                 # 쓰임
        "p2": "촉촉하게 잘 맞아요",                 # 쓰임, p1 과 같은 문장
        "p3": "레티놀로 탄력을 챙기는 크림입니다",   # 쓰임, 없는 성분, 해요체가 아니다
        "p4": "가" * 41,                            # 글자 수 넘김
        "p5": "아토피 치료에 좋아요",                # 금지 표현
    }
    실패한_건 = _건([_카드("q1"), _카드("q2")], id_="compose-g-0002")
    요약 = 측정.summarize_run([
        Trial(건, 답, seconds=2.0, calls=[_호출()]),
        Trial(실패한_건, None, seconds=15.0, calls=[_호출(0, 0, 15.0)], error="TimeoutError()"),
    ], _묶음들)

    assert 요약["문장이 실제로 쓰인 비율"] == pytest.approx(3 / 7)
    assert 요약["호출이 실패한 카드 비율"] == pytest.approx(2 / 7)
    assert 요약["글자 수를 넘긴 카드 비율"] == pytest.approx(1 / 7)
    assert 요약["금지 표현이 든 카드 비율"] == pytest.approx(1 / 7)
    assert 요약["양식을 못 지킨 답의 카드 비율"] == 0 and 요약["문장이 오지 않은 카드 비율"] == 0
    assert 요약["금지 표현 점검(Guard) 통과율"] == pytest.approx(3 / 4)
    assert 요약["사실과 다른 내용이 든 문장 비율"] == pytest.approx(1 / 3)
    assert 요약["근거에 없는 성분을 쓴 문장 비율"] == pytest.approx(1 / 3)
    assert 요약["가격이 근거와 다른 문장 비율"] == 0 and 요약["근거에 없는 숫자를 쓴 문장 비율"] == 0
    assert 요약["점수 숫자를 그대로 쓴 문장 비율"] == 0
    assert 요약["해요체로 끝난 문장 비율"] == pytest.approx(2 / 3)
    assert 요약["한 결과 안에서 겹친 문장 비율"] == pytest.approx(2 / 3)
    assert 요약["문장 글자 수 평균"] == pytest.approx((10 + 10 + 18) / 3)
    # 실패한 호출도 기다린 시간이다
    assert 요약["걸린 시간 가운데 값(초)"] == 2.0 and 요약["걸린 시간 느린 쪽 값(초)"] == 15.0
    assert 요약["호출당 입력 토큰"] == 750 and 요약["호출당 출력 토큰"] == 250
    # qwen-plus 입력 0.40, 출력 1.20 달러. 추천 2건에 (1500 * 0.40 + 500 * 1.20) / 100만 달러
    assert 요약["추천 1,000건당 비용(달러)"] == pytest.approx(0.6)


def test_점수_숫자만_쓴_문장은_사실과_다른_문장으로_세지_않는다():
    요약 = 측정.summarize_run([Trial(_건(), {"p1": "조건 일치 93점이에요"})], _묶음들)
    assert 요약["점수 숫자를 그대로 쓴 문장 비율"] == 1.0
    assert 요약["사실과 다른 내용이 든 문장 비율"] == 0


def test_쓰인_문장이_없으면_문장_비율은_비운다():
    요약 = 측정.summarize_run([Trial(_건(), None)], _묶음들)
    assert 요약["문장이 실제로 쓰인 비율"] == 0 and 요약["양식을 못 지킨 답의 카드 비율"] == 1.0
    assert 요약["사실과 다른 내용이 든 문장 비율"] is None and 요약["문장 글자 수 평균"] is None
    assert 요약["호출당 입력 토큰"] is None


@pytest.mark.parametrize("문장, 해요체", [
    ("촉촉하게 잘 맞아요", True), ("잘 맞아요!", True), ("잘 맞아요.", True),
    ("잘 맞는 크림입니다", False), ("촉촉한 수분 크림", False), ("요즘 인기가 많음", False),
])
def test_해요체는_끝의_문장_부호를_떼고_본다(문장, 해요체):
    assert 측정.polite_ending(문장) is 해요체


def test_반복해도_문장이_글자까지_같았던_카드를_센다():
    건 = _건([_카드("p1"), _카드("p2")])
    같음 = [Trial(건, {"p1": "잘 맞아요", "p2": "촉촉해요"})]
    다름 = [Trial(건, {"p1": "잘 맞아요", "p2": "촉촉하고 순해요"})]
    assert 측정.repeat_agreement([같음, 같음, 다름], _묶음들) == 0.5
    assert 측정.repeat_agreement([같음], _묶음들) is None


# 저장, 리포트

def test_실행_결과를_적었다가_읽으면_측정값이_같다():
    건 = _건([_카드("p1"), _카드("p2")])
    runs = [[Trial(건, {"p1": "레티놀이 든 크림이에요", "p2": 3}, seconds=1.5, calls=[_호출()])],
            [Trial(건, None, seconds=15.0, error="TimeoutError()")]]
    적힌 = 측정.to_records(runs)
    assert 적힌[0][0] == {
        "id": "compose-g-0001", "answer": {"p1": "레티놀이 든 크림이에요", "p2": 3}, "seconds": 1.5,
        "calls": [{"model": "qwen-plus", "input_tokens": 1500, "output_tokens": 500, "seconds": 2.0}],
        "error": "",
    }
    읽은 = 측정.from_records(적힌, [건])
    assert [측정.summarize_run(run, _묶음들) for run in 읽은] == [측정.summarize_run(run, _묶음들) for run in runs]


def test_리포트는_측정값과_걸린_문장과_예시를_싣는다():
    검색 = _건([_카드("p1", name="수분 크림"), _카드("p2", name="진정 크림"), _카드("p3", name="탄력 크림")])
    평가 = _건([_카드("b1", name="기준 크림")], id_="compose-g-0061", scenario="S1_EVALUATE", conditions=())
    못_읽음 = _건([_카드("q1")], id_="compose-g-0002")
    run = [
        Trial(검색, {"p1": "레티놀로 탄력을 챙겨요", "p2": "1만원대로 부담이 적어요", "p3": "가" * 41},
              seconds=2.0, calls=[_호출()]),
        Trial(평가, {"b1": "조건 일치 93점이에요"}, seconds=1.0, calls=[_호출()]),
        Trial(못_읽음, None, seconds=1.0, calls=[_호출()]),
    ]
    본문 = 측정.to_markdown(runs=[run, run], groups=_묶음들, 제목="Compose 모델 비교: qwen-plus",
                             머리말={"날짜": "2026-11-30", "문제": "reason_v1 `dev` 3건"})

    assert 본문.startswith("# Compose 모델 비교: qwen-plus\n\n- 날짜: 2026-11-30\n")
    assert "- 반복: 2번" in 본문
    assert "| 문장이 실제로 쓰인 비율 | 60.0% | 0.0% | 60.0%, 60.0% |" in 본문
    assert "| 반복해도 문장이 같았던 카드 비율 | 100.0% | - | - |" in 본문
    assert "평가 6번(3건을 2번), LLM 호출 6번이다. 호출이 실패한 평가 0번, 답이 JSON 객체가 아닌 평가 2번이다." in 본문
    assert "| `S1_EVALUATE` | 2 | 100.0% | 0.0% |" in 본문
    assert "| `S2_SEARCH` | 8 | 50.0% | 100.0% |" in 본문
    # 쓰이지 못한 카드는 사유별 수와 예시를 싣는다. 답 전체가 오지 않은 호출은 한 줄로 적는다
    assert "## 쓰이지 못한 카드 (4개)" in 본문 and "글자 수 넘김 2개, 양식 어김 2개." in 본문
    assert "- **compose-g-0002** 카드 1개: 양식 어김. 답을 JSON 으로 읽지 못했다 (2번 중 2번)" in 본문
    assert f"- **compose-g-0001** 탄력 크림: 글자 수 넘김. “{'가' * 41}” (41자) (2번 중 2번)" in 본문
    # 걸린 문장은 같은 문장을 한 번만 싣고, 근거를 옆에 적는다
    assert "## 사실 검사에서 걸린 문장 (2개)" in 본문
    assert "- **compose-g-0001** 수분 크림 (2번 중 2번)\n  - “레티놀로 탄력을 챙겨요”\n  - 성분: `레티놀` (상품 성분 판테놀)" in 본문
    assert "  - 가격: `1만원대` (상품 가격 21,800원, 28,000원)" in 본문
    assert "## 점수 숫자를 그대로 쓴 문장 (1개)" in 본문 and "  - 점수 숫자: `93점`" in 본문
    # 예시는 경로마다 한 건이다
    assert "**compose-g-0001** `S2_SEARCH` 촉촉한 크림 (조건: 촉촉)" in 본문
    assert f"- 탄력 크림 (조건 일치, 내 피부 적합): “{'가' * 41}” [글자 수 넘김]" in 본문
    assert "**compose-g-0061** `S1_EVALUATE` 촉촉한 크림 (조건: 없음)" in 본문
    assert "compose-g-0002** `S2_SEARCH`" not in 본문
    assert 본문.endswith("## 원인과 다음 조치\n\n- (여기에 적는다)")


def test_리포트는_평가한_횟수와_LLM_호출_수를_따로_적는다():
    # 규칙 문장으로 잰 실행에는 호출 기록이 없다. 호출 실패와 답의 양식은 따질 것이 없다
    규칙 = [Trial(_건(), {"p1": "조건 일치 점수가 높아요"}), Trial(_건(id_="compose-g-0002"), {"p1": "촉촉해요"})]
    본문 = 측정.to_markdown(runs=[규칙, 규칙, 규칙], groups=_묶음들, 제목="Compose 모델 비교: 규칙 문장", 머리말={})
    assert "평가 6번(2건을 3번), LLM 호출 0번이다. LLM 을 부르지 않아 호출 실패와 답의 양식은 해당하지 않는다." in 본문
    # 호출 기록을 남기지 못하고 실패한 평가는 실패로 적는다
    실패 = [Trial(_건(), error="TimeoutError()")]
    본문 = 측정.to_markdown(runs=[실패], groups=_묶음들, 제목="Compose 모델 비교: qwen-plus", 머리말={})
    assert "평가 1번(1건을 1번), LLM 호출 0번이다. 호출이 실패한 평가 1번, 답이 JSON 객체가 아닌 평가 0번이다." in 본문


def test_리포트는_값이_같아도_종류가_다른_근거를_옆에_적는다():
    run = [Trial(_건(conditions=["30대"]), {"p1": "정가보다 30% 저렴해요"}, seconds=1.0, calls=[_호출()])]
    본문 = 측정.to_markdown(runs=[run], groups=_묶음들, 제목="Compose 모델 비교: qwen-plus", 머리말={})
    assert "  - 수치: `30%` (같은 숫자가 근거에는 다른 종류(나이)로만 있다)" in 본문
