# 시나리오 골든셋 평가 (2026-12-14)

## 1. 데이터

- split: `test`, 레코드 55건
- 파일: `home_env_v1.jsonl`, `home_routine_v1.jsonl`, `s1_evaluate_v1.jsonl`, `s2_search_v1.jsonl`, `s2_search_v2.jsonl`, `s2_search_v4.jsonl`, `s2_search_v5.jsonl`, `s7_refine_v1.jsonl`, `s7_refine_v2.jsonl`, `s7_refine_v3.jsonl`, `s7_refine_v4.jsonl`

## 2. 핵심 지표

| 시나리오 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `HOME_ENV` | 4 / 4 | 100.0% |
| `HOME_ROUTINE` | 2 / 2 | 100.0% |
| `S1_EVALUATE` | 6 / 6 | 100.0% |
| `S2_SEARCH` | 30 / 32 | 93.8% |
| `S7_REFINE` | 11 / 11 | 100.0% |

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `alternatives_min_score` | 6 / 6 | 100.0% |
| `badge_any` | 7 / 7 | 100.0% |
| `brand_all` | 6 / 6 | 100.0% |
| `breakdown_has` | 17 / 17 | 100.0% |
| `breakdown_lacks` | 19 / 19 | 100.0% |
| `budget_first` | 3 / 3 | 100.0% |
| `change_present` | 11 / 11 | 100.0% |
| `conditions_cover` | 4 / 4 | 100.0% |
| `min_items` | 4 / 4 | 100.0% |
| `must_exclude` | 25 / 25 | 100.0% |
| `non_empty` | 53 / 53 | 100.0% |
| `replace_target_in` | 2 / 2 | 100.0% |
| `replacement_items_no_avoid` | 2 / 2 | 100.0% |
| `top5_all` | 50 / 52 | 96.2% |

| 난이도 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `easy` | 33 / 33 | 100.0% |
| `hard` | 20 / 22 | 90.9% |

쉬움인데 실패 (0건): 없다.

| 태그 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `CHEAPER` | 4 / 4 | 100.0% |
| `LONG_LASTING` | 1 / 1 | 100.0% |
| `SENSITIVE_OK` | 1 / 1 | 100.0% |
| `UNSCENTED` | 1 / 1 | 100.0% |
| `UV_PROTECT` | 1 / 1 | 100.0% |
| `brand` | 4 / 4 | 100.0% |
| `brand_fallback` | 1 / 1 | 100.0% |
| `brand_keep` | 2 / 2 | 100.0% |
| `budget` | 2 / 2 | 100.0% |
| `budget_tight` | 5 / 5 | 100.0% |
| `cheaper` | 4 / 4 | 100.0% |
| `conflict_pending` | 5 / 5 | 100.0% |
| `contradicts_profile` | 3 / 5 | 60.0% |
| `env` | 5 / 5 | 100.0% |
| `feature` | 1 / 1 | 100.0% |
| `info_ambiguous` | 1 / 1 | 100.0% |
| `info_sufficient` | 46 / 48 | 95.8% |
| `mixed` | 1 / 1 | 100.0% |
| `multi` | 1 / 1 | 100.0% |
| `no_inventory` | 6 / 6 | 100.0% |
| `opened_at` | 2 / 2 | 100.0% |
| `other` | 1 / 1 | 100.0% |
| `partial` | 2 / 2 | 100.0% |
| `plain` | 3 / 3 | 100.0% |
| `popular` | 4 / 4 | 100.0% |
| `popular_user` | 5 / 5 | 100.0% |
| `preset` | 2 / 2 | 100.0% |
| `refine_shrink` | 3 / 3 | 100.0% |
| `scoped_brand` | 8 / 8 | 100.0% |
| `scoped_category` | 2 / 2 | 100.0% |
| `text` | 1 / 1 | 100.0% |
| `value` | 2 / 2 | 100.0% |
| `value_compare` | 2 / 2 | 100.0% |

## 3. 실패 사례 (2건)

(실패가 5건보다 적다. 있는 것을 모두 싣는다)

- **scenario-g-0158** `S2_SEARCH` `contradicts_profile info_sufficient` 웜톤용 틴트 골라줘
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d personal_color 뉴트럴
- **scenario-g-0161** `S2_SEARCH` `contradicts_profile info_sufficient` 매트한 선크림 찾아줘
  - `top5_all`: c4a16ee3-cfab-4c90-92eb-ace60209138d finish 촉촉

원인 추정:

- `0158`: 다섯 개 중 하나(롬앤 더 쥬시 래스팅 틴트)가 뉴트럴이다. 12월 13일에는 다섯 개가 모두 뉴트럴이었다
- `0161`: 다섯 개 중 하나(싸이닉 UV 엑스퍼트 리페어 선 에센스)가 촉촉한 선크림이다. 12월 13일에는 네 개였다

## 4. 다음 조치

- 전체 정리는 [final_20261214.md](final_20261214.md)에 있다
