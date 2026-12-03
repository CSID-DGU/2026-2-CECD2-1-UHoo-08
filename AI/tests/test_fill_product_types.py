"""빈 제품 종류 채우기. 모델과 DB 는 부르지 않는다."""
from unittest.mock import MagicMock

import pytest

from rules.product_types import CATEGORY_TYPES
from scripts import fill_product_types as fill

_마스카라 = [("eye", "마스카라")]


def _상품(name, **바꿀):
    return {
        "name": name, "brand": "ETUDE", "category": "eye", "original_price": 12000,
        "price_options": [{"platform": "올리브영", "final_price": 11000}],
        "average_score": None, "review_count": None, "skin_type_satisfaction": None,
        "review_summary": "번지지 않고 오래 간다는 의견이 많습니다",
        "feature_json": {"product_type": "마스카라", "finish": "매트"},
        **바꿀,
    }


@pytest.fixture(autouse=True)
def _환경(monkeypatch, tmp_path):
    monkeypatch.setattr(fill, "PREVIEW_DIR", tmp_path)
    monkeypatch.setattr(fill, "_known_products", lambda: [])


@pytest.fixture
def sb(monkeypatch):
    db, 임베딩 = MagicMock(), MagicMock(model_version="bge-m3")
    표들: dict = {}
    db.table.side_effect = lambda 이름: 표들.setdefault(이름, MagicMock())
    임베딩.embed.return_value = [0.1]
    임베딩.embed_batch.side_effect = lambda 글들: [[0.2]] * len(글들)
    monkeypatch.setattr(fill, "get_supabase", lambda: db)
    monkeypatch.setattr(fill.EmbeddingService, "get", lambda: 임베딩)
    monkeypatch.setattr(fill, "fetch_image", lambda *_: None)
    db.표들, db.임베딩 = 표들, 임베딩
    return db


def test_채울_종류는_모두_그_카테고리에_있다():
    for 카테고리, 종류들 in fill.TARGETS.items():
        assert set(종류들) <= set(CATEGORY_TYPES[카테고리])


def test_모자란_만큼_여러_번_찾고_실패하면_다시_찾는다(monkeypatch):
    답들 = iter([
        {"products": [_상품("가")], "dropped": [{"name": "나"}]},
        RuntimeError("검색 실패"),
        {"products": [_상품("다"), _상품("라")], "dropped": []},
    ])

    def 찾기(*_):
        답 = next(답들)
        if isinstance(답, Exception):
            raise 답
        return 답

    monkeypatch.setattr(fill, "find_by_type", 찾기)
    fill.find(_마스카라, limit=2)
    남은 = fill._read("eye", "마스카라")
    assert [p["name"] for p in 남은["products"]] == ["가", "다"]
    assert 남은["dropped"] == [{"name": "나"}]


def test_목표를_채웠으면_다시_찾지_않는다(monkeypatch):
    fill._write("eye", "마스카라", {"products": [_상품("가")], "dropped": []})
    찾기 = MagicMock(return_value={"products": [], "dropped": []})
    monkeypatch.setattr(fill, "find_by_type", 찾기)
    fill.find(_마스카라, limit=1)
    찾기.assert_not_called()


def test_다른_종류의_미리보기도_있는_상품으로_넘긴다(monkeypatch):
    fill._write("eye", "아이섀도", {"products": [_상품("섀도")], "dropped": []})
    받은 = []
    monkeypatch.setattr(
        fill, "find_by_type",
        lambda c, t, n, known: 받은.extend(p["name"] for p in known) or {"products": [_상품("가")], "dropped": []},
    )
    fill.find(_마스카라, limit=1)
    assert 받은 == ["섀도"]


@pytest.mark.parametrize("답", ["", "y", "no"])
def test_yes_가_아니면_저장하지_않는다(sb, 답):
    fill._write("eye", "마스카라", {"products": [_상품("가")], "dropped": []})
    fill.save(_마스카라, confirm=lambda _: 답)
    assert not sb.표들


def test_이미_있는_상품은_건너뛴다(sb, monkeypatch):
    monkeypatch.setattr(fill, "_known_products", lambda: [{"brand": "ETUDE", "name": "에뛰드 컬픽스 마스카라"}])
    fill._write("eye", "마스카라", {"products": [_상품("컬픽스 마스카라 8g")], "dropped": []})
    fill.save(_마스카라, confirm=lambda _: "yes")
    assert not sb.표들


def test_상품과_두_임베딩을_저장한다(sb):
    fill._write("eye", "마스카라", {"products": [_상품("가")], "dropped": []})
    fill.save(_마스카라, confirm=lambda _: "yes")
    행 = sb.표들["products"].insert.call_args.args[0]
    assert (행["lowest_price"], 행["savings"], 행["image_url"]) == (11000, 1000, None)
    assert sb.표들["product_embeddings"].insert.call_args.args[0]["product_id"] == 행["product_id"]
    assert sb.표들["review_embeddings"].insert.call_args.args[0][0]["product_id"] == 행["product_id"]


def test_후기_요약이_없으면_후기_임베딩은_넣지_않는다(sb):
    fill._save_one(_상품("가", review_summary=None), None)
    assert "review_embeddings" not in sb.표들


def test_임베딩을_만들지_못하면_상품을_넣지_않는다(sb):
    sb.임베딩.embed.side_effect = RuntimeError
    with pytest.raises(RuntimeError):
        fill._save_one(_상품("가"), None)
    assert not sb.표들


def test_임베딩_저장이_실패하면_방금_넣은_상품을_지우고_다음_상품을_이어간다(sb):
    sb.table("product_embeddings").insert.side_effect = [RuntimeError("실패"), MagicMock()]
    fill._write("eye", "마스카라", {"products": [_상품("가"), _상품("나")], "dropped": []})
    fill.save(_마스카라, confirm=lambda _: "yes")
    넣은 = [호출.args[0] for 호출 in sb.표들["products"].insert.call_args_list]
    assert [행["name"] for 행 in 넣은] == ["가", "나"]
    sb.표들["products"].delete.return_value.eq.assert_called_once_with("product_id", 넣은[0]["product_id"])


def test_성분이_빈_상품만_성분을_채운다(monkeypatch):
    있는 = _상품("가", feature_json={"product_type": "마스카라", "key_ingredient": ["판테놀"]})
    fill._write("eye", "마스카라", {"products": [있는, _상품("나"), _상품("다")], "dropped": []})
    받은 = []
    monkeypatch.setattr(
        fill, "find_ingredients", lambda 상품들: 받은.extend(p["name"] for p in 상품들) or [["비오틴"], None])
    fill.ingredients(_마스카라)
    assert 받은 == ["나", "다"]
    assert [p["feature_json"].get("key_ingredient") for p in fill._read("eye", "마스카라")["products"]] == [
        ["판테놀"], ["비오틴"], None]


@pytest.mark.parametrize("실패한_표", ["products", "product_embeddings", "review_embeddings"])
@pytest.mark.parametrize("올린_주소, 지울_이미지", [("https://img", True), (None, False)])
def test_저장이_실패하면_올린_이미지도_지운다(sb, monkeypatch, 실패한_표, 올린_주소, 지울_이미지):
    올리기, 지우기 = MagicMock(return_value=올린_주소), MagicMock()
    monkeypatch.setattr(fill, "store_image", 올리기)
    monkeypatch.setattr(fill, "remove_image", 지우기)
    sb.table(실패한_표).insert.side_effect = RuntimeError("실패")
    with pytest.raises(RuntimeError):
        fill._save_one(_상품("가"), (b"img", "image/png"))
    product_id = 올리기.call_args.args[0]
    sb.표들["products"].delete.return_value.eq.assert_called_once_with("product_id", product_id)
    assert [호출.args for 호출 in 지우기.call_args_list] == ([(product_id, "image/png")] if 지울_이미지 else [])


def test_상품을_지우지_못하면_이미지는_둔다(sb, monkeypatch):
    지우기 = MagicMock()
    monkeypatch.setattr(fill, "store_image", lambda *_: "https://img")
    monkeypatch.setattr(fill, "remove_image", 지우기)
    sb.table("product_embeddings").insert.side_effect = RuntimeError("실패")
    sb.table("products").delete.side_effect = RuntimeError("삭제 실패")
    with pytest.raises(RuntimeError):
        fill._save_one(_상품("가"), (b"img", "image/png"))
    지우기.assert_not_called()


def test_올릴_때와_같은_경로의_이미지를_지우고_실패해도_멈추지_않는다(monkeypatch):
    from services import product_image

    db = MagicMock()
    monkeypatch.setattr(product_image, "get_supabase", lambda: db)
    통 = db.storage.from_.return_value
    product_image.store_image("p1", b"img", "image/png")
    product_image.remove_image("p1", "image/png")
    통.remove.assert_called_once_with([통.upload.call_args.kwargs["path"]])
    통.remove.side_effect = RuntimeError
    product_image.remove_image("p1", "image/png")
