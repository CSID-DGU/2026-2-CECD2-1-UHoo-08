"""합성 데이터와 골든셋의 형식을 검사한다.

형식이 어긋나도 파일은 그냥 읽힌다. 그래서 어긋남은 데이터를 쓰는 쪽에서
"결과가 이상한데 왜인지 모르겠다"로 나타난다. 가장 자주 겪게 될 것은
상품 마스터에 없는 product_id 다. 적재까지는 되지만 PreFilter 가 그 제품을
찾지 못해, 보유 제품이 하나도 없는 사람처럼 동작한다.

    python -m eval.validate         형식만 본다. DB 없이 돈다
    python -m eval.validate --db    product_id 가 실제로 있는지까지 본다

규칙은 eval/README.md 에 적혀 있다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parent.parent

SYNTHETIC = AI_ROOT / "data" / "synthetic"
GOLDEN = AI_ROOT / "eval" / "golden"

# 폴더 이름 → id 접두어. 폴더 이름을 그대로 쓰면 personas-0001 처럼 읽히므로
# 네 곳만 따로 적는다. 골든셋은 폴더 이름 뒤에 -g 를 붙인다.
SYNTHETIC_PREFIX = {
    "personas": "persona",
    "queries": "query",
    "feedback": "feedback",
    "env": "env",
    "trend": "trend",
}

SPLITS = {"dev", "test"}
# 시나리오 골든셋의 난이도. 정하는 규칙은 eval/prompts/scenario_difficulty_v1.md
DIFFICULTIES = {"easy", "hard"}
SOURCES = {"claude", "manual", "real"}
CHECKS = {"exact", "contains", "property"}
# user_products.usage_type 의 DB CHECK 와 같은 세 값. 조회·좋아요·온보딩 제품은 다른 테이블에 있어
# 보유 제품(inventory)으로 적을 수 없다. 여기서 막지 않으면 적재할 때 CHECK 에 걸려 실패한다.
USAGE_TYPES = {"USING", "USED", "DISCARDED"}


def _접두어(path: Path) -> str | None:
    """이 파일의 레코드가 가져야 할 id 접두어."""
    try:
        상대 = path.relative_to(AI_ROOT)
    except ValueError:
        return None
    부분 = 상대.parts
    if 부분[:2] == ("data", "synthetic") and len(부분) > 3:
        return SYNTHETIC_PREFIX.get(부분[2])
    if 부분[:2] == ("eval", "golden") and len(부분) > 3:
        return f"{부분[2]}-g"
    return None


def _레코드_검사(rec: dict, 접두어: str, 골든: bool, 파일: str = "") -> list[str]:
    문제: list[str] = []

    아이디 = rec.get("id")
    if not isinstance(아이디, str):
        문제.append("id 가 없다")
    elif not re.fullmatch(rf"{re.escape(접두어)}-\d{{4,}}", 아이디):
        문제.append(f"id 가 {접두어}-0001 모양이 아니다: {아이디!r}")

    if rec.get("split") not in SPLITS:
        문제.append(f"split 은 dev 또는 test 다: {rec.get('split')!r}")
    if rec.get("source") not in SOURCES:
        문제.append(f"source 는 claude·manual·real 중 하나다: {rec.get('source')!r}")

    if 골든:
        for 키 in ("input", "expected", "check"):
            if 키 not in rec:
                문제.append(f"골든셋인데 {키} 가 없다")
        if "check" in rec and rec["check"] not in CHECKS:
            문제.append(f"check 는 exact·contains·property 중 하나다: {rec['check']!r}")
        # 시나리오 골든셋은 평가 러너가 판정할 수 있는 성질만 쓴다. 모르는 키를 쓰면
        # 러너가 그 레코드를 실패로 세어, 데이터 실수가 추천 품질 문제로 보인다.
        # 피드백 골든셋(feedback_*.jsonl)은 피드백 러너의 성질을 쓴다.
        if 접두어 == "scenario-g" and isinstance(rec.get("expected"), dict):
            from eval import feedback_checks, scenario_checks

            아는 = (feedback_checks.PROPERTY_KEYS if 파일.startswith("feedback_")
                    else scenario_checks.PROPERTY_KEYS)
            모르는 = sorted(set(rec["expected"]) - 아는)
            if 모르는:
                문제.append(f"시나리오 골든셋에 모르는 성질이 있다: {모르는}")
            # 난이도는 리포트의 난이도별 표에 쓴다. 다른 값이면 그 표에서 빠진다
            if not 파일.startswith("feedback_") and "difficulty" in rec \
                    and rec["difficulty"] not in DIFFICULTIES:
                문제.append(f"difficulty 는 easy 또는 hard 다: {rec['difficulty']!r}")

        if 접두어 == "recognize-g":
            문제 += _사진_인식_검사(rec)

    for i, 보유 in enumerate(rec.get("inventory") or []):
        if not isinstance(보유, dict) or not 보유.get("product_id"):
            문제.append(f"inventory[{i}] 에 product_id 가 없다")
            continue
        사용 = 보유.get("usage_type")
        if 사용 is not None and 사용 not in USAGE_TYPES:
            문제.append(f"inventory[{i}].usage_type 이 알 수 없는 값이다: {사용!r}")

    return 문제


def _사진_인식_검사(rec: dict) -> list[str]:
    """사진 인식 골든셋. 사진 파일이 있는지, 정답 자리가 맞는지 본다."""
    from eval.run_recognize_eval import NOT_IN_MASTER, TAGS, UNKNOWN

    문제: list[str] = []
    사진 = (rec.get("input") or {}).get("image") if isinstance(rec.get("input"), dict) else None
    if not isinstance(사진, str) or not 사진:
        문제.append("input.image 에 사진 경로가 없다")
    elif not (AI_ROOT / 사진).is_file():
        문제.append(f"사진 파일이 없다: {사진}")
    elif not 사진.startswith("eval/assets/recognize/") or not 사진.lower().endswith((".jpg", ".jpeg")):
        문제.append(f"사진은 eval/assets/recognize/ 의 JPEG 다: {사진}")

    정답 = rec.get("expected", {}).get("product_id") if isinstance(rec.get("expected"), dict) else None
    if 정답 != UNKNOWN and not _상품_id_같다(정답):
        문제.append(f"expected.product_id 는 상품 id 나 {UNKNOWN} 다: {정답!r}")

    # 모양이 틀리면 아래 비교가 예외로 멈춰 나머지 줄을 검사하지 못한다
    태그 = rec.get("tags")
    if 태그 is None:
        태그 = []
    if not isinstance(태그, list) or not all(isinstance(t, str) for t in 태그):
        문제.append(f"tags 는 문자열 목록이다: {태그!r}")
        return 문제
    if (정답 == UNKNOWN) != (NOT_IN_MASTER in 태그):
        문제.append(f"expected.product_id 가 {UNKNOWN} 이면 태그 {NOT_IN_MASTER} 를, 아니면 그 태그를 빼고 쓴다")
    모르는 = sorted(set(태그) - TAGS)
    if 모르는:
        문제.append(f"사진 인식 골든셋에 모르는 태그가 있다: {모르는}")
    return 문제


_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def _상품_id_같다(v: object) -> bool:
    """상품 id 는 UUID 다. 길이만 보면 캡션 같은 긴 문장도 상품 id 로 모은다."""
    return isinstance(v, str) and bool(_UUID.fullmatch(v))


def _상품_id_모으기(rec: dict) -> set[str]:
    ids = {보유["product_id"] for 보유 in (rec.get("inventory") or [])
           if isinstance(보유, dict) and 보유.get("product_id")}
    for 키 in ("expected", "input"):
        값 = rec.get(키)
        if isinstance(값, dict):
            for 칸 in 값.values():
                # 목록(must_exclude), 키가 상품 id 인 dict(must_exclude_reason),
                # 상품 id 하나(base_product_id)를 모두 모은다
                if isinstance(칸, list):
                    ids.update(v for v in 칸 if _상품_id_같다(v))
                elif isinstance(칸, dict):
                    ids.update(k for k in 칸 if _상품_id_같다(k))
                elif _상품_id_같다(칸):
                    ids.add(칸)
    return ids


def _대신하기_검사(대신: list[tuple[str, dict]], 시나리오: dict[str, dict]) -> list[str]:
    """replaces 가 가리키는 예전 레코드를 본다. 시나리오 러너가 이 레코드를 빼고 돈다.

    가리키는 곳이 틀리면 엉뚱한 문제가 평가에서 조용히 빠진다. split 이 다르면 dev 를 보고 고친
    것이 test 수치에 섞인다.
    """
    문제: list[str] = []
    본_대신: dict[str, str] = {}
    for 위치, rec in 대신:
        예전_id = rec["replaces"]
        예전 = 시나리오.get(예전_id) if isinstance(예전_id, str) else None
        if 예전 is None or 예전_id == rec.get("id"):
            문제.append(f"{위치}: replaces 가 시나리오 골든셋에 있는 다른 레코드의 id 가 아니다: {예전_id!r}")
            continue
        if 예전.get("split") != rec.get("split"):
            문제.append(f"{위치}: 대신하는 레코드와 split 이 다르다: {예전_id}")
        if 예전_id in 본_대신:
            문제.append(f"{위치}: {예전_id} 를 대신하는 레코드가 이미 있다 ({본_대신[예전_id]})")
        본_대신[예전_id] = 위치
    return 문제


def collect(roots: tuple[Path, ...] = (SYNTHETIC, GOLDEN)) -> tuple[list[str], set[str]]:
    """검사 결과와, 데이터가 참조하는 상품 id 를 돌려준다."""
    문제: list[str] = []
    본_아이디: dict[str, str] = {}
    상품_ids: set[str] = set()
    시나리오: dict[str, dict] = {}
    대신: list[tuple[str, dict]] = []

    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.jsonl")):
            접두어 = _접두어(path)
            if 접두어 is None:
                문제.append(f"{path}: 규칙에 없는 자리다. eval/README.md 의 폴더를 쓴다")
                continue
            골든 = "golden" in path.parts

            for 줄번호, 줄 in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if not 줄.strip():
                    continue
                위치 = f"{path.relative_to(AI_ROOT)}:{줄번호}"
                try:
                    rec = json.loads(줄)
                except json.JSONDecodeError as e:
                    문제.append(f"{위치}: JSON 이 아니다 ({e.msg})")
                    continue
                if not isinstance(rec, dict):
                    문제.append(f"{위치}: 한 줄에 객체 하나여야 한다")
                    continue

                for 사유 in _레코드_검사(rec, 접두어, 골든, path.name):
                    문제.append(f"{위치}: {사유}")

                아이디 = rec.get("id")
                if isinstance(아이디, str):
                    if 아이디 in 본_아이디:
                        문제.append(f"{위치}: id 가 겹친다 ({본_아이디[아이디]} 에도 있다)")
                    else:
                        본_아이디[아이디] = 위치

                # 피드백 골든셋은 다른 러너가 돌아 대신하기가 없다
                if 접두어 == "scenario-g" and not path.name.startswith("feedback_"):
                    if isinstance(아이디, str):
                        시나리오[아이디] = rec
                    if "replaces" in rec:
                        대신.append((위치, rec))

                상품_ids |= _상품_id_모으기(rec)

    문제 += _대신하기_검사(대신, 시나리오)
    return 문제, 상품_ids


def _없는_상품(ids: set[str]) -> list[str]:
    """상품 마스터에 실제로 있는지 본다. DB 가 필요해 기본 검사에서 뺐다."""
    if not ids:
        return []
    from db.supabase_client import get_supabase

    sb = get_supabase()
    있는: set[str] = set()
    목록 = sorted(ids)
    for i in range(0, len(목록), 200):
        묶음 = 목록[i:i + 200]
        행 = (sb.table("products").select("product_id")
              .in_("product_id", 묶음).execute()).data or []
        있는 |= {r["product_id"] for r in 행}
    return sorted(ids - 있는)


def main() -> None:
    ap = argparse.ArgumentParser(description="합성 데이터·골든셋 형식 검사")
    ap.add_argument("--db", action="store_true",
                    help="product_id 가 상품 마스터에 있는지까지 본다")
    args = ap.parse_args()

    문제, 상품_ids = collect()

    if args.db:
        for pid in _없는_상품(상품_ids):
            문제.append(f"상품 마스터에 없는 product_id: {pid}")

    if 문제:
        print(f"문제 {len(문제)}건\n")
        for 줄 in 문제:
            print(f"  {줄}")
        sys.exit(1)

    print(f"통과. 상품 id {len(상품_ids)}개를 참조한다.")


if __name__ == "__main__":
    main()
