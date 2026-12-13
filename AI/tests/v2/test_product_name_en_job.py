"""마스터 상품명 영문 변환 일괄 작업. 답 확인, 묶음, 미리 보기, 저장 실패를 본다.

DB 와 모델은 대역으로 둔다.
"""
import asyncio
import json
import sys

import pytest

from prompts.product_name_en import PRODUCT_NAME_EN_SYSTEM
from services import product_name_en_job as 작업
from services import product_store


def _상품(수, 시작=0):
    return [{"product_id": f"p{i:04d}", "brand": "LANEIGE", "name": f"라네즈 상품 {i}"}
            for i in range(시작, 시작 + 수)]


class 가짜모델:
    """번호마다 PRODUCT <번호> 를 돌려준다. 답을 바꿀 수 있다."""

    def __init__(self, 답=None, 실패=0):
        self.받은: list[list[dict]] = []
        self.답 = 답
        self.실패 = 실패

    async def chat_json(self, *, system, user):
        assert system == PRODUCT_NAME_EN_SYSTEM
        묶음 = json.loads(user)
        self.받은.append(묶음)
        if self.실패:
            self.실패 -= 1
            raise TimeoutError("모델이 늦다")
        if self.답 is not None:
            return self.답
        return {항목["no"]: f"product {항목['no']}" for 항목 in 묶음}


@pytest.fixture
def 가짜DB(monkeypatch):
    상품들 = _상품(75)
    저장: list[dict] = []

    def 읽기(after_id, limit, brand=None):
        남은 = [r for r in 상품들 if (after_id is None or r["product_id"] > after_id)]
        return 남은[:limit]

    def 쓰기(names):
        저장.append(dict(names))
        return len(names)

    monkeypatch.setattr(product_store, "fetch_without_name_en", 읽기)
    monkeypatch.setattr(product_store, "set_name_en", 쓰기)
    return 저장


@pytest.mark.parametrize("답, 나올_값", [
    (" neo  cushion matte ", "NEO CUSHION MATTE"),   # 공백 정리, 대문자
    ("JUICY LASTING TINT", "JUICY LASTING TINT"),
    ("DIVE-IN LOW MOLECULAR HYALURONIC ACID CREAM", "DIVE-IN LOW MOLECULAR HYALURONIC ACID CREAM"),
    ("BEAUTY & THE BEAST'S LIP BALM 2.0+", "BEAUTY & THE BEAST'S LIP BALM 2.0+"),
    ("HEARTLEAF 77% SOOTHING TONER", "HEARTLEAF 77% SOOTHING TONER"),
    ("PIXELBIOME™ GLOW BARRIER SERUM", "PIXELBIOME GLOW BARRIER SERUM"),  # 상표 기호는 뗀다
    ("™", None),
    ("네오 쿠션 매트", None),                          # 한글
    ("NEO 쿠션", None),                               # 한글이 섞임
    ("NEO CUSHION (MATTE)", None),                    # 괄호
    ("", None),
    ("   ", None),
    ("A" * 81, None),                                 # 너무 긺
    (None, None),
    (123, None),
])
def test_영문_제품명으로_쓸_수_있는_답만_받는다(답, 나올_값):
    assert 작업.clean_name(답) == 나올_값


def test_번호로_묶음의_상품에_답을_잇는다():
    묶음 = _상품(3)
    답 = {"1": "neo cushion", "2": "네오 쿠션", "4": "EXTRA"}
    assert 작업.parse_names(답, 묶음) == {"p0000": "NEO CUSHION"}
    assert 작업.parse_names(["NEO"], 묶음) == {}


def test_묶음에_번호와_브랜드와_이름을_담는다():
    보낸 = json.loads(작업.build_user_message([{"product_id": "x", "brand": "ROM&ND", "name": "쥬시 래스팅 틴트"}]))
    assert 보낸 == [{"no": "1", "brand": "ROM&ND", "name": "쥬시 래스팅 틴트"}]


def test_전체를_30개씩_묶어_묻고_저장한다(가짜DB):
    모델 = 가짜모델()
    나온 = asyncio.run(작업.run(llm=모델))

    assert sorted(len(묶음) for 묶음 in 모델.받은) == [15, 30, 30]
    assert 나온.stats["asked"] == 75 and 나온.stats["translated"] == 75
    assert 나온.stats["saved"] == 75 and 나온.stats["left_null"] == 0
    # 묶음은 동시에 저장되어 순서가 정해져 있지 않다. 합쳐서 상품 id 로 본다
    저장된 = {아이디: 이름 for 묶음 in 가짜DB for 아이디, 이름 in 묶음.items()}
    assert len(저장된) == 75 and 저장된["p0000"] == "PRODUCT 1"
    assert 나온.samples == []  # 저장하는 실행에서는 예시를 모으지 않는다


def test_미리_보기는_저장하지_않고_예시만_모은다(가짜DB):
    나온 = asyncio.run(작업.run(llm=가짜모델(), write=False, limit=25))

    assert 가짜DB == []
    assert 나온.stats["asked"] == 25
    assert len(나온.samples) == 작업.보여줄_예시_수
    assert 나온.samples[0] == ("LANEIGE", "라네즈 상품 0", "PRODUCT 1")


def test_쓸_수_없는_답은_비어_있는_채로_남긴다(가짜DB):
    모델 = 가짜모델(답={"1": "NEO CUSHION", "2": "네오 쿠션"})
    나온 = asyncio.run(작업.run(llm=모델, limit=3))

    assert 나온.stats["translated"] == 1 and 나온.stats["left_null"] == 2
    assert 가짜DB == [{"p0000": "NEO CUSHION"}]


def test_통째로_실패한_묶음은_한_번만_다시_묻는다(가짜DB):
    모델 = 가짜모델(실패=1)
    나온 = asyncio.run(작업.run(llm=모델, limit=3))
    assert len(모델.받은) == 2 and 나온.stats["translated"] == 3

    모델 = 가짜모델(실패=2)
    나온 = asyncio.run(작업.run(llm=모델, limit=3))
    assert len(모델.받은) == 2 and 나온.stats["left_null"] == 3


def test_저장_실패는_세고_다른_묶음은_계속한다(가짜DB, monkeypatch):
    def 첫_묶음만_실패(names):
        # 저장 순서는 정해져 있지 않으므로 몇 번째 호출인지가 아니라 든 상품으로 고른다
        if "p0000" in names:
            raise ConnectionError("끊김")
        return len(names)

    monkeypatch.setattr(product_store, "set_name_en", 첫_묶음만_실패)
    나온 = asyncio.run(작업.run(llm=가짜모델(), limit=60))

    assert 나온.stats["write_failed"] == 30 and 나온.stats["saved"] == 30
    assert 나온.stats["left_null"] == 30


def test_스크립트는_저장_실패가_있으면_1로_끝난다(monkeypatch, capsys):
    from scripts import translate_product_names as 스크립트

    async def 실행(**_):
        나온 = 작업.결과()
        나온.stats.update(asked=30, translated=30, write_failed=30, left_null=30)
        return 나온

    monkeypatch.setattr(스크립트, "run", 실행)
    monkeypatch.setattr(sys, "argv", ["translate"])
    with pytest.raises(SystemExit) as 끝:
        스크립트.main()
    assert 끝.value.code == 1


def test_스크립트_미리_보기는_기본_20개를_묻고_결과를_보여_준다(monkeypatch, capsys):
    from scripts import translate_product_names as 스크립트

    받은 = {}

    async def 실행(**인자):
        받은.update(인자)
        나온 = 작업.결과()
        나온.samples.append(("LANEIGE", "라네즈 네오 쿠션 매트", "NEO CUSHION MATTE"))
        return 나온

    monkeypatch.setattr(스크립트, "run", 실행)
    monkeypatch.setattr(sys, "argv", ["translate", "--dry-run"])
    스크립트.main()
    assert 받은 == {"write": False, "limit": 20, "brand": None}
    assert "[LANEIGE] 라네즈 네오 쿠션 매트 → NEO CUSHION MATTE" in capsys.readouterr().out
