"""직접 쓴 글을 이유로 옮길 때, 정해 둔 이유만 나오고 실패해도 멈추지 않는지 본다."""
import pytest

from services import feedback_reader

허용 = ["TOO_EXPENSIVE", "NOT_MY_SKIN", "BAD_REVIEWS"]


class 가짜LLM:
    def __init__(self, 답):
        self.답 = 답
        self.받은 = []

    async def chat_json(self, system, user, timeout):
        self.받은.append((user, timeout))
        if isinstance(self.답, Exception):
            raise self.답
        return self.답


@pytest.mark.asyncio
@pytest.mark.parametrize("답, 기대", [
    ({"reasons": ["BAD_REVIEWS", "TOO_EXPENSIVE", "BAD_REVIEWS"]}, ["TOO_EXPENSIVE", "BAD_REVIEWS"]),
    ({"reasons": ["BAD_SMELL", 1, None, {}]}, []),
    ({"reasons": []}, []),
    ({"reasons": "TOO_EXPENSIVE"}, []),
    ({}, []),
    ([], []),
    (None, []),
    (TimeoutError(), []),
])
async def test_정해_둔_이유만_돌려주고_쓸_수_없는_답은_빈_목록이다(답, 기대):
    assert await feedback_reader.read_reasons("글", 허용, 가짜LLM(답)) == 기대


@pytest.mark.asyncio
@pytest.mark.parametrize("글", [None, "", "  \n"])
async def test_글이_없으면_LLM을_부르지_않는다(글):
    llm = 가짜LLM({"reasons": 허용})
    assert await feedback_reader.read_reasons(글, 허용, llm) == []
    assert llm.받은 == []


@pytest.mark.asyncio
async def test_기다리는_시간을_정해서_부른다():
    llm = 가짜LLM({"reasons": []})
    await feedback_reader.read_reasons(" 비싸요 ", 허용, llm)
    assert llm.받은 == [("[사용자가 쓴 글]\n비싸요", feedback_reader.LLM_TIMEOUT_S)]
