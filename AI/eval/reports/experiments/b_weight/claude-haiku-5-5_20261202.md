# Weight 모델 비교: claude-haiku-5-5

- 날짜: 2026-12-02
- 문제: inputs_v1 `test` 입력 22건 × 검색 목적 = 110건
- 모델: claude-haiku-5-5
- 부르는 곳: Anthropic API
- 모델 설정: temperature 보내지 않음 (받지 않는 모델), 생각 기능 끔, JSON 응답 프롬프트로만 지킴 (강제하는 옵션 없음)
- 응답 제한 시간: 10초 (서비스와 같음)
- 코드: ec68f08
- 반복: 5번

## 측정값

| 항목 | 평균 | 표준편차 | 실행별 |
| --- | ---: | ---: | --- |
| 형식을 지킨 답 비율 | 62.0% | 2.2% | 60.0%, 65.5%, 60.9%, 60.9%, 62.7% |
| 호출이 실패한 비율 | 0.0% | 0.0% | 0.0%, 0.0%, 0.0%, 0.0%, 0.0% |
| 답이 JSON 객체가 아닌 비율 | 0.0% | 0.0% | 0.0%, 0.0%, 0.0%, 0.0%, 0.0% |
| 켜진 항목이 빠진 답 비율 | 38.0% | 2.2% | 40.0%, 34.5%, 39.1%, 39.1%, 37.3% |
| 값이 숫자가 아니거나 범위 밖인 답 비율 | 0.0% | 0.0% | 0.0%, 0.0%, 0.0%, 0.0%, 0.0% |
| 켜지지 않은 항목을 적은 답 비율 | 0.0% | 0.0% | 0.0%, 0.0%, 0.0%, 0.0%, 0.0% |
| 판단 기준을 지킨 비율 | 98.0% | 0.8% | 97.5%, 97.5%, 97.5%, 98.1%, 99.4% |
| 판단 기준을 모두 지킨 건 비율 | 96.5% | 1.4% | 95.6%, 95.6%, 95.6%, 96.7%, 98.9% |
| 기준이 없는 항목을 바꾼 비율 | 1.8% | 0.2% | 2.0%, 1.7%, 1.7%, 1.5%, 2.0% |
| 바꿀 이유가 없는 건을 그대로 둔 비율 | 100.0% | 0.0% | 100.0%, 100.0%, 100.0%, 100.0%, 100.0% |
| 보정 전과 상위 5개가 달라진 비율 | 38.0% | 0.7% | 38.0%, 38.0%, 38.0%, 37.0%, 39.0% |
| 걸린 시간 가운데 값(초) | 0.762 | 0.039 | 0.693, 0.787, 0.784, 0.780, 0.765 |
| 걸린 시간 느린 쪽 값(초) | 0.862 | 0.054 | 0.771, 0.885, 0.882, 0.910, 0.860 |
| 호출당 입력 토큰 | 727.827 | 0.000 | 727.827, 727.827, 727.827, 727.827, 727.827 |
| 호출당 출력 토큰 | 42.122 | 0.741 | 41.745, 43.300, 41.464, 41.718, 42.382 |
| 추천 1,000건당 비용(달러) | 0.094 | 0.000 | 0.094, 0.094, 0.094, 0.094, 0.094 |
| 반복해도 배수가 같았던 건 비율 | 54.5% | - | - |
| 반복해도 상위 5개가 같았던 건 비율 | 87.0% | - | - |
| 반복했을 때 비중의 흔들림(표준편차 평균) | 0.16%p | - | - |

평가 550번(110건을 5번), LLM 호출 550번이다. 호출이 실패한 평가 0번, 답이 JSON 객체가 아닌 평가 0번이다.

## 판단 기준별

반복 실행을 모두 합쳐 계산했다. 칸의 값은 지킨 수 / 걸린 수다.

| 기준 | 항목 | 지킨 비율 | 지킨 수 / 걸린 수 |
| --- | --- | ---: | ---: |
| 후기를 찾는 조건 | review ↑ | 100.0% | 125 / 125 |
| 검색 목적 GIFT | review ↑ | 100.0% | 110 / 110 |
| 검색 목적 GIFT | personalization ↓ | 100.0% | 95 / 95 |
| 검색 목적 DAILY | personalization ↑ | 87.4% | 83 / 95 |
| 검색 목적 TRAVEL | budget_fit ↑ | 100.0% | 110 / 110 |
| 검색 목적 TRAVEL | price_value ↑ | 100.0% | 110 / 110 |
| 검색 목적 SPECIAL | review ↑ | 100.0% | 110 / 110 |
| 검색 목적 SPECIAL | personalization ↑ | 95.8% | 91 / 95 |

## 검색 목적별

| 검색 목적 | 건 | 판단 기준을 지킨 비율 | 기준이 없는 항목을 바꾼 비율 | 상위 5개가 달라진 비율 |
| --- | ---: | ---: | ---: | ---: |
| 없음 | 110 | 100.0% | 0.2% | 5.0% |
| DAILY | 110 | 90.0% | 0.0% | 25.0% |
| GIFT | 110 | 100.0% | 4.4% | 74.0% |
| TRAVEL | 110 | 100.0% | 1.6% | 41.0% |
| SPECIAL | 110 | 98.0% | 3.9% | 45.0% |

## 기준이 없는 항목을 바꾼 횟수

| 항목 | 올림 | 내림 |
| --- | ---: | ---: |
| personalization | 0 | 1 |
| popularity | 21 | 0 |
| query_fit | 9 | 0 |
| value_signal | 5 | 0 |

## 판단 기준을 어긴 답 (9가지)

- **weight-g-0111/SPECIAL** (조건 수분, 가성비 아니오, 기준 SELF) 5번 중 2번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.1
- **weight-g-0145/DAILY** (조건 없음, 가성비 아니오, 기준 SELF) 5번 중 2번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1
- **weight-g-0147/DAILY** (조건 무향, 가성비 예, 기준 SELF) 5번 중 2번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1, value_signal 1
- **weight-g-0151/DAILY** (조건 없음, 가성비 아니오, 기준 SELF) 5번 중 3번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, review 1
- **weight-g-0101/SPECIAL** (조건 진정, 가성비 아니오, 기준 SELF) 5번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.1
- **weight-g-0140/DAILY** (조건 리뷰 좋은, 가성비 아니오, 기준 SELF) 5번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.2
- **weight-g-0102/DAILY** (조건 없음, 가성비 예, 기준 SELF) 5번 중 3번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1, value_signal 1
- **weight-g-0111/SPECIAL** (조건 수분, 가성비 아니오, 기준 SELF) 5번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.2
- **weight-g-0148/DAILY** (조건 리뷰 많은, 가성비 예, 기준 SELF) 5번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.2, value_signal 1

## 형식을 못 지킨 답 (91가지)

- **weight-g-0101/DAILY** 빠진 항목: budget_fit, price_value, query_fit, review. 답: {'personalization': 1.2} (5번 중 1번)
- **weight-g-0101/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.7} (5번 중 1번)
- **weight-g-0103/TRAVEL** 빠진 항목: popularity, query_fit, review. 답: {'budget_fit': 1.2, 'price_value': 1.2} (5번 중 4번)
- **weight-g-0103/SPECIAL** 빠진 항목: budget_fit, price_value. 답: {'review': 1.2, 'popularity': 1.1, 'query_fit': 1.1} (5번 중 1번)
- **weight-g-0107/DAILY** 빠진 항목: budget_fit, price_value, query_fit, review. 답: {'personalization': 1.2} (5번 중 1번)
- **weight-g-0107/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.8} (5번 중 4번)
- **weight-g-0107/SPECIAL** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.2, 'personalization': 1.1} (5번 중 3번)
- **weight-g-0108/GIFT** 빠진 항목: budget_fit, env_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.8} (5번 중 3번)
- **weight-g-0108/TRAVEL** 빠진 항목: env_fit, personalization, query_fit, review. 답: {'budget_fit': 1.2, 'price_value': 1.2} (5번 중 2번)
- **weight-g-0108/SPECIAL** 빠진 항목: budget_fit, env_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 1.2} (5번 중 1번)
- (나머지 81가지는 싣지 않았다)

## 답 예시

첫 실행에서 입력 하나의 검색 목적 다섯 가지를 그대로 옮겼다.

- **weight-g-0101/없음** (조건 진정, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1
- **weight-g-0101/DAILY** (조건 진정, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1.2, price_value 1, query_fit 1, review 1
- **weight-g-0101/GIFT** (조건 진정, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 0.7, price_value 1, query_fit 1, review 1.3
- **weight-g-0101/TRAVEL** (조건 진정, 가성비 아니오, 기준 SELF): budget_fit 1.2, personalization 1, price_value 1.2, query_fit 1, review 1
- **weight-g-0101/SPECIAL** (조건 진정, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1.2, price_value 1, query_fit 1, review 1.3

## 원인과 다음 조치

- 어긴 판단 기준 16번은 모두 올려야 할 personalization 을 1.0 으로 둔 것이다(일상 12번, 특별한 날 4번). 반대로 간 답은 없다.
- 형식을 지킨 답은 62.0% 다. 어긴 209번은 모두 켜진 항목을 뺀 답이고 값이 틀린 답은 없다. 그중 208번은 판단 기준이 걸리지 않은 항목만 뺐고, 1번은 올려야 할 personalization 을 뺐다(weight-g-0140/DAILY, 답 {'review': 1.2}). 서비스는 빠진 항목을 1.0 으로 보므로, 208번은 그 항목을 1.0 으로 적은 것과 결과가 같고 1번은 판단 기준을 어긴 것이 된다.
- 가장 싸다(1,000건당 0.094달러, 지금 모델의 35%). 올린 배수가 평균 1.22 로 가장 작아 보정 폭이 좁다.
- 인기 기준에서 popularity 를 올린 것이 21번이다. 프롬프트에 없는 판단이다.
