"""Compose 평가 묶음을 만드는 도구가 지켜야 할 성질.

실제 경로는 키와 DB 가 있어야 돌므로 여기서는 돌리지 않는다. 물으려던 입력을 받아 적는 일과,
문제와 돌린 상태로 묶음 한 건을 만드는 일만 본다.
"""
import json
import sys
import types

import pytest

from eval import make_compose_cases as 도구
from eval import run_scenario_eval as 러너
from eval import validate
from graph.nodes import compose as 노드

_점수_항목 = [{"key": "personalization", "label": "내 피부 적합", "score": 93.0, "weight": 1.0}]


def _문제(id_, scenario="S2_SEARCH", split="test", **입력):
    return {
        "id": id_, "split": split, "source": "claude", "tags": ["plain"],
        "input": {"persona_id": "persona-0001", "scenario": scenario, **입력},
        "expected": {"non_empty": ["items"]}, "check": "property",
    }


def _카드(pid):
    """LLM 에 보내는 카드."""
    return {"product_id": pid, "name": f"상품{pid}",
            "top_items": [{"label": "내 피부 적합", "score": 93}], "badges": []}


def _상품_정보(pid):
    return {"name": f"상품{pid}", "brand": "브랜드", "category": "skincare", "image_url": "http://img",
            "price": 20000, "original_price": 25000, "lowest_price": 20000,
            "average_score": 4.6, "review_count": 120,
            "feature_json": {"key_ingredient": ["판테놀"]}, "ingredients": ["판테놀"]}


def _상태(*pids):
    """경로를 다 돈 상태. 결과 카드는 pids 순서다. 카드에 실리지 않은 상품의 정보도 들어 있다."""
    return {
        "result": {
            "query": {"raw": "촉촉한 토너", "conditions": ["촉촉"], "budgetMax": 30000},
            "items": [{"productId": pid, "name": f"상품{pid}", "brand": "브랜드", "price": 20000,
                       "totalScore": 85, "breakdown": _점수_항목, "badges": []} for pid in pids],
        },
        "product_meta": {pid: _상품_정보(pid) for pid in (*pids, "후보로만_남은_상품")},
        "user_profile": {"skin_type": "DRY", "skin_concerns": ["건조"]},
    }


def test_묶음_번호는_원래_문제의_번호를_따른다():
    assert 도구.case_id("scenario-g-0004") == "compose-g-0004"


def test_이유_문장을_쓰는_질문_경로의_문제만_고른다():
    기록 = [_문제(f"scenario-g-000{i}", 시나리오) for i, 시나리오 in enumerate(
        ["S2_SEARCH", "HOME_ENV", "S7_REFINE", "S6_BUNDLE", "S1_EVALUATE", "HOME_ROUTINE"], 1)]
    assert [rec["input"]["scenario"] for rec in 도구.select(기록)] == \
        ["S2_SEARCH", "S7_REFINE", "S1_EVALUATE"]


@pytest.mark.asyncio
async def test_물으려던_입력을_받아_적고_끝나면_원래_함수로_되돌린다():
    원래 = 노드.ask_reasons
    카드들 = [_카드("p1")]
    with 도구.capture_asks() as 받은:
        assert await 노드.ask_reasons(["촉촉"], 카드들) == {}
        # 받아 적은 뒤에 카드가 바뀌어도 적어 둔 값은 그대로다
        카드들[0]["name"] = "바뀐 이름"
    assert 받은 == [(["촉촉"], [_카드("p1")])]
    assert 노드.ask_reasons is 원래


@pytest.mark.asyncio
async def test_결과를_조립하는_동안_LLM을_부르지_않고_입력만_받아_적는다(monkeypatch):
    모듈 = types.SimpleNamespace(get_trending_product_ids=lambda: set())
    import db
    monkeypatch.setitem(sys.modules, "db.trend_reader", 모듈)
    monkeypatch.setattr(db, "trend_reader", 모듈, raising=False)
    # 받아 적기가 듣지 않아 실제 호출로 넘어가면 LLM 모듈을 불러오다 실패하게 둔다
    monkeypatch.setitem(sys.modules, "services.llm", None)

    상태 = {
        "scenario": "S2_SEARCH", "job_id": "j1", "user_id": "u1", "raw_query": "촉촉한 토너",
        "query_spec": {"request_type": "SEARCH", "category": "skincare", "conditions": ["촉촉"]},
        "scored": [{"product_id": "p1", "total": 85, "breakdown": _점수_항목}],
        "product_meta": {"p1": _상품_정보("p1")},
        "trace": ["retrieve", "inventory", "prefilter", "score"],
    }
    with 도구.capture_asks() as 받은:
        결과 = (await 노드.compose(상태))["result"]
    assert 받은 == [(["촉촉"], [_카드("p1")])]
    assert 결과["items"][0]["reason"] == "내 피부 적합 점수가 높아요"


def test_문제와_돌린_상태로_묶음_한_건을_만든다():
    건 = 도구.build_case(_문제("scenario-g-0004", raw_query="촉촉한 토너"),
                         ["촉촉"], [_카드("p1")], _상태("p1", "p2"))
    assert (건["id"], 건["split"], 건["source"], 건["tags"]) == ("compose-g-0004", "test", "claude", ["plain"])
    assert 건["input"] == {
        "from": "scenario-g-0004", "scenario": "S2_SEARCH",
        "query": {"raw": "촉촉한 토너", "conditions": ["촉촉"], "budgetMax": 30000},
        "user_profile": {"skin_type": "DRY", "skin_concerns": ["건조"]},
        "conditions": ["촉촉"], "cards": [_카드("p1")],
    }
    # 근거는 LLM 에 보낸 카드의 상품만 담는다. 카드에 이미 있는 이름과, 사진 주소는 담지 않는다
    assert 건["expected"]["evidence"] == {"p1": {
        "brand": "브랜드", "category": "skincare",
        "price": 20000, "original_price": 25000, "lowest_price": 20000,
        "average_score": 4.6, "review_count": 120,
        "feature_json": {"key_ingredient": ["판테놀"]}, "ingredients": ["판테놀"],
        "breakdown": _점수_항목,
    }}
    assert 건["check"] == "property"
    assert validate._레코드_검사(건, "compose-g", True) == []
    json.dumps(건, ensure_ascii=False)


def test_조건_수정_문제는_이전_검색의_질문도_적는다():
    rec = _문제("scenario-g-0081", "S7_REFINE", raw_query="더 저렴한 제품으로",
                parent={"raw_query": "4만원 이하 쿠션", "query_spec": {"category": "base"}})
    assert 도구.build_case(rec, [], [_카드("p1")], _상태("p1"))["input"]["parent_query"] == "4만원 이하 쿠션"
    assert "parent_query" not in 도구.build_case(_문제("scenario-g-0004"), [], [_카드("p1")], _상태("p1"))["input"]


@pytest.mark.asyncio
async def test_문제마다_한_건씩_만들고_카드가_없거나_터진_문제는_따로_남긴다():
    돌린 = {
        "scenario-g-0001": ([(["촉촉"], [_카드("p1")])], _상태("p1")),
        "scenario-g-0002": ([], _상태()),
    }

    async def 한_건(rec):
        if rec["id"] == "scenario-g-0003":
            raise RuntimeError("DB 끊김")
        return 돌린[rec["id"]]

    만든 = await 도구.make([_문제(f"scenario-g-000{i}") for i in (1, 2, 3)], 한_건)
    assert [건["id"] for 건 in 만든["cases"]] == ["compose-g-0001"]
    assert 만든["skipped"] == ["scenario-g-0002"]
    assert 만든["errors"] == [{"id": "scenario-g-0003", "error": "RuntimeError('DB 끊김')"}]


@pytest.mark.asyncio
async def test_조건_수정은_이전_검색이_아니라_이번_결과의_입력을_쓴다():
    이전 = (["쿠션"], [_카드("p1"), _카드("p2")])
    이번 = (["쿠션", "더 저렴하게"], [_카드("p2"), _카드("p3")])
    rec = _문제("scenario-g-0081", "S7_REFINE", parent={"raw_query": "4만원 이하 쿠션"})

    async def 한_건(rec):
        return [이전, 이번], _상태("p2", "p3")

    건 = (await 도구.make([rec], 한_건))["cases"][0]
    assert 건["input"]["conditions"] == ["쿠션", "더 저렴하게"]
    assert [카드["product_id"] for 카드 in 건["input"]["cards"]] == ["p2", "p3"]

    # 이번 결과에 이유를 맡길 카드가 없으면 이전 검색의 입력을 대신 쓰지 않는다
    async def 이번에는_묻지_않음(rec):
        return [이전], _상태()

    만든 = await 도구.make([rec], 이번에는_묻지_않음)
    assert 만든["cases"] == [] and 만든["skipped"] == ["scenario-g-0081"]


def _묶음_건(번호, split, 조건=("촉촉",), pid="p1", 점수=93, 피부="DRY"):
    카드 = {**_카드(pid), "top_items": [{"label": "내 피부 적합", "score": 점수}]}
    상태 = {**_상태(pid), "user_profile": {"skin_type": 피부}}
    return 도구.build_case(_문제(f"scenario-g-{번호:04d}", split=split), list(조건), [카드], 상태)


def test_모델_입력이_같은_건끼리_모은다():
    묶음 = [
        _묶음_건(1, "dev", pid="p2"), _묶음_건(2, "dev", pid="p2"),
        # 사용자가 달라도 조건과 카드가 같으면 모델은 같은 입력을 받는다
        _묶음_건(3, "dev"), _묶음_건(4, "test", 피부="OILY"),
        _묶음_건(5, "dev", 점수=88),                  # 카드의 점수가 다르다
        _묶음_건(6, "test", 조건=("촉촉", "크림")),    # 조건이 다르다
    ]
    assert [[건["id"] for 건 in 건들] for 건들 in 도구.same_inputs(묶음)] == [
        ["compose-g-0001", "compose-g-0002"], ["compose-g-0003", "compose-g-0004"]]
    # 시험용과 연습용에 걸친 것을 먼저 적는다
    assert 도구.same_input_lines(묶음) == [
        "모델 입력(조건, 카드)이 같은 건: 2묶음, 그중 시험용과 연습용에 걸친 것 1묶음",
        "  시험용과 연습용: compose-g-0003(dev), compose-g-0004(test)",
        "  같은 split: compose-g-0001(dev), compose-g-0002(dev)",
    ]
    assert 도구.same_input_lines(묶음[4:]) == ["모델 입력(조건, 카드)이 같은 건: 0묶음, 그중 시험용과 연습용에 걸친 것 0묶음"]


def _실행(monkeypatch, 기록, 한_건, *인자):
    monkeypatch.setattr(러너, "read_golden", lambda split, only: (기록, ["s2_search_v1.jsonl"]))
    monkeypatch.setattr(도구, "_한_건_실제", 한_건)
    monkeypatch.setattr(sys, "argv", ["make_compose_cases", *인자])
    도구.main()


def test_만든_묶음을_한_줄에_한_건씩_저장한다(tmp_path, monkeypatch, capsys):
    async def 한_건(rec):
        return [(["촉촉"], [_카드("p1")])], _상태("p1")

    파일 = tmp_path / "compose" / "reason_v1.jsonl"
    기록 = [_문제("scenario-g-0001"), _문제("scenario-g-0002", "HOME_ENV"), _문제("scenario-g-0003")]
    _실행(monkeypatch, 기록, 한_건, "--out", str(파일))

    줄들 = 파일.read_text(encoding="utf-8").splitlines()
    assert [json.loads(줄)["id"] for 줄 in 줄들] == ["compose-g-0001", "compose-g-0003"]
    assert "촉촉" in 줄들[0]
    # 두 건의 입력이 같다. 만들고 나면 알린다
    assert "  같은 split: compose-g-0001(test), compose-g-0003(test)" in capsys.readouterr().err


def test_이미_있는_파일은_덮어쓰지_않는다(tmp_path, monkeypatch):
    async def 한_건(rec):
        raise AssertionError("돌리기 전에 멈춰야 한다")

    파일 = tmp_path / "reason_v1.jsonl"
    파일.write_text("이전 내용\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="덮어쓰지 않는다"):
        _실행(monkeypatch, [_문제("scenario-g-0001")], 한_건, "--out", str(파일))
    assert 파일.read_text(encoding="utf-8") == "이전 내용\n"


def test_터진_문제가_있으면_만든_것은_저장하고_실패로_끝낸다(tmp_path, monkeypatch):
    async def 한_건(rec):
        if rec["id"] == "scenario-g-0002":
            raise RuntimeError("DB 끊김")
        return [(["촉촉"], [_카드("p1")])], _상태("p1")

    파일 = tmp_path / "reason_v1.jsonl"
    with pytest.raises(SystemExit) as 끝:
        _실행(monkeypatch, [_문제("scenario-g-0001"), _문제("scenario-g-0002")], 한_건, "--out", str(파일))
    assert 끝.value.code == 1
    assert [json.loads(줄)["id"] for 줄 in 파일.read_text(encoding="utf-8").splitlines()] == ["compose-g-0001"]


def test_만든_묶음에서_입력이_같은_건을_찾을_때는_묶음을_만들지_않는다(tmp_path, monkeypatch, capsys):
    async def 한_건(rec):
        raise AssertionError("묶음을 만들지 않아야 한다")

    파일 = tmp_path / "reason_v1.jsonl"
    파일.write_text(도구._줄들([_묶음_건(18, "dev"), _묶음_건(41, "test")]), encoding="utf-8")
    _실행(monkeypatch, [_문제("scenario-g-0001")], 한_건, "--check", str(파일))
    assert capsys.readouterr().out.splitlines() == [
        "모델 입력(조건, 카드)이 같은 건: 1묶음, 그중 시험용과 연습용에 걸친 것 1묶음",
        "  시험용과 연습용: compose-g-0018(dev), compose-g-0041(test)",
    ]
