"""Weight 평가 묶음을 만드는 도구가 지켜야 할 성질.

실제 경로는 키와 DB 가 있어야 돌므로 여기서는 돌리지 않는다. 물으려던 입력과 채점한 후보를
받아 적는 일과, 문제와 돌린 상태로 묶음 한 건을 만드는 일만 본다.
"""
import json
import sys

import pytest

from contracts.query_spec import QuerySpec, RequestType
from contracts.score import ScoreContext
from eval import make_weight_cases as 도구
from eval import run_scenario_eval as 러너
from eval import validate
from services import scoring

_가중치 = {"budget_fit": 0.25, "personalization": 0.25, "price_value": 0.25, "review": 0.0}


def _문제(id_, scenario="S2_SEARCH", split="test", **입력):
    return {
        "id": id_, "split": split, "source": "claude", "tags": ["plain"],
        "input": {"persona_id": "persona-0001", "scenario": scenario, **입력},
        "expected": {"non_empty": ["items"]}, "check": "property",
    }


def _후보(pid, 예산=80.0, 피부=50.0):
    return {"product_id": pid, "similarity": 0.5, "rated": True,
            "scores": {"budget_fit": 예산, "personalization": 피부}}


def _입력(*후보들, 가중치=None, 조건=("촉촉",), 가성비=False, 목적=None, 기준="SELF", job="j1"):
    return {"job_id": job, "weights": dict(가중치 or _가중치), "conditions": list(조건), "value_seeking": 가성비,
            "search_purpose": 목적, "target": 기준, "products": list(후보들) or [_후보("p1")]}


def _상태():
    return {"job_id": "j1", "result": {"query": {"raw": "촉촉한 토너", "conditions": ["촉촉"]}, "items": []}}


def _맥락(**스펙):
    return ScoreContext(
        job_id="j1", user_id="u1", user_profile={"search_purpose": "GIFT"},
        query_spec=QuerySpec(request_type=RequestType.SEARCH, conditions=["촉촉"], **스펙),
    )


def _항목(점수표: dict):
    async def 항목(products, ctx):
        return {p["product_id"]: 점수표.get(p["product_id"]) for p in products}
    return 항목


def test_묶음_번호는_원래_문제의_번호를_따른다():
    assert 도구.case_id("scenario-g-0004") == "weight-g-0004"


def test_채점을_거치는_질문_경로의_문제만_고른다():
    기록 = [_문제(f"scenario-g-000{i}", 시나리오) for i, 시나리오 in enumerate(
        ["S2_SEARCH", "HOME_ENV", "S7_REFINE", "S6_BUNDLE", "S1_EVALUATE", "HOME_ROUTINE"], 1)]
    assert [rec["input"]["scenario"] for rec in 도구.select(기록)] == \
        ["S2_SEARCH", "S7_REFINE", "S1_EVALUATE"]


@pytest.mark.asyncio
async def test_보정을_묻지_않고_입력과_채점한_후보를_받아_적고_끝나면_되돌린다(monkeypatch):
    monkeypatch.setattr(scoring, "load_scorers", lambda *a, **k: {
        "budget_fit": _항목({"p1": 100, "p2": 0}), "personalization": _항목({"p1": 0, "p2": 60}),
        "review": _항목({}),
    })
    # 받아 적기가 듣지 않아 실제 호출로 넘어가면 LLM 모듈을 불러오다 실패하게 둔다
    monkeypatch.setitem(sys.modules, "services.llm", None)
    원래 = (scoring._llm_배수, scoring.score_products)
    상품들 = [{"product_id": "p1", "category": "toner", "price": 10000, "similarity": 0.9},
            {"product_id": "p2", "category": "toner", "price": 20000, "similarity": 0.3,
             "average_score": 4.5}]

    with 도구.capture_weights() as 받은:
        보정 = await scoring.score_products(상품들, _맥락(value_seeking=True), _가중치, lite=False)
        # 간단 채점은 보정을 묻지 않아 받아 적지 않는다
        await scoring.score_products(상품들, _맥락(), _가중치, lite=True)

    assert (scoring._llm_배수, scoring.score_products) == 원래
    assert len(받은) == 1
    # 보정하지 않은 가중치로 채점했다. 예산 0.25, 피부 0.25 가 반씩 섞인다
    assert [r["total"] for r in 보정] == [50, 30]
    입력 = 받은[0]
    assert 입력["job_id"] == "j1"
    assert 입력["weights"]["budget_fit"] == 0.25 and 입력["weights"]["value_signal"] == 0.0
    assert (입력["conditions"], 입력["value_seeking"], 입력["search_purpose"], 입력["target"]) == \
        (["촉촉"], True, "GIFT", "SELF")
    assert 입력["products"] == [
        {"product_id": "p1", "similarity": 0.9, "rated": False,
         "scores": {"budget_fit": 100, "personalization": 0}},
        {"product_id": "p2", "similarity": 0.3, "rated": True,
         "scores": {"budget_fit": 0, "personalization": 60}},
    ]


def test_문제와_돌린_상태로_묶음_한_건을_만든다():
    건 = 도구.build_case(_문제("scenario-g-0004"), _입력(_후보("p1"), _후보("p2")), _상태())
    assert (건["id"], 건["split"], 건["source"], 건["tags"]) == ("weight-g-0004", "test", "claude", ["plain"])
    assert 건["input"] == {
        "from": "scenario-g-0004", "scenario": "S2_SEARCH",
        "query": {"raw": "촉촉한 토너", "conditions": ["촉촉"]}, "target": "SELF",
        "weights": _가중치, "conditions": ["촉촉"], "value_seeking": False, "search_purpose": None,
    }
    assert 건["expected"] == {"products": [_후보("p1"), _후보("p2")]}
    assert 건["check"] == "property"
    assert validate._레코드_검사(건, "weight-g", True) == []
    json.dumps(건, ensure_ascii=False)


def test_조건_수정_문제는_이전_검색의_질문도_적는다():
    rec = _문제("scenario-g-0081", "S7_REFINE", parent={"raw_query": "4만원 이하 쿠션"})
    assert 도구.build_case(rec, _입력(), _상태())["input"]["parent_query"] == "4만원 이하 쿠션"
    assert "parent_query" not in 도구.build_case(_문제("scenario-g-0004"), _입력(), _상태())["input"]


@pytest.mark.asyncio
async def test_문제마다_한_건씩_만들고_보정할_항목이_없거나_터진_문제는_따로_남긴다():
    꺼짐 = {키: 0.0 for 키 in _가중치}
    돌린 = {
        "scenario-g-0001": ([_입력()], _상태()),
        "scenario-g-0002": ([_입력(가중치=꺼짐)], _상태()),
        "scenario-g-0003": ([], _상태()),
    }

    async def 한_건(rec):
        if rec["id"] == "scenario-g-0004":
            raise RuntimeError("DB 끊김")
        return 돌린[rec["id"]]

    만든 = await 도구.make([_문제(f"scenario-g-000{i}") for i in (1, 2, 3, 4)], 한_건)
    assert [건["id"] for 건 in 만든["cases"]] == ["weight-g-0001"]
    assert 만든["skipped"] == ["scenario-g-0002", "scenario-g-0003"]
    assert 만든["errors"] == [{"id": "scenario-g-0004", "error": "RuntimeError('DB 끊김')"}]


@pytest.mark.asyncio
async def test_조건_수정은_이전_검색이_아니라_이번_채점의_입력을_쓴다():
    이전 = _입력(_후보("p1"), 조건=("쿠션",), job="j1-parent")
    이번 = _입력(_후보("p2"), 조건=("쿠션", "더 저렴하게"))
    # 채점 결과가 붙지 않은 입력은 채점이 끝나지 않은 것이라 고르지 않는다
    끝나지_않음 = {**_입력(조건=("다른",)), "products": None}
    rec = _문제("scenario-g-0081", "S7_REFINE", parent={"raw_query": "4만원 이하 쿠션"})

    async def 한_건(rec):
        return [이전, 이번, 끝나지_않음], _상태()

    건 = (await 도구.make([rec], 한_건))["cases"][0]
    assert 건["input"]["conditions"] == ["쿠션", "더 저렴하게"]
    assert [후보["product_id"] for 후보 in 건["expected"]["products"]] == ["p2"]


@pytest.mark.asyncio
async def test_이번_검색이_채점하지_않았으면_이전_검색의_입력을_쓰지_않는다():
    async def 한_건(rec):
        return [_입력(_후보("p1"), 조건=("쿠션",), job="j1-parent")], _상태()

    만든 = await 도구.make([_문제("scenario-g-0081", "S7_REFINE")], 한_건)
    assert 만든["cases"] == [] and 만든["skipped"] == ["scenario-g-0081"]


def _묶음_건(번호, split, 조건=("촉촉",), 가중치=None, 후보="p1"):
    return 도구.build_case(_문제(f"scenario-g-{번호:04d}", split=split),
                           _입력(_후보(후보), 조건=조건, 가중치=가중치), _상태())


def test_모델_입력이_같은_건끼리_모은다():
    묶음 = [
        _묶음_건(1, "dev"), _묶음_건(2, "dev", 후보="p2"),            # 후보가 달라도 모델 입력은 같다
        _묶음_건(3, "dev", 가중치={**_가중치, "review": 0.4}),
        # 꺼진 항목은 모델에 보내지 않으므로, 꺼진 항목만 다르면 입력이 같다
        _묶음_건(4, "test", 가중치={**_가중치, "review": 0.4, "popularity": 0.0}),
        _묶음_건(5, "test", 조건=("촉촉", "크림")),
    ]
    assert [[건["id"] for 건 in 건들] for 건들 in 도구.same_inputs(묶음)] == [
        ["weight-g-0001", "weight-g-0002"], ["weight-g-0003", "weight-g-0004"]]
    assert 도구.same_input_lines(묶음) == [
        "모델 입력(가중치, 조건, 가성비 요청)이 같은 건: 2묶음, 그중 시험용과 연습용에 걸친 것 1묶음",
        "  시험용과 연습용: weight-g-0003(dev), weight-g-0004(test)",
        "  같은 split: weight-g-0001(dev), weight-g-0002(dev)",
    ]


def _실행(monkeypatch, 기록, 한_건, *인자):
    monkeypatch.setattr(러너, "read_golden", lambda split, only: (기록, ["s2_search_v1.jsonl"]))
    monkeypatch.setattr(도구, "_한_건_실제", 한_건)
    monkeypatch.setattr(sys, "argv", ["make_weight_cases", *인자])
    도구.main()


def test_만든_묶음을_한_줄에_한_건씩_저장한다(tmp_path, monkeypatch, capsys):
    async def 한_건(rec):
        return [_입력()], _상태()

    파일 = tmp_path / "weight" / "adjust_v1.jsonl"
    기록 = [_문제("scenario-g-0001"), _문제("scenario-g-0002", "HOME_ENV"), _문제("scenario-g-0003")]
    _실행(monkeypatch, 기록, 한_건, "--out", str(파일))

    줄들 = 파일.read_text(encoding="utf-8").splitlines()
    assert [json.loads(줄)["id"] for 줄 in 줄들] == ["weight-g-0001", "weight-g-0003"]
    assert "  같은 split: weight-g-0001(test), weight-g-0003(test)" in capsys.readouterr().err


def test_이미_있는_파일은_덮어쓰지_않는다(tmp_path, monkeypatch):
    async def 한_건(rec):
        raise AssertionError("돌리기 전에 멈춰야 한다")

    파일 = tmp_path / "adjust_v1.jsonl"
    파일.write_text("이전 내용\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="덮어쓰지 않는다"):
        _실행(monkeypatch, [_문제("scenario-g-0001")], 한_건, "--out", str(파일))
    assert 파일.read_text(encoding="utf-8") == "이전 내용\n"


def test_터진_문제가_있으면_만든_것은_저장하고_실패로_끝낸다(tmp_path, monkeypatch):
    async def 한_건(rec):
        if rec["id"] == "scenario-g-0002":
            raise RuntimeError("DB 끊김")
        return [_입력()], _상태()

    파일 = tmp_path / "adjust_v1.jsonl"
    with pytest.raises(SystemExit) as 끝:
        _실행(monkeypatch, [_문제("scenario-g-0001"), _문제("scenario-g-0002")], 한_건, "--out", str(파일))
    assert 끝.value.code == 1
    assert [json.loads(줄)["id"] for 줄 in 파일.read_text(encoding="utf-8").splitlines()] == ["weight-g-0001"]


def test_만든_묶음에서_입력이_같은_건을_찾을_때는_묶음을_만들지_않는다(tmp_path, monkeypatch, capsys):
    async def 한_건(rec):
        raise AssertionError("묶음을 만들지 않아야 한다")

    파일 = tmp_path / "adjust_v1.jsonl"
    파일.write_text(도구._줄들([_묶음_건(18, "dev"), _묶음_건(41, "test")]), encoding="utf-8")
    _실행(monkeypatch, [_문제("scenario-g-0001")], 한_건, "--check", str(파일))
    assert capsys.readouterr().out.splitlines() == [
        "모델 입력(가중치, 조건, 가성비 요청)이 같은 건: 1묶음, 그중 시험용과 연습용에 걸친 것 1묶음",
        "  시험용과 연습용: weight-g-0018(dev), weight-g-0041(test)",
    ]
