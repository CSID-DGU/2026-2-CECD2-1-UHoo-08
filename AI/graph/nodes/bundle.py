"""칸별 후보로 예산 안의 세트 조합을 고른다. 고르는 규칙은 rules/bundle_pick.py.

READS:  budget_plan, candidates, scored, product_meta, query_spec
WRITES: bundles, bundle_slots

    bundles       contracts.result.BundleOption 모양의 dict. Compose 가 그대로 싣는다.
                  조합 이름 옆에 붙는 설명(description)도 여기서 만든다
    bundle_slots  칸마다 바꿀 수 있는 후보 (BundleSlot, by_alias). 스냅샷에 남아
                  BE 가 칸 교체 후보 · 교체 합계를 이것으로 계산한다

칸은 Retrieve 칸별 검색이 후보에 붙인 slot_key 로 안다. 가격을 모르는 후보는 쓰지 않는다.
합계를 낼 수 없고, 교체 후보로도 보여 줄 수 없다(BundleSlotCandidate 계약).
"""
from __future__ import annotations

import logging

from contracts.query_spec import Target
from contracts.result import BundleSlot, BundleSlotCandidate
from graph.state import GraphState
from rules.bundle_pick import pick
from rules.guard_rules import fallback_summary

logger = logging.getLogger(__name__)

# 칸 교체 화면에 보여 줄 후보 수
교체_후보_수 = 10

_단계_수 = {2: "두", 3: "세", 4: "네", 5: "다섯"}
_설명 = {
    "알뜰형": "균형형과 점수 차이가 크지 않으면서 가장 저렴해요",
    "가성비형": "쓰는 돈에 비해 점수가 가장 높아요",
    "다른 조합": "평균 점수가 높은 순으로 더 고른 조합이에요",
    "최저가 조합": "모든 단계를 채울 수 있는 가장 저렴한 조합이에요",
}


def slot_options(state: GraphState) -> list[dict]:
    """budget_plan 순서대로 칸마다 [{product_id, price, score, name}] (점수 높은 순)."""
    점수 = {s["product_id"]: s for s in state.get("scored") or []}
    메타 = state.get("product_meta") or {}
    칸_of: dict[str, str] = {}
    for 후보 in state.get("candidates") or []:
        if 후보.get("slot_key"):
            칸_of.setdefault(후보["product_id"], 후보["slot_key"])

    칸들 = []
    for 칸 in state.get("budget_plan") or []:
        옵션 = []
        for pid, s in 점수.items():
            가격 = (메타.get(pid) or {}).get("price")
            if 칸_of.get(pid) != 칸["slot_key"] or 가격 is None:
                continue
            옵션.append({"product_id": pid, "price": int(가격), "score": int(s["total"]),
                       "name": (메타.get(pid) or {}).get("name") or ""})
        옵션.sort(key=lambda o: (-o["score"], o["price"], o["product_id"]))
        칸들.append({**칸, "options": 옵션})
    return 칸들


def _카드(칸: dict, 옵션: dict, 점수: dict, 메타: dict, 인기: bool) -> dict:
    m = 메타.get(옵션["product_id"]) or {}
    점수들 = (점수.get(옵션["product_id"]) or {}).get("breakdown") or []
    return {
        "product_id": 옵션["product_id"],
        "name": m.get("name") or "",
        "brand": m.get("brand") or "",
        "image_url": m.get("image_url"),
        "price": 옵션["price"],
        "total_score": 옵션["score"],
        "breakdown": 점수들,
        # 세트 카드에는 LLM 이유 문장을 쓰지 않는다. 요약도 점수 항목으로 만든 규칙 요약이다.
        # 인기 기준은 점수 대신 평점을 보여 주는 화면이라 요약을 싣지 않는다
        "summary": None if 인기 else fallback_summary(점수들),
        "slot_key": 칸["slot_key"],
        "slot_label": 칸["label"],
    }


def describe(label: str, 칸_수: int) -> str | None:
    """조합 성격 이름(rules/bundle_pick.py)에 맞는 설명 한 줄. 모르는 이름이면 None."""
    if label == "균형형":
        수 = _단계_수.get(칸_수)
        return f"{수} 단계 점수가 고르게 높아요" if 수 else "모든 단계 점수가 고르게 높아요"
    if label.endswith(" 집중형"):
        return f"{label.removesuffix(' 집중형')} 점수를 가장 높게 맞췄어요"
    return _설명.get(label)


async def bundle(state: GraphState) -> dict:
    칸들 = slot_options(state)
    총액 = ((state.get("query_spec") or {}).get("budget") or {}).get("total")
    고른 = pick(칸들, 총액)

    빈_칸 = [c["label"] for c in 칸들 if not c["options"]]
    if 빈_칸:
        logger.warning("bundle: 후보가 없는 칸 %s 는 빼고 조합했다.", 빈_칸)

    점수 = {s["product_id"]: s for s in state.get("scored") or []}
    메타 = state.get("product_meta") or {}
    인기 = (state.get("query_spec") or {}).get("target") == Target.POPULAR.value
    세트들 = [
        {
            "label": b["label"],
            "description": describe(b["label"], len(b["picks"])),
            "total_price": b["total_price"],
            "over_budget_reason": b["over_budget_reason"],
            "items": [_카드(칸, 옵션, 점수, 메타, 인기) for 칸, 옵션 in b["picks"]],
        }
        for b in 고른
    ]
    교체_후보 = [
        BundleSlot(
            slot_key=c["slot_key"], label=c["label"],
            candidates=[BundleSlotCandidate(product_id=o["product_id"], name=o["name"],
                                            price=o["price"], score=o["score"])
                        for o in c["options"][:교체_후보_수]],
        ).model_dump(by_alias=True)
        for c in 칸들 if c["options"]
    ]
    logger.info("bundle: 칸 %d개, 조합 %d개 %s", len(칸들), len(세트들), [b["label"] for b in 세트들])
    return {"bundles": 세트들, "bundle_slots": 교체_후보}
