# Weight 모델 비교: qwen-plus

- 날짜: 2026-12-02
- 문제: inputs_v1 `dev` 입력 29건 × 검색 목적 = 145건
- 모델: qwen-plus
- 부르는 곳: DashScope
- 모델 설정: temperature 그대로 보냄, 생각 기능 기본으로 꺼져 있음, JSON 응답 API 옵션
- 응답 제한 시간: 10초 (서비스와 같음)
- 코드: 4eb611b
- 다시 채점한 코드: ec68f08
- 반복: 1번

## 측정값

| 항목 | 평균 | 표준편차 | 실행별 |
| --- | ---: | ---: | --- |
| 형식을 지킨 답 비율 | 97.9% | - | 97.9% |
| 호출이 실패한 비율 | 0.0% | - | 0.0% |
| 답이 JSON 객체가 아닌 비율 | 0.0% | - | 0.0% |
| 켜진 항목이 빠진 답 비율 | 1.4% | - | 1.4% |
| 값이 숫자가 아니거나 범위 밖인 답 비율 | 0.7% | - | 0.7% |
| 켜지지 않은 항목을 적은 답 비율 | 0.0% | - | 0.0% |
| 판단 기준을 지킨 비율 | 99.5% | - | 99.5% |
| 판단 기준을 모두 지킨 건 비율 | 99.2% | - | 99.2% |
| 기준이 없는 항목을 바꾼 비율 | 3.1% | - | 3.1% |
| 바꿀 이유가 없는 건을 그대로 둔 비율 | 85.7% | - | 85.7% |
| 보정 전과 상위 5개가 달라진 비율 | 57.7% | - | 57.7% |
| 걸린 시간 가운데 값(초) | 0.777 | - | 0.777 |
| 걸린 시간 느린 쪽 값(초) | 0.973 | - | 0.973 |
| 호출당 입력 토큰 | 539.448 | - | 539.448 |
| 호출당 출력 토큰 | 44.331 | - | 44.331 |
| 추천 1,000건당 비용(달러) | 0.269 | - | 0.269 |
| 반복해도 배수가 같았던 건 비율 | - | - | - |
| 반복해도 상위 5개가 같았던 건 비율 | - | - | - |
| 반복했을 때 비중의 흔들림(표준편차 평균) | - | - | - |

평가 145번(145건을 1번), LLM 호출 145번이다. 호출이 실패한 평가 0번, 답이 JSON 객체가 아닌 평가 0번이다.

## 판단 기준별

반복 실행을 모두 합쳐 계산했다. 칸의 값은 지킨 수 / 걸린 수다.

| 기준 | 항목 | 지킨 비율 | 지킨 수 / 걸린 수 |
| --- | --- | ---: | ---: |
| 후기를 찾는 조건 | review ↑ | 97.5% | 39 / 40 |
| 검색 목적 GIFT | review ↑ | 96.6% | 28 / 29 |
| 검색 목적 GIFT | personalization ↓ | 100.0% | 27 / 27 |
| 검색 목적 DAILY | personalization ↑ | 100.0% | 27 / 27 |
| 검색 목적 TRAVEL | budget_fit ↑ | 100.0% | 29 / 29 |
| 검색 목적 TRAVEL | price_value ↑ | 100.0% | 29 / 29 |
| 검색 목적 SPECIAL | review ↑ | 100.0% | 29 / 29 |
| 검색 목적 SPECIAL | personalization ↑ | 100.0% | 27 / 27 |

## 검색 목적별

| 검색 목적 | 건 | 판단 기준을 지킨 비율 | 기준이 없는 항목을 바꾼 비율 | 상위 5개가 달라진 비율 |
| --- | ---: | ---: | ---: | ---: |
| 없음 | 29 | 100.0% | 3.6% | 23.1% |
| DAILY | 29 | 100.0% | 0.0% | 53.8% |
| GIFT | 29 | 98.2% | 5.5% | 76.9% |
| TRAVEL | 29 | 100.0% | 7.4% | 84.6% |
| SPECIAL | 29 | 100.0% | 0.0% | 50.0% |

## 기준이 없는 항목을 바꾼 횟수

| 항목 | 올림 | 내림 |
| --- | ---: | ---: |
| budget_fit | 0 | 2 |
| personalization | 3 | 4 |
| price_value | 0 | 2 |
| query_fit | 3 | 0 |
| review | 0 | 2 |

## 판단 기준을 어긴 답 (1가지)

- **weight-g-0135/GIFT** (조건 리뷰 많은, 가성비 아니오, 기준 POPULAR) 1번 중 1번
  - 기대: review ↑. 답: budget_fit 1, popularity 1, price_value 1, query_fit 1, review 0.5

## 형식을 못 지킨 답 (3가지)

- **weight-g-0135/GIFT** 틀린 값: budget_fit, popularity, price_value, query_fit. 답: {'budget_fit': 0.25, 'popularity': 0.35, 'price_value': 0.25, 'query_fit': 0.3, 'review': 0.5} (1번 중 1번)
- **weight-g-0130/TRAVEL** 빠진 항목: env_fit, personalization, query_fit. 답: {'budget_fit': 1.5, 'price_value': 1.5, 'review': 1.5} (1번 중 1번)
- **weight-g-0135/TRAVEL** 빠진 항목: popularity, query_fit. 답: {'budget_fit': 1.5, 'price_value': 1.5, 'review': 1.5} (1번 중 1번)

## 답 예시

첫 실행에서 입력 하나의 검색 목적 다섯 가지를 그대로 옮겼다.

- **weight-g-0104/없음** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1
- **weight-g-0104/DAILY** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1.5, price_value 1, query_fit 1, review 1
- **weight-g-0104/GIFT** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 0.8, price_value 1, query_fit 1, review 1.2
- **weight-g-0104/TRAVEL** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1.5, personalization 1, price_value 1.5, query_fit 1, review 1
- **weight-g-0104/SPECIAL** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1.5, price_value 1, query_fit 1, review 1.5

## 원인과 다음 조치

- 연습용은 측정 규칙을 맞추는 데 썼다. 고친 규칙과 이유는 `summary_20261202.md` 에 있다.
