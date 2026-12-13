# 시나리오 골든셋 평가 (2026-12-14)

## 1. 데이터

- split: `dev`, 레코드 115건
- 파일: `home_env_v1.jsonl`, `home_routine_v1.jsonl`, `s1_evaluate_v1.jsonl`, `s2_search_v1.jsonl`, `s2_search_v2.jsonl`, `s2_search_v4.jsonl`, `s2_search_v5.jsonl`, `s7_refine_v1.jsonl`, `s7_refine_v2.jsonl`, `s7_refine_v3.jsonl`, `s7_refine_v4.jsonl`

## 2. 핵심 지표

### 최종 결과

처음 실행에서 `0061`이 DB 연결 오류로 채점되지 않아, 같은 코드로 이 문제만 다시 재어 더했다. 값이 달라지는 항목만 싣는다. 여기에 없는 항목은 처음 실행과 같다. [종합 리포트](final_20261214.md)는 최종 값을 쓴다.

| 항목 | 처음 실행 | 최종 |
| --- | ---: | ---: |
| 전체 | 112 / 115 (97.4%) | 113 / 115 (98.3%) |
| 시나리오 `S1_EVALUATE` | 13 / 14 (92.9%) | 14 / 14 (100.0%) |
| 난이도 `easy` | 67 / 68 (98.5%) | 68 / 68 (100.0%) |
| 태그 `conflict_pending` | 19 / 20 (95.0%) | 20 / 20 (100.0%) |
| 태그 `info_sufficient` | 101 / 104 (97.1%) | 102 / 104 (98.1%) |
| 성질 `alternatives_min_score` | 13 / 13 (100.0%) | 14 / 14 (100.0%) |
| 성질 `must_exclude` | 66 / 66 (100.0%) | 67 / 67 (100.0%) |
| 성질 `non_empty` | 107 / 107 (100.0%) | 108 / 108 (100.0%) |
| 성질 `top5_all` | 103 / 105 (98.1%) | 104 / 106 (98.1%) |

성질 표는 채점한 문제만 세므로, 처음 실행에서는 `0061`이 분모에서도 빠져 있다.

### 처음 실행

| 시나리오 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `HOME_ENV` | 6 / 6 | 100.0% |
| `HOME_ROUTINE` | 5 / 5 | 100.0% |
| `S1_EVALUATE` | 13 / 14 | 92.9% |
| `S2_SEARCH` | 65 / 67 | 97.0% |
| `S7_REFINE` | 23 / 23 | 100.0% |

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `alternatives_min_score` | 13 / 13 | 100.0% |
| `badge_any` | 11 / 11 | 100.0% |
| `brand_all` | 11 / 11 | 100.0% |
| `breakdown_has` | 33 / 33 | 100.0% |
| `breakdown_lacks` | 43 / 43 | 100.0% |
| `budget_first` | 3 / 3 | 100.0% |
| `change_present` | 23 / 23 | 100.0% |
| `conditions_cover` | 6 / 6 | 100.0% |
| `items_empty` | 2 / 2 | 100.0% |
| `min_items` | 6 / 6 | 100.0% |
| `must_exclude` | 66 / 66 | 100.0% |
| `non_empty` | 107 / 107 | 100.0% |
| `replace_target_in` | 5 / 5 | 100.0% |
| `replacement_items_no_avoid` | 4 / 4 | 100.0% |
| `top5_all` | 103 / 105 | 98.1% |

| 난이도 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `easy` | 67 / 68 | 98.5% |
| `hard` | 45 / 47 | 95.7% |

쉬움인데 실패 (1건): `scenario-g-0061`

| 태그 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `CHEAPER` | 10 / 10 | 100.0% |
| `HIGH_COVERAGE` | 1 / 1 | 100.0% |
| `LONG_LASTING` | 2 / 2 | 100.0% |
| `SENSITIVE_OK` | 1 / 1 | 100.0% |
| `UNSCENTED` | 1 / 1 | 100.0% |
| `brand` | 3 / 3 | 100.0% |
| `brand_fallback` | 1 / 1 | 100.0% |
| `brand_keep` | 4 / 4 | 100.0% |
| `budget` | 5 / 5 | 100.0% |
| `budget_tight` | 15 / 15 | 100.0% |
| `cheaper` | 8 / 8 | 100.0% |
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

## 3. 실패 사례 (처음 실행 3건, 최종 2건)

(실패가 5건보다 적다. 있는 것을 모두 싣는다)

- **scenario-g-0061** `S1_EVALUATE` `conflict_pending info_sufficient`
  - 실행 중 오류: ConnectError('[SSL: TLSV1_ALERT_DECODE_ERROR] tlsv1 alert decode error (_ssl.c:1006)')
- **scenario-g-0157** `S2_SEARCH` `contradicts_profile info_sufficient` 웜톤한테 어울리는 틴트 추천
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d personal_color 뉴트럴
- **scenario-g-0162** `S2_SEARCH` `contradicts_profile info_sufficient` 매트한 틴트 추천
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d finish 글로우

원인 추정:

- `0061`: 평가 도중 DB 연결이 끊겨 채점하지 못했다. 같은 코드로 이 문제만 다시 돌려 통과했다. 2절의 "처음 실행" 표는 이 문제를 실패로 센 값이고, 다시 잰 값은 "최종 결과" 표에 있다
- `0157`, `0162`: 다섯 개 중 하나가 말한 특징과 다르다. 두 문제 모두 롬앤 더 쥬시 래스팅 틴트다

## 4. 다음 조치

- 전체 정리는 [final_20261214.md](final_20261214.md)에 있다
