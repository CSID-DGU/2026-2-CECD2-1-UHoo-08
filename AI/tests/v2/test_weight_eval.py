"""Weight 평가 도구가 지켜야 할 성질.

모델은 부르지 않는다. 묶음을 읽고, 물은 결과로 리포트를 쓰고, 저장한 결과로 다시 채점하는지를 본다.
묶음을 묻는 실행부(run_model)는 호출 기록을 모으느라 LLM 모듈을 불러온다. 그 테스트는
tests/test_weight_experiment.py 에 있다.
"""
import json
import sys
from dataclasses import dataclass

import pytest

from eval import run_weight_eval as 러너
from eval.weight_metrics import Trial

_가중치 = {"budget_fit": 0.25, "personalization": 0.25, "price_value": 0.25, "review": 0.25, "popularity": 0.0}


@dataclass
class _호출:
    """LLM 호출 기록의 대역."""

    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


def _입력(id_, split="test", 후기=False):
    return {
        "id": id_, "split": split, "source": "claude", "tags": ["written"],
        "input": {"base": "weight-g-0001", "target": "SELF", "weights": _가중치,
                  "conditions": ["후기 좋은"] if 후기 else ["촉촉"], "value_seeking": False, "prior": None},
        "expected": {"review_request": 후기}, "check": "property",
    }


_후보_건 = {"id": "weight-g-0001", "split": "dev", "source": "claude", "tags": [],
            "input": {}, "check": "property",
            "expected": {"products": [
                {"product_id": "p1", "similarity": 0.5, "rated": True, "scores": {"budget_fit": 100, "review": 0}},
                {"product_id": "p2", "similarity": 0.4, "rated": True, "scores": {"budget_fit": 0, "review": 90}},
            ]}}


@pytest.fixture
def 묶음(tmp_path, monkeypatch):
    """연습용 입력 한 건과 시험용 입력 두 건, 후보 목록 한 건."""
    입력 = [_입력("weight-g-0101", "dev"), _입력("weight-g-0102"), _입력("weight-g-0103", 후기=True)]
    (tmp_path / "inputs_v1.jsonl").write_text(
        "".join(json.dumps(건, ensure_ascii=False) + "\n" for 건 in 입력), encoding="utf-8")
    (tmp_path / "adjust_v1.jsonl").write_text(json.dumps(_후보_건, ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setattr(러너, "GOLDEN_DIR", tmp_path)
    return 입력


def _입력_id들(cases):
    return list(dict.fromkeys(건["input_id"] for 건 in cases))


def test_입력마다_검색_목적을_끼워_split으로_골라_읽는다(묶음):
    건들 = 러너.read_cases("test")
    assert _입력_id들(건들) == ["weight-g-0102", "weight-g-0103"]
    assert len(건들) == 10
    assert 건들[0]["products"][0]["product_id"] == "p1"
    assert _입력_id들(러너.read_cases("dev")) == ["weight-g-0101"]
    assert len(러너.read_cases()) == 15


def _실행(monkeypatch, 인자, 돌린=None):
    """도구를 돌린다. 모델을 부르는 자리는 돌린 것을 그대로 돌려주는 함수로 바꾼다."""
    불린: list = []

    def 돌리기(args, cases):
        불린.append(_입력_id들(cases))
        if 돌린 is None:
            raise AssertionError("모델을 부르면 안 된다")
        return 돌린(cases)

    monkeypatch.setattr(러너, "_돌리기", 돌리기)
    monkeypatch.setattr(러너, "_코드_버전", lambda: "abc1234")
    monkeypatch.setattr(sys, "argv", ["run_weight_eval", *인자])
    러너.main()
    return 불린


def _답하기(cases):
    호출 = _호출(model="claude-haiku-5-5", input_tokens=600, output_tokens=40, seconds=1.0)
    return [[Trial(건, {"review": 1.5, "personalization": 1.0, "budget_fit": 1.0, "price_value": 1.0},
                   seconds=1.0, calls=[호출]) for 건 in cases]]


def test_고른_묶음을_묻고_리포트와_실행_결과를_남긴다(묶음, tmp_path, monkeypatch):
    리포트, 저장 = tmp_path / "b_weight" / "haiku.md", tmp_path / "runs" / "haiku.json"
    불린 = _실행(monkeypatch, ["--model", "claude-haiku-5-5", "--runs", "1",
                               "--out", str(리포트), "--dump", str(저장)], _답하기)

    # 기본은 시험용이다
    assert 불린 == [["weight-g-0102", "weight-g-0103"]]
    본문 = 리포트.read_text(encoding="utf-8")
    assert 본문.startswith("# Weight 모델 비교: claude-haiku-5-5\n")
    for 줄 in ("- 문제: inputs_v1 `test` 입력 2건 × 검색 목적 = 10건", "- 모델: claude-haiku-5-5",
               "- 부르는 곳: Anthropic API", "JSON 응답 프롬프트로만 지킴",
               "- 응답 제한 시간: 10초 (서비스와 같음)", "- 코드: abc1234", "- 반복: 1번"):
        assert 줄 in 본문, 줄
    assert "다시 채점한 코드" not in 본문
    assert "| 후기를 찾는 조건 | review ↑ | 100.0% | 5 / 5 |" in 본문

    적힌 = json.loads(저장.read_text(encoding="utf-8"))
    assert 적힌["코드"] == "abc1234" and 적힌["묶음 버전"] == "v1"
    assert 적힌["모델 후보"]["이름"] == "claude-haiku-5-5"
    assert 적힌["runs"][0][0]["id"] == "weight-g-0102/없음"


def test_연습용이나_입력_하나만_골라_물을_수_있다(묶음, monkeypatch, capsys):
    assert _실행(monkeypatch, ["--split", "dev", "--runs", "1"], _답하기) == [["weight-g-0101"]]
    assert _실행(monkeypatch, ["--split", "all", "--only", "weight-g-0103"], _답하기) == [["weight-g-0103"]]
    assert _실행(monkeypatch, ["--split", "all", "--limit", "2"], _답하기) == [["weight-g-0101", "weight-g-0102"]]
    # 모델을 고르지 않으면 호출 기록의 모델 이름으로 제목을 단다
    assert "# Weight 모델 비교: claude-haiku-5-5" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="물을 묶음이 없다"):
        _실행(monkeypatch, ["--only", "weight-g-9999"], _답하기)


@pytest.mark.parametrize("값", ["0", "-1"])
def test_입력_수_제한이_1보다_작으면_모델을_부르기_전에_끝낸다(묶음, monkeypatch, capsys, 값):
    with pytest.raises(SystemExit) as 끝:
        _실행(monkeypatch, ["--limit", 값])
    assert 끝.value.code == 2
    assert "--limit 은 1 이상이어야 한다" in capsys.readouterr().err


def test_저장한_결과로_다시_채점할_때는_모델을_부르지_않는다(묶음, tmp_path, monkeypatch, capsys):
    저장 = tmp_path / "haiku.json"
    _실행(monkeypatch, ["--model", "claude-haiku-5-5", "--dump", str(저장)], _답하기)
    capsys.readouterr()

    monkeypatch.setattr(러너, "_코드_버전", lambda: "def5678")
    monkeypatch.setattr(sys, "argv", ["run_weight_eval", "--load", str(저장)])
    monkeypatch.setattr(러너, "_돌리기", lambda *_: pytest.fail("모델을 부르면 안 된다"))
    러너.main()
    본문 = capsys.readouterr().out

    # 실행한 때의 커밋과 모델 설정을 적고, 다시 채점한 커밋을 따로 적는다
    assert "- 코드: abc1234" in 본문 and "- 다시 채점한 코드: def5678" in 본문
    assert "# Weight 모델 비교: claude-haiku-5-5" in 본문 and "- 부르는 곳: Anthropic API" in 본문
    assert "- 문제: inputs_v1 `test` 입력 2건 × 검색 목적 = 10건" in 본문


def test_다른_모델의_결과에_모델_이름을_붙이지_않는다(묶음, tmp_path, monkeypatch):
    저장 = tmp_path / "haiku.json"
    _실행(monkeypatch, ["--model", "claude-haiku-5-5", "--dump", str(저장)], _답하기)

    monkeypatch.setattr(sys, "argv", ["run_weight_eval", "--load", str(저장), "--model", "qwen-plus"])
    with pytest.raises(SystemExit, match="claude-haiku-5-5"):
        러너.main()


@pytest.mark.asyncio
async def test_건의_입력을_서비스가_쓰는_함수로_묻는다(묶음, monkeypatch):
    from services import scoring

    받은: list = []

    async def ask_multipliers(가중치, 목적, 조건, 가성비):
        받은.append((가중치, 목적, 조건, 가성비))
        return {"review": 1.5}

    monkeypatch.setattr(scoring, "ask_multipliers", ask_multipliers)
    건 = 러너.read_cases("test")[2]
    assert await 러너.ask_model(건) == {"review": 1.5}
    assert 받은 == [(_가중치, "GIFT", ["촉촉"], False)]


@pytest.mark.asyncio
async def test_서비스의_보정도_같은_함수로_묻는다(monkeypatch):
    """평가가 묻는 함수와 서비스가 묻는 함수가 같아야 프롬프트와 제한 시간이 같다."""
    from contracts.query_spec import QuerySpec, RequestType
    from contracts.score import ScoreContext
    from services import scoring

    받은: list = []

    async def ask_multipliers(가중치, 목적, 조건, 가성비):
        받은.append((목적, 조건, 가성비))
        return {"review": 1.5, "budget_fit": 9}

    monkeypatch.setattr(scoring, "ask_multipliers", ask_multipliers)
    ctx = ScoreContext(job_id="j1", user_id="u1", user_profile={"search_purpose": "GIFT"},
                       query_spec=QuerySpec(request_type=RequestType.SEARCH, conditions=["촉촉"]))
    배수 = await scoring._llm_배수({"review": 0.25, "budget_fit": 0.25, "popularity": 0.0}, ctx)
    assert 받은 == [("GIFT", ["촉촉"], False)]
    # 범위 밖 배수는 1.0 이 된다
    assert 배수 == {"review": 1.5, "budget_fit": 1.0}
