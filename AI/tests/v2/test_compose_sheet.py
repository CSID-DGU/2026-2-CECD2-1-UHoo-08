"""Compose 사람 평가 시트 도구가 지켜야 할 성질.

모델은 부르지 않는다. 글자와 모델을 섞는 순서가 늘 같은지, 시트에 모델 이름이 드러나지 않는지,
채운 답이 제 모델로 모이는지를 본다.
"""
import json
import sys

import pytest

from eval import compose_sheet as 시트
from eval import run_compose_eval as 러너
from eval.compose_metrics import Trial

_모델들 = ("qwen-plus", "claude-haiku-5-5", "gemini-3.5-flash-lite", "claude-sonnet-5-5")
_점수_항목 = [{"key": "query_fit", "label": "조건 일치", "score": 100.0, "weight": 0.5},
              {"key": "budget_fit", "label": "예산 적합", "score": 90.0, "weight": 0.5}]


def _건(id_, pids=("p1", "p2"), scenario="S2_SEARCH", split="test", **입력):
    카드들 = [{"product_id": pid, "name": f"상품 {pid}", "badges": ["요즘 언급이 늘고 있어요"] if pid == "p1" else [],
               "top_items": [{"label": "조건 일치", "score": 100}, {"label": "예산 적합", "score": 90}]}
              for pid in pids]
    return {
        "id": id_, "split": split, "source": "claude",
        "input": {"from": id_, "scenario": scenario, "query": {"raw": "촉촉한 크림 추천"}, "user_profile": {},
                  "conditions": ["촉촉", "크림"], "cards": 카드들, **입력},
        "expected": {"evidence": {pid: {"price": 20000, "ingredients": [], "feature_json": {},
                                        "breakdown": _점수_항목} for pid in pids}},
        "check": "property",
    }


def _기록들(건들, 답=None):
    """모델마다 "<모델> <상품>" 꼴의 문장을 쓴 것으로 둔다. 답을 주면 그 모델만 그 답을 쓴다."""
    답 = 답 or {}
    def 한_건의_답(모델, 건):
        if 모델 in 답:
            return 답[모델]
        return {카드["product_id"]: f"{모델} {카드['product_id']}" for 카드 in 건["input"]["cards"]}

    return {모델: {건["id"]: Trial(건, 한_건의_답(모델, 건)) for 건 in 건들} for 모델 in _모델들}


# 글자와 모델 잇기

def test_글자와_모델은_추천마다_섞고_같은_값이면_늘_같은_순서다():
    한_번 = 시트.labels_for("compose-g-0004", _모델들)
    assert 한_번 == 시트.labels_for("compose-g-0004", _모델들)
    assert list(한_번) == ["A", "B", "C", "D"] and sorted(한_번.values()) == sorted(_모델들)
    # 추천이 다르면 순서도 달라진다. 서른 건이 모두 같은 순서일 수는 없다
    순서들 = {tuple(시트.labels_for(f"compose-g-{i:04d}", _모델들).values()) for i in range(30)}
    assert len(순서들) > 1
    # 씨앗 값이 다르면 다른 순서다
    assert any(시트.labels_for(f"compose-g-{i:04d}", _모델들, seed=1) != 시트.labels_for(f"compose-g-{i:04d}", _모델들)
               for i in range(30))


# 시트

def test_시트는_모델_이름을_드러내지_않고_글자_아래에_그_모델의_문장을_싣는다():
    건 = _건("compose-g-0004")
    본문 = 시트.make_sheet([건], _기록들([건]), models=_모델들)
    글자 = 시트.labels_for("compose-g-0004", _모델들)

    assert "## 1. 촉촉한 크림 추천" in 본문
    assert "- 묶음: compose-g-0004 (조건 탐색)" in 본문 and "- 조건: 촉촉, 크림" in 본문
    assert "| 1 | 상품 p1 | 조건 일치, 예산 적합 | 요즘 언급이 늘고 있어요 |" in 본문
    assert "| 카드 | A | B | C | D |" in 본문
    # 문장 줄의 칸 순서는 그 추천의 글자 순서다
    assert "| 1 | " + " | ".join(f"{글자[글]} p1" for 글 in "ABCD") + " |" in 본문
    # 문장 말고는 모델 이름이 나오지 않는다
    문장_뺀_본문 = "\n".join(줄 for 줄 in 본문.splitlines() if " p1 |" not in 줄 and " p2 |" not in 줄)
    assert not any(모델 in 문장_뺀_본문 for 모델 in _모델들)


def test_쓰이지_못한_문장_자리에는_규칙_문장을_싣는다():
    건 = _건("compose-g-0004")
    기록들 = _기록들([건], 답={"qwen-plus": {"p1": "가" * 41}, "claude-haiku-5-5": None})
    본문 = 시트.make_sheet([건], 기록들, models=_모델들)
    글자 = {모델: 글 for 글, 모델 in 시트.labels_for("compose-g-0004", _모델들).items()}
    첫_카드 = next(줄 for 줄 in 본문.splitlines() if 줄.startswith("| 1 | ") and "상품" not in 줄)
    칸들 = [칸.strip() for 칸 in 첫_카드.strip("|").split("|")][1:]
    문장 = dict(zip("ABCD", 칸들))

    # 글자 수를 넘긴 문장도, 답 전체가 오지 않은 것도 사용자는 규칙 문장으로 본다
    assert 문장[글자["qwen-plus"]] == "조건 일치, 예산 적합 점수가 높아요"
    assert 문장[글자["claude-haiku-5-5"]] == "조건 일치, 예산 적합 점수가 높아요"
    assert 문장[글자["claude-sonnet-5-5"]] == "claude-sonnet-5-5 p1"
    assert "가" * 41 not in 본문


def test_카드는_앞에서_정한_수만_싣고_조건_수정은_이전_질문을_적는다():
    건 = _건("compose-g-0081", pids=("p1", "p2", "p3"), scenario="S7_REFINE", parent_query="4만원 이하 쿠션")
    본문 = 시트.make_sheet([건], _기록들([건]), models=_모델들, cards=2)
    assert "- 이전 질문: 4만원 이하 쿠션" in 본문 and "(조건 수정)" in 본문
    assert "상품 p2" in 본문 and "상품 p3" not in 본문 and " p3 |" not in 본문
    assert "앞에서 2개만 실었다" in 본문


def test_답_양식은_추천마다_빈_칸_두_개를_둔다():
    assert 시트.answer_template([_건("compose-g-0004"), _건("compose-g-0005")]) == (
        "번호,묶음,가장 나은 것,근거 없는 말이 있는 것\n"
        "1,compose-g-0004,,\n"
        "2,compose-g-0005,,\n"
    )


# 답 모으기

def _글자(묶음, 모델):
    return next(글 for 글, 이름 in 시트.labels_for(묶음, _모델들).items() if 이름 == 모델)


def test_채운_답을_읽는다(tmp_path):
    파일 = tmp_path / "answers_하림.csv"
    # 엑셀이 저장하면 맨 앞에 표시 글자가 붙고, 여러 글자는 따옴표로 묶인다
    파일.write_text('번호,묶음,가장 나은 것,근거 없는 말이 있는 것\n1,compose-g-0004,b,"A, c"\n2,compose-g-0005,,\n',
                    encoding="utf-8-sig")
    assert 시트.read_answers(파일) == {
        "compose-g-0004": {"best": ["B"], "unsupported": ["A", "C"]},
        "compose-g-0005": {"best": [], "unsupported": []},
    }


def test_답을_글자가_가리키는_모델로_모은다():
    가, 나 = "compose-g-0004", "compose-g-0005"
    answers = {
        "하림": {가: {"best": [_글자(가, "claude-haiku-5-5")], "unsupported": [_글자(가, "qwen-plus")]},
                 나: {"best": [_글자(나, "claude-sonnet-5-5")], "unsupported": []}},
        "민수": {가: {"best": [_글자(가, "claude-haiku-5-5")], "unsupported": [_글자(가, "qwen-plus")]},
                 # 둘을 적으면 표를 반씩 나눈다
                 나: {"best": [_글자(나, "claude-sonnet-5-5"), _글자(나, "qwen-plus")], "unsupported": []}},
        "지우": {가: {"best": [_글자(가, "claude-haiku-5-5")], "unsupported": []},
                 나: {"best": [], "unsupported": [_글자(나, "gemini-3.5-flash-lite")]}},
    }
    결과 = 시트.tally(answers, models=_모델들)

    assert 결과["표"]["claude-haiku-5-5"] == {"하림": 1, "민수": 1, "지우": 1}
    assert 결과["표"]["claude-sonnet-5-5"] == {"하림": 1, "민수": 0.5, "지우": 0}
    assert 결과["표"]["qwen-plus"] == {"하림": 0, "민수": 0.5, "지우": 0}
    assert 결과["짚임"] == {"qwen-plus": 2, "claude-haiku-5-5": 0, "gemini-3.5-flash-lite": 1, "claude-sonnet-5-5": 0}
    assert 결과["빈_칸"] == 1 and 결과["묶음_수"] == 2
    # 세 사람이 모두 답한 추천은 하나이고, 그 추천에서 모두 같은 모델을 골랐다
    assert (결과["모두_답한_묶음"], 결과["모두_같음"]) == (1, 1)

    본문 = 시트.tally_markdown(결과)
    assert "## 사람 평가 (평가자 3명, 추천 2건)" in 본문
    assert "| claude-haiku-5-5 | 3 | 60.0% | 하림 1, 민수 1, 지우 1 | 0 |" in 본문
    assert "| claude-sonnet-5-5 | 1.5 | 30.0% | 하림 1, 민수 0.5, 지우 0 | 0 |" in 본문
    assert "- 평가자가 모두 같은 모델을 고른 추천: 1 / 1" in 본문 and "- 가장 나은 것을 비워 둔 칸: 1" in 본문
    # 많이 뽑힌 모델이 위에 온다
    assert 본문.index("claude-haiku-5-5") < 본문.index("claude-sonnet-5-5") < 본문.index("qwen-plus |")


def test_시트에_없는_글자를_적은_답이_있으면_멈춘다():
    with pytest.raises(ValueError, match="하림 의 compose-g-0004: 시트에 없는 글자다"):
        시트.tally({"하림": {"compose-g-0004": {"best": ["E"], "unsupported": []}}}, models=_모델들)


def test_모을_답_파일에서_빈_답_양식은_뺀다():
    # 답과 같은 폴더에 있어 answers_*.csv 로 주면 함께 잡힌다
    경로들 = ["human/answers_민수.csv", "human/answers_template.csv", "human/answers_하림.csv"]
    assert [파일.name for 파일 in 시트.answer_files(경로들)] == ["answers_민수.csv", "answers_하림.csv"]


# 명령

def test_저장해_둔_실행_결과로_시트와_답_양식을_만들고_채운_답을_모은다(tmp_path, monkeypatch, capsys):
    건들 = [_건("compose-g-0004"), _건("compose-g-0005"), _건("compose-g-0001", split="dev")]
    (tmp_path / "reason_v1.jsonl").write_text(
        "".join(json.dumps(건, ensure_ascii=False) + "\n" for 건 in 건들), encoding="utf-8")
    monkeypatch.setattr(러너, "GOLDEN_DIR", tmp_path)
    실행 = tmp_path / "runs"
    실행.mkdir()
    for 모델 in _모델들:
        줄 = [{"id": 건["id"], "answer": {"p1": f"{모델} 첫 실행", "p2": "촉촉해요"}, "seconds": 1.0,
               "calls": [], "error": ""} for 건 in 건들[:2]]
        둘째 = [{**기록, "answer": {"p1": f"{모델} 둘째 실행"}} for 기록 in 줄]
        (실행 / f"{모델}_test.json").write_text(json.dumps({"runs": [줄, 둘째]}, ensure_ascii=False), encoding="utf-8")

    폴더 = tmp_path / "human"
    monkeypatch.setattr(sys, "argv", ["compose_sheet", "make", "--runs-dir", str(실행), "--out-dir", str(폴더)])
    시트.main()
    본문 = (폴더 / "sheet.md").read_text(encoding="utf-8")
    # 시험용만, 첫 실행의 문장으로 만든다
    assert "## 2. 촉촉한 크림 추천" in 본문 and "## 3." not in 본문 and "compose-g-0001" not in 본문
    assert "첫 실행" in 본문 and "둘째 실행" not in 본문
    양식 = (폴더 / "answers_template.csv").read_text(encoding="utf-8-sig")
    assert 양식.splitlines() == ["번호,묶음,가장 나은 것,근거 없는 말이 있는 것", "1,compose-g-0004,,", "2,compose-g-0005,,"]

    채운 = 폴더 / "answers_하림.csv"
    채운.write_text(양식.replace("compose-g-0004,,", f"compose-g-0004,{_글자('compose-g-0004', 'qwen-plus')},"),
                    encoding="utf-8-sig")
    # 문서에 적은 대로 answers_*.csv 를 주면 빈 답 양식도 함께 온다. 평가자로 세지 않는다
    받은 = sorted(str(파일) for 파일 in 폴더.glob("answers_*.csv"))
    assert len(받은) == 2
    monkeypatch.setattr(sys, "argv", ["compose_sheet", "tally", *받은])
    capsys.readouterr()
    시트.main()
    나온 = capsys.readouterr()
    assert "## 사람 평가 (평가자 1명, 추천 2건)" in 나온.out and "template" not in 나온.out
    assert "| qwen-plus | 1 | 100.0% | 하림 1 | 0 |" in 나온.out
    assert "- 평가자가 모두 같은 모델을 고른 추천: 1 / 1" in 나온.out and "- 가장 나은 것을 비워 둔 칸: 1" in 나온.out
    assert "빈 답 양식(answers_template.csv)은 빼고 모은다" in 나온.err


@pytest.mark.parametrize("받은", [[], ["human/answers_template.csv"]])
def test_답을_모을_때는_채운_답_파일을_줘야_한다(받은, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["compose_sheet", "tally", *받은])
    with pytest.raises(SystemExit):
        시트.main()
