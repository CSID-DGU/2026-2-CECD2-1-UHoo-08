"""사진 인식 골든셋에 넣을 사진을 줄여 eval/assets/recognize/ 에 옮긴다.

    python -m eval.shrink_photos ~/Downloads/쿠션.HEIC ~/Downloads/틴트.jpg

사진마다 이렇게 한다.
    1. 바로 세우고(EXIF 회전), 긴 변을 1280px 로 줄여 JPEG 로 저장한다
    2. EXIF 를 버린다. 찍은 곳(GPS), 기기 같은 정보가 공개 저장소에 올라가지 않게 한다
    3. 비어 있는 다음 번호로 0001_name.jpg 처럼 이름을 붙인다

끝나면 사진마다 골든셋 줄 틀을 화면에 낸다. product_id 와 tags 를 채워
eval/golden/recognize/name_v1.jsonl 에 붙인다. split 은 dev, test 를 번갈아 적는다.
얼굴, 주소, 영수증처럼 개인 정보가 찍힌 사진은 넣지 않는다. 이 스크립트는 사진 내용을 보지 않는다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = AI_ROOT / "eval" / "assets" / "recognize"

최대_변 = 1280
저장_품질 = 85
_번호 = re.compile(r"^(\d{4})_")


def next_number(폴더: Path) -> int:
    """폴더에 있는 사진 번호 다음 번호. 비어 있으면 1."""
    번호들 = [int(m.group(1)) for p in 폴더.glob("*.jpg") if (m := _번호.match(p.name))]
    return max(번호들, default=0) + 1


def shrink(원본: bytes) -> bytes:
    """바로 세우고 줄인 JPEG 바이트. EXIF 는 담지 않는다."""
    import io

    from PIL import Image, ImageOps

    from services import photo_loader

    photo_loader._HEIC_열기()
    with Image.open(io.BytesIO(원본)) as 열린:
        사진 = photo_loader._RGB로(ImageOps.exif_transpose(열린))
    사진.thumbnail((최대_변, 최대_변), Image.Resampling.LANCZOS)
    담을_곳 = io.BytesIO()
    사진.save(담을_곳, format="JPEG", quality=저장_품질)
    return 담을_곳.getvalue()


def template(번호: int) -> dict:
    """골든셋 줄 틀. product_id 와 tags 는 사람이 채운다."""
    return {
        "id": f"recognize-g-{번호:04d}",
        "split": "dev" if 번호 % 2 else "test",
        "source": "real",
        "tags": [],
        "input": {"image": f"eval/assets/recognize/{번호:04d}_name.jpg"},
        "expected": {"product_id": "<상품 id 또는 UNKNOWN>"},
        "check": "contains",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="사진 인식 골든셋 사진 줄이기")
    ap.add_argument("photos", nargs="+", help="줄일 사진 파일(JPEG, PNG, HEIC)")
    args = ap.parse_args()

    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    번호 = next_number(ASSET_DIR)
    줄들: list[str] = []
    for 파일 in args.photos:
        try:
            줄인 = shrink(Path(파일).expanduser().read_bytes())
        except Exception as 오류:
            print(f"건너뜀: {파일} ({type(오류).__name__}: {오류})", file=sys.stderr)
            continue
        저장 = ASSET_DIR / f"{번호:04d}_name.jpg"
        저장.write_bytes(줄인)
        print(f"{파일} → {저장.relative_to(AI_ROOT)} ({len(줄인) // 1024}KB)", file=sys.stderr)
        줄들.append(json.dumps(template(번호), ensure_ascii=False))
        번호 += 1

    if 줄들:
        print("\n# product_id 와 tags 를 채워 eval/golden/recognize/name_v1.jsonl 에 붙인다", file=sys.stderr)
        print("\n".join(줄들))


if __name__ == "__main__":
    main()
