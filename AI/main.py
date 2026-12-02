import asyncio
import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from api.internal.recognize_router import router as recognize_router
from api.internal.agent_router import router as agent_router
from api.search_router import router as search_router
from api.iot.router import router as iot_router
from api.care.router import router as care_router
from api.internal.v2 import router as v2_router
from services.influencer_collector import run_schedule
from services.env_collector import run_schedule as run_env_schedule

# LangSmith 트레이싱 활성화 (LANGSMITH_API_KEY가 있을 때만)
if settings.LANGSMITH_API_KEY:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGSMITH_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGSMITH_PROJECT

logger = logging.getLogger(__name__)


def _warm_embedding() -> None:
    """임베딩 모델을 미리 불러온다. 실패해도 앱은 뜨고, 처음 쓸 때 다시 불러온다."""
    try:
        from services.embedding_service import warmup

        warmup()
    except Exception:
        logger.exception("임베딩 모델을 미리 불러오지 못했다")


app = FastAPI(title="Cosmetic AI Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # 운영 환경에서는 Spring Backend 도메인으로 제한
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(recognize_router, prefix="/internal")
app.include_router(agent_router, prefix="/internal")
app.include_router(search_router, prefix="/internal")
app.include_router(iot_router)     # ESP32 직접 호출, /internal 밖
app.include_router(care_router)    # 키오스크 직접 호출, /internal 밖
# v2 경로. 기존 /internal/agent/run(ReAct)은 그대로 두고 옆에 붙인다.
app.include_router(v2_router, prefix="/internal")

@app.on_event("startup")
async def startup_event():
    # 모델 로딩이 끝나기를 기다리지 않는다. 그동안에도 다른 요청을 받아야 한다.
    app.state.embedding_warmup = asyncio.create_task(asyncio.to_thread(_warm_embedding))

    # 인플루언서 게시물 수집. 오늘 안 모으면 오늘 것은 영영 없어서 앱과 같이 뜬다.
    app.state.influencer_schedule = asyncio.create_task(run_schedule())
    # 지역별 실외 환경 매시 수집. 지난 날씨는 소급할 수 없어 앱과 같이 뜬다.
    app.state.env_schedule = asyncio.create_task(run_env_schedule())
