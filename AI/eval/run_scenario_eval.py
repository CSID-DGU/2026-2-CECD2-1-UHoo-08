"""시나리오 골든셋으로 추천 경로를 실제로 돌려 성질을 판정한다.

    python -m eval.run_scenario_eval                       test split 으로 잰다
    python -m eval.run_scenario_eval --split dev           규칙, 프롬프트를 고칠 때
    python -m eval.run_scenario_eval --only scenario-g-0007
    python -m eval.run_scenario_eval --limit 5 --out -     리포트를 화면에만 낸다
    python -m eval.run_scenario_eval --version v1          기준선과 견줄 때. 파일 이름 끝(_v1)으로 고른다

페르소나는 먼저 DB 에 넣어 둔다(python -m eval.load_synthetic). 실제 키와 실제 DB 를
쓰므로 CI 에서는 돌지 않는다.

레코드마다 이렇게 돈다.
    1. 페르소나의 합성 사용자 id 로 사용자 맥락(프로필, 선호 가중치)을 읽는다
    2. 골든셋에 적힌 질의 해석(query_spec)으로 그 시나리오의 경로를 돈다.
       질의 해석 단계(Normalize, Router)는 거치지 않는다. 라우터는 따로 잰다
    3. 결과를 기대 성질에 대어 본다(eval/scenario_checks.py)

홈 환경 레코드는 질의 대신 input.env_summary 에 환경 요약을 적는다. 그 레코드를 도는
동안 환경 집계 단계를 이 값을 내는 단계로 바꾼다. 같은 입력으로 다시 잴 수 있게 하려는
것이라, 환경 집계(B)가 들어온 뒤에도 바꾼다. 질의 해석은 홈 실행과 같은 값을 쓴다.
환경을 묻는 조건 탐색 레코드도 같은 칸에 환경 요약을 적는다.

홈 루틴 레코드는 input.routine_pairs 에 보유 상품 id 로 적은 성분 궁합 쌍을 적는다.
성분 충돌 규칙(B)이 비어 있어도 바꿀 제품 고르기와 대체 후보를 잴 수 있게 하려는 것이다.
그 레코드를 도는 동안 루틴 점검 단계를, 실제 보유 제품 단계가 읽은 보유 제품에 이 쌍을
옮겨 적는 단계로 바꾼다. 보유 제품은 실제 경로의 것을 쓴다. 판정에 쓰도록 보유 제품의
상품 id 와, 대체 후보가 남은 보유 제품과 함께 쓰지 않는 게 좋은 조합인지를 함께 넘긴다.

조건 수정 레코드는 input.parent 에 이전 검색의 질의를 적는다. 이전 검색을 먼저 돌리고,
그 결과를 메모리의 이전 job 으로 두고 조건 수정을 돈다. 조건 수정 노드가 job 을 읽는
함수를 이 동안만 메모리에서 읽는 것으로 바꾼다.

최근 검색은 레코드의 input.recent_queries(없으면 빈 목록)로 고정한다. 합성 사용자는 검색
기록이 없고, 평가를 돌릴 때마다 쌓인 기록이 결과를 바꾸면 같은 입력으로 다시 잴 수 없다.
최근 검색을 읽는 함수를 그 레코드를 도는 동안만 이 목록을 돌려주는 것으로 바꾼다.

리포트에는 시나리오별, 성질별 표에 더해 난이도(difficulty)별, 태그별 통과율과 "쉬움인데
실패" 목록을 낸다. 난이도를 정하는 규칙은 eval/prompts/scenario_difficulty_v1.md 에 있다.

job 을 DB 에 쓰지 않는다. 진행률, 완료 기록 콜백을 넘기지 않으므로 노드는 읽기만 한다.

수치는 test 로 낸다. 규칙과 프롬프트는 dev 를 보고만 고친다.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import types
from collections import defaultdict
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any, Awaitable, Callable

from eval.scenario_checks import ROUTINE_KEY, judge

GOLDEN_DIR = Path(__file__).resolve().parent / "golden" / "scenario"
REPORT_DIR = Path(__file__).resolve().parent / "reports"

# 리포트에 싣는 실패 사례 수의 하한. README 의 리포트 양식이 5개 이상이다.
실패_사례_최소 = 5

# 시나리오 → 질의 해석에 요청 유형이 없을 때 채울 값
_요청_유형 = {"S1_EVALUATE": "EVALUATE", "S2_SEARCH": "SEARCH", "S6_BUNDLE": "BUNDLE",
              "S7_REFINE": "REFINE"}
_이전_검색 = "S2_SEARCH"
# 홈 시나리오 → 홈 실행의 종류
_홈_종류 = {"HOME_ENV": "ENV", "HOME_ROUTINE": "ROUTINE"}
_환경_단계 = "graph.nodes.env_history"
_루틴_단계 = "graph.nodes.compatibility"

# (결과 dict, 상품 정보) 를 돌려준다
OneRun = Callable[[dict], Awaitable[tuple[dict, dict]]]


def read_golden(
    split: str | None = None, only: str | None = None, version: str | None = None,
) -> tuple[list[dict], list[str]]:
    """(레코드, 읽은 파일 이름). version 을 주면 이름이 _{version}.jsonl 로 끝나는 파일만 읽는다.

    레코드의 replaces 는 이 레코드가 대신하는 예전 레코드의 id 다. 모든 버전을 읽을 때는 예전
    레코드를 뺀다. 같은 질의를 두 번 세지 않기 위해서다. version 이나 only 로 고르면 빼지 않아,
    예전 레코드도 그대로 다시 잴 수 있다.
    """
    기록: list[dict] = []
    대신한: set[str] = set()
    파일들: list[str] = []
    for path in sorted(GOLDEN_DIR.glob("*.jsonl")):
        # 피드백 골든셋은 두 결과를 비교하므로 피드백 러너(eval/run_feedback_eval.py)가 돈다
        if path.name.startswith("feedback_"):
            continue
        if version is not None and not path.stem.endswith(f"_{version}"):
            continue
        파일들.append(path.name)
        for 줄 in path.read_text(encoding="utf-8").splitlines():
            if not 줄.strip():
                continue
            rec = json.loads(줄)
            if rec.get("replaces"):
                대신한.add(rec["replaces"])
            if split is not None and rec.get("split") != split:
                continue
            if only is not None and rec.get("id") != only:
                continue
            기록.append(rec)
    if version is None and only is None:
        기록 = [rec for rec in 기록 if rec.get("id") not in 대신한]
    return 기록, 파일들


def initial_state(rec: dict, user_id: str) -> dict:
    """골든셋 레코드 하나를 경로의 처음 상태로 바꾼다.

    추천 기준은 basis 가 있으면 그것, 없으면 질의 해석의 target 이다. 실제 실행에서
    화면의 탭이 문장보다 우선하는 것과 같게, 정한 기준을 질의 해석에도 맞춰 둔다.
    상품 평가는 기준 상품 id 를 질의 해석의 base_product_ref 자리에도 둔다.
    """
    입력 = rec["input"]
    시나리오 = 입력["scenario"]
    스펙 = dict(입력.get("query_spec") or {})
    if 시나리오 in _홈_종류 and not 스펙:
        from contracts.internal_api import HomeKind
        from services.home_runner import initial_state as 홈_처음_상태

        스펙 = 홈_처음_상태(user_id, HomeKind(_홈_종류[시나리오]), {})["query_spec"]
    스펙.setdefault("request_type", _요청_유형.get(시나리오, "SEARCH"))
    기준 = 입력.get("basis") or 스펙.get("target") or "SELF"
    스펙["target"] = 기준
    if 입력.get("base_product_id"):
        스펙.setdefault("base_product_ref", 입력["base_product_id"])

    상태: dict[str, Any] = {
        "job_id": f"eval-{rec['id']}",
        "user_id": user_id,
        "scenario": 시나리오,
        "raw_query": 입력.get("raw_query") or "",
        "query_spec": 스펙,
        "basis": 기준,
        "target_profile": 입력.get("target_profile"),
        "trace": [],
    }
    if 입력.get("base_product_id"):
        상태["base_product_id"] = 입력["base_product_id"]
    if 입력.get("parent"):
        상태["parent_job_id"] = parent_job_id(rec)
    return 상태


def parent_job_id(rec: dict) -> str:
    return f"eval-{rec['id']}-parent"


def parent_record(rec: dict) -> dict:
    """조건 수정 레코드의 이전 검색을 레코드 하나로 만든다."""
    이전 = rec["input"]["parent"]
    return {
        "id": f"{rec['id']}-parent",
        "input": {
            "persona_id": rec["input"]["persona_id"], "scenario": _이전_검색,
            "raw_query": 이전.get("raw_query"), "query_spec": 이전.get("query_spec"),
        },
    }


def memory_jobs(rec: dict, 이전_상태: dict) -> dict[str, dict]:
    """조건 수정 노드가 읽을 이전 job 과 이번 job. 실제 완료 스냅샷과 같은 모양으로 둔다."""
    from api.internal.v2.agent import _완료_스냅샷

    return {
        parent_job_id(rec): {
            "id": parent_job_id(rec), "scenario": _이전_검색,
            "result": 이전_상태.get("result") or {},
            "query_spec": 이전_상태.get("query_spec"),
            "state_snapshot": _완료_스냅샷(이전_상태),
        },
        f"eval-{rec['id']}": {
            "id": f"eval-{rec['id']}", "refine_presets": rec["input"].get("refine_presets") or [],
        },
    }


@contextmanager
def _메모리에서_job_읽기(job들: dict[str, dict]):
    from services import job_store

    원래 = job_store.load_job

    async def load_job(job_id: str, columns: str = job_store.기본_컬럼):
        return job들.get(job_id)

    job_store.load_job = load_job
    try:
        yield
    finally:
        job_store.load_job = 원래


@contextmanager
def _최근_검색_고정(문장들: list[str]):
    """최근 검색을 읽는 함수를 잠시 이 문장들을 돌려주는 것으로 바꾼다."""
    from services import job_store

    원래 = job_store.recent_queries

    async def recent_queries(user_id: str, **_: Any) -> list[str]:
        return list(문장들)

    job_store.recent_queries = recent_queries
    try:
        yield
    finally:
        job_store.recent_queries = 원래


@contextmanager
def _단계_고정(경로: str, **노드):
    """그래프 단계 모듈을 잠시 바꾼다. 끝나면 원래 모듈(없었으면 없음)로 되돌린다."""
    원래 = sys.modules.get(경로)
    sys.modules[경로] = types.SimpleNamespace(**노드)
    try:
        yield
    finally:
        if 원래 is None:
            sys.modules.pop(경로, None)
        else:
            sys.modules[경로] = 원래


@contextmanager
def _환경_고정(env_summary: dict):
    """환경 집계 단계를 이 환경 요약을 내는 단계로 잠시 바꾼다."""
    async def env_history(state: dict) -> dict:
        return {"env_summary": env_summary}

    with _단계_고정(_환경_단계, env_history=env_history):
        yield


def routine_check_from(pairs: list[dict], inventory: list[dict]) -> dict:
    """상품 id 로 적은 궁합 쌍을 보유 제품 행(user_product_id)의 루틴 점검 결과로 옮긴다."""
    if not inventory:
        raise RuntimeError("보유 제품이 없어 루틴 점검을 만들 수 없다(보유 제품 단계 확인)")
    행 = {항목["product_id"]: 항목 for 항목 in inventory}
    쌍들: list[dict] = []
    for 쌍 in pairs:
        없는 = [pid for pid in (쌍["a"], 쌍["b"]) if pid not in 행]
        if 없는:
            raise RuntimeError(f"보유 제품에 없는 상품이다: {없는}")
        쌍들.append({
            **{쪽: {"user_product_id": 행[쌍[쪽]]["user_product_id"], "name": 행[쌍[쪽]].get("name") or ""}
               for 쪽 in ("a", "b")},
            "level": 쌍["level"], "title": None, "reason": None,
        })
    개수 = {"ok": 0, "separate": 0, "avoid": 0}
    for 쌍 in 쌍들:
        개수[쌍["level"].lower()] += 1
    return {
        "pairs": 쌍들, "counts": 개수,
        "schedule": {"morning": [], "evening": [], "tip": None},
        "uncompared_count": 0,
        "checked_user_product_ids": [항목["user_product_id"] for 항목 in inventory],
    }


@contextmanager
def _루틴_고정(pairs: list[dict]):
    """루틴 점검 단계를 이 궁합 쌍을 지금 보유 제품에 옮겨 적는 단계로 잠시 바꾼다."""
    async def compatibility(state: dict) -> dict:
        return {"routine_check": routine_check_from(pairs, state.get("inventory") or [])}

    with _단계_고정(_루틴_단계, compatibility=compatibility):
        yield


async def routine_context(상태: dict) -> dict:
    """홈 루틴 판정에 쓰는 자료. 보유 제품의 상품 id 와 대체 후보의 AVOID 상대.

    AVOID 상대는 PreFilter 와 같은 함수(성분 부품, B)로 다시 판정한다. 성분 부품이 없으면 None 이다.
    """
    from graph.nodes.prefilter import conflict_pairs, ingredient_parts

    보유 = 상태.get("inventory") or []
    바꿀 = (상태.get("replace_target") or {}).get("user_product_id")
    대체 = (상태.get("result") or {}).get("replacement") or {}
    후보_ids = [i["productId"] for i in 대체.get("items") or []]
    상대: dict[str, list[str]] | None = None
    if ingredient_parts() is not None:
        남은 = [항목 for 항목 in 보유 if 항목.get("user_product_id") != 바꿀]
        쌍들, _ = await conflict_pairs(후보_ids, 남은, 상태.get("product_meta") or {})
        상대 = {
            pid: [걸린["user_product_id"] for 걸린 in 쌍들.get(pid) or [] if 걸린.get("level") == "AVOID"]
            for pid in 후보_ids
        }
    return {
        "product_of": {항목["user_product_id"]: 항목["product_id"] for 항목 in 보유},
        "avoid_with": 상대,
    }


async def _돌리기(rec: dict) -> dict:
    from eval.load_synthetic import synthetic_user_id
    from graph.builder import run_scenario
    from services import user_context

    상태 = initial_state(rec, synthetic_user_id(rec["input"]["persona_id"]))
    상태.update(await user_context.load(상태["user_id"], 상태["basis"], 상태["target_profile"]))
    return await run_scenario(상태["scenario"], 상태)


async def run_record(rec: dict) -> dict:
    """레코드 하나를 실제 경로로 돌린 끝 상태.

    레코드에 적힌 최근 검색, 이전 검색, 환경 요약, 루틴 쌍은 그 레코드를 도는 동안만 둔다.
    """
    with _최근_검색_고정(rec["input"].get("recent_queries") or []):
        return await _레코드_돌리기(rec)


async def _레코드_돌리기(rec: dict) -> dict:
    if rec["input"].get("parent"):
        이전_상태 = await _돌리기(parent_record(rec))
        with _메모리에서_job_읽기(memory_jobs(rec, 이전_상태)):
            return await _돌리기(rec)
    if rec["input"].get("env_summary") is not None:
        with _환경_고정(rec["input"]["env_summary"]):
            return await _돌리기(rec)
    if rec["input"].get("routine_pairs") is not None:
        with _루틴_고정(rec["input"]["routine_pairs"]):
            return await _돌리기(rec)
    return await _돌리기(rec)


async def _한_건_실제(rec: dict) -> tuple[dict, dict]:
    상태 = await run_record(rec)
    메타 = 상태.get("product_meta") or {}
    if rec["input"].get("routine_pairs") is not None:
        메타 = {**메타, ROUTINE_KEY: await routine_context(상태)}
    return 상태.get("result") or {}, 메타


async def evaluate(기록: list[dict], 한_건: OneRun) -> dict[str, Any]:
    """성질별, 시나리오별 통과 수와 실패 사례를 모은다. 한 건이 터져도 나머지는 잰다."""
    성질_통과: dict[str, int] = defaultdict(int)
    성질_전체: dict[str, int] = defaultdict(int)
    경로_통과: dict[str, int] = defaultdict(int)
    경로_전체: dict[str, int] = defaultdict(int)
    난이도: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    태그: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    쉬움_실패: list[str] = []
    실패: list[dict] = []

    def 묶음에_더하기(rec: dict, 통과: bool) -> None:
        if rec.get("difficulty"):
            난이도[rec["difficulty"]][0] += int(통과)
            난이도[rec["difficulty"]][1] += 1
        for 하나 in dict.fromkeys(rec.get("tags") or []):
            태그[하나][0] += int(통과)
            태그[하나][1] += 1
        if rec.get("difficulty") == "easy" and not 통과:
            쉬움_실패.append(rec["id"])

    for rec in 기록:
        시나리오 = rec["input"]["scenario"]
        경로_전체[시나리오] += 1
        단계 = "실행"
        try:
            결과, 메타 = await 한_건(rec)
            # 기대 값 모양이 틀려도(예: dict 자리에 빈 목록) 이 레코드만 오류로 남긴다
            단계 = "판정"
            판정 = judge(rec["expected"], 결과, 메타)
        except Exception as e:
            실패.append({"id": rec["id"], "scenario": 시나리오, "tags": rec.get("tags") or [],
                         "stage": 단계, "error": repr(e)})
            묶음에_더하기(rec, False)
            continue

        for 키, (통과, _) in 판정.items():
            성질_전체[키] += 1
            성질_통과[키] += int(통과)
        틀린 = {키: 설명 for 키, (통과, 설명) in 판정.items() if not 통과}
        if 틀린:
            실패.append({"id": rec["id"], "scenario": 시나리오, "tags": rec.get("tags") or [],
                         "query": rec["input"].get("raw_query"), "틀린_성질": 틀린})
        else:
            경로_통과[시나리오] += 1
        묶음에_더하기(rec, not 틀린)

    return {
        "총건수": len(기록),
        "성질": {키: (성질_통과[키], 성질_전체[키]) for 키 in 성질_전체},
        "경로": {키: (경로_통과[키], 경로_전체[키]) for 키 in 경로_전체},
        "난이도": {키: tuple(값) for 키, 값 in 난이도.items()},
        "태그": {키: tuple(값) for 키, 값 in 태그.items()},
        "쉬움_실패": 쉬움_실패,
        "실패": 실패,
    }


def _비율(통과: int, 전체: int) -> str:
    return f"{통과 / 전체 * 100:.1f}%" if 전체 else "-"


def to_markdown(결과: dict, split: str, 파일들: list[str]) -> str:
    """README 의 리포트 양식(데이터, 핵심 지표, 실패 사례, 다음 조치)으로 쓴다."""
    줄 = [
        f"# 시나리오 골든셋 평가 ({date.today()})",
        "",
        "## 1. 데이터",
        "",
        f"- split: `{split}`, 레코드 {결과['총건수']}건",
        f"- 파일: {', '.join(f'`{f}`' for f in 파일들) or '없음'}",
        "",
        "## 2. 핵심 지표",
        "",
        "| 시나리오 | 모든 성질 통과 / 전체 | 통과율 |",
        "| --- | ---: | ---: |",
    ]
    for 키, (통과, 전체) in sorted(결과["경로"].items()):
        줄.append(f"| `{키}` | {통과} / {전체} | {_비율(통과, 전체)} |")
    줄 += ["", "| 성질 | 통과 / 전체 | 통과율 |", "| --- | ---: | ---: |"]
    for 키, (통과, 전체) in sorted(결과["성질"].items()):
        줄.append(f"| `{키}` | {통과} / {전체} | {_비율(통과, 전체)} |")

    # 난이도와 태그는 레코드 하나가 모든 성질을 통과했는지로 센다
    if 결과.get("난이도"):
        줄 += ["", "| 난이도 | 모든 성질 통과 / 전체 | 통과율 |", "| --- | ---: | ---: |"]
        for 키 in sorted(결과["난이도"], key=lambda k: (k != "easy", k)):
            통과, 전체 = 결과["난이도"][키]
            줄.append(f"| `{키}` | {통과} / {전체} | {_비율(통과, 전체)} |")
        쉬움_실패 = 결과.get("쉬움_실패") or []
        줄 += ["", f"쉬움인데 실패 ({len(쉬움_실패)}건): "
                   + (", ".join(f"`{i}`" for i in 쉬움_실패) if 쉬움_실패 else "없다.")]
    if 결과.get("태그"):
        줄 += ["", "| 태그 | 모든 성질 통과 / 전체 | 통과율 |", "| --- | ---: | ---: |"]
        for 키, (통과, 전체) in sorted(결과["태그"].items()):
            줄.append(f"| `{키}` | {통과} / {전체} | {_비율(통과, 전체)} |")

    실패 = 결과["실패"]
    줄 += ["", f"## 3. 실패 사례 ({len(실패)}건)", ""]
    if not 실패:
        줄.append("없다.")
    elif len(실패) < 실패_사례_최소:
        줄.append(f"(실패가 {실패_사례_최소}건보다 적다. 있는 것을 모두 싣는다)")
        줄.append("")
    for 사례 in 실패:
        태그 = f" `{' '.join(사례['tags'])}`" if 사례.get("tags") else ""
        질의 = f" {사례['query']}" if 사례.get("query") else ""
        줄.append(f"- **{사례['id']}** `{사례['scenario']}`{태그}{질의}")
        if "error" in 사례:
            줄.append(f"  - {사례.get('stage', '실행')} 중 오류: {사례['error']}")
            continue
        for 키, 설명 in 사례["틀린_성질"].items():
            줄.append(f"  - `{키}`: {설명}")
    if 실패:
        줄 += ["", "원인 추정:", "", "- (여기에 적는다)"]

    줄 += ["", "## 4. 다음 조치", "", "- (여기에 적는다)"]
    return "\n".join(줄)


def main() -> None:
    ap = argparse.ArgumentParser(description="시나리오 골든셋 평가")
    ap.add_argument("--split", default="test", choices=["dev", "test", "all"])
    ap.add_argument("--only", help="이 id 하나만 돌린다")
    ap.add_argument("--limit", type=int, help="앞에서 N건만 돌린다")
    ap.add_argument("--version", default="all",
                    help="골든셋 버전(v1, v2 등). 파일 이름 끝으로 고른다. 기본은 all")
    ap.add_argument("--out", help="리포트 경로. '-' 면 화면에만 낸다. "
                                  "기본은 eval/reports/scenario_<오늘>.md")
    args = ap.parse_args()

    split = None if args.split == "all" else args.split
    버전 = None if args.version == "all" else args.version
    기록, 파일들 = read_golden(split, args.only, 버전)
    if args.limit:
        기록 = 기록[:args.limit]
    if not 기록:
        print(f"돌릴 레코드가 없다: {GOLDEN_DIR} (split={args.split}, only={args.only}, "
              f"version={args.version})")
        return

    본문 = to_markdown(asyncio.run(evaluate(기록, _한_건_실제)), args.split, 파일들)
    if args.out == "-":
        print(본문)
        return
    경로 = Path(args.out) if args.out else REPORT_DIR / f"scenario_{date.today():%Y%m%d}.md"
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_text(본문 + "\n", encoding="utf-8")
    print(f"저장: {경로}")


if __name__ == "__main__":
    main()
