"""사용자 맥락(B) 골든셋 평가. 성분 궁합 · 4주 환경 · 예산 세트.

    python -m eval.run_context_eval                       # 셋 다, 화면에만
    python -m eval.run_context_eval --out eval/reports/context_20261129.md
    python -m eval.run_context_eval --only compatibility  # 하나만

    compatibility  성분 쌍 → 충돌 등급. 실제 별칭 사전 · 충돌 규칙(DB)으로 판정한다 (exact)
    env            28일 하루 집계 → 필요한 기능 키 목록. rules/env_needs.summarize (exact)
    bundle         예산 요청 → 실제 S6 경로(Budget → Retrieve → … → Bundle)를 돌려 성질로 본다 (property)

리포트 수치는 test 로 낸다(eval/README.md). dev 는 규칙을 고칠 때 보는 칸이라 따로 적는다.
bundle 은 DB · 임베딩 · LLM(가중치 보정)을 쓴다. 합성 사용자가 적재돼 있어야 한다(eval.load_synthetic).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

GOLDEN = Path(__file__).resolve().parent / "golden"
FILES = {
    "compatibility": GOLDEN / "compatibility" / "pairs_v1.jsonl",
    "env": GOLDEN / "env" / "needs_v1.jsonl",
    "bundle": GOLDEN / "bundle" / "requests_v1.jsonl",
}

logger = logging.getLogger(__name__)


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ── 판정 (순수 함수) ─────────────────────────────────────────────

def pair_level(found: list[dict]) -> str:
    """find_pairs 결과 → 가장 센 등급. 걸린 쌍이 없으면 OK."""
    from rules.compatibility import strongest
    return strongest([p["level"] for p in found])


BUNDLE_PROPERTIES = frozenset({
    "bundles_non_empty", "slots_filled", "totals_match_items", "distinct_bundles",
    "all_within_budget", "over_budget_flagged", "excludes_owned", "no_avoid_with_owned",
})


def bundle_checks(expected: dict, bundles: list[dict], budget: int, owned_ids: set[str],
                  avoid_ids: set[str]) -> dict[str, bool]:
    """기대 성질마다 맞았는지. avoid_ids 는 보유 제품과 AVOID 로 걸린 상품 id."""
    items = [i for b in bundles for i in b.get("items") or []]
    결과: dict[str, bool] = {}
    for key, want in expected.items():
        if key == "bundles_non_empty":
            got = bool(bundles)
        elif key == "slots_filled":
            got = bool(bundles) and all(len(b.get("items") or []) == want for b in bundles)
            결과[key] = got
            continue
        elif key == "totals_match_items":
            got = all(b["total_price"] == sum(i.get("price") or 0 for i in b["items"]) for b in bundles)
        elif key == "distinct_bundles":
            sets = [frozenset(i["product_id"] for i in b["items"]) for b in bundles]
            got = len(sets) == len(set(sets))
        elif key == "all_within_budget":
            got = bool(bundles) and all(b["total_price"] <= budget and not b.get("over_budget_reason") for b in bundles)
        elif key == "over_budget_flagged":
            got = bool(bundles) and all(b.get("over_budget_reason") for b in bundles)
        elif key == "excludes_owned":
            got = not any(i["product_id"] in owned_ids for i in items)
        elif key == "no_avoid_with_owned":
            got = not any(i["product_id"] in avoid_ids for i in items)
        else:
            raise KeyError(f"모르는 성질: {key}")
        결과[key] = got == want
    return 결과


# ── 실행 ─────────────────────────────────────────────────────────

async def eval_compatibility(recs: list[dict]) -> list[dict]:
    from rules.compatibility import find_pairs
    from services.ingredient_store import canonicalize, load_rules

    규칙 = await load_rules()
    나옴 = []
    for rec in recs:
        a, b = rec["input"]["ingredient_a"], rec["input"]["ingredient_b"]
        표준 = await canonicalize({"a": [a], "b": [b]})
        got = pair_level(find_pairs(표준["a"], 표준["b"], 규칙))
        나옴.append({**rec, "got": {"level": got}, "canonical": [표준["a"], 표준["b"]],
                   "ok": got == rec["expected"]["level"]})
    return 나옴


async def eval_env(recs: list[dict]) -> list[dict]:
    from rules.env_needs import summarize

    나옴 = []
    for rec in recs:
        요약 = summarize(rec["input"].get("region"), rec["input"]["days"], date(2026, 1, 1), date(2026, 1, 28))
        got = sorted(n["key"] for n in 요약["needs"])
        나옴.append({**rec, "got": {"needs": got, "stats": 요약["stats"], "day_count": 요약["day_count"]},
                   "ok": got == sorted(rec["expected"]["needs"])})
    return 나옴


async def eval_bundle(recs: list[dict]) -> list[dict]:
    from eval.load_synthetic import synthetic_user_id
    from graph.builder import run_scenario
    from graph.nodes.prefilter import conflict_pairs, ingredient_parts
    from services import user_context

    나옴 = []
    for rec in recs:
        inp = rec["input"]
        user_id = synthetic_user_id(inp["persona_id"])
        문맥 = await user_context.load(user_id, "SELF", None)
        spec = {"request_type": "BUNDLE", "target": "SELF",
                "budget": {"total": inp["budget_total"]}, "bundle_steps": inp["bundle_steps"]}
        try:
            상태 = await run_scenario("S6_BUNDLE", {
                "job_id": f"eval-{rec['id']}", "user_id": user_id, "raw_query": "",
                "query_spec": spec, **문맥,
            })
        except Exception as e:  # 경로가 실패하면 그 레코드의 모든 성질이 실패다
            logger.exception("bundle 실행 실패 %s", rec["id"])
            나옴.append({**rec, "error": f"{type(e).__name__}: {e}", "checks": {k: False for k in rec["expected"]},
                       "ok": False})
            continue

        세트 = 상태.get("bundles") or []
        보유 = 상태.get("inventory") or []
        avoid: set[str] = set()
        ids = list({i["product_id"] for b in 세트 for i in b["items"]})
        if 보유 and ids and ingredient_parts() is not None:
            쌍들, _ = await conflict_pairs(ids, 보유, 상태.get("product_meta") or {})
            avoid = {pid for pid, ps in 쌍들.items() if any(p["level"] == "AVOID" for p in ps)}
        checks = bundle_checks(rec["expected"], 세트, inp["budget_total"],
                               {i["product_id"] for i in 보유}, avoid)
        나옴.append({**rec, "checks": checks, "ok": all(checks.values()),
                   "got": {"bundles": [{"label": b["label"], "total_price": b["total_price"],
                                        "slots": [i["slot_key"] for i in b["items"]],
                                        "over": b.get("over_budget_reason")} for b in 세트],
                           "owned": len(보유)}})
    return 나옴


# ── 리포트 ───────────────────────────────────────────────────────

def _rate(rows: list[dict]) -> str:
    if not rows:
        return "-"
    n = sum(1 for r in rows if r["ok"])
    return f"{n} / {len(rows)} ({n / len(rows) * 100:.0f}%)"


def _splits(rows: list[dict]) -> str:
    test = [r for r in rows if r["split"] == "test"]
    dev = [r for r in rows if r["split"] == "dev"]
    return f"| {_rate(test)} | {_rate(dev)} | {_rate(rows)} |"


def report(results: dict[str, list[dict]], today: str) -> str:
    out = [f"# 사용자 맥락 골든셋 평가 ({today})", "",
           "성분 궁합 · 4주 환경 · 예산 세트. 정답은 지금 규칙을 베끼지 않고 일반적인 성분 · 날씨 안내 기준으로 붙였다",
           "(`eval/prompts/context_golden_v1.md`). 리포트 수치는 **test** 다.", "",
           "| 골든셋 | test | dev | 전체 |", "| --- | ---: | ---: | ---: |"]
    이름 = {"compatibility": "성분 궁합 (성분 쌍 → 등급)", "env": "4주 환경 (→ 필요한 기능)",
          "bundle": "예산 세트 (요청 → 조합 성질)"}
    for key, rows in results.items():
        out.append(f"| {이름[key]} {_splits(rows)}")

    if "compatibility" in results:
        rows = results["compatibility"]
        out += ["", "## 성분 궁합", ""]
        표 = Counter((r["expected"]["level"], r["got"]["level"]) for r in rows)
        out += ["| 기대 \\ 판정 | AVOID | SEPARATE | OK |", "| --- | ---: | ---: | ---: |"]
        for want in ("AVOID", "SEPARATE", "OK"):
            out.append(f"| {want} | " + " | ".join(str(표[(want, got)]) for got in ("AVOID", "SEPARATE", "OK")) + " |")
        별칭 = [r for r in rows if "alias" in (r.get("tags") or [])]
        out += ["", f"- 별칭 표기(영문 · 약어) 쌍: {_rate(별칭)}"]
        틀린 = [r for r in rows if not r["ok"]]
        if 틀린:
            out += ["", f"틀린 쌍 {len(틀린)}개", ""]
            for r in 틀린:
                a, b = r["input"]["ingredient_a"], r["input"]["ingredient_b"]
                out.append(f"- **{r['id']}** `{r['split']}` {a} + {b} — 기대 `{r['expected']['level']}` · 판정 "
                           f"`{r['got']['level']}`. {r.get('note') or ''}")

    if "env" in results:
        out += ["", "## 4주 환경", ""]
        for r in results["env"]:
            mark = "✅" if r["ok"] else "❌"
            out.append(f"- {mark} **{r['id']}** `{r['split']}` {r.get('note')}  ")
            out.append(f"  기대 `{r['expected']['needs']}` · 판정 `{r['got']['needs']}` · 관측 {r['got']['day_count']}일 · "
                       f"일수 {r['got']['stats']}")

    if "bundle" in results:
        rows = results["bundle"]
        out += ["", "## 예산 세트", "", "| 성질 | 맞음 / 전체 |", "| --- | ---: |"]
        성질 = sorted({k for r in rows for k in r["checks"]})
        for k in 성질:
            있는 = [r for r in rows if k in r["checks"]]
            out.append(f"| `{k}` | {sum(1 for r in 있는 if r['checks'][k])} / {len(있는)} |")
        out += [""]
        for r in rows:
            mark = "✅" if r["ok"] else "❌"
            inp = r["input"]
            단계 = "·".join(s["label"] for s in inp["bundle_steps"])
            out.append(f"- {mark} **{r['id']}** `{r['split']}` {inp['persona_id']} {inp['budget_total']:,}원 {단계}"
                       f" — {r.get('note') or ''}")
            if r.get("error"):
                out.append(f"  - 실행 실패: {r['error']}")
                continue
            세트 = r["got"]["bundles"]
            out.append(f"  - 조합 {len(세트)}개: " + ", ".join(f"{b['label']} {b['total_price']:,}원" for b in 세트)
                       + f" · 보유 제품 {r['got']['owned']}개")
            for k, v in r["checks"].items():
                if not v:
                    out.append(f"  - ❌ `{k}`")
    return "\n".join(out) + "\n"


async def main_async(only: str | None) -> dict[str, list[dict]]:
    실행 = {"compatibility": eval_compatibility, "env": eval_env, "bundle": eval_bundle}
    results = {}
    for key, fn in 실행.items():
        if only and key != only:
            continue
        results[key] = await fn(read(FILES[key]))
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=list(FILES))
    parser.add_argument("--out", help="리포트를 저장할 경로 (.md)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    results = asyncio.run(main_async(args.only))
    text = report(results, date.today().isoformat())
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
