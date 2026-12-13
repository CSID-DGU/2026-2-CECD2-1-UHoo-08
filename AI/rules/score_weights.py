"""점수 항목별 가중치를 정한다.

사용자의 선호 가중치(피드백으로 쌓인 값)에서 시작해, 이번 요청이 무엇을 따지는지에
맞춰 고친다. 합을 1로 맞추는 일은 build_score 가 한다. 그래서 여기서는 항목끼리의
비율만 신경 쓴다.

요청 플래그가 켜는 항목은 선호 가중치보다 작아지지 않게 한다. 피드백으로 올라간
값이 요청 때문에 도로 내려가면 피드백이 반영되지 않은 것처럼 보인다.

최근 관심사(history)는 본인 기준일 때만 이력_가중치로 켠다. 선호 가중치를 읽지 않는다.
피드백으로 학습하는 항목이 아니고, 약하게 넣기로 한 값이 커지면 과거 검색이 순위를
끌고 간다. 합을 1로 맞춘 뒤 전체의 5% 안팎이라, 순위를 뒤집기보다 비슷한 후보 사이의
순서를 정하는 정도다.
"""
from __future__ import annotations

from contracts.query_spec import QuerySpec, Target
from contracts.score import SCORE_LABELS

# 사용자 선호 가중치가 없을 때 쓰는 값. build_score 가 합을 1로 맞추므로 합이 1일
# 필요는 없다. env_fit, value_signal, query_fit, popularity, history 는 요청에 따라
# 켜는 항목이라 0 이다.
DEFAULT_WEIGHTS: dict[str, float] = {
    "budget_fit": 0.25,
    "price_value": 0.25,
    "review": 0.25,
    "personalization": 0.25,
    "env_fit": 0.0,
    "value_signal": 0.0,
    "query_fit": 0.0,
    "popularity": 0.0,
    "history": 0.0,
}

# 요청 플래그가 켜는 항목의 최소 가중치. 선호 가중치가 더 크면 선호 가중치를 쓴다.
조건_일치_가중치 = 0.3
# 제품 종류 말고 특징(마무리감, 제형 등)도 말했을 때의 조건 일치 가중치. 0.3 이면 말한 특징과 정반대인
# 상품이 피부 적합, 가격, 후기 점수로 앞선다. 종류만 말한 질의는 후보의 종류가 거의 다 맞아 올릴 이유가 없다
특징_일치_가중치 = 0.5
환경_최소_가중치 = 0.25
가성비_최소_가중치 = 0.3
인기_가중치 = 0.35
# 최근 관심사 가중치. 본인 기준일 때만 쓴다
이력_가중치 = 0.05

# 총점에 섞는 항목. similarity 는 대체 후보 화면에 보여 주는 이름일 뿐이다.
_점수_키 = frozenset(SCORE_LABELS) - {"similarity"}


def _특징을_말했다(spec: QuerySpec) -> bool:
    """제품 종류 말고 다른 특징이 하나라도 있는지."""
    return any(키 != "product_type" and 값 is not None for 키, 값 in spec.features.items())


def decide(
    prior: dict | None,
    spec: QuerySpec,
    basis: str,
    active: set[str],
) -> dict[str, float]:
    """이번 요청의 항목별 가중치. 값은 0~1 이다.

    prior    사용자 선호 가중치. 없으면 DEFAULT_WEIGHTS
    basis    추천 기준(SELF, OTHER, POPULAR)
    active   이번에 불러온 점수 항목. 여기에 없는 항목은 0 이다
    """
    시작 = prior if prior else DEFAULT_WEIGHTS
    가중치: dict[str, float] = {
        키: float(값) for 키, 값 in 시작.items()
        if 키 in _점수_키 and isinstance(값, (int, float)) and not isinstance(값, bool)
    }

    if spec.features:
        최소 = 특징_일치_가중치 if _특징을_말했다(spec) else 조건_일치_가중치
        가중치["query_fit"] = max(가중치.get("query_fit", 0.0), 최소)
    if spec.use_env:
        가중치["env_fit"] = max(가중치.get("env_fit", 0.0), 환경_최소_가중치)
    if spec.value_seeking:
        가중치["value_signal"] = max(가중치.get("value_signal", 0.0), 가성비_최소_가중치)
    if basis == Target.POPULAR:
        # 전체 인기 기준이면 개인 프로필을 따지지 않는다
        가중치["personalization"] = 0.0
        가중치["popularity"] = max(가중치.get("popularity", 0.0), 인기_가중치)
    가중치["history"] = 이력_가중치 if basis == Target.SELF else 0.0

    return {
        키: (min(1.0, max(0.0, 가중치.get(키, 0.0))) if 키 in active else 0.0)
        for 키 in sorted(_점수_키)
    }
