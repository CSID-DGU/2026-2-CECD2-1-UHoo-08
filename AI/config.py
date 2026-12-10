from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DASHSCOPE_API_KEY: str
    QWEN_VL_BASE_URL: str = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    QWEN_VL_MODEL: str = "qwen3-vl-plus"
    QWEN_TEXT_BASE_URL: str = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    QWEN_TEXT_MODEL: str = "qwen-plus"

    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # 역할별 LLM. services.llm.get_llm(role) 이 읽는다.
    #
    # 모델 이름을 부르는 쪽에 두면 "Normalize 만 상위 모델로 올려 정확도가
    # 얼마나 오르는지" 같은 비교를 할 때마다 코드를 고쳐야 한다. 비용 대비
    # 효과가 큰 곳만 골라 올리려면 그 비교가 쉬워야 한다.
    #
    # 비워 두면 역할 기본값을 쓴다. BASE_URL·API_KEY 를 함께 바꾸면
    # 다른 제공자의 OpenAI 호환 주소로 코드 수정 없이 옮길 수 있다.
    LLM_NORMALIZE_MODEL: str = ""
    LLM_NORMALIZE_BASE_URL: str = ""
    LLM_NORMALIZE_API_KEY: str = ""

    LLM_WEIGHT_MODEL: str = ""
    LLM_WEIGHT_BASE_URL: str = ""
    LLM_WEIGHT_API_KEY: str = ""

    LLM_COMPOSE_MODEL: str = ""
    LLM_COMPOSE_BASE_URL: str = ""
    LLM_COMPOSE_API_KEY: str = ""

    LLM_VLM_MODEL: str = ""
    LLM_VLM_BASE_URL: str = ""
    LLM_VLM_API_KEY: str = ""

    LLM_AD_MODEL: str = ""
    LLM_AD_BASE_URL: str = ""
    LLM_AD_API_KEY: str = ""

    LLM_FEEDBACK_MODEL: str = ""
    LLM_FEEDBACK_BASE_URL: str = ""
    LLM_FEEDBACK_API_KEY: str = ""

    LLM_BATCH_MODEL: str = ""
    LLM_BATCH_BASE_URL: str = ""
    LLM_BATCH_API_KEY: str = ""

    # Claude (Anthropic). 역할의 모델 이름이 claude- 로 시작하면 OpenAI 호환 주소가
    # 아니라 Anthropic SDK 로 부르고, 역할에 키를 따로 주지 않았으면 이 키를 쓴다.
    # Claude 를 쓰는 역할이 없으면 비워 둬도 된다.
    ANTHROPIC_API_KEY: str = ""

    # Gemini 를 Vertex AI 로 부를 때 쓰는 구글 클라우드 프로젝트와 위치.
    # 역할의 모델 이름이 gemini- 로 시작하고 주소를 따로 주지 않았으면 Vertex AI 로
    # 부른다. 키 대신 로그인 정보를 쓴다(로컬은 gcloud auth application-default login).
    # 프로젝트를 비워 두면 Vertex AI 로 부르지 않는다.
    #
    # GOOGLE_GENAI_USE_VERTEXAI 는 여기서 읽지 않는다. 그 값이 실제 환경 변수로
    # 들어가면 키로 부르던 다른 Gemini 호출(상품 정보 추출 등)까지 Vertex AI 로 바뀐다.
    GOOGLE_CLOUD_PROJECT: str = ""
    GOOGLE_CLOUD_LOCATION: str = "global"

    # 동국 AI Gateway (OpenAI 호환). 모델 비교 실험에서 Qwen 후보를 학교 크레딧으로
    # 부를 때만 쓴다(eval/model_candidates.py). 서비스는 읽지 않는다.
    QWEN_GATEWAY_BASE_URL: str = ""
    QWEN_GATEWAY_API_KEY: str = ""

    # 의사결정 모델 Jev (TypeSafe). 시나리오 결정 실험에서만 쓴다.
    # 글은 쓰지 못하고, 미리 정한 보기 중 하나를 확률과 함께 고른다.
    # 별칭(jev-latest) 대신 버전을 적어 둔다. 별칭은 가리키는 모델이 바뀌어
    # 같은 실험을 다시 돌렸을 때 결과를 견줄 수 없다.
    TYPESAFE_API_KEY: str = ""
    TYPESAFE_BASE_URL: str = "https://api.typesafe.ai"
    TYPESAFE_MODEL: str = "jev-1.14.0"

    # Supabase
    SUPABASE_URL: str
    SUPABASE_SERVICE_KEY: str

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # Embedding
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DEVICE: str = "cpu"
    EMBEDDING_USE_FP16: bool = False
    HF_HOME: str = "/app/.cache/huggingface"

    # Vector search
    VECTOR_SEARCH_EF_SEARCH: int = 40

    # Monitoring
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "capstone-ai"

    class Config:
        env_file = ".env"
        extra = "ignore"

    # IoT
    IOT_API_KEY: str = ""          # 비어 있으면 인증 생략 (개발용)
    IOT_MAX_BATCH: int = 288       # 10분 주기 × 2일치

    # 측정 세션이 열린 채로 유지되는 시간.
    # 사람이 백색 표준판을 올리고 시료로 바꿔 다시 재는 데 걸리는 시간이며,
    # 도중에 자리를 뜬 세션이 노드를 계속 붙잡고 있지 않게 하는 상한이기도 하다.
    MEASURE_SESSION_TTL_SEC: int = 300
    # 측정 노드가 "내 일감 있나"를 묻는 간격. 펌웨어와 맞춰 둔다.
    MEASURE_POLL_SEC: int = 2

    # 기상청 단기예보 (공공데이터포털)
    KMA_SERVICE_KEY: str = ""

    # 지역별 실외 환경 매시 수집 (services/env_collector.py).
    # 초단기실황이 매시 40분쯤 나오므로 그 뒤에 돈다. KMA_SERVICE_KEY 가 없으면 돌지 않는다.
    ENV_COLLECT_ENABLED: bool = True
    ENV_COLLECT_MINUTE: int = 50

    # Instagram Graph API. 인플루언서 게시물 수집이 읽는다.
    #
    # 토큰은 화담 페이지 토큰이라 만료가 없다. 수집 배치를 쓰지 않는
    # 환경에서도 서버가 떠야 하므로 필수 값으로 두지 않는다.
    META_PAGE_ACCESS_TOKEN: str = ""
    META_IG_USER_ID: str = ""
    META_GRAPH_API_VERSION: str = "v26.0"
    # 게시물 수집 시각 (KST, 쉼표 구분). 비우면 스케줄을 띄우지 않는다.
    # 호출 횟수 제한이 있어 하루 몇 번만 돈다.
    INFLUENCER_COLLECT_HOURS: str = "6,18"

settings = Settings()