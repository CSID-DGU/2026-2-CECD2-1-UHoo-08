"""추천 결과. Compose 의 출력이고, BE 가 저장하는 값이고, FE 가 그리는 값이다.

셋이 같은 모양이어야 해서 여기 한 곳에서 정의한다. 필드 이름은 화면 쪽
관례를 따라 camelCase 로 직렬화한다(`model_dump(by_alias=True)`).
파이썬 쪽에서는 그대로 snake_case 로 쓴다.

QuerySpec 전체는 싣지 않는다. BE 가 `recommendation_jobs.query_spec` 컬럼에
따로 저장하므로, 여기에는 화면이 실제로 그리는 요약만 담는다. 내부 계약이
화면 응답으로 새어 나가면 계약을 고칠 때마다 FE가 깨진다.
"""
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from contracts.query_spec import Category, Target
from contracts.scenario import Scenario
from contracts.score import ScoreItem


class CamelModel(BaseModel):
    """FE로 나가는 모델의 공통 설정."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,  # 파이썬 쪽에서는 snake_case 로 만든다
        extra="forbid",
    )


class BadgeType(str, Enum):
    """카드에 붙는 한 줄짜리 표시."""

    CONFLICT_SEPARATE = "CONFLICT_SEPARATE"  # 보유 제품과 시간대를 나눠 쓰라는 안내
    ENV = "ENV"                              # 요즘 환경에 맞는 이유
    VALUE = "VALUE"                          # 가성비 근거
    TREND = "TREND"                          # 요즘 언급이 늘고 있다


class ExcludeReason(str, Enum):
    OWNED = "OWNED"        # 이미 쓰고 있다
    CONFLICT = "CONFLICT"  # 보유 제품과 함께 쓰지 않는 게 낫다


class RankChange(str, Enum):
    """조건 수정 전후 비교. 수정 결과 화면에서만 채운다."""

    NEW = "NEW"
    SAME = "SAME"
    UP = "UP"
    DOWN = "DOWN"


class Badge(CamelModel):
    type: BadgeType
    text: str = Field(min_length=1)


class ResultItem(CamelModel):
    """결과 카드 하나."""

    product_id: str = Field(min_length=1)
    name: str
    brand: str
    image_url: str | None = None
    price: int | None = None

    total_score: int = Field(ge=0, le=100)
    # 고정 키가 아니라 리스트다. 점수 항목이 늘어도 FE를 고치지 않는다.
    breakdown: list[ScoreItem] = Field(default_factory=list)

    badges: list[Badge] = Field(default_factory=list)
    reason: str | None = None
    # 핵심 키워드를 **…** 로 감싼 한 줄 요약. 점수 분해 옆에 보인다. 인기 기준이면 None 이다
    summary: str | None = None

    # 조건 수정 결과에서만 채운다. 평소에는 None 이다.
    change: RankChange | None = None
    rank_delta: int | None = None


class ExcludedItem(CamelModel):
    """걸러낸 후보. 버리지 않고 사유와 함께 남긴다.

    "보유 제품과 충돌해 3개 제외" 처럼 보여줘야 사용자가 결과를 납득한다.
    """

    product_id: str = Field(min_length=1)
    name: str | None = None
    reason: ExcludeReason
    detail: str | None = None


class BundleItem(ResultItem):
    """세트 조합의 제품 하나. 어느 칸을 채우는지 함께 담는다.

    칸 정보가 없는 결과가 이미 저장되어 있어 선택값으로 둔다.
    """

    slot_key: str | None = Field(default=None, min_length=1)  # 예: "toner"
    slot_label: str | None = Field(default=None, min_length=1)  # 예: "토너"


class BundleSlotCandidate(CamelModel):
    """칸을 바꿀 때 고를 수 있는 제품.

    교체하면 합계를 다시 계산하므로 가격을 모르는 제품은 후보에 넣지 않는다.
    """

    product_id: str = Field(min_length=1)
    name: str
    price: int = Field(ge=0)
    score: int = Field(ge=0, le=100)


class BundleSlot(CamelModel):
    """칸 하나와 후보. state_snapshot 의 bundle_slots 에 by_alias 로 저장한다."""

    slot_key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    candidates: list[BundleSlotCandidate] = Field(default_factory=list)


class BundleOption(CamelModel):
    """예산 세트 조합 하나."""

    label: str = Field(min_length=1)  # "균형형", "알뜰형" 같은 성격 이름
    # 이름 옆에 붙는 설명 한 줄. 예: "두 단계 점수가 고르게 높아요"
    description: str | None = None
    total_price: int = Field(ge=0)
    items: list[BundleItem] = Field(min_length=1)
    # 예산을 넘겼다면 왜 넘겼는지. 넘기지 않았으면 None.
    over_budget_reason: str | None = None


class Clarify(CamelModel):
    """되물을 내용. 채워져 있으면 job 이 NEEDS_CLARIFICATION 으로 멈춘 상태다."""

    question: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list)  # 고르기 쉽게 주는 보기
    # 비어서 묻는 필드. QuerySpec.missing_required() 의 이름 그대로다.
    # 기준 제품이 "이거"처럼 어떤 제품인지 알 수 없는 말일 때도 base_product_ref 가 든다.
    # 필수 값은 다 있는데 찾을 단서가 없어 묻는 경우에는 비어 있다.
    missing_fields: list[str] = Field(default_factory=list)


class QuerySummary(CamelModel):
    """화면에 보여줄 만큼의 질의 요약.

    조건 수정 화면이 "지금 걸린 조건"을 그리는 데 쓴다.
    """

    raw: str = ""
    category: Category | None = None
    # features 와 conditions 를 사람이 읽는 문장으로 합친 것. "세미매트", "여름"
    conditions: list[str] = Field(default_factory=list)
    budget_max: int | None = None
    budget_total: int | None = None
    target: Target = Target.SELF
    use_env: bool = False
    value_seeking: bool = False


class EnvCondition(CamelModel):
    """홈 환경 카드의 조건 하나. 요즘 환경에 필요한 기능과 그것을 채운 제품."""

    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    basis: str | None = None  # 왜 필요한지. 예: "미세먼지 나쁨 14일"
    covered: bool = False
    covered_by: str | None = None  # 채운 보유 제품 이름


class CompatibilityLevel(str, Enum):
    OK = "OK"              # 같이 써도 된다
    SEPARATE = "SEPARATE"  # 시간대를 나눠 쓴다
    AVOID = "AVOID"        # 같이 쓰지 않는다


class RoutineCounts(CamelModel):
    ok: int = Field(ge=0)
    separate: int = Field(ge=0)
    avoid: int = Field(ge=0)


class UserProductRef(CamelModel):
    """사용자의 보유 제품 하나를 가리킨다. 상품이 아니라 user_products 의 행이다."""

    user_product_id: str = Field(min_length=1)
    name: str


class CompatibilityPair(CamelModel):
    a: UserProductRef
    b: UserProductRef
    level: CompatibilityLevel
    title: str | None = None
    reason: str | None = None


class ReplacementItem(CamelModel):
    """바꿀 제품 대신 권하는 후보."""

    product_id: str = Field(min_length=1)
    name: str
    brand: str
    price: int | None = None
    total_score: int | None = Field(default=None, ge=0, le=100)
    badge: str | None = None


class Replacement(CamelModel):
    replace_target: UserProductRef
    message: str | None = None
    items: list[ReplacementItem] = Field(default_factory=list)


class RoutineSchedule(CamelModel):
    """아침, 저녁에 쓸 순서. 제품 이름을 순서대로 담는다."""

    morning: list[str] = Field(default_factory=list)
    evening: list[str] = Field(default_factory=list)
    tip: str | None = None


class RecommendationResult(CamelModel):
    """job 하나의 최종 결과."""

    job_id: str = Field(min_length=1)
    scenario: Scenario
    query: QuerySummary = Field(default_factory=QuerySummary)

    items: list[ResultItem] = Field(default_factory=list)
    alternatives: list[ResultItem] = Field(default_factory=list)
    similar_user_products: list[ResultItem] = Field(default_factory=list)
    bundles: list[BundleOption] = Field(default_factory=list)
    excluded: list[ExcludedItem] = Field(default_factory=list)

    clarify: Clarify | None = None

    # 목록 위에 보여 줄 한 줄 안내. 조건 수정에서 예산을 지킨 상품이 모자라 예산 밖 상품을
    # 함께 실었을 때만 채운다. 없으면 싣지 않는다.
    notice: str | None = None

    # 홈 카드에서만 채운다. None 은 아직 분석 전이고, 빈 목록은 분석했지만 해당
    # 항목이 없다는 뜻이다. 둘을 합치면 분석 전 카드가 문제없는 카드로 보인다.
    conditions: list[EnvCondition] | None = None  # HOME_ENV

    # 이 아래는 HOME_ROUTINE. replacement 는 분석한 뒤에도 바꿀 제품이 없으면 None 이다.
    counts: RoutineCounts | None = None
    pairs: list[CompatibilityPair] | None = None
    replacement: Replacement | None = None
    schedule: RoutineSchedule | None = None
    uncompared_count: int | None = Field(default=None, ge=0)
    # 점검할 때 쓰는 중이던 보유 제품 id 전부. 성분이 없어 비교하지 못한 제품도 넣는다.
    # BE 가 지금 쓰는 제품과 비교해 달라졌으면 지난 결과로 보고 점검 전으로 내린다.
    checked_user_product_ids: list[str] | None = None
