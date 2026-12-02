"""조건 수정 전후의 순위 변화를 낸다.

READS:  scored, parent_result, candidates
WRITES: scored, rank_changes

이전 결과 카드의 순위(1부터)와 이번 점수 상위 몇 개의 순위를 비교한다.
    이전에 없던 상품    NEW, 순위 차이는 없다
    차이 = 이전 순위 - 이번 순위. 양수면 UP, 음수면 DOWN, 0 이면 SAME

줄 세우기는 Score 가 이미 했다. 여기서는 예산 밖으로 채운 후보(Retrieve 가 over_budget 을
단 것)만 예산을 지킨 후보 뒤로 보낸다. 두 묶음 안의 순서는 점수 순 그대로다. 예산을 낮춰
달라고 했는데 예산을 넘는 상품이 맨 위에 오지 않게 하려는 것이다.
"""
from __future__ import annotations

from graph.state import GraphState

# 비교하는 이번 결과 수. 결과 카드 수와 같다
비교_수 = 10


def rank_changes(이전_카드: list[dict], 이번: list[dict]) -> dict[str, dict]:
    이전_순위 = {}
    for 순위, 카드 in enumerate(이전_카드, start=1):
        이전_순위.setdefault(카드.get("productId"), 순위)

    변화: dict[str, dict] = {}
    for 순위, 점수 in enumerate(이번[:비교_수], start=1):
        pid = 점수["product_id"]
        전 = 이전_순위.get(pid)
        if 전 is None:
            변화[pid] = {"change": "NEW", "rank_delta": None}
            continue
        차이 = 전 - 순위
        변화[pid] = {
            "change": "UP" if 차이 > 0 else "DOWN" if 차이 < 0 else "SAME",
            "rank_delta": 차이,
        }
    return 변화


def within_budget_first(점수들: list[dict], 후보들: list[dict]) -> list[dict]:
    밖 = {후보["product_id"] for 후보 in 후보들 if 후보.get("over_budget")}
    if not 밖:
        return 점수들
    return sorted(점수들, key=lambda 점수: 점수["product_id"] in 밖)


async def rerank(state: GraphState) -> dict:
    이전_카드 = (state.get("parent_result") or {}).get("items") or []
    점수들 = within_budget_first(state.get("scored") or [], state.get("candidates") or [])
    return {"scored": 점수들, "rank_changes": rank_changes(이전_카드, 점수들)}
