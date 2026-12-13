# 피드백 반영 (2026-12-13)

## 1. 데이터

- split: `all`, 레코드 24건
- 파일: `feedback_v1.jsonl`, `feedback_v2.jsonl`

## 2. 핵심 지표

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `cheaper_rank_gain` | 3 / 4 | 75.0% |
| `cheaper_rank_up` | 10 / 16 | 62.5% |
| `revert_restores` | 8 / 8 | 100.0% |

## 3. 실패 사례 (6건)

- **scenario-g-0101** 세션 `feedback-0001` `cheaper_once` 건조할 때 바를 수분크림 추천해줘
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 3.60 → 3.60
- **scenario-g-0106** 세션 `feedback-0006` `cheaper_once` 커버력 높은 쿠션 추천
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 4.20 → 4.20
- **scenario-g-0107** 세션 `feedback-0007` `cheaper_repeat` 커버력 높은 쿠션 추천
  - `cheaper_rank_up`: 저렴한 상품 6개의 평균 순위 4.50 → 4.50
- **scenario-g-0108** 세션 `feedback-0008` `cheaper_mixed` 촉촉한 선크림 추천해줘
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 3.20 → 3.20
- **scenario-g-0111** 세션 `feedback-0011` `cheaper_once` 촉촉한 선크림 추천해줘
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 3.80 → 3.80
- **scenario-g-0143** 세션 `feedback-0002` `cheaper_repeat rank_gain` 촉촉한 선크림 추천해줘
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 3.80 → 3.80
  - `cheaper_rank_gain`: 저렴한 상품 5개의 평균 순위 3.80 → 3.80, 오른 폭 0.00 (기대 0.5 이상)

원인 추정:

- 기본 결과가 이미 저렴한 상품을 앞에 두어, 피드백으로 더 움직일 폭이 작다. 남은 상품은 조건 일치와 피부 적합 점수에 붙잡혀 있다
- dev 3건(`0101`, `0106`, `0108`)은 가격 점수를 바꿀 때 확인한 것과 같다(`eval/prompts/feedback_v2.md`). test 3건(`0107`, `0111`, `0143`)은 이번에 처음 나왔다

## 4. 다음 조치

- 전체 정리와 다음 조치는 [final_20261213.md](final_20261213.md)에 있다
