"""사용자 맥락 골든셋 평가의 판정 함수와 골든 파일 모양. DB 없이 돈다."""
from eval.run_context_eval import BUNDLE_PROPERTIES, FILES, bundle_checks, pair_level, read


def _세트(label, *items, over=None):
    return {"label": label, "total_price": sum(p for _, p in items), "over_budget_reason": over,
            "items": [{"product_id": pid, "price": p, "slot_key": f"s{i}"} for i, (pid, p) in enumerate(items)]}


def test_걸린_쌍이_없으면_OK_있으면_가장_센_등급():
    assert pair_level([]) == "OK"
    assert pair_level([{"level": "SEPARATE"}, {"level": "AVOID"}]) == "AVOID"


def test_예산_안의_서로_다른_조합이면_모든_성질을_지킨다():
    세트 = [_세트("균형형", ("a", 30000), ("b", 40000)), _세트("알뜰형", ("c", 20000), ("b", 40000))]
    기대 = {"bundles_non_empty": True, "slots_filled": 2, "totals_match_items": True,
          "distinct_bundles": True, "all_within_budget": True, "excludes_owned": True,
          "no_avoid_with_owned": True}
    assert all(bundle_checks(기대, 세트, 100000, owned_ids={"z"}, avoid_ids={"y"}).values())


def test_보유_제품이나_AVOID_제품이_들어가면_실패다():
    세트 = [_세트("균형형", ("a", 30000), ("b", 40000))]
    결과 = bundle_checks({"excludes_owned": True, "no_avoid_with_owned": True}, 세트, 100000,
                       owned_ids={"a"}, avoid_ids={"b"})
    assert 결과 == {"excludes_owned": False, "no_avoid_with_owned": False}


def test_칸이_빠지거나_예산을_넘거나_같은_조합이_겹치면_실패다():
    세트 = [_세트("균형형", ("a", 60000), ("b", 50000)), _세트("다른 조합", ("b", 50000), ("a", 60000))]
    결과 = bundle_checks({"slots_filled": 3, "all_within_budget": True, "distinct_bundles": True},
                       세트, 100000, set(), set())
    assert 결과 == {"slots_filled": False, "all_within_budget": False, "distinct_bundles": False}


def test_예산_초과는_모든_조합에_이유가_있어야_한다():
    세트 = [_세트("최저가 조합", ("a", 30000), over="예산 안에서… (10,000원 초과)")]
    assert bundle_checks({"over_budget_flagged": True}, 세트, 20000, set(), set()) == {"over_budget_flagged": True}
    assert bundle_checks({"over_budget_flagged": True}, [], 20000, set(), set()) == {"over_budget_flagged": False}


def test_골든_파일은_러너가_아는_성질과_등급만_쓴다():
    for rec in read(FILES["bundle"]):
        assert set(rec["expected"]) <= BUNDLE_PROPERTIES, rec["id"]
    for rec in read(FILES["compatibility"]):
        assert rec["expected"]["level"] in {"AVOID", "SEPARATE", "OK"}, rec["id"]
    for rec in read(FILES["env"]):
        assert len(rec["input"]["days"]) == 28, rec["id"]
