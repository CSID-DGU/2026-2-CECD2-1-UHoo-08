"""데이터 검증이 실제로 어긋남을 잡는지 본다.

잡지 못하는 검증은 있으나 마나다. 통과하는 경우 하나와, 흔히 낼 실수마다
하나씩 본다.
"""
import json

import pytest

from eval import validate


def _쓰기(경로, 레코드들):
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in 레코드들) + "\n",
        encoding="utf-8",
    )


@pytest.fixture
def 가짜루트(tmp_path, monkeypatch):
    monkeypatch.setattr(validate, "AI_ROOT", tmp_path)
    return tmp_path


def _수집(tmp_path):
    return validate.collect((tmp_path / "data" / "synthetic", tmp_path / "eval" / "golden"))


def test_제대로_된_데이터는_통과한다(가짜루트):
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [{
        "id": "persona-0001", "split": "dev", "source": "claude",
        "skin_type": "DRY",
        "inventory": [{"product_id": "p-1", "usage_type": "USING"}],
    }])
    문제, 상품 = _수집(가짜루트)
    assert 문제 == []
    assert 상품 == {"p-1"}  # 보유 제품의 id 는 그대로 모은다


def test_폴더와_다른_접두어를_잡는다(가짜루트):
    """id 를 복사해 붙이다 보면 다른 폴더의 접두어가 따라온다."""
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl",
         [{"id": "query-0001", "split": "dev", "source": "claude"}])
    문제, _ = _수집(가짜루트)
    assert any("persona-0001 모양이 아니다" in p for p in 문제)


def test_골든셋은_g접미어를_붙인다(가짜루트):
    _쓰기(가짜루트 / "eval/golden/router/router_v1.jsonl", [{
        "id": "router-0001", "split": "test", "source": "claude",
        "input": {}, "expected": {}, "check": "exact",
    }])
    문제, _ = _수집(가짜루트)
    assert any("router-g-0001" in p for p in 문제)


def test_같은_id가_두_번이면_잡는다(가짜루트):
    """파일을 v2 로 복사하면서 id 를 그대로 두는 일이 자주 생긴다.
    겹친 채로 리포트를 만들면 한쪽 결과가 조용히 덮인다."""
    레코드 = {"id": "persona-0001", "split": "dev", "source": "claude"}
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [레코드])
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v2.jsonl", [레코드])
    문제, _ = _수집(가짜루트)
    assert any("id 가 겹친다" in p for p in 문제)


@pytest.mark.parametrize("고친_곳, 값, 조각", [
    ("split", "train", "dev 또는 test"),
    ("source", "gpt", "claude·manual·real"),
])
def test_정해진_값만_받는다(가짜루트, 고친_곳, 값, 조각):
    레코드 = {"id": "persona-0001", "split": "dev", "source": "claude"}
    레코드[고친_곳] = 값
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [레코드])
    문제, _ = _수집(가짜루트)
    assert any(조각 in p for p in 문제)


def test_골든셋에_필수_키가_없으면_잡는다(가짜루트):
    _쓰기(가짜루트 / "eval/golden/compatibility/pairs_v1.jsonl",
         [{"id": "compatibility-g-0001", "split": "dev", "source": "manual"}])
    문제, _ = _수집(가짜루트)
    assert sum("가 없다" in p for p in 문제) == 3  # input·expected·check


def test_판정_방식이_셋_중_하나여야_한다(가짜루트):
    _쓰기(가짜루트 / "eval/golden/router/router_v1.jsonl", [{
        "id": "router-g-0001", "split": "dev", "source": "claude",
        "input": {}, "expected": {}, "check": "eyeball",
    }])
    문제, _ = _수집(가짜루트)
    assert any("exact·contains·property" in p for p in 문제)


def test_보유_제품에_상품_id가_없으면_잡는다(가짜루트):
    """상품 없는 보유 제품은 적재는 되지만 아무것도 걸러내지 못한다."""
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [{
        "id": "persona-0001", "split": "dev", "source": "claude",
        "inventory": [{"opened_at": "2026-08-01"}],
    }])
    문제, _ = _수집(가짜루트)
    assert any("product_id 가 없다" in p for p in 문제)


def test_알_수_없는_보유_상태를_잡는다(가짜루트):
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [{
        "id": "persona-0001", "split": "dev", "source": "claude",
        "inventory": [{"product_id": "p-1", "usage_type": "OWNED"}],
    }])
    문제, _ = _수집(가짜루트)
    assert any("usage_type" in p for p in 문제)


@pytest.mark.parametrize("옛_값", ["ONBOARDING", "VIEWED", "INTERESTED"])
def test_사용_기록이_아닌_옛_보유_상태를_잡는다(가짜루트, 옛_값):
    """조회·좋아요·온보딩 제품은 user_products 에 없다. DB CHECK 와 같은 세 값만 받는다."""
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [{
        "id": "persona-0001", "split": "dev", "source": "claude",
        "inventory": [{"product_id": "p-1", "usage_type": 옛_값}],
    }])
    문제, _ = _수집(가짜루트)
    assert any("usage_type" in p for p in 문제)


@pytest.mark.parametrize("값", ["USING", "USED", "DISCARDED"])
def test_적재기는_세_사용_상태를_그대로_넣는다(값):
    from eval.load_synthetic import _보유_행

    assert _보유_행("u-1", {"product_id": "p-1", "usage_type": 값})["usage_type"] == 값


def test_적재기는_보유_상태가_없으면_USING으로_넣는다():
    from eval.load_synthetic import _보유_행

    assert _보유_행("u-1", {"product_id": "p-1"})["usage_type"] == "USING"


@pytest.mark.parametrize("옛_값", ["ONBOARDING", "VIEWED", "INTERESTED", "OWNED"])
def test_적재기는_세_값이_아니면_DB에_넣기_전에_멈춘다(옛_값):
    from eval.load_synthetic import _보유_행

    with pytest.raises(ValueError, match="usage_type"):
        _보유_행("u-1", {"product_id": "p-1", "usage_type": 옛_값})


def test_깨진_줄은_그_줄만_알린다(가짜루트):
    경로 = 가짜루트 / "data/synthetic/queries/queries_v1.jsonl"
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_text(
        json.dumps({"id": "query-0001", "split": "dev", "source": "claude"}) + "\n"
        + "{깨진 줄\n",
        encoding="utf-8",
    )
    문제, _ = _수집(가짜루트)
    assert len(문제) == 1 and "queries_v1.jsonl:2" in 문제[0]


def test_규칙에_없는_자리에_둔_파일을_알린다(가짜루트):
    _쓰기(가짜루트 / "data/synthetic/misc/x_v1.jsonl", [{"id": "x-0001"}])
    문제, _ = _수집(가짜루트)
    assert any("규칙에 없는 자리" in p for p in 문제)


def test_참조한_상품_id를_모은다(가짜루트):
    """--db 검사가 이 목록을 상품 마스터와 대조한다."""
    uuid = "3f2504e0-4f89-11d3-9a0c-0305e82c3301"
    _쓰기(가짜루트 / "data/synthetic/personas/personas_v1.jsonl", [{
        "id": "persona-0001", "split": "dev", "source": "claude",
        "inventory": [{"product_id": uuid, "usage_type": "USING"}],
    }])
    _, 상품 = _수집(가짜루트)
    assert 상품 == {uuid}


def test_같은_페르소나는_항상_같은_사용자가_된다():
    """데이터를 고쳐 다시 넣어도 같은 사람이 여럿 생기면 안 된다."""
    from eval.load_synthetic import synthetic_user_id

    assert synthetic_user_id("persona-0001") == synthetic_user_id("persona-0001")
    assert synthetic_user_id("persona-0001") != synthetic_user_id("persona-0002")


_정답_id = "11111111-2222-3333-4444-555555555555"


def _사진_레코드(**바꿀):
    rec = {
        "id": "recognize-g-0001", "split": "dev", "source": "real", "tags": ["en_only"],
        "input": {"image": "eval/assets/recognize/0001_name.jpg"},
        "expected": {"product_id": _정답_id}, "check": "contains",
    }
    rec.update(바꿀)
    return rec


def _사진_두기(루트, 이름="0001_name.jpg"):
    경로 = 루트 / "eval/assets/recognize" / 이름
    경로.parent.mkdir(parents=True, exist_ok=True)
    경로.write_bytes(b"jpg")


def test_사진_인식_골든셋은_사진과_정답이_있으면_통과한다(가짜루트):
    _사진_두기(가짜루트)
    _쓰기(가짜루트 / "eval/golden/recognize/name_v1.jsonl", [_사진_레코드()])
    문제, 상품 = _수집(가짜루트)
    assert 문제 == []
    assert 상품 == {_정답_id}  # --db 검사에서 상품 마스터에 있는지 본다


def test_사진_인식_골든셋의_사진이_없으면_잡는다(가짜루트):
    _쓰기(가짜루트 / "eval/golden/recognize/name_v1.jsonl", [_사진_레코드()])
    문제, _ = _수집(가짜루트)
    assert any("사진 파일이 없다" in p for p in 문제)


@pytest.mark.parametrize("정답, 태그, 조각", [
    ("UNKNOWN", ["en_only"], "not_in_master"),            # 마스터에 없는데 태그를 빼먹음
    (_정답_id, ["not_in_master"], "not_in_master"),        # 마스터에 있는데 태그를 붙임
    ("<상품 id 또는 UNKNOWN>", [], "상품 id 나 UNKNOWN"),   # 틀을 채우지 않음
    (_정답_id, ["english"], "모르는 태그"),
])
def test_사진_인식_골든셋의_정답과_태그가_어긋나면_잡는다(가짜루트, 정답, 태그, 조각):
    _사진_두기(가짜루트)
    _쓰기(가짜루트 / "eval/golden/recognize/name_v1.jsonl",
         [_사진_레코드(tags=태그, expected={"product_id": 정답})])
    문제, _ = _수집(가짜루트)
    assert any(조각 in p for p in 문제)


@pytest.mark.parametrize("태그", [7, 0, "en_only", {"en_only": True}, [{"x": 1}], ["en_only", 7]])
def test_태그가_문자열_목록이_아니면_멈추지_않고_문제로_적는다(가짜루트, 태그):
    _사진_두기(가짜루트)
    _쓰기(가짜루트 / "eval/golden/recognize/name_v1.jsonl", [
        _사진_레코드(tags=태그),
        _사진_레코드(id="recognize-g-0002", tags=["english"]),
    ])
    문제, _ = _수집(가짜루트)
    assert any("name_v1.jsonl:1: tags 는 문자열 목록이다" in p for p in 문제)
    assert any("name_v1.jsonl:2: " in p and "모르는 태그" in p for p in 문제)  # 다음 줄도 검사한다


def test_마스터에_없는_제품은_UNKNOWN과_태그로_적는다(가짜루트):
    _사진_두기(가짜루트)
    _쓰기(가짜루트 / "eval/golden/recognize/name_v1.jsonl",
         [_사진_레코드(tags=["not_in_master"], expected={"product_id": "UNKNOWN"})])
    문제, 상품 = _수집(가짜루트)
    assert 문제 == []
    assert 상품 == set()


def _시나리오_레코드(번호, **바꿀):
    return {"id": f"scenario-g-{번호}", "split": "dev", "source": "claude",
            "input": {}, "expected": {}, "check": "property", **바꿀}


def test_대신하는_레코드가_맞으면_통과한다(가짜루트):
    """파일 이름 순서로 나중에 읽는 레코드를 가리켜도 찾는다."""
    폴더 = 가짜루트 / "eval/golden/scenario"
    _쓰기(폴더 / "a_v2.jsonl", [_시나리오_레코드("0002", replaces="scenario-g-0001")])
    _쓰기(폴더 / "b_v1.jsonl", [_시나리오_레코드("0001")])
    assert _수집(가짜루트)[0] == []


@pytest.mark.parametrize("새것들, 조각", [
    ([{"replaces": "scenario-g-0009"}], "다른 레코드의 id 가 아니다"),
    ([{"replaces": "scenario-g-0002"}], "다른 레코드의 id 가 아니다"),
    ([{"replaces": ["scenario-g-0001"]}], "다른 레코드의 id 가 아니다"),
    ([{"replaces": "scenario-g-0001", "split": "test"}], "split 이 다르다"),
    ([{"replaces": "scenario-g-0001"}, {"replaces": "scenario-g-0001"}], "이미 있다"),
])
def test_대신하는_레코드가_틀리면_잡는다(가짜루트, 새것들, 조각):
    폴더 = 가짜루트 / "eval/golden/scenario"
    _쓰기(폴더 / "s2_search_v1.jsonl", [_시나리오_레코드("0001")])
    _쓰기(폴더 / "s2_search_v2.jsonl",
         [_시나리오_레코드(f"{i:04d}", **바꿀) for i, 바꿀 in enumerate(새것들, 2)])
    문제, _ = _수집(가짜루트)
    assert len(문제) == 1 and 조각 in 문제[0]
