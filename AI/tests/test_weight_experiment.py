"""Weight 모델 비교의 실행부를 본다. LLM 은 부르지 않는다.

묶음을 묻는 실행부는 호출 기록을 모으느라 LLM 모듈을 불러온다. LLM SDK 없이 도는
코어 테스트(tests/v2)에서는 돌 수 없어 여기에 둔다.
"""
import pytest

from eval import run_weight_eval as 러너
from services.llm.usage import LLMCall, record


def _건(id_):
    return {"id": id_, "input_id": id_.split("/")[0], "split": "test", "tags": [],
            "input": {"weights": {"review": 0.25}, "conditions": [], "value_seeking": False,
                      "search_purpose": None, "target": "SELF"},
            "expected": {"review_request": False}, "products": []}


@pytest.mark.asyncio
async def test_묶음을_정한_횟수만큼_묻고_답과_시간과_호출_기록을_남긴다():
    받은: list = []

    async def 묻기(건):
        받은.append(건["id"])
        record(LLMCall(role="weight", model="qwen-plus", input_tokens=500, output_tokens=20, seconds=0.1))
        return {"review": 1.2}

    묶음 = [_건("weight-g-0101/없음"), _건("weight-g-0101/GIFT")]
    runs = await 러너.run_model(묶음, runs=2, ask=묻기)

    assert 받은 == ["weight-g-0101/없음", "weight-g-0101/GIFT"] * 2
    처음 = runs[0][0]
    assert 처음.answer == {"review": 1.2} and 처음.error == "" and 처음.seconds >= 0
    # 호출 기록은 그 건을 묻는 동안의 것만 든다
    assert [(c.model, c.input_tokens) for c in 처음.calls] == [("qwen-plus", 500)]
    assert len(runs[1][1].calls) == 1


@pytest.mark.asyncio
async def test_한_건이_실패해도_나머지는_묻고_실패를_기록한다():
    async def 묻기(건):
        if 건["id"].endswith("없음"):
            raise TimeoutError("느림")
        return None

    실패, 못_읽음 = (await 러너.run_model([_건("weight-g-0101/없음"), _건("weight-g-0101/GIFT")], ask=묻기))[0]
    assert 실패.error == "TimeoutError('느림')" and 실패.answer is None
    assert 못_읽음.error == "" and 못_읽음.answer is None
