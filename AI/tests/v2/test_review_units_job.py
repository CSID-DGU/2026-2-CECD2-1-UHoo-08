"""리뷰 조각을 의미 단위로 다시 나누는 작업. 모델, 임베딩, DB 는 가짜로 둔다."""
import json
import sys
import types
from unittest.mock import MagicMock

import pytest

from services import review_sentiment_store
from services import review_units_job as job

_헤라 = ("얇고 촉촉하게 발려 피부 표현이 예쁘다. 다만, 높은 커버력을 기대하는 사용자에게는 "
        "아쉬울 수 있으며, 마스크 착용 시 묻어남이 있을 수 있다.")
_헤라_답 = [
    {"text": "얇고 촉촉하게 발려", "sentiment": 1},
    {"text": "피부 표현이 예쁘다", "sentiment": 1},
    {"text": "높은 커버력을 기대하는 사용자에게는 아쉬울 수 있으며", "sentiment": -1},
    {"text": "마스크 착용 시 묻어남이 있을 수 있다", "sentiment": -1},
]


def _조각(아이디, 글, 상품="p1", 출처="GEMINI_EXTRACTED"):
    return {"id": 아이디, "product_id": 상품, "review_text": 글, "source": 출처}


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
        return 답


# 원문 확인

@pytest.mark.parametrize("단위", [
    "얇고 촉촉하게 발려",
    "얇고, 촉촉하게 발려!",           # 공백과 부호는 보지 않는다
    "높은 커버력을 기대하는 사용자에게는 아쉬울 수 있으며",
])
def test_원문에서_옮긴_단위는_받는다(단위):
    assert job.원문에_있나(단위, _헤라)


def test_원문의_앞말을_붙인_단위는_받는다():
    원문 = "파운데이션이 밀착력은 좋아요. 그런데 오후가 되면 무너져요."
    assert job.원문에_있나("파운데이션이 오후가 되면 무너져요", 원문)


def test_다른_측면의_평가를_앞말에_붙인_단위는_받지_않는다():
    원문 = "커버력은 좋지만 지속력은 너무 아쉬워요."
    # "커버력은"과 "너무 아쉬워요"는 각각 원문에 있지만, 아쉽다는 것은 지속력이다
    assert not job.원문에_있나("커버력은 너무 아쉬워요", 원문)
    assert job.원문에_있나("지속력은 너무 아쉬워요", 원문)


def test_절을_끊고_접속어_하나는_건너뛴다():
    assert job.절_머리들("밀착력은 좋아요. 그런데, 오후가 되면 무너져요!") == ["밀착력은좋아요", "그런데", "오후가되면무너져요"]
    assert job.원문에_있나("밀착력은 오후가 되면 무너져요", "밀착력은 좋아요 그런데 오후가 되면 무너져요")


@pytest.mark.parametrize("단위", [
    "커버력이 낮아서 아쉽다",              # 바꿔 쓴 글
    "이 쿠션은 오후가 되면 무너져요",      # 원문에 없는 앞말
    "높은 커버력을 기대하는 사용자에게는 아쉬울 수 있다",  # 어미를 바꾼 글
])
def test_원문에_없는_글은_받지_않는다(단위):
    원문 = "파운데이션이 밀착력은 좋아요. 그런데 오후가 되면 무너져요. " + _헤라
    assert not job.원문에_있나(단위, 원문)


@pytest.mark.parametrize("단위", [
    {"text": "촉촉해요", "sentiment": 1},                 # 10자 미만
    {"text": "얇고 촉촉하게 발려", "sentiment": 2},        # 범위 밖
    {"text": "얇고 촉촉하게 발려", "sentiment": True},     # 값이 아니라 참거짓
    {"text": "얇고 촉촉하게 발려", "sentiment": "1"},
    {"text": None, "sentiment": 1},
    "얇고 촉촉하게 발려",
])
def test_쓸_수_없는_단위는_버린다(단위):
    assert job.단위_확인(단위, _헤라) is None


def test_답에서_쓸_수_있는_단위만_조각_id_로_모은다():
    묶음 = [_조각("a", _헤라), _조각("b", "흡수가 빨라서 끈적임이 없어요"), _조각("c", "발림성이 좋아서 자주 써요")]
    답 = {
        "1": [{"text": "얇고 촉촉하게 발려", "sentiment": 1},
              {"text": "얇고 촉촉하게 발려", "sentiment": 1},     # 같은 글은 한 번만
              {"text": "지어낸 말로 된 단위입니다", "sentiment": 1}],
        "2": [{"text": "짧다", "sentiment": 1}],                    # 쓸 단위가 없으면 조각이 빠진다
        # 3번은 답에서 빠졌다
    }
    assert job.parse_units(답, 묶음) == {"a": [{"text": "얇고 촉촉하게 발려", "sentiment": 1}]}


@pytest.mark.parametrize("답", [None, [], "1", {"1": "얇고 촉촉하게 발려"}])
def test_모양이_다른_답은_쓰지_않는다(답):
    assert job.parse_units(답, [_조각("a", _헤라)]) == {}


def test_조각에_1부터_번호를_붙여_보낸다():
    보낸 = json.loads(job.build_user_message([_조각("a", "가"), _조각("b", "나")]))
    assert 보낸 == [{"no": "1", "text": "가"}, {"no": "2", "text": "나"}]


# 묶음 하나 묻기

@pytest.mark.asyncio
async def test_통째로_실패하면_한_번만_다시_묻는다():
    모델 = _가짜_모델(RuntimeError("시간 초과"), {"1": _헤라_답})
    assert len((await job.split_batch([_조각("a", _헤라)], 모델))["a"]) == 4
    assert len(모델.받은) == 2


@pytest.mark.asyncio
async def test_다시_물어도_실패하면_빈_결과():
    모델 = _가짜_모델("JSON 아님", None, {"1": _헤라_답})
    assert await job.split_batch([_조각("a", _헤라)], 모델) == {}
    assert len(모델.받은) == 2


# 실행 전체

@pytest.fixture
def 저장소(monkeypatch):
    """상품별 감성이 빈 조각을 가짜로 둔다. 임베딩과 바꾸기를 기록한다."""
    상태 = {"상품별": {}, "바꾸기": [], "임베딩": [], "실패_상품": set()}

    def replace_chunks(old_ids, new_rows):
        if new_rows[0]["product_id"] in 상태["실패_상품"]:
            raise RuntimeError("연결 끊김")
        상태["바꾸기"].append((list(old_ids), new_rows))
        return len(new_rows)

    def 임베딩(글들):
        상태["임베딩"].append(list(글들))
        return [[float(i)] for i in range(len(글들))]

    monkeypatch.setattr(review_sentiment_store, "products_with_unclassified", lambda: list(상태["상품별"]))
    monkeypatch.setattr(review_sentiment_store, "fetch_unclassified_of_product",
                        lambda pid: 상태["상품별"].get(pid, []))
    monkeypatch.setattr(review_sentiment_store, "replace_chunks", replace_chunks)
    monkeypatch.setattr(job, "_임베딩", 임베딩)
    return 상태


@pytest.mark.asyncio
async def test_헤라_요약이_장점과_단점_단위로_나뉘어_다시_적재된다(저장소):
    저장소["상품별"] = {"p1": [_조각("a", _헤라)]}
    나온 = await job.run(llm=_가짜_모델({"1": _헤라_답}), apply=True)

    옛_id, 행들 = 저장소["바꾸기"][0]
    assert 옛_id == ["a"]
    assert [(행["review_text"], 행["sentiment"]) for 행 in 행들] == [(u["text"], u["sentiment"]) for u in _헤라_답]
    assert all(행["product_id"] == "p1" and 행["source"] == "GEMINI_EXTRACTED" for 행 in 행들)
    assert [행["embedding"] for 행 in 행들] == [[0.0], [1.0], [2.0], [3.0]]
    assert 저장소["임베딩"] == [[u["text"] for u in _헤라_답]]
    assert (나온.stats["units"], 나온.stats["positive"], 나온.stats["negative"]) == (4, 2, 2)
    assert 나온.stats["rows_inserted"] == 4


@pytest.mark.asyncio
async def test_나뉘지_않은_조각은_그대로_둔다(저장소):
    남길 = _조각("b", "발림성이 좋아서 자주 써요")
    저장소["상품별"] = {"p1": [_조각("a", _헤라), 남길]}
    나온 = await job.run(llm=_가짜_모델({"1": _헤라_답, "2": [{"text": "지어낸 말입니다 정말로", "sentiment": 1}]}),
                        apply=True)
    assert 저장소["바꾸기"][0][0] == ["a"]
    assert (나온.stats["chunks_split"], 나온.stats["chunks_left"]) == (1, 1)


@pytest.mark.asyncio
async def test_계획만_볼_때는_임베딩도_쓰기도_하지_않는다(저장소):
    저장소["상품별"] = {"p1": [_조각("a", _헤라)]}
    나온 = await job.run(llm=_가짜_모델({"1": _헤라_답}))
    assert 저장소["바꾸기"] == [] and 저장소["임베딩"] == []
    assert 나온.samples == [(_헤라, _헤라_답)]
    assert 나온.stats["units"] == 4


@pytest.mark.asyncio
async def test_한_상품이_실패해도_다음_상품을_처리한다(저장소):
    저장소["상품별"] = {"p1": [_조각("a", _헤라, 상품="p1")], "p2": [_조각("b", _헤라, 상품="p2")]}
    저장소["실패_상품"] = {"p1"}
    나온 = await job.run(llm=_가짜_모델({"1": _헤라_답}, {"1": _헤라_답}), apply=True)
    assert [옛 for 옛, _ in 저장소["바꾸기"]] == [["b"]]
    assert (나온.stats["products"], 나온.stats["products_failed"]) == (1, 1)
    # 실패한 상품의 수는 합치지 않는다
    assert 나온.stats["units"] == 4


@pytest.mark.asyncio
async def test_정한_상품_수만큼_한_상품만_고를_수_있다(저장소):
    저장소["상품별"] = {"p1": [], "p2": [], "p3": []}
    assert (await job.run(llm=_가짜_모델(), limit=2)).stats["products"] == 2
    assert (await job.run(llm=_가짜_모델(), product_id="p3")).stats["products"] == 1


@pytest.mark.asyncio
async def test_조각을_정한_크기로_묶어_묻는다(저장소, monkeypatch):
    monkeypatch.setattr(job, "묶음_크기", 2)
    저장소["상품별"] = {"p1": [_조각(f"c{i}", _헤라) for i in range(5)]}
    모델 = _가짜_모델({}, {}, {})
    await job.run(llm=모델)
    assert sorted(len(json.loads(받은)) for 받은 in 모델.받은) == [1, 2, 2]


# 저장소 모듈

@pytest.fixture
def 가짜_DB(monkeypatch):
    import db
    sb = MagicMock()
    모듈 = types.SimpleNamespace(get_supabase=lambda: sb)
    monkeypatch.setitem(sys.modules, "db.supabase_client", 모듈)
    monkeypatch.setattr(db, "supabase_client", 모듈, raising=False)
    return sb


def test_새_행을_넣은_뒤_옛_조각을_지운다(가짜_DB):
    표 = 가짜_DB.table.return_value
    표.insert.return_value.execute.return_value.data = [{"id": "n1"}, {"id": "n2"}]
    assert review_sentiment_store.replace_chunks(["a"], [{"review_text": "x"}, {"review_text": "y"}]) == 2
    표.delete.return_value.in_.assert_called_once_with("id", ["a"])


def test_옛_조각을_못_지우면_넣은_행을_되돌린다(가짜_DB):
    표 = 가짜_DB.table.return_value
    표.insert.return_value.execute.return_value.data = [{"id": "n1"}]
    표.delete.return_value.in_.return_value.execute.side_effect = [RuntimeError("끊김"), None]
    with pytest.raises(RuntimeError):
        review_sentiment_store.replace_chunks(["a"], [{"review_text": "x"}])
    assert [c.args for c in 표.delete.return_value.in_.call_args_list] == [("id", ["a"]), ("id", ["n1"])]


def test_넣기가_실패하면_옛_조각을_지우지_않는다(가짜_DB):
    표 = 가짜_DB.table.return_value
    표.insert.return_value.execute.side_effect = RuntimeError("끊김")
    with pytest.raises(RuntimeError):
        review_sentiment_store.replace_chunks(["a"], [{"review_text": "x"}])
    표.delete.assert_not_called()


def test_상품의_조각이_한_번에_읽는_수보다_많아도_끝까지_읽는다(가짜_DB, monkeypatch):
    monkeypatch.setattr(review_sentiment_store, "_한_쪽", 2)
    조회 = 가짜_DB.table.return_value.select.return_value.eq.return_value.is_.return_value
    조회.order.return_value.limit.return_value.execute.return_value = MagicMock(data=[{"id": "a"}, {"id": "b"}])
    조회.gt.return_value.order.return_value.limit.return_value.execute.side_effect = [
        MagicMock(data=[{"id": "c"}, {"id": "d"}]),
        MagicMock(data=[{"id": "e"}]),
    ]
    assert [r["id"] for r in review_sentiment_store.fetch_unclassified_of_product("p1")] == list("abcde")
    assert [c.args for c in 조회.gt.call_args_list] == [("id", "b"), ("id", "d")]


def test_감성이_빈_조각의_상품을_순서대로_한_번씩(가짜_DB, monkeypatch):
    monkeypatch.setattr(review_sentiment_store, "_한_쪽", 2)
    조회 = 가짜_DB.table.return_value.select.return_value.is_.return_value.order.return_value.range.return_value.execute
    조회.side_effect = [
        MagicMock(data=[{"product_id": "p1"}, {"product_id": "p1"}]),
        MagicMock(data=[{"product_id": "p2"}]),
    ]
    assert review_sentiment_store.products_with_unclassified() == ["p1", "p2"]


# 계획 예시와 실패 종료

@pytest.mark.asyncio
async def test_다시_적재하는_실행에서는_예시를_모으지_않는다(저장소):
    저장소["상품별"] = {"p1": [_조각("a", _헤라)]}
    나온 = await job.run(llm=_가짜_모델({"1": _헤라_답}), apply=True)
    assert 나온.samples == []


@pytest.mark.asyncio
async def test_계획_예시는_여러_상품을_합쳐_정한_수까지만_모은다(저장소, monkeypatch):
    monkeypatch.setattr(job, "보여줄_예시_수", 3)
    저장소["상품별"] = {p: [_조각(f"{p}a", _헤라, 상품=p), _조각(f"{p}b", _헤라, 상품=p)] for p in ("p1", "p2")}
    나온 = await job.run(llm=_가짜_모델({"1": _헤라_답, "2": _헤라_답}, {"1": _헤라_답, "2": _헤라_답}))
    assert len(나온.samples) == 3
    assert 나온.stats["chunks_split"] == 4


def _스크립트_실행(monkeypatch, 인자, stats):
    from collections import Counter

    from scripts import split_review_units as 스크립트

    async def 가짜_run(**_):
        return job.결과(stats=Counter(stats))

    monkeypatch.setattr(스크립트, "run", 가짜_run)
    monkeypatch.setattr(sys, "argv", ["스크립트", *인자])
    스크립트.main()


def test_실패한_상품이_있으면_실패로_끝난다(monkeypatch):
    with pytest.raises(SystemExit) as 끝:
        _스크립트_실행(monkeypatch, ["--apply"], {"products": 1, "products_failed": 1})
    assert 끝.value.code == 1


def test_모든_상품이_되면_정상으로_끝난다(monkeypatch):
    _스크립트_실행(monkeypatch, ["--apply"], {"products": 2})
    _스크립트_실행(monkeypatch, [], {"products": 2})
