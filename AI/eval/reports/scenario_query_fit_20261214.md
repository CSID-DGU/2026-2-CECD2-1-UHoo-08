# 시나리오 골든셋 평가 (2026-12-14)

## 1. 데이터

- split: `dev`, 레코드 115건
- 파일: `home_env_v1.jsonl`, `home_routine_v1.jsonl`, `s1_evaluate_v1.jsonl`, `s2_search_v1.jsonl`, `s2_search_v2.jsonl`, `s2_search_v4.jsonl`, `s2_search_v5.jsonl`, `s7_refine_v1.jsonl`, `s7_refine_v2.jsonl`, `s7_refine_v3.jsonl`, `s7_refine_v4.jsonl`

## 2. 핵심 지표

| 시나리오 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `HOME_ENV` | 6 / 6 | 100.0% |
| `HOME_ROUTINE` | 5 / 5 | 100.0% |
| `S1_EVALUATE` | 14 / 14 | 100.0% |
| `S2_SEARCH` | 65 / 67 | 97.0% |
| `S7_REFINE` | 22 / 23 | 95.7% |

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `alternatives_min_score` | 14 / 14 | 100.0% |
| `badge_any` | 11 / 11 | 100.0% |
| `brand_all` | 11 / 11 | 100.0% |
| `breakdown_has` | 33 / 33 | 100.0% |
| `breakdown_lacks` | 43 / 43 | 100.0% |
| `budget_first` | 3 / 3 | 100.0% |
| `change_present` | 23 / 23 | 100.0% |
| `conditions_cover` | 6 / 6 | 100.0% |
| `items_empty` | 2 / 2 | 100.0% |
| `min_items` | 6 / 6 | 100.0% |
| `must_exclude` | 67 / 67 | 100.0% |
| `non_empty` | 108 / 108 | 100.0% |
| `replace_target_in` | 5 / 5 | 100.0% |
| `replacement_items_no_avoid` | 4 / 4 | 100.0% |
| `top5_all` | 103 / 106 | 97.2% |

| 난이도 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `easy` | 67 / 68 | 98.5% |
| `hard` | 45 / 47 | 95.7% |

쉬움인데 실패 (1건): `scenario-g-0085`

| 태그 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `CHEAPER` | 9 / 10 | 90.0% |
| `HIGH_COVERAGE` | 1 / 1 | 100.0% |
| `LONG_LASTING` | 2 / 2 | 100.0% |
| `SENSITIVE_OK` | 1 / 1 | 100.0% |
| `UNSCENTED` | 1 / 1 | 100.0% |
| `brand` | 3 / 3 | 100.0% |
| `brand_fallback` | 1 / 1 | 100.0% |
| `brand_keep` | 4 / 4 | 100.0% |
| `budget` | 5 / 5 | 100.0% |
| `budget_tight` | 15 / 15 | 100.0% |
| `cheaper` | 7 / 8 | 87.5% |
| `conflict_pending` | 19 / 20 | 95.0% |
| `contradicts_profile` | 14 / 16 | 87.5% |
| `covered` | 1 / 1 | 100.0% |
| `env` | 4 / 4 | 100.0% |
| `feature` | 5 / 5 | 100.0% |
| `info_sufficient` | 101 / 104 | 97.1% |
| `mixed` | 2 / 2 | 100.0% |
| `most_avoid` | 2 / 2 | 100.0% |
| `multi` | 1 / 1 | 100.0% |
| `no_avoid` | 1 / 1 | 100.0% |
| `no_inventory` | 6 / 6 | 100.0% |
| `no_needs` | 1 / 1 | 100.0% |
| `other` | 7 / 7 | 100.0% |
| `partial` | 1 / 1 | 100.0% |
| `plain` | 7 / 7 | 100.0% |
| `popular` | 7 / 7 | 100.0% |
| `popular_user` | 10 / 10 | 100.0% |
| `preset` | 4 / 4 | 100.0% |
| `rating` | 2 / 2 | 100.0% |
| `refine_shrink` | 5 / 5 | 100.0% |
| `scoped_brand` | 13 / 13 | 100.0% |
| `scoped_category` | 6 / 6 | 100.0% |
| `single` | 1 / 1 | 100.0% |
| `text` | 2 / 2 | 100.0% |
| `value` | 7 / 7 | 100.0% |
| `value_compare` | 2 / 2 | 100.0% |

## 3. 실패 사례 (3건)

(실패가 5건보다 적다. 있는 것을 모두 싣는다)

- **scenario-g-0157** `S2_SEARCH` `contradicts_profile info_sufficient` 웜톤한테 어울리는 틴트 추천
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d personal_color 뉴트럴
- **scenario-g-0162** `S2_SEARCH` `contradicts_profile info_sufficient` 매트한 틴트 추천
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d finish 글로우
- **scenario-g-0085** `S7_REFINE` `cheaper CHEAPER conflict_pending info_sufficient` 더 저렴한 제품으로
  - `top5_all`: 95245000-6064-4074-8a40-b6c0c37873b0 제품 종류 None

원인 추정:

- `0157`, `0162`: 상위 5개 중 4개가 말한 특징에 맞고 하나만 다르다. 남은 상품(롬앤 더 쥬시 래스팅 틴트)은 조건 일치가 0점인데도 예산, 피부 적합, 가격, 후기가 모두 거의 만점이라 올라온다
- `0085`: 머리에 바르는 세럼이 스킨케어로, 제품 종류 없이 들어 있다. 조건 일치와 관계없는 데이터 문제다

## 4. 다음 조치

- 조건 일치 계산과 비중을 고치기 전(`final_scenario_dev_20261213.md`, 환경 문제는 v5 결과)과 견주면 이렇다. 통과하던 문제 가운데 깨진 것은 없다

| | 고치기 전 | 고친 뒤 |
| --- | ---: | ---: |
| 전체 | 107 / 115 | 112 / 115 |
| 개인화와 상반된 질의 | 9 / 16 | 14 / 16 |

- 실행한 코드는 `59d89a4`이다
- 비중은 0.5에서 멈췄다. dev 채점 입력으로 모의 계산하니 0.6이면 `0157`도 통과하지만, 문제 하나를 맞추려고 순위가 바뀌는 문제가 16건에서 20건으로 는다
- 헤어 세럼은 따로 고친다. test 는 고치기가 모두 끝난 뒤 최종 평가에서 잰다
