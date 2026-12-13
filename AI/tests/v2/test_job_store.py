"""스냅샷 저장·조회가 실제로 그 job 만 건드리는지 본다.

job_id 를 빠뜨린 갱신은 에러 없이 테이블 전체를 덮는다. 그때는 다른
사용자의 결과까지 사라진다.
"""
import sys
import types

import pytest

from services import job_store


class 가짜테이블:
    def __init__(self, 기록, 돌려줄):
        self.기록 = 기록
        self.돌려줄 = 돌려줄

    def update(self, payload):
        self.기록["update"] = payload
        return self

    def select(self, columns):
        self.기록["select"] = columns
        return self

    def eq(self, 칼럼, 값):
        self.기록.setdefault("eq", []).append((칼럼, 값))
        return self

    def limit(self, n):
        self.기록["limit"] = n
        return self

    def gte(self, 칼럼, 값):
        self.기록["gte"] = (칼럼, 값)
        return self

    def order(self, 칼럼, desc=False):
        self.기록["order"] = (칼럼, desc)
        return self

    def execute(self):
        return types.SimpleNamespace(data=self.돌려줄)


@pytest.fixture
def DB(monkeypatch):
    def 세우기(돌려줄=None):
        기록: dict = {}

        def get_supabase():
            return types.SimpleNamespace(table=lambda 이름: 가짜테이블(기록, 돌려줄))

        모듈 = types.SimpleNamespace(get_supabase=get_supabase)
        import db
        monkeypatch.setitem(sys.modules, "db.supabase_client", 모듈)
        monkeypatch.setattr(db, "supabase_client", 모듈, raising=False)
        return 기록

    return 세우기


@pytest.mark.asyncio
async def test_그_job만_갱신한다(DB):
    기록 = DB()
    await job_store.save_snapshot("j1", {"raw_query": "쿠션"})

    assert 기록["update"] == {"state_snapshot": {"raw_query": "쿠션"}}
    assert 기록["eq"] == [("id", "j1")]


@pytest.mark.asyncio
async def test_읽으면_상태와_스냅샷이_같이_온다(DB):
    DB([{"id": "j1", "user_id": "u1", "status": "NEEDS_CLARIFICATION",
         "state_snapshot": {"raw_query": "세트"}}])
    job = await job_store.load_job("j1")

    assert job["status"] == "NEEDS_CLARIFICATION"
    assert job["state_snapshot"]["raw_query"] == "세트"


@pytest.mark.asyncio
async def test_없는_job은_None이다(DB):
    """없는 job 에 빈 dict 을 돌려주면 부른 쪽이 정상으로 읽고 진행한다."""
    DB([])
    assert await job_store.load_job("없음") is None


@pytest.mark.asyncio
async def test_읽을_컬럼을_고를_수_있다(DB):
    기록 = DB([{"id": "j1", "result": {}}])
    await job_store.load_job("j1")
    assert 기록["select"] == job_store.기본_컬럼
    await job_store.load_job("j1", columns="id, result")
    assert 기록["select"] == "id, result"


@pytest.mark.asyncio
async def test_최근_검색은_완료된_본인_기준_조건_탐색만_최근_순으로_읽는다(DB):
    기록 = DB([{"id": "j3", "raw_query": "매트 쿠션"}])
    assert await job_store.recent_queries("u1", days=30) == ["매트 쿠션"]

    assert sorted(기록["eq"]) == sorted([
        ("user_id", "u1"), ("status", "COMPLETED"), ("scenario", "S2_SEARCH"), ("basis", "SELF"),
    ])
    assert 기록["order"] == ("created_at", True)
    칼럼, 기한 = 기록["gte"]
    from datetime import datetime, timedelta, timezone
    차이 = datetime.now(timezone.utc) - datetime.fromisoformat(기한)
    assert 칼럼 == "created_at" and timedelta(days=29) < 차이 < timedelta(days=31)


@pytest.mark.asyncio
async def test_최근_검색은_지금_job을_빼고_같은_문장은_한_번만_앞에서_limit개(DB):
    DB([
        {"id": "지금", "raw_query": "촉촉한 쿠션"},
        {"id": "j5", "raw_query": "3만원 이하 쿠션"},
        {"id": "j4", "raw_query": " 3만원 이하 쿠션 "},
        {"id": "j3", "raw_query": ""},
        {"id": "j2", "raw_query": None},
        {"id": "j1", "raw_query": "매트 쿠션"},
        {"id": "j0", "raw_query": "무향 토너"},
        {"id": "j-1", "raw_query": "선크림"},
    ])
    assert await job_store.recent_queries("u1", exclude_job_id="지금") == [
        "3만원 이하 쿠션", "매트 쿠션", "무향 토너",
    ]


@pytest.mark.asyncio
async def test_최근_검색을_읽지_못하면_빈_목록이다(monkeypatch):
    def get_supabase():
        raise RuntimeError("연결 끊김")

    모듈 = types.SimpleNamespace(get_supabase=get_supabase)
    import db
    monkeypatch.setitem(sys.modules, "db.supabase_client", 모듈)
    monkeypatch.setattr(db, "supabase_client", 모듈, raising=False)
    assert await job_store.recent_queries("u1") == []
