"""Compose 모델 비교의 실행부를 본다. LLM 은 부르지 않는다.

묶음을 묻는 실행부는 호출 기록을 모으느라 LLM 모듈을 불러온다. LLM SDK 없이 도는
코어 테스트(tests/v2)에서는 돌 수 없어 여기에 둔다.
"""
import json
import sys

import pytest

from eval import run_compose_eval as 러너
from services.llm.usage import LLMCall, record


def _건(id_, pids=("p1", "p2")):
    카드들 = [{"product_id": pid, "name": f"상품{pid}", "badges": [],
               "top_items": [{"label": "조건 일치", "score": 93}]} for pid in pids]
    return {
        "id": id_, "split": "test", "source": "claude",
        "input": {"from": id_.replace("compose", "scenario"), "scenario": "S2_SEARCH",
                  "query": {"raw": "촉촉한 크림"}, "user_profile": {},
                  "conditions": ["촉촉"], "cards": 카드들},
        "expected": {"evidence": {pid: {"price": 20000, "ingredients": ["판테놀"], "feature_json": {}}
                                  for pid in pids}},
        "check": "property",
    }


@pytest.mark.asyncio
async def test_묶음을_정한_횟수만큼_묻고_답과_시간과_호출_기록을_남긴다():
    받은: list = []

    async def 묻기(건):
        받은.append(건["id"])
        record(LLMCall(role="compose", model="qwen-plus", input_tokens=100, output_tokens=20, seconds=0.1))
        return {카드["product_id"]: "촉촉하게 잘 맞아요" for 카드 in 건["input"]["cards"]}

    묶음 = [_건("compose-g-0002"), _건("compose-g-0003", pids=("p3",))]
    runs = await 러너.run_model(묶음, runs=2, ask=묻기)

    assert 받은 == ["compose-g-0002", "compose-g-0003"] * 2
    assert [[t.case["id"] for t in run] for run in runs] == [["compose-g-0002", "compose-g-0003"]] * 2
    처음 = runs[0][0]
    assert 처음.answer == {"p1": "촉촉하게 잘 맞아요", "p2": "촉촉하게 잘 맞아요"} and 처음.error == ""
    assert 처음.seconds >= 0
    # 호출 기록은 그 건을 묻는 동안의 것만 든다
    assert [(c.model, c.input_tokens) for c in 처음.calls] == [("qwen-plus", 100)]
    assert len(runs[0][1].calls) == 1


@pytest.mark.asyncio
async def test_한_건이_실패해도_나머지는_묻고_실패를_기록한다():
    async def 묻기(건):
        if 건["id"] == "compose-g-0002":
            record(LLMCall(role="compose", model="qwen-plus", input_tokens=0, output_tokens=0,
                           seconds=15.0, ok=False))
            raise TimeoutError("느림")
        return None

    실패, 못_읽음 = (await 러너.run_model([_건("compose-g-0002"), _건("compose-g-0003")], ask=묻기))[0]
    assert 실패.error == "TimeoutError('느림')" and 실패.answer is None and len(실패.calls) == 1
    assert 못_읽음.error == "" and 못_읽음.answer is None


def test_규칙_문장으로_재면_모델을_부르지_않고_기준선으로_적는다(tmp_path, monkeypatch, capsys):
    건 = _건("compose-g-0004")
    건["expected"]["evidence"]["p1"]["breakdown"] = [
        {"key": "budget_fit", "label": "예산 적합", "score": 60.0, "weight": 0.3},
        {"key": "query_fit", "label": "조건 일치", "score": 100.0, "weight": 0.4},
        {"key": "personalization", "label": "내 피부 적합", "score": 93.0, "weight": 0.3},
    ]
    (tmp_path / "reason_v1.jsonl").write_text(json.dumps(건, ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setattr(러너, "GOLDEN_DIR", tmp_path)
    monkeypatch.setattr(러너, "_코드_버전", lambda: "abc1234")
    monkeypatch.setattr(sys, "argv", ["run_compose_eval", "--rule", "--runs", "1"])
    러너.main()
    본문 = capsys.readouterr().out

    assert 본문.startswith("# Compose 모델 비교: 규칙 문장 (LLM 없음)\n")
    # 호출 기록이 하나도 없다
    assert "- 모델: LLM 을 부르지 않음" in 본문 and "| 호출당 입력 토큰 | - |" in 본문
    assert "평가 1번(1건을 1번), LLM 호출 0번이다. LLM 을 부르지 않아 호출 실패와 답의 양식은 해당하지 않는다." in 본문
    assert "| 문장이 실제로 쓰인 비율 | 50.0% |" in 본문
    assert "“조건 일치, 내 피부 적합 점수가 높아요”" in 본문
