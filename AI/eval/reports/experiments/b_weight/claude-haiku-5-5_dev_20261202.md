# Weight 모델 비교: claude-haiku-5-5

- 날짜: 2026-12-02
- 문제: inputs_v1 `dev` 입력 29건 × 검색 목적 = 145건
- 모델: claude-haiku-5-5
- 부르는 곳: Anthropic API
- 모델 설정: temperature 보내지 않음 (받지 않는 모델), 생각 기능 끔, JSON 응답 프롬프트로만 지킴 (강제하는 옵션 없음)
- 응답 제한 시간: 10초 (서비스와 같음)
- 코드: 4eb611b
- 다시 채점한 코드: ec68f08
- 반복: 1번

## 측정값

| 항목 | 평균 | 표준편차 | 실행별 |
| --- | ---: | ---: | --- |
| 형식을 지킨 답 비율 | 57.9% | - | 57.9% |
| 호출이 실패한 비율 | 0.0% | - | 0.0% |
| 답이 JSON 객체가 아닌 비율 | 0.0% | - | 0.0% |
| 켜진 항목이 빠진 답 비율 | 42.1% | - | 42.1% |
| 값이 숫자가 아니거나 범위 밖인 답 비율 | 0.0% | - | 0.0% |
| 켜지지 않은 항목을 적은 답 비율 | 0.0% | - | 0.0% |
| 판단 기준을 지킨 비율 | 97.3% | - | 97.3% |
| 판단 기준을 모두 지킨 건 비율 | 95.1% | - | 95.1% |
| 기준이 없는 항목을 바꾼 비율 | 2.3% | - | 2.3% |
| 바꿀 이유가 없는 건을 그대로 둔 비율 | 95.2% | - | 95.2% |
| 보정 전과 상위 5개가 달라진 비율 | 48.5% | - | 48.5% |
| 걸린 시간 가운데 값(초) | 0.678 | - | 0.678 |
| 걸린 시간 느린 쪽 값(초) | 0.796 | - | 0.796 |
| 호출당 입력 토큰 | 728.186 | - | 728.186 |
| 호출당 출력 토큰 | 39.869 | - | 39.869 |
| 추천 1,000건당 비용(달러) | 0.093 | - | 0.093 |
| 반복해도 배수가 같았던 건 비율 | - | - | - |
| 반복해도 상위 5개가 같았던 건 비율 | - | - | - |
| 반복했을 때 비중의 흔들림(표준편차 평균) | - | - | - |

평가 145번(145건을 1번), LLM 호출 145번이다. 호출이 실패한 평가 0번, 답이 JSON 객체가 아닌 평가 0번이다.

## 판단 기준별

반복 실행을 모두 합쳐 계산했다. 칸의 값은 지킨 수 / 걸린 수다.

| 기준 | 항목 | 지킨 비율 | 지킨 수 / 걸린 수 |
| --- | --- | ---: | ---: |
| 후기를 찾는 조건 | review ↑ | 100.0% | 40 / 40 |
| 검색 목적 GIFT | review ↑ | 100.0% | 29 / 29 |
| 검색 목적 GIFT | personalization ↓ | 100.0% | 27 / 27 |
| 검색 목적 DAILY | personalization ↑ | 92.6% | 25 / 27 |
| 검색 목적 TRAVEL | budget_fit ↑ | 100.0% | 29 / 29 |
| 검색 목적 TRAVEL | price_value ↑ | 100.0% | 29 / 29 |
| 검색 목적 SPECIAL | review ↑ | 100.0% | 29 / 29 |
| 검색 목적 SPECIAL | personalization ↑ | 85.2% | 23 / 27 |

## 검색 목적별

| 검색 목적 | 건 | 판단 기준을 지킨 비율 | 기준이 없는 항목을 바꾼 비율 | 상위 5개가 달라진 비율 |
| --- | ---: | ---: | ---: | ---: |
| 없음 | 29 | 100.0% | 2.2% | 15.4% |
| DAILY | 29 | 94.3% | 1.8% | 61.5% |
| GIFT | 29 | 100.0% | 2.2% | 69.2% |
| TRAVEL | 29 | 100.0% | 1.2% | 61.5% |
| SPECIAL | 29 | 92.9% | 4.4% | 34.6% |

## 기준이 없는 항목을 바꾼 횟수

| 항목 | 올림 | 내림 |
| --- | ---: | ---: |
| personalization | 1 | 0 |
| popularity | 3 | 0 |
| query_fit | 8 | 0 |

## 판단 기준을 어긴 답 (6가지)

- **weight-g-0106/SPECIAL** (조건 각질, 가성비 아니오, 기준 SELF) 1번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.2
- **weight-g-0118/DAILY** (조건 평점 높은, 가성비 아니오, 기준 SELF) 1번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.2
- **weight-g-0118/SPECIAL** (조건 평점 높은, 가성비 아니오, 기준 SELF) 1번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1.1, review 1.3
- **weight-g-0127/SPECIAL** (조건 물광, 가성비 아니오, 기준 OTHER) 1번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.2
- **weight-g-0133/DAILY** (조건 평 좋은, 가성비 예, 기준 SELF) 1번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.3, value_signal 1
- **weight-g-0133/SPECIAL** (조건 평 좋은, 가성비 예, 기준 SELF) 1번 중 1번
  - 기대: personalization ↑. 답: budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1.5, value_signal 1

## 형식을 못 지킨 답 (61가지)

- **weight-g-0104/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.8} (1번 중 1번)
- **weight-g-0104/SPECIAL** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.2, 'personalization': 1.2} (1번 중 1번)
- **weight-g-0105/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.8} (1번 중 1번)
- **weight-g-0105/SPECIAL** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.2, 'personalization': 1.1} (1번 중 1번)
- **weight-g-0106/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.8} (1번 중 1번)
- **weight-g-0110/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.2, 'personalization': 0.8} (1번 중 1번)
- **weight-g-0110/SPECIAL** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.2, 'personalization': 1.1} (1번 중 1번)
- **weight-g-0113/GIFT** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.3, 'personalization': 0.8} (1번 중 1번)
- **weight-g-0113/SPECIAL** 빠진 항목: budget_fit, price_value, query_fit. 답: {'review': 1.2, 'personalization': 1.2} (1번 중 1번)
- **weight-g-0116/없음** 빠진 항목: budget_fit, personalization, price_value. 답: {'review': 1.3, 'query_fit': 1.1} (1번 중 1번)
- (나머지 51가지는 싣지 않았다)

## 답 예시

첫 실행에서 입력 하나의 검색 목적 다섯 가지를 그대로 옮겼다.

- **weight-g-0104/없음** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1, price_value 1, query_fit 1, review 1
- **weight-g-0104/DAILY** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1.2, price_value 1, query_fit 1, review 1
- **weight-g-0104/GIFT** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 0.8, price_value 1, query_fit 1, review 1.3
- **weight-g-0104/TRAVEL** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1.2, personalization 1, price_value 1.2, query_fit 1, review 1
- **weight-g-0104/SPECIAL** (조건 주름 개선, 가성비 아니오, 기준 SELF): budget_fit 1, personalization 1.2, price_value 1, query_fit 1, review 1.2

## 원인과 다음 조치

- 연습용은 측정 규칙을 맞추는 데 썼다. 고친 규칙과 이유는 `summary_20261202.md` 에 있다.
