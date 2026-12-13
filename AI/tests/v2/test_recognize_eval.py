"""사진 인식 평가 러너. 판정, 지표, 저장한 답으로 다시 재기를 본다.

DB, 사진 모델, 사진 파일 없이 돈다.
"""
import asyncio
import io
import json

import pytest

from eval import run_recognize_eval as 러너
from eval import shrink_photos

쿠션 = {"id": "p-cushion", "brand": "LANEIGE", "name": "라네즈 네오 쿠션 매트"}
글로우 = {"id": "p-glow", "brand": "LANEIGE", "name": "라네즈 네오 쿠션 글로우"}
틴트 = {"id": "p-tint", "brand": "ROMAND", "name": "롬앤 쥬시 래스팅 틴트"}
상품들 = [쿠션, 글로우, 틴트]


def _레코드(아이디, 정답, split="dev", tags=("en_only",)):
    return {"id": 아이디, "split": split, "source": "real", "tags": list(tags),
            "input": {"image": f"eval/assets/recognize/{아이디[-4:]}_name.jpg"},
            "expected": {"product_id": 정답}, "check": "contains"}


class _후보:
    def __init__(self, 아이디):
        self.product = {"id": 아이디}
        self.confidence = 0.9


def test_마스터에_있는_제품은_1위와_3위_안을_따로_본다():
    rec = _레코드("recognize-g-0001", "p-cushion")
    assert 러너.judge(rec, [_후보("p-cushion")]) == {
        "in_master": True, "top1": True, "top3": True, "none": False}
    assert 러너.judge(rec, [_후보("p-glow"), _후보("p-cushion")])["top1"] is False
    assert 러너.judge(rec, [_후보("p-glow"), _후보("p-cushion")])["top3"] is True
    assert 러너.judge(rec, [_후보(i) for i in ("a", "b", "c", "p-cushion")])["top3"] is False
    assert 러너.judge(rec, [])["none"] is True


def test_마스터에_없는_제품은_후보를_내면_오답이다():
    rec = _레코드("recognize-g-0002", 러너.UNKNOWN, tags=["not_in_master"])
    assert 러너.judge(rec, []) == {"in_master": False, "wrong": False, "none": True}
    assert 러너.judge(rec, [_후보("p-glow")])["wrong"] is True


def test_지표를_split과_태그별로_모은다():
    기록 = [
        _레코드("recognize-g-0001", "p-cushion"),
        _레코드("recognize-g-0003", "p-tint", tags=["en_only", "hard_photo"]),
        _레코드("recognize-g-0005", 러너.UNKNOWN, tags=["not_in_master"]),
        _레코드("recognize-g-0002", "p-tint", split="test"),
    ]
    답들 = {
        # 영문과 한글 표기를 둘 다 읽은 답. 지금 방식(자모)으로 맞힌다
        "recognize-g-0001": {"brand": "LANEIGE", "product_name": "NEO CUSHION MATTE",
                             "product_name_ko": "네오 쿠션 매트"},
        # 한글 표기를 다르게 읽었지만 자모로는 대부분 겹친다
        "recognize-g-0003": {"brand": "rom&nd", "brand_ko": "롬앤",
                             "product_name": "JUICY LASTING TINT", "product_name_ko": "주시 라스팅 틴트"},
        # 마스터에 없는 제품. 어느 상품과도 이름이 겹치지 않는다
        "recognize-g-0005": {"brand": "HERA", "product_name": "BLACK CUSHION",
                             "product_name_ko": "블랙 파운데이션 스틱"},
        "recognize-g-0002": {"error": "TimeoutError: "},
    }
    결과 = 러너.evaluate(기록, 답들, 상품들, "ko")

    assert 결과["split"]["dev"] == {"in": 2, "top1": 2, "top3": 2, "none": 0, "out": 1, "wrong": 0}
    # 모델 호출이 실패한 레코드는 후보가 없는 것으로 센다
    assert 결과["split"]["test"] == {"in": 1, "top1": 0, "top3": 0, "none": 1, "out": 0, "wrong": 0}
    assert 결과["tag"]["dev"]["hard_photo"]["top1"] == 1
    assert 결과["tag"]["dev"]["not_in_master"]["out"] == 1
    assert 결과["failures"].get("dev", []) == []
    실패 = 결과["failures"]["test"][0]
    assert 실패["id"] == "recognize-g-0002" and 실패["error"].startswith("TimeoutError")
    assert 실패["expected_name"] == "ROMAND 롬앤 쥬시 래스팅 틴트"


def test_실패_사례에_읽은_값과_후보를_남긴다():
    rec = _레코드("recognize-g-0001", "p-cushion")
    답 = {"brand": "LANEIGE", "product_name": "NEO CUSHION GLOW", "product_name_ko": "네오 쿠션 글로우"}
    결과 = 러너.evaluate([rec], {rec["id"]: 답}, 상품들, "ko")
    실패 = 결과["failures"]["dev"][0]
    assert 실패["read"]["product_name_ko"] == "네오 쿠션 글로우"
    assert 실패["candidates"][0]["id"] == "p-glow"
    assert 실패["top3"] is False  # 매트는 일치도 기준에 못 미쳐 후보에 없다

    본문 = 러너.to_markdown(결과, "ko", ["name_v1.jsonl"], "abc1234")
    assert "recognize-g-0001" in 본문 and "1위 LANEIGE 라네즈 네오 쿠션 글로우" in 본문
    assert "정답: LANEIGE 라네즈 네오 쿠션 매트\n" in 본문
    assert "| 전체 | 0 / 1 (0.0%) | 0 / 1 (0.0%) | 0 / 1 (0.0%) | - |" in 본문
    assert "`abc1234`" in 본문

    실패["top3"] = True
    assert "(3위 안에 있다)" in 러너.to_markdown(결과, "ko", [], "abc1234")


def test_저장한_답에_없는_레코드는_지표에서_빼고_따로_적는다():
    기록 = [
        _레코드("recognize-g-0001", "p-cushion"),
        _레코드("recognize-g-0003", "p-tint"),
        _레코드("recognize-g-0005", 러너.UNKNOWN, tags=["not_in_master"]),
        _레코드("recognize-g-0007", 러너.UNKNOWN, tags=["not_in_master"]),
    ]
    답들 = {
        "recognize-g-0001": {"brand": "LANEIGE", "product_name_ko": "네오 쿠션 매트"},
        "recognize-g-0007": {},  # 모델이 아무것도 읽지 못한 답은 빠진 것이 아니다
    }
    결과 = 러너.evaluate(기록, 답들, 상품들, "ko")
    assert 결과["split"]["dev"] == {"in": 1, "top1": 1, "top3": 1, "none": 0, "out": 1, "wrong": 0}
    assert 결과["tag"]["dev"]["not_in_master"]["out"] == 1
    assert 결과["failures"] == {}
    assert 결과["missing"] == ["recognize-g-0003", "recognize-g-0005"]

    본문 = 러너.to_markdown(결과, "ko", [], "abc1234")
    assert "지표에서 뺀 레코드 2건: `recognize-g-0003`, `recognize-g-0005`" in 본문


def test_저장한_답을_그대로_다시_읽는다(tmp_path, monkeypatch):
    monkeypatch.setattr(러너, "_코드_버전", lambda: "abc1234")
    경로 = tmp_path / "answers.json"
    답들 = {"recognize-g-0001": {"brand": "LANEIGE", "product_name": "네오 쿠션"}}
    러너.save_answers(경로, 답들)
    assert 러너.load_answers(경로) == (답들, "abc1234")


def test_저장한_답으로_잴_때는_사진_모델을_부르지_않는다(tmp_path, monkeypatch):
    """--load 는 매칭만 다시 잰다. 사진 모델 읽기 함수를 가져오지도 않는다."""
    경로 = tmp_path / "answers.json"
    경로.write_text(json.dumps({"commit": "abc", "answers": {
        "recognize-g-0001": {"brand": "LANEIGE", "product_name_ko": "네오 쿠션 매트"}}}))
    monkeypatch.setattr(러너, "read_golden", lambda split, only: ([_레코드("recognize-g-0001", "p-cushion")], ["name_v1.jsonl"]))
    monkeypatch.setattr(러너, "_상품_목록", lambda: 상품들)

    def 부르면_안_됨(*_, **__):
        raise AssertionError("사진 모델을 불렀다")

    monkeypatch.setattr(러너, "read_answers", 부르면_안_됨)
    import services.photo_recognizer as 인식
    monkeypatch.setattr(인식, "read_name", 부르면_안_됨)
    monkeypatch.setattr("sys.argv", ["run", "--load", str(경로), "--split", "all", "--out", "-"])
    러너.main()


def test_사진마다_모델에_묻고_실패는_이유로_남긴다(tmp_path, monkeypatch):
    from services import photo_loader

    monkeypatch.setattr(러너, "AI_ROOT", tmp_path)
    (tmp_path / "eval/assets/recognize").mkdir(parents=True)
    (tmp_path / "eval/assets/recognize/0001_name.jpg").write_bytes(b"one")
    monkeypatch.setattr(photo_loader, "prepare", lambda 원본: 원본 + b"-prepared")
    받은: list[bytes] = []

    async def 읽기(사진):
        받은.append(사진)
        return {"product_name": "NEO CUSHION"}

    기록 = [_레코드("recognize-g-0001", "p-cushion"), _레코드("recognize-g-0002", "p-tint")]
    답들 = asyncio.run(러너.read_answers(기록, 읽기))
    assert 받은 == [b"one-prepared"]
    assert 답들["recognize-g-0001"] == {"product_name": "NEO CUSHION"}
    assert 답들["recognize-g-0002"]["error"].startswith("FileNotFoundError")


def test_정답_id를_찾을_때_띄어쓰기와_대소문자를_보지_않는다():
    assert 러너.find_products("네오쿠션", 상품들) == [쿠션, 글로우]
    assert 러너.find_products("romand", 상품들) == [틴트]


def test_같은_답으로_두_매칭_방식을_나란히_잰다():
    """포장에 영문만 있는 사진. 한글 비교로는 못 찾고 영문 비교로 찾는다."""
    영문_상품들 = [{**쿠션, "name_en": "NEO CUSHION MATTE"}, {**글로우, "name_en": "NEO CUSHION GLOW"}, 틴트]
    rec = _레코드("recognize-g-0001", "p-cushion")
    답들 = {rec["id"]: {"brand": "LANEIGE", "product_name": "NEO CUSHION MATTE"}}

    한글만 = 러너.evaluate([rec], 답들, 영문_상품들, "ko")
    둘_다 = 러너.evaluate([rec], 답들, 영문_상품들, "both")

    assert 한글만["split"]["dev"]["none"] == 1
    assert 둘_다["split"]["dev"]["top1"] == 1


def test_실패_사례에_영문_제품명과_견준_쪽을_남긴다():
    영문_상품들 = [{**쿠션, "name_en": "NEO CUSHION MATTE"}, {**글로우, "name_en": "NEO CUSHION GLOW"}]
    rec = _레코드("recognize-g-0001", "p-cushion")
    답들 = {rec["id"]: {"brand": "LANEIGE", "product_name": "NEO CUSHION GLOW"}}
    결과 = 러너.evaluate([rec], 답들, 영문_상품들, "both")
    본문 = 러너.to_markdown(결과, "both", [], "abc1234")
    assert "1위 LANEIGE 라네즈 네오 쿠션 글로우, NEO CUSHION GLOW (1.00, en)" in 본문
    assert "정답 영문 제품명 'NEO CUSHION MATTE'" in 본문


def test_모르는_매칭_방식은_멈춘다():
    with pytest.raises(ValueError):
        러너.candidates({"product_name": "x"}, 상품들, "en")


def test_사진을_줄이고_EXIF를_버린다():
    from PIL import Image

    원본 = Image.new("RGB", (4000, 3000), "white")
    exif = Image.Exif()
    exif[0x010F] = "기기 이름"  # Make
    exif[0x0112] = 6            # 오른쪽으로 90도 돌려 보는 사진
    담을_곳 = io.BytesIO()
    원본.save(담을_곳, format="JPEG", exif=exif.tobytes())

    with Image.open(io.BytesIO(shrink_photos.shrink(담을_곳.getvalue()))) as 줄인:
        assert 줄인.size == (960, 1280)  # 바로 세운 뒤 긴 변 1280
        assert not 줄인.getexif()


def test_사진_번호는_있는_것_다음부터_붙인다(tmp_path):
    assert shrink_photos.next_number(tmp_path) == 1
    (tmp_path / "0001_name.jpg").write_bytes(b"")
    (tmp_path / "0007_name.jpg").write_bytes(b"")
    (tmp_path / "메모.jpg").write_bytes(b"")
    assert shrink_photos.next_number(tmp_path) == 8
    틀 = shrink_photos.template(8)
    assert 틀["id"] == "recognize-g-0008" and 틀["split"] == "test"
    assert 틀["input"]["image"] == "eval/assets/recognize/0008_name.jpg"
