"""Compose 평가 도구가 지켜야 할 성질.

모델은 부르지 않는다. 묶음을 읽고, 물은 결과로 리포트를 쓰고, 저장한 결과로 다시 채점하는지를 본다.
묶음을 묻는 실행부(run_model)는 호출 기록을 모으느라 LLM 모듈을 불러온다. 그 테스트는
tests/test_compose_experiment.py 에 있다.
"""
import asyncio
import json
import sys
from dataclasses import dataclass

import pytest

from eval import run_compose_eval as 러너
from eval.compose_metrics import Trial


@dataclass
class _호출:
    """LLM 호출 기록의 대역."""

    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


def _건(id_, split="test", scenario="S2_SEARCH", pids=("p1", "p2")):
    카드들 = [{"product_id": pid, "name": f"상품{pid}", "badges": [],
               "top_items": [{"label": "조건 일치", "score": 93}]} for pid in pids]
    return {
        "id": id_, "split": split, "source": "claude",
        "input": {"from": id_.replace("compose", "scenario"), "scenario": scenario,
                  "query": {"raw": "촉촉한 크림"}, "user_profile": {},
                  "conditions": ["촉촉"], "cards": 카드들},
        "expected": {"evidence": {pid: {"price": 20000, "ingredients": ["판테놀"], "feature_json": {}}
                                  for pid in pids}},
        "check": "property",
    }


@pytest.fixture
def 묶음(tmp_path, monkeypatch):
    """연습용 한 건과 시험용 두 건이 든 묶음 파일."""
    건들 = [_건("compose-g-0001", "dev"), _건("compose-g-0002"), _건("compose-g-0003", pids=("p3",))]
    (tmp_path / "reason_v1.jsonl").write_text(
        "".join(json.dumps(건, ensure_ascii=False) + "\n" for 건 in 건들), encoding="utf-8")
    monkeypatch.setattr(러너, "GOLDEN_DIR", tmp_path)
    return 건들


def test_묶음을_split으로_골라_읽는다(묶음):
    assert [건["id"] for 건 in 러너.read_cases()] == ["compose-g-0001", "compose-g-0002", "compose-g-0003"]
    assert [건["id"] for 건 in 러너.read_cases("test")] == ["compose-g-0002", "compose-g-0003"]
    assert [건["id"] for 건 in 러너.read_cases("dev")] == ["compose-g-0001"]


def _실행(monkeypatch, 인자, 돌린=None):
    """도구를 돌린다. 모델을 부르는 자리는 돌린 것을 그대로 돌려주는 함수로 바꾼다."""
    불린: list = []

    def 돌리기(args, cases):
        불린.append([건["id"] for 건 in cases])
        if 돌린 is None:
            raise AssertionError("모델을 부르면 안 된다")
        return 돌린(cases)

    monkeypatch.setattr(러너, "_돌리기", 돌리기)
    monkeypatch.setattr(러너, "_코드_버전", lambda: "abc1234")
    monkeypatch.setattr(sys, "argv", ["run_compose_eval", *인자])
    러너.main()
    return 불린


def _답하기(cases):
    호출 = _호출(model="claude-haiku-5-5", input_tokens=1000, output_tokens=200, seconds=1.0)
    return [[Trial(건, {카드["product_id"]: "레티놀로 탄력을 챙겨요" for 카드 in 건["input"]["cards"]},
                   seconds=1.0, calls=[호출]) for 건 in cases]]


def test_고른_묶음을_묻고_리포트와_실행_결과를_남긴다(묶음, tmp_path, monkeypatch):
    리포트, 저장 = tmp_path / "b_compose" / "haiku.md", tmp_path / "haiku.json"
    불린 = _실행(monkeypatch, ["--model", "claude-haiku-5-5", "--runs", "1",
                               "--out", str(리포트), "--dump", str(저장)], _답하기)

    # 기본은 시험용이다
    assert 불린 == [["compose-g-0002", "compose-g-0003"]]
    본문 = 리포트.read_text(encoding="utf-8")
    assert 본문.startswith("# Compose 모델 비교: claude-haiku-5-5\n")
    for 줄 in ("- 문제: reason_v1 `test` 2건, 카드 3개", "- 모델: claude-haiku-5-5", "- 부르는 곳: Anthropic API",
               "JSON 응답 프롬프트로만 지킴", "- 응답 제한 시간: 15초 (서비스와 같음)", "- 코드: abc1234", "- 반복: 1번"):
        assert 줄 in 본문, 줄
    assert "다시 채점한 코드" not in 본문
    assert "| 근거에 없는 성분을 쓴 문장 비율 | 100.0% |" in 본문

    적힌 = json.loads(저장.read_text(encoding="utf-8"))
    assert 적힌["코드"] == "abc1234" and 적힌["묶음 버전"] == "v1"
    assert 적힌["모델 후보"]["이름"] == "claude-haiku-5-5"
    assert [줄["id"] for 줄 in 적힌["runs"][0]] == ["compose-g-0002", "compose-g-0003"]


def test_연습용이나_한_건만_골라_물을_수_있다(묶음, monkeypatch, capsys):
    assert _실행(monkeypatch, ["--split", "dev", "--runs", "1"], _답하기) == [["compose-g-0001"]]
    assert _실행(monkeypatch, ["--split", "all", "--only", "compose-g-0003"], _답하기) == [["compose-g-0003"]]
    assert _실행(monkeypatch, ["--split", "all", "--limit", "2"], _답하기) == [["compose-g-0001", "compose-g-0002"]]
    # 모델을 고르지 않으면 호출 기록의 모델 이름으로 제목을 단다
    assert "# Compose 모델 비교: claude-haiku-5-5" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="물을 묶음이 없다"):
        _실행(monkeypatch, ["--only", "compose-g-9999"], _답하기)


def test_저장한_결과로_다시_채점할_때는_모델을_부르지_않는다(묶음, tmp_path, monkeypatch, capsys):
    저장 = tmp_path / "haiku.json"
    _실행(monkeypatch, ["--model", "claude-haiku-5-5", "--dump", str(저장)], _답하기)
    capsys.readouterr()

    monkeypatch.setattr(러너, "_코드_버전", lambda: "def5678")
    monkeypatch.setattr(sys, "argv", ["run_compose_eval", "--load", str(저장)])
    monkeypatch.setattr(러너, "_돌리기", lambda *_: pytest.fail("모델을 부르면 안 된다"))
    러너.main()
    본문 = capsys.readouterr().out

    # 실행한 때의 커밋과 모델 설정을 적고, 다시 채점한 커밋을 따로 적는다
    assert "- 코드: abc1234" in 본문 and "- 다시 채점한 코드: def5678" in 본문
    assert "# Compose 모델 비교: claude-haiku-5-5" in 본문 and "- 부르는 곳: Anthropic API" in 본문
    assert "- 문제: reason_v1 `test` 2건, 카드 3개" in 본문


def test_다른_모델의_결과에_모델_이름을_붙이지_않는다(묶음, tmp_path, monkeypatch):
    저장 = tmp_path / "haiku.json"
    _실행(monkeypatch, ["--model", "claude-haiku-5-5", "--dump", str(저장)], _답하기)

    monkeypatch.setattr(sys, "argv", ["run_compose_eval", "--load", str(저장), "--model", "qwen-plus"])
    with pytest.raises(SystemExit, match="claude-haiku-5-5"):
        러너.main()


@pytest.mark.asyncio
async def test_묶음의_입력을_서비스가_쓰는_함수로_묻는다(묶음, monkeypatch):
    from graph.nodes import compose as 노드

    받은: list = []

    async def ask_reasons(조건, 카드들):
        받은.append((조건, [카드["product_id"] for 카드 in 카드들]))
        return {"p3": "촉촉해요"}

    monkeypatch.setattr(노드, "ask_reasons", ask_reasons)
    assert await 러너.ask_model(묶음[2]) == {"p3": "촉촉해요"}
    assert 받은 == [(["촉촉"], ["p3"])]


def _점수_항목을_넣은_건():
    건 = _건("compose-g-0004", pids=("p1", "p2"))
    건["expected"]["evidence"]["p1"]["breakdown"] = [
        {"key": "budget_fit", "label": "예산 적합", "score": 60.0, "weight": 0.3},
        {"key": "query_fit", "label": "조건 일치", "score": 100.0, "weight": 0.4},
        {"key": "personalization", "label": "내 피부 적합", "score": 93.0, "weight": 0.3},
    ]
    return 건


@pytest.mark.asyncio
async def test_규칙_문장은_서비스가_쓰는_규칙으로_만든다():
    # 점수가 높은 두 항목의 이름을 쓴다. 점수 항목이 없는 상품은 문장이 없다
    assert await 러너.ask_rule(_점수_항목을_넣은_건()) == {"p1": "조건 일치, 내 피부 적합 점수가 높아요", "p2": None}


def test_규칙_문장으로_잰_결과는_기준선으로_적는다(tmp_path, monkeypatch, capsys):
    (tmp_path / "reason_v1.jsonl").write_text(
        json.dumps(_점수_항목을_넣은_건(), ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setattr(러너, "GOLDEN_DIR", tmp_path)

    def 규칙_문장으로_답하기(cases):
        return [[Trial(건, asyncio.run(러너.ask_rule(건))) for 건 in cases]]

    _실행(monkeypatch, ["--rule", "--runs", "1"], 규칙_문장으로_답하기)
    본문 = capsys.readouterr().out

    assert 본문.startswith("# Compose 모델 비교: 규칙 문장 (LLM 없음)\n")
    assert "- 모델: LLM 을 부르지 않음" in 본문 and "- 부르는 곳: LLM 을 부르지 않음" in 본문
    assert "응답 제한 시간" not in 본문
    assert "| 문장이 실제로 쓰인 비율 | 50.0% |" in 본문 and "| 문장이 오지 않은 카드 비율 | 50.0% |" in 본문
    assert "| 추천 1,000건당 비용(달러) | 0.000 |" in 본문
    assert "평가 1번(1건을 1번), LLM 호출 0번이다. LLM 을 부르지 않아 호출 실패와 답의 양식은 해당하지 않는다." in 본문
    assert "“조건 일치, 내 피부 적합 점수가 높아요”" in 본문


def test_규칙_문장으로_잴_때는_모델을_함께_고를_수_없다(묶음, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_compose_eval", "--rule", "--model", "qwen-plus"])
    with pytest.raises(SystemExit):
        러너.main()
