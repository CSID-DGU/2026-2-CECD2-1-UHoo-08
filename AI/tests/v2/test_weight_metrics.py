"""Weight 모델 비교의 측정 항목이 지켜야 할 성질."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from eval import weight_metrics as 측정

_묶음 = Path(__file__).resolve().parents[2] / "eval" / "golden" / "weight"
_가중치 = {"budget_fit": 0.25, "personalization": 0.25, "price_value": 0.25, "review": 0.25,
          "query_fit": 0.0, "popularity": 0.0}


def _후보(pid, 예산, 후기, 유사도=0.5, 평점=True):
    return {"product_id": pid, "similarity": 유사도, "rated": 평점,
            "scores": {"budget_fit": 예산, "review": 후기}}


def _건(목적=None, 후기_요청=False, 가중치=None, 기준="SELF", 후보들=None, id_="weight-g-0101"):
    return {
        "id": f"{id_}/{측정.purpose_name(목적)}", "input_id": id_, "split": "test", "tags": [],
        "input": {"base": "weight-g-0001", "target": 기준, "weights": dict(가중치 or _가중치),
                  "conditions": ["후기 좋은"] if 후기_요청 else [], "value_seeking": False,
                  "prior": None, "search_purpose": 목적},
        "expected": {"review_request": 후기_요청},
        "products": 후보들 or [_후보("p1", 100, 0), _후보("p2", 0, 90)],
    }


def _호출(입력=500, 출력=40, 모델="qwen-plus"):
    return SimpleNamespace(model=모델, input_tokens=입력, output_tokens=출력, seconds=1.0)


def _시도(건, 답, 초=1.0, 오류=""):
    return 측정.Trial(case=건, answer=답, seconds=초, calls=[] if 오류 else [_호출()], error=오류)


def test_입력마다_검색_목적_다섯_가지를_끼우고_후보_목록을_붙인다():
    입력 = {"id": "weight-g-0101", "split": "dev", "tags": ["written"],
            "input": {"base": "weight-g-0003", "target": "SELF", "weights": _가중치,
                      "conditions": [], "value_seeking": False, "prior": None},
            "expected": {"review_request": False}, "check": "property"}
    후보 = [{"id": "weight-g-0003", "expected": {"products": [_후보("p1", 1, 1)]}}]
    건들 = 측정.expand([입력], 후보)
    assert [건["id"] for 건 in 건들] == [
        "weight-g-0101/없음", "weight-g-0101/DAILY", "weight-g-0101/GIFT",
        "weight-g-0101/TRAVEL", "weight-g-0101/SPECIAL"]
    assert [건["input"]["search_purpose"] for 건 in 건들] == [None, "DAILY", "GIFT", "TRAVEL", "SPECIAL"]
    assert all(건["products"] == [_후보("p1", 1, 1)] and 건["split"] == "dev" for 건 in 건들)
    # 원래 입력은 바꾸지 않는다
    assert "search_purpose" not in 입력["input"]


def test_검색_목적과_후기_조건으로_기대하는_방향을_정하고_꺼진_항목은_뺀다():
    assert 측정.expected_directions(_건("GIFT")) == {"review": "↑", "personalization": "↓"}
    assert 측정.expected_directions(_건("TRAVEL", 후기_요청=True)) == \
        {"review": "↑", "budget_fit": "↑", "price_value": "↑"}
    assert 측정.expected_directions(_건(None)) == {}
    # 인기 기준은 내 피부 적합이 꺼져 있어 그 기준을 세지 않는다
    인기 = {**_가중치, "personalization": 0.0, "popularity": 0.35}
    assert 측정.expected_directions(_건("DAILY", 가중치=인기, 기준="POPULAR")) == {}


def test_답을_서비스처럼_검증한_배수로_기준을_본다():
    판정 = 측정.judge(_시도(_건("GIFT"), {"review": 1.5, "personalization": 0.7,
                                          "budget_fit": 1.0, "price_value": 1}))
    assert 판정.status == "" and 판정.checks == {"review": True, "personalization": True}
    assert 판정.unruled_changed == () and 측정.well_formed(판정)

    # 범위 밖 배수는 1.0 이 되어 기준을 지키지 못한다. 꺼진 항목을 적은 것은 버린다
    판정 = 측정.judge(_시도(_건("GIFT"), {"review": 3.0, "personalization": 0.7,
                                          "budget_fit": 1.2, "popularity": 2.0}))
    assert 판정.multipliers == {"budget_fit": 1.2, "personalization": 0.7, "price_value": 1.0, "review": 1.0}
    assert 판정.checks == {"review": False, "personalization": True}
    assert 판정.missing_keys == ("price_value",) and 판정.bad_keys == ("review",)
    assert 판정.extra_keys == ("popularity",)
    assert 판정.unruled_changed == ("budget_fit",)
    assert not 측정.well_formed(판정)


def test_호출이_실패하거나_JSON_객체가_아니면_보정하지_않은_것으로_본다():
    실패 = 측정.judge(_시도(_건("DAILY"), None, 오류="TimeoutError()"))
    assert 실패.status == 측정.FAILED and 실패.checks == {"personalization": False}
    assert set(실패.multipliers.values()) == {1.0} and 실패.bad_keys == () and 실패.missing_keys == ()
    양식 = 측정.judge(_시도(_건("DAILY"), [1.2]))
    assert 양식.status == 측정.BAD_FORMAT and not 측정.well_formed(양식)


def test_순위는_서비스처럼_반올림한_총점과_검색_유사도로_매긴다():
    건 = _건(후보들=[
        _후보("예산", 100, 0, 유사도=0.1),
        _후보("후기", 0, 100, 유사도=0.9),
        _후보("후기_없음", 60, None, 유사도=0.5),   # 점수가 없는 항목은 빼고 남은 항목으로 나눈다
    ])
    가중치 = {"budget_fit": 1.0, "review": 1.0}
    # 50, 50, 60. 같은 50 은 검색 유사도가 높은 쪽이 앞선다
    assert 측정.rank(건, 가중치) == ["후기_없음", "후기", "예산"]
    assert 측정.rank(건, {"budget_fit": 1.0, "review": 2.0}) == ["후기", "후기_없음", "예산"]
    assert 측정.rank(건, 가중치, k=1) == ["후기_없음"]


def test_인기_기준이면_평점이_없는_상품을_뒤로_보낸다():
    건 = _건(기준="POPULAR", 후보들=[_후보("평점_없음", 100, 100, 평점=False), _후보("평점", 10, 10)])
    assert 측정.rank(건, {"budget_fit": 1.0, "review": 1.0}) == ["평점", "평점_없음"]


def test_실제_경로_묶음의_후보_순서를_그대로_다시_만든다():
    """보정하지 않은 가중치로 다시 줄 세우면, 추천 경로가 채점한 순서와 같아야 한다."""
    for 줄 in (_묶음 / "adjust_v1.jsonl").read_text(encoding="utf-8").splitlines():
        묶음_건 = json.loads(줄)
        건 = {"input": 묶음_건["input"], "products": 묶음_건["expected"]["products"]}
        assert 측정.rank(건, 묶음_건["input"]["weights"], k=1000) == \
            [후보["product_id"] for 후보 in 묶음_건["expected"]["products"]], 묶음_건["id"]


def test_입력_묶음의_건은_모두_후보_목록을_찾고_켜진_항목의_점수가_있다():
    후보 = [json.loads(줄) for 줄 in (_묶음 / "adjust_v1.jsonl").read_text(encoding="utf-8").splitlines()]
    입력 = [json.loads(줄) for 줄 in (_묶음 / "inputs_v1.jsonl").read_text(encoding="utf-8").splitlines()]
    건들 = 측정.expand(입력, 후보)
    assert len(건들) == len(입력) * len(측정.PURPOSES)
    for 건 in 건들:
        켜진 = set(측정.active_keys(건))
        assert any(set(상품["scores"]) <= 켜진 and 상품["scores"] for 상품 in 건["products"]), 건["id"]


def test_실행_하나의_측정값():
    시도들 = [
        _시도(_건("GIFT"), {"review": 1.5, "personalization": 0.7, "budget_fit": 1, "price_value": 1}, 초=1.0),
        # 내 피부 적합을 올려야 하는데 그대로 두고, 기준이 없는 예산을 바꿨다
        _시도(_건("DAILY"), {"review": 1, "personalization": 1, "budget_fit": 1.3, "price_value": 1}, 초=2.0),
        # 바꿀 이유가 없는 건을 그대로 뒀다
        _시도(_건(None), {"review": 1, "personalization": 1, "budget_fit": 1, "price_value": 1}, 초=3.0),
        _시도(_건(None, id_="weight-g-0102"), None, 초=10.0, 오류="TimeoutError()"),
    ]
    요약 = 측정.summarize_run(시도들)
    assert 요약["형식을 지킨 답 비율"] == 0.75
    assert 요약["켜진 항목이 빠진 답 비율"] == 0 and 요약["값이 숫자가 아니거나 범위 밖인 답 비율"] == 0
    assert 요약["호출이 실패한 비율"] == 0.25
    assert 요약["판단 기준을 지킨 비율"] == pytest.approx(2 / 3)
    assert 요약["판단 기준을 모두 지킨 건 비율"] == 0.5
    # 기준이 없는 항목: GIFT 2개, DAILY 3개, 없음 4개. 그중 바뀐 것은 DAILY 의 예산 하나다. 실패한 호출은 세지 않는다
    assert 요약["기준이 없는 항목을 바꾼 비율"] == pytest.approx(1 / 9)
    assert 요약["바꿀 이유가 없는 건을 그대로 둔 비율"] == 1.0
    # 후보 p1(예산 100, 후기 0), p2(예산 0, 후기 90). GIFT 는 후기를 올려 p2 가 앞선다. DAILY 는 예산을 올려 p1 이 앞선다
    # 보정 전은 50 대 45 로 p1 이 앞이다
    assert 요약["보정 전과 상위 5개가 달라진 비율"] == 0.25
    assert 요약["걸린 시간 가운데 값(초)"] == 2.0
    assert 요약["호출당 입력 토큰"] == 500
    assert 요약["추천 1,000건당 비용(달러)"] == pytest.approx(3 * (500 * 0.4 + 40 * 1.2) / 1_000_000 / 4 * 1000)


def test_반복의_흔들림을_건마다_본다():
    같은_답 = {"review": 1.5, "personalization": 0.7, "budget_fit": 1, "price_value": 1}
    실행1 = [_시도(_건("GIFT"), 같은_답), _시도(_건("DAILY"), {"personalization": 1.2})]
    실행2 = [_시도(_건("GIFT"), 같은_답), _시도(_건("DAILY"), {"personalization": 1.5})]
    assert 측정.answer_agreement([실행1, 실행2]) == 0.5
    # DAILY 는 배수가 달라도 후보 두 개의 순서는 같다
    assert 측정.top_agreement([실행1, 실행2]) == 1.0
    assert 측정.share_spread([실행1, 실행2]) > 0
    assert 측정.share_spread([실행1, 실행1]) == 0
    assert 측정.answer_agreement([실행1]) is None and 측정.top_agreement([실행1]) is None

    # 순위가 갈리면 같지 않다고 센다
    후기_올림 = [_시도(_건("GIFT"), {"review": 2.0})]
    그대로 = [_시도(_건("GIFT"), {"review": 1.0})]
    assert 측정.top_agreement([후기_올림, 그대로]) == 0.0


def test_실행_결과를_적었다가_다시_읽으면_같은_측정값이_나온다():
    건들 = [_건("GIFT"), _건(None, id_="weight-g-0102")]
    runs = [[_시도(건들[0], {"review": 1.5}), _시도(건들[1], None, 오류="TimeoutError()")]]
    적힌 = json.loads(json.dumps(측정.to_records(runs), ensure_ascii=False))
    다시 = 측정.from_records(적힌, 건들)
    assert 측정.summarize_run(다시[0]) == 측정.summarize_run(runs[0])


def test_리포트에_측정값과_기준별_결과와_어긴_답을_싣는다():
    건들 = [_건(목적) for 목적 in 측정.PURPOSES]
    run = [_시도(건, {"review": 1.5, "personalization": 1, "budget_fit": 1, "price_value": 1}) for 건 in 건들]
    글 = 측정.to_markdown(runs=[run, run], 머리말={"모델": "qwen-plus"}, 제목="Weight 모델 비교: qwen-plus")
    assert 글.startswith("# Weight 모델 비교: qwen-plus\n\n- 모델: qwen-plus\n- 반복: 2번")
    assert "| 판단 기준을 지킨 비율 |" in 글
    assert "| 반복해도 배수가 같았던 건 비율 | 100.0% |" in 글
    assert "| 검색 목적 GIFT | review ↑ | 100.0% | 2 / 2 |" in 글
    assert "| 검색 목적 GIFT | personalization ↓ | 0.0% | 0 / 2 |" in 글
    # DAILY, TRAVEL 은 기준을 어기고 후기를 올렸다. 없음은 이유 없이 후기를 올렸다
    assert "- **weight-g-0101/DAILY** (조건 없음, 가성비 아니오, 기준 SELF) 2번 중 2번" in 글
    # 세 건에서 두 번씩
    assert "| review | 6 | 0 |" in 글
    assert "## 답 예시" in 글 and "- **weight-g-0101/없음**" in 글


def test_실패한_호출은_바꿀_이유가_없는_건을_그대로_둔_것으로_세지_않는다():
    요약 = 측정.summarize_run([
        _시도(_건(None), None, 오류="TimeoutError()"),
        _시도(_건(None, id_="weight-g-0102"), [1.0]),
        _시도(_건(None, id_="weight-g-0103"), {"review": 1.2}),
    ])
    assert 요약["바꿀 이유가 없는 건을 그대로 둔 비율"] == 0.0
    모두_실패 = 측정.summarize_run([_시도(_건(None), None, 오류="TimeoutError()")])
    assert 모두_실패["바꿀 이유가 없는 건을 그대로 둔 비율"] is None
    assert 모두_실패["기준이 없는 항목을 바꾼 비율"] is None


def test_빠진_항목과_틀린_값을_나눠_센다():
    run = [
        _시도(_건("GIFT"), {"review": 1.5, "personalization": 0.7}),
        _시도(_건("GIFT", id_="weight-g-0102"),
              {"review": "높게", "personalization": 0.7, "budget_fit": 1, "price_value": 0.25}),
    ]
    요약 = 측정.summarize_run(run)
    # 바꿀 이유가 없는 항목만 빠져도 형식은 어긴 것이고, 판단 기준은 지킨 것이다
    assert 요약["형식을 지킨 답 비율"] == 0.0
    assert 요약["켜진 항목이 빠진 답 비율"] == 0.5 and 요약["값이 숫자가 아니거나 범위 밖인 답 비율"] == 0.5
    assert 요약["판단 기준을 지킨 비율"] == 0.75
    글 = 측정.to_markdown(runs=[run], 머리말={}, 제목="제목")
    assert 글.index("weight-g-0102/GIFT** 틀린 값: price_value, review") < \
        글.index("weight-g-0101/GIFT** 빠진 항목: budget_fit, price_value")


def test_후보가_하나인_건은_순위를_보는_항목에서_뺀다():
    하나 = _건("GIFT", 후보들=[_후보("p1", 100, 0)], id_="weight-g-0102")
    올림 = {"review": 2.0, "personalization": 0.7, "budget_fit": 1, "price_value": 1}
    그대로 = {**올림, "review": 1.0}
    실행1, 실행2 = ([_시도(_건("GIFT"), 답), _시도(하나, 답)] for 답 in (올림, 그대로))
    # 후보가 둘인 건만 센다. 넣으면 0.5 가 된다
    assert 측정.summarize_run(실행1)["보정 전과 상위 5개가 달라진 비율"] == 1.0
    assert 측정.top_agreement([실행1, 실행2]) == 0.0
    # 배수와 비중은 후보와 관계없이 본다
    assert 측정.answer_agreement([실행1, 실행2]) == 0.0
    assert 측정.top_agreement([[_시도(하나, 올림)], [_시도(하나, 그대로)]]) is None
