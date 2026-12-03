from __future__ import annotations

from pydantic import BaseModel


# 판매 페이지에서 확인한 값만 담는 필드
_CONFIRMED_FIELDS = {"official_name", "official_url", "image_url"}


class ExtractedProduct(BaseModel):
    product_name: str | None = None
    brand: str | None = None
    product_name_ko: str | None = None # 제품 이름의 한글 표기. 상품 목록과 견줄 때만 쓴다
    brand_ko: str | None = None        # 브랜드의 한글 표기. 상품 목록과 견줄 때만 쓴다
    official_name: str | None = None   # 올리브영 상품 페이지에서 확인한 상품명
    official_url: str | None = None    # 올리브영 상품 페이지 주소
    category: dict | None = None       # {"main": base|sun|lip|skincare|eye|cheek, "sub": ...}
    attributes: dict | None = None     # {"shade", "type", "volume", "unit"}
    package_claims: list[str] = []
    detected_objects: list[str] = []
    image_url: str | None = None

    @classmethod
    def from_answer(cls, answer: dict) -> ExtractedProduct:
        """모델의 답으로 만든다. 페이지에서 확인해야 하는 값은 답에 들어 있어도 버린다."""
        return cls(**{key: value for key, value in answer.items() if key not in _CONFIRMED_FIELDS})


class UserQuery(BaseModel):
    budget: int | None = None          # 예산 (원)
    category: str | None = None        # 예: "스킨케어", "립"
    conditions: list[str] = []         # 기타 조건: ["보습", "저자극"]
    raw_text: str = ""                 # 원문 보존 (RAG 입력용)
