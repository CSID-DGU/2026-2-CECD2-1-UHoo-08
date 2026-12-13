"""사진 인식 골든셋으로 제품명 면의 상품 매칭을 잰다.

    python -m eval.run_recognize_eval --live --split all --dump eval/reports/recognize_answers_v1.json
        사진 모델을 실제로 불러 답을 받고, 답을 파일로 저장한 뒤 매칭까지 잰다
    python -m eval.run_recognize_eval --load eval/reports/recognize_answers_v1.json --out -
        저장한 답으로 매칭만 다시 잰다. 사진 모델을 부르지 않는다
    python -m eval.run_recognize_eval --find "네오 쿠션"
        골든셋의 정답 상품 id 를 찾는다. 이름이나 브랜드에 이 말이 든 상품을 보여 준다

매칭 규칙을 바꿀 때마다 사진 모델을 다시 부르지 않도록, 모델의 답과 매칭을 나눈다.
같은 답으로 매칭 방식(--matcher)만 바꿔 나란히 잴 수 있다. 상품 목록은 매번 DB 에서
읽기만 한다.

    ko      포장에서 읽은 이름(한글 표기 포함)을 상품 이름과 자모로만 견준다. 예전 방식
    both    영문으로 읽은 이름을 상품의 영문 제품명과도 견주고 더 잘 맞는 쪽을 쓴다. 서비스 방식

레코드마다 이렇게 판정한다.
    마스터에 있는 제품     정답 상품이 후보 1위인지(Top-1), 후보 3개 안에 있는지(Top-3)
    마스터에 없는 제품     후보가 없어야 맞다. 후보를 하나라도 내면 엉뚱한 후보다
                           (expected.product_id 가 UNKNOWN, 태그 not_in_master)
모델 호출이 실패한 레코드는 후보가 없는 것으로 센다. 저장한 답에 아예 없는 레코드는 잰 적이
없는 것이라 지표에서 빼고, 리포트에 빠진 레코드로 따로 적는다.

수치는 test 로 낸다. 매칭 규칙의 기준값은 dev 를 보고만 정한다.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Awaitable, Callable, Mapping, Sequence

AI_ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = Path(__file__).resolve().parent / "golden" / "recognize"
REPORT_DIR = Path(__file__).resolve().parent / "reports"

# 골든셋에서 마스터에 없는 제품의 정답 자리
UNKNOWN = "UNKNOWN"
NOT_IN_MASTER = "not_in_master"
# 골든셋에 쓰는 태그
TAGS = {"en_only", "ko_only", "mixed", NOT_IN_MASTER, "hard_photo"}
MATCHERS = ("ko", "both")

# 리포트의 실패 사례에 싣는 후보 수
_보일_후보_수 = 3
# 동시에 사진 모델에 묻는 수
_동시_호출 = 3
# 실패 사례에 싣는 모델의 답 키. 사진 모델의 답 키 그대로다
_읽은_키 = ("brand", "brand_en", "brand_ko", "product_name", "product_name_ko")

# 사진 바이트 → 모델의 답
ReadName = Callable[[bytes], Awaitable[dict]]


def read_golden(split: str | None = None, only: str | None = None) -> tuple[list[dict], list[str]]:
    """골든셋 레코드와 읽은 파일 이름. split 이 None 이면 모두 읽는다."""
    기록: list[dict] = []
    파일들: list[str] = []
    for 경로 in sorted(GOLDEN_DIR.glob("*.jsonl")):
        읽은 = [json.loads(줄) for 줄 in 경로.read_text(encoding="utf-8").splitlines() if 줄.strip()]
        읽은 = [rec for rec in 읽은 if (split is None or rec.get("split") == split)
               and (only is None or rec.get("id") == only)]
        if 읽은:
            기록 += 읽은
            파일들.append(경로.name)
    return 기록, 파일들


def _코드_버전() -> str:
    """리포트와 저장한 답에 적을 커밋. 프롬프트 버전을 따로 매기지 않으므로 커밋으로 가리킨다."""
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=True, cwd=Path(__file__).parent,
        ).stdout.strip()
    except Exception:
        return "알 수 없음"


async def read_answers(기록: Sequence[dict], 읽기: ReadName) -> dict[str, dict]:
    """레코드마다 사진을 다듬어 모델에 묻는다. id → 모델의 답. 실패하면 {"error": 이유}."""
    from services import photo_loader

    제한 = asyncio.Semaphore(_동시_호출)

    async def 한_장(rec: dict) -> tuple[str, dict]:
        async with 제한:
            try:
                원본 = (AI_ROOT / rec["input"]["image"]).read_bytes()
                사진 = await asyncio.to_thread(photo_loader.prepare, 원본)
                return rec["id"], await 읽기(사진)
            except Exception as 오류:
                return rec["id"], {"error": f"{type(오류).__name__}: {오류}"}

    return dict(await asyncio.gather(*(한_장(rec) for rec in 기록)))


def save_answers(경로: Path, 답들: Mapping[str, dict]) -> None:
    경로.parent.mkdir(parents=True, exist_ok=True)
    내용 = {"commit": _코드_버전(), "date": str(date.today()), "answers": dict(답들)}
    경로.write_text(json.dumps(내용, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_answers(경로: Path) -> tuple[dict[str, dict], str]:
    """저장한 답과, 답을 받은 커밋."""
    내용 = json.loads(경로.read_text(encoding="utf-8"))
    return 내용["answers"], 내용.get("commit") or "알 수 없음"


def candidates(답: Mapping[str, Any], 상품들: Sequence[Mapping[str, Any]], matcher: str) -> list:
    """매칭 방식으로 후보를 고른다. 모델 호출이 실패한 답은 후보가 없다."""
    from rules import name_matching

    if "error" in 답:
        return []
    if matcher not in MATCHERS:
        raise ValueError(f"모르는 매칭 방식: {matcher}")
    return name_matching.match(답, 상품들, use_en=matcher == "both")


def judge(rec: dict, 후보들: Sequence[Any]) -> dict:
    """레코드 하나의 판정. 후보는 name_matching.Candidate 목록이다."""
    정답 = rec["expected"]["product_id"]
    ids = [str(후보.product.get("id")) for 후보 in 후보들]
    if 정답 == UNKNOWN:
        return {"in_master": False, "wrong": bool(ids), "none": not ids}
    return {
        "in_master": True,
        "top1": ids[:1] == [정답],
        "top3": 정답 in ids[:3],
        "none": not ids,
    }


def _묶음() -> dict[str, int]:
    return {"in": 0, "top1": 0, "top3": 0, "none": 0, "out": 0, "wrong": 0}


def _더하기(묶음: dict[str, int], 판정: dict) -> None:
    if 판정["in_master"]:
        묶음["in"] += 1
        묶음["top1"] += 판정["top1"]
        묶음["top3"] += 판정["top3"]
        묶음["none"] += 판정["none"]
    else:
        묶음["out"] += 1
        묶음["wrong"] += 판정["wrong"]


def evaluate(
    기록: Sequence[dict],
    답들: Mapping[str, dict],
    상품들: Sequence[Mapping[str, Any]],
    matcher: str,
) -> dict[str, Any]:
    """split 별, 태그별 지표와 실패 사례. 모델을 부르지 않는다.

    답들에 없는 레코드는 지표에 넣지 않고 missing 에 id 를 남긴다. 후보가 없는 것으로 세면
    마스터에 없는 제품은 재지 않고도 맞힌 것이 된다.
    """
    이름 = {str(상품.get("id")): 상품 for 상품 in 상품들}
    split별: dict[str, dict[str, int]] = defaultdict(_묶음)
    태그별: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(_묶음))
    실패: dict[str, list[dict]] = defaultdict(list)
    빠짐: list[str] = []

    for rec in 기록:
        답 = 답들.get(rec["id"])
        if 답 is None:
            빠짐.append(rec["id"])
            continue
        후보들 = candidates(답, 상품들, matcher)
        판정 = judge(rec, 후보들)
        split = rec.get("split", "dev")
        _더하기(split별[split], 판정)
        for 태그 in rec.get("tags") or []:
            _더하기(태그별[split][태그], 판정)

        틀림 = 판정["wrong"] if not 판정["in_master"] else not 판정["top1"]
        if 틀림:
            정답 = rec["expected"]["product_id"]
            상품 = 이름.get(정답)
            실패[split].append({
                "id": rec["id"],
                "tags": rec.get("tags") or [],
                "expected": 정답,
                "expected_name": f"{상품.get('brand')} {상품.get('name')}" if 상품 else None,
                "expected_name_en": 상품.get("name_en") if 상품 else None,
                "top3": 판정.get("top3", False),
                "error": 답.get("error"),
                "read": {키: 답.get(키) for 키 in _읽은_키 if 답.get(키)},
                "candidates": [
                    {"id": str(후보.product.get("id")), "brand": 후보.product.get("brand"),
                     "name": 후보.product.get("name"), "name_en": 후보.product.get("name_en"),
                     "confidence": 후보.confidence, "matched_by": 후보.matched_by}
                    for 후보 in 후보들[:_보일_후보_수]
                ],
            })

    return {"split": dict(split별), "tag": {k: dict(v) for k, v in 태그별.items()},
            "failures": dict(실패), "missing": 빠짐}


def _비율(수: int, 전체: int) -> str:
    return f"{수} / {전체} ({수 / 전체 * 100:.1f}%)" if 전체 else "-"


def _지표_줄(이름: str, 묶음: Mapping[str, int]) -> str:
    return (f"| {이름} | {_비율(묶음['top1'], 묶음['in'])} | {_비율(묶음['top3'], 묶음['in'])} "
            f"| {_비율(묶음['none'], 묶음['in'])} | {_비율(묶음['wrong'], 묶음['out'])} |")


def to_markdown(결과: dict, matcher: str, 파일들: list[str], 답_커밋: str) -> str:
    """README 의 리포트 양식(데이터, 핵심 지표, 실패 사례, 다음 조치)으로 쓴다."""
    머리 = "| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |\n| --- | --- | --- | --- | --- |"
    줄 = [
        f"# 사진 인식 골든셋 평가 ({date.today()})",
        "",
        "## 1. 데이터",
        "",
        f"- 파일: {', '.join(f'`{f}`' for f in 파일들) or '없음'}",
        f"- 매칭 방식: `{matcher}`",
        f"- 모델의 답을 받은 커밋: `{답_커밋}`, 매칭을 잰 커밋: `{_코드_버전()}`",
    ]
    for split, 묶음 in sorted(결과["split"].items()):
        줄.append(f"- `{split}`: 마스터에 있는 제품 {묶음['in']}장, 없는 제품 {묶음['out']}장")
    if 결과["missing"]:
        줄.append(f"- 저장한 답에 없어 지표에서 뺀 레코드 {len(결과['missing'])}건: "
                  f"{', '.join(f'`{아이디}`' for 아이디 in 결과['missing'])}")

    줄 += ["", "## 2. 핵심 지표", "", "Top-1, Top-3, 후보 없음은 마스터에 있는 제품 중 비율이다.", ""]
    for split, 묶음 in sorted(결과["split"].items()):
        줄 += [f"### `{split}`", "", 머리, _지표_줄("전체", 묶음)]
        for 태그, 태그_묶음 in sorted(결과["tag"].get(split, {}).items()):
            줄.append(_지표_줄(f"`{태그}`", 태그_묶음))
        줄.append("")

    줄 += ["## 3. 실패 사례", "", "1위가 정답이 아니거나, 마스터에 없는 제품에 후보를 낸 사진이다.", ""]
    for split, 사례들 in sorted(결과["failures"].items()):
        줄 += [f"### `{split}` ({len(사례들)}건)", ""]
        for 사례 in 사례들:
            태그 = f" `{' '.join(사례['tags'])}`" if 사례["tags"] else ""
            정답 = 사례["expected_name"] or 사례["expected"]
            표시 = " (3위 안에 있다)" if 사례["top3"] else ""
            줄.append(f"- **{사례['id']}**{태그} 정답: {정답}{표시}")
            if 사례["error"]:
                줄.append(f"  - 모델 호출 실패: {사례['error']}")
                continue
            읽은 = ", ".join(f"{키}={값!r}" for 키, 값 in 사례["read"].items()) or "없음"
            if 정답_영문 := 사례.get("expected_name_en"):
                읽은 += f" / 정답 영문 제품명 {정답_영문!r}"
            줄.append(f"  - 읽은 값: {읽은}")
            if not 사례["candidates"]:
                줄.append("  - 후보 없음")
            for 순위, 후보 in enumerate(사례["candidates"], 1):
                영문 = f", {후보['name_en']}" if 후보.get("name_en") else ""
                줄.append(f"  - {순위}위 {후보['brand']} {후보['name']}{영문} "
                          f"({후보['confidence']:.2f}, {후보.get('matched_by', 'ko')})")
        줄.append("")
    if not 결과["failures"]:
        줄 += ["없다.", ""]
    else:
        줄 += ["원인 추정:", "", "- (여기에 적는다)", ""]

    줄 += ["## 4. 다음 조치", "", "- (여기에 적는다)"]
    return "\n".join(줄)


def find_products(말: str, 상품들: Sequence[Mapping[str, Any]], limit: int = 20) -> list[Mapping[str, Any]]:
    """이름이나 브랜드에 말이 든 상품. 띄어쓰기와 대소문자는 보지 않는다."""
    찾을 = "".join(말.split()).lower()
    return [
        상품 for 상품 in 상품들
        if 찾을 in "".join(f"{상품.get('brand') or ''}{상품.get('name') or ''}".split()).lower()
    ][:limit]


def _상품_목록() -> list:
    from db.product_reader import list_products_meta

    return list_products_meta()


def main() -> None:
    ap = argparse.ArgumentParser(description="사진 인식 골든셋 평가")
    출처 = ap.add_mutually_exclusive_group(required=True)
    출처.add_argument("--live", action="store_true", help="사진 모델을 실제로 불러 답을 받는다")
    출처.add_argument("--load", help="저장한 답 파일로 매칭만 다시 잰다")
    출처.add_argument("--find", help="이름이나 브랜드에 이 말이 든 상품을 보여 준다(정답 id 찾기)")
    ap.add_argument("--split", default="test", choices=["dev", "test", "all"])
    ap.add_argument("--only", help="이 id 하나만 잰다")
    ap.add_argument("--limit", type=int, help="앞에서 N건만 잰다")
    ap.add_argument("--dump", help="--live 로 받은 답을 저장할 경로")
    ap.add_argument("--matcher", default="ko", choices=MATCHERS)
    ap.add_argument("--out", help="리포트 경로. '-' 면 화면에만 낸다. "
                                  "기본은 eval/reports/recognize_<오늘>.md")
    args = ap.parse_args()

    if args.find:
        for 상품 in find_products(args.find, _상품_목록()):
            print(f"{상품.get('id')}  {상품.get('brand')}  {상품.get('name')}")
        return
    if args.dump and not args.live:
        ap.error("--dump 는 --live 와 함께 쓴다")

    기록, 파일들 = read_golden(None if args.split == "all" else args.split, args.only)
    if args.limit:
        기록 = 기록[:args.limit]
    if not 기록:
        print(f"잴 레코드가 없다: {GOLDEN_DIR} (split={args.split}, only={args.only})")
        return

    if args.live:
        from services.photo_recognizer import read_name

        답들 = asyncio.run(read_answers(기록, read_name))
        답_커밋 = _코드_버전()
        if args.dump:
            save_answers(Path(args.dump), 답들)
            print(f"답 저장: {args.dump}", file=sys.stderr)
    else:
        답들, 답_커밋 = load_answers(Path(args.load))

    결과 = evaluate(기록, 답들, _상품_목록(), args.matcher)
    if 결과["missing"]:
        print(f"저장한 답에 없는 레코드 {len(결과['missing'])}건을 지표에서 뺐다.", file=sys.stderr)
    본문 = to_markdown(결과, args.matcher, 파일들, 답_커밋)
    if args.out == "-":
        print(본문)
        return
    경로 = Path(args.out) if args.out else REPORT_DIR / f"recognize_{date.today():%Y%m%d}.md"
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_text(본문 + "\n", encoding="utf-8")
    print(f"저장: {경로}")


if __name__ == "__main__":
    main()
