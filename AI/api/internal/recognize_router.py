from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

import agents.input_agent as input_agent
import agents.product_agent as product_agent
from models.product_response import ProductResponse

router = APIRouter()


class RecognizeRequest(BaseModel):
    type: str                   # IMAGE | NFC | TEXT
    data: str                   # base64 이미지 / 올리브영 URL / 평문 텍스트
    userId: str | None = None


@router.post("/recognize", response_model=ProductResponse)
def recognize(req: RecognizeRequest, background: BackgroundTasks) -> ProductResponse:
    try:
        extracted = input_agent.run(req.type, req.data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 임베딩은 수십 초 걸릴 수 있다. BE 는 30초만 기다리므로 응답한 뒤에 저장한다.
    # 찍은 사진은 읽기만 한다. 상품 이미지는 모두가 보므로 판매 페이지의 것만 쓴다.
    return product_agent.run(extracted, later=background.add_task)
