# 피드백 반영 (2026-12-14)

## 1. 데이터

- split: `dev`, 레코드 16건
- 파일: `feedback_v1.jsonl`, `feedback_v2.jsonl`

## 2. 핵심 지표

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `cheaper_rank_gain` | 2 / 2 | 100.0% |
| `cheaper_rank_up` | 9 / 11 | 81.8% |
| `revert_restores` | 5 / 5 | 100.0% |

## 3. 실패 사례 (2건)

- **scenario-g-0101** 세션 `feedback-0001` `cheaper_once` 건조할 때 바를 수분크림 추천해줘
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 3.60 → 3.60
- **scenario-g-0106** 세션 `feedback-0006` `cheaper_once` 커버력 높은 쿠션 추천
  - `cheaper_rank_up`: 저렴한 상품 5개의 평균 순위 4.40 → 4.40

원인 추정:

- 두 문제 모두 한 번 남긴 피드백이다. 기본 결과가 이미 저렴한 상품을 앞에 두어 더 움직일 폭이 작다

## 4. 다음 조치

- 고치기 전 dev 는 `cheaper_rank_up` 8 / 11이었다. `0108`이 새로 통과했고 깨진 문제는 없다
- 실행한 코드는 `59d89a4`이다
