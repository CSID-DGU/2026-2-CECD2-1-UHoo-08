"""리뷰 감성 일괄 분류. 모델과 DB 는 가짜로 둔다."""
import json

import pytest

from services import review_sentiment_job as job
from services import review_sentiment_store


def _조각(n: int, 시작: int = 0) -> list[dict]:
    return [{"id": f"r{i:03d}", "review_text": f"후기 {i}"} for i in range(시작, 시작 + n)]


class _가짜_모델:
    """정해 둔 답을 차례로 돌려준다. 답이 예외면 그 예외를 낸다."""

    def __init__(self, *답들):
        self.답들 = list(답들)
        self.받은: list[str] = []

    async def chat_json(self, system, user):
        self.받은.append(user)
        답 = self.답들.pop(0) if self.답들 else None
        if isinstance(답, Exception):
            raise 답
        if callable(답):
            return 답(user)
        return 답


def _모두(값: int):
    """받은 번호마다 같은 값을 답한다."""
    return lambda user: {d["no"]: 값 for d in json.loads(user)}


# 묶기, 보내는 글

def test_정한_크기로_묶고_남은_것은_마지막_묶음():
    assert [len(b) for b in job.묶기(_조각(85))] == [40, 40, 5]


def test_조각에_1부터_번호를_붙여_보낸다():
    보낸 = json.loads(job.build_user_message(_조각(2)))
    assert 보낸 == [{"no": "1", "text": "후기 0"}, {"no": "2", "text": "후기 1"}]


# 답 확인

def test_맞는_값만_조각_id_로_옮긴다():
    묶음 = _조각(4)
    답 = {"1": 1, "2": 5, "3": True, "5": 0, "4": "-1"}
    assert job.parse_sentiments(답, 묶음) == {"r000": 1}


def test_세_값을_모두_받는다():
    assert job.parse_sentiments({"1": -1, "2": 0, "3": 1}, _조각(3)) == {"r000": -1, "r001": 0, "r002": 1}


@pytest.mark.parametrize("답", [None, [], "1", [{"1": 1}]])
def test_객체가_아닌_답은_쓰지_않는다(답):
    assert job.parse_sentiments(답, _조각(1)) == {}


# 묶음 하나 묻기

@pytest.mark.asyncio
async def test_통째로_실패하면_한_번만_다시_묻는다():
    모델 = _가짜_모델(None, {"1": 1})
    assert await job.classify_batch(_조각(1), 모델) == {"r000": 1}
    assert len(모델.받은) == 2


@pytest.mark.asyncio
async def test_다시_물어도_실패하면_빈_결과():
    모델 = _가짜_모델(RuntimeError("시간 초과"), "JSON 아님", {"1": 1})
    assert await job.classify_batch(_조각(1), 모델) == {}
    assert len(모델.받은) == 2


@pytest.mark.asyncio
async def test_일부_번호만_답해도_다시_묻지_않는다():
    모델 = _가짜_모델({"1": 1})
    assert await job.classify_batch(_조각(2), 모델) == {"r000": 1}
    assert len(모델.받은) == 1


# 실행 전체

@pytest.fixture
def 저장소(monkeypatch):
    """감성이 비어 있는 조각을 가짜로 둔다. 읽은 범위와 저장한 값을 기록한다."""
    상태 = {"조각": [], "읽기": [], "저장": [], "저장_오류": None}

    def fetch_unclassified(after_id, limit, product_id=None):
        상태["읽기"].append((after_id, limit, product_id))
        남은 = [r for r in 상태["조각"] if after_id is None or r["id"] > after_id]
        return 남은[:limit]

    def save(값들):
        if 상태["저장_오류"]:
            raise 상태["저장_오류"]
        상태["저장"].append(dict(값들))
        return len(값들)

    monkeypatch.setattr(review_sentiment_store, "fetch_unclassified", fetch_unclassified)
    monkeypatch.setattr(review_sentiment_store, "save", save)
    return 상태


@pytest.mark.asyncio
async def test_미리_보기는_저장하지_않는다(저장소):
    저장소["조각"] = _조각(3)
    나온 = await job.run(llm=_가짜_모델(_모두(1)), write=False, limit=20)
    assert 저장소["저장"] == []
    assert 나온.stats["classified"] == 3
    assert 나온.samples[0] == ("후기 0", 1)


@pytest.mark.asyncio
async def test_분류한_값을_저장하고_비율을_센다(저장소):
    저장소["조각"] = _조각(2)
    나온 = await job.run(llm=_가짜_모델({"1": 1, "2": -1}))
    assert 저장소["저장"] == [{"r000": 1, "r001": -1}]
    assert 나온.stats["saved"] == 2
    assert (나온.stats["positive"], 나온.stats["negative"], 나온.stats["left_null"]) == (1, 1, 0)


@pytest.mark.asyncio
async def test_동시에_저장한_묶음의_수를_모두_센다(저장소):
    """묶음 셋을 동시에 저장한다. 앞 묶음의 수를 덮어쓰지 않고 모두 더한다."""
    저장소["조각"] = _조각(85)
    나온 = await job.run(llm=_가짜_모델(_모두(1), _모두(1), _모두(1)))
    assert sum(len(값들) for 값들 in 저장소["저장"]) == 85
    assert 나온.stats["saved"] == 85


@pytest.mark.asyncio
async def test_답을_못_받은_조각은_비어_있는_채로_남긴다(저장소):
    저장소["조각"] = _조각(2)
    나온 = await job.run(llm=_가짜_모델({"1": 0}))
    assert 저장소["저장"] == [{"r000": 0}]
    assert 나온.stats["left_null"] == 1


@pytest.mark.asyncio
async def test_마지막으로_읽은_id_다음부터_읽는다(저장소, monkeypatch):
    monkeypatch.setattr(job, "한_쪽", 3)
    저장소["조각"] = _조각(5)
    # 분류에 실패해 비어 있는 채로 남아도 같은 조각을 다시 읽지 않는다
    나온 = await job.run(llm=_가짜_모델(None, None, None, None))
    assert [읽기[0] for 읽기 in 저장소["읽기"]] == [None, "r002"]
    assert 나온.stats["asked"] == 5


@pytest.mark.asyncio
async def test_정한_수만큼만_묻는다(저장소, monkeypatch):
    monkeypatch.setattr(job, "한_쪽", 3)
    저장소["조각"] = _조각(10)
    나온 = await job.run(llm=_가짜_모델(*[_모두(0)] * 5), limit=4)
    assert 나온.stats["asked"] == 4
    assert [읽기[1] for 읽기 in 저장소["읽기"]] == [3, 1]


@pytest.mark.asyncio
async def test_한_상품만_고를_수_있다(저장소):
    await job.run(llm=_가짜_모델(), product_id="p1")
    assert 저장소["읽기"][0][2] == "p1"


@pytest.mark.asyncio
async def test_저장이_실패해도_실패_수만_센다(저장소):
    저장소["조각"] = _조각(2)
    저장소["저장_오류"] = RuntimeError("연결 끊김")
    나온 = await job.run(llm=_가짜_모델(_모두(1)))
    assert 나온.stats["write_failed"] == 2
    assert 나온.stats["saved"] == 0


# 저장소 모듈

@pytest.fixture
def 가짜_DB(monkeypatch):
    import sys
    import types
    from unittest.mock import MagicMock

    import db
    sb = MagicMock()
    모듈 = types.SimpleNamespace(get_supabase=lambda: sb)
    monkeypatch.setitem(sys.modules, "db.supabase_client", 모듈)
    monkeypatch.setattr(db, "supabase_client", 모듈, raising=False)
    return sb


def test_비어_있는_조각을_id_다음부터_읽는다(가짜_DB):
    조회 = 가짜_DB.table.return_value.select.return_value.is_.return_value
    조회.eq.return_value.gt.return_value.order.return_value.limit.return_value.execute.return_value.data = [{"id": "r9"}]
    assert review_sentiment_store.fetch_unclassified("r5", 10, "p1") == [{"id": "r9"}]
    가짜_DB.table.return_value.select.return_value.is_.assert_called_once_with("sentiment", "null")
    조회.eq.assert_called_once_with("product_id", "p1")
    조회.eq.return_value.gt.assert_called_once_with("id", "r5")


def test_id_와_값을_같은_순서의_배열로_한_번에_저장한다(가짜_DB):
    가짜_DB.rpc.return_value.execute.return_value.data = 2
    assert review_sentiment_store.save({"r1": 1, "r2": -1}) == 2
    가짜_DB.rpc.assert_called_once_with("set_review_sentiments", {"ids": ["r1", "r2"], "vals": [1, -1]})


def test_저장할_것이_없으면_DB_를_부르지_않는다(가짜_DB):
    assert review_sentiment_store.save({}) == 0
    가짜_DB.rpc.assert_not_called()


# 미리 보기 예시와 저장 실패

@pytest.mark.asyncio
async def test_저장하는_실행에서는_예시를_모으지_않는다(저장소):
    저장소["조각"] = _조각(3)
    나온 = await job.run(llm=_가짜_모델(_모두(1)))
    assert 나온.samples == []


@pytest.mark.asyncio
async def test_미리_보기_예시는_정한_수까지만_모은다(저장소, monkeypatch):
    monkeypatch.setattr(job, "보여줄_예시_수", 2)
    저장소["조각"] = _조각(5)
    나온 = await job.run(llm=_가짜_모델(_모두(0)), write=False)
    assert len(나온.samples) == 2
    assert 나온.stats["classified"] == 5


@pytest.mark.asyncio
async def test_저장에_실패한_조각은_비어_있는_채로_남은_수에도_센다(저장소):
    저장소["조각"] = _조각(2)
    저장소["저장_오류"] = RuntimeError("연결 끊김")
    나온 = await job.run(llm=_가짜_모델({"1": 1}))
    # 값을 못 받은 1개 + 저장에 실패한 1개
    assert 나온.stats["left_null"] == 2


def _스크립트_실행(monkeypatch, 모듈, 인자, stats):
    """run 을 정해 둔 통계로 바꿔 스크립트의 main 을 부른다."""
    import sys
    from collections import Counter

    async def 가짜_run(**_):
        return job.결과(stats=Counter(stats))

    monkeypatch.setattr(모듈, "run", 가짜_run)
    monkeypatch.setattr(sys, "argv", ["스크립트", *인자])
    모듈.main()


def test_분류_스크립트는_저장_실패가_있으면_실패로_끝난다(monkeypatch):
    from scripts import classify_review_sentiment as 스크립트
    with pytest.raises(SystemExit) as 끝:
        _스크립트_실행(monkeypatch, 스크립트, [], {"classified": 2, "write_failed": 1})
    assert 끝.value.code == 1


def test_분류_스크립트는_저장이_모두_되면_정상으로_끝난다(monkeypatch):
    from scripts import classify_review_sentiment as 스크립트
    _스크립트_실행(monkeypatch, 스크립트, [], {"classified": 2, "saved": 2})
    _스크립트_실행(monkeypatch, 스크립트, ["--dry-run"], {"classified": 2})
