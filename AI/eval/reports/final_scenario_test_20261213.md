# 시나리오 골든셋 평가 (2026-12-13)

## 1. 데이터

- split: `test`, 레코드 55건
- 파일: `home_env_v1.jsonl`, `home_routine_v1.jsonl`, `s1_evaluate_v1.jsonl`, `s2_search_v1.jsonl`, `s2_search_v2.jsonl`, `s2_search_v4.jsonl`, `s7_refine_v1.jsonl`, `s7_refine_v2.jsonl`, `s7_refine_v3.jsonl`, `s7_refine_v4.jsonl`

## 2. 핵심 지표

| 시나리오 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `HOME_ENV` | 4 / 4 | 100.0% |
| `HOME_ROUTINE` | 2 / 2 | 100.0% |
| `S1_EVALUATE` | 6 / 6 | 100.0% |
| `S2_SEARCH` | 24 / 32 | 75.0% |
| `S7_REFINE` | 10 / 11 | 90.9% |

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `alternatives_min_score` | 6 / 6 | 100.0% |
| `badge_any` | 2 / 7 | 28.6% |
| `brand_all` | 6 / 6 | 100.0% |
| `breakdown_has` | 12 / 17 | 70.6% |
| `breakdown_lacks` | 19 / 19 | 100.0% |
| `budget_first` | 3 / 3 | 100.0% |
| `change_present` | 11 / 11 | 100.0% |
| `conditions_cover` | 4 / 4 | 100.0% |
| `min_items` | 4 / 4 | 100.0% |
| `must_exclude` | 25 / 25 | 100.0% |
| `non_empty` | 53 / 53 | 100.0% |
| `replace_target_in` | 2 / 2 | 100.0% |
| `replacement_items_no_avoid` | 2 / 2 | 100.0% |
| `top5_all` | 48 / 52 | 92.3% |

| 난이도 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `easy` | 28 / 33 | 84.8% |
| `hard` | 18 / 22 | 81.8% |

쉬움인데 실패 (5건): `scenario-g-0021`, `scenario-g-0033`, `scenario-g-0042`, `scenario-g-0050`, `scenario-g-0059`

| 태그 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `CHEAPER` | 3 / 4 | 75.0% |
| `LONG_LASTING` | 1 / 1 | 100.0% |
| `SENSITIVE_OK` | 1 / 1 | 100.0% |
| `UNSCENTED` | 1 / 1 | 100.0% |
| `UV_PROTECT` | 1 / 1 | 100.0% |
| `brand` | 4 / 4 | 100.0% |
| `brand_fallback` | 1 / 1 | 100.0% |
| `brand_keep` | 2 / 2 | 100.0% |
| `budget` | 2 / 2 | 100.0% |
| `budget_tight` | 4 / 5 | 80.0% |
| `cheaper` | 3 / 4 | 75.0% |
| `conflict_pending` | 5 / 5 | 100.0% |
| `contradicts_profile` | 2 / 5 | 40.0% |
| `env` | 0 / 5 | 0.0% |
| `feature` | 1 / 1 | 100.0% |
| `info_ambiguous` | 1 / 1 | 100.0% |
| `info_sufficient` | 39 / 48 | 81.2% |
| `mixed` | 1 / 1 | 100.0% |
| `multi` | 1 / 1 | 100.0% |
| `no_inventory` | 5 / 6 | 83.3% |
| `opened_at` | 2 / 2 | 100.0% |
| `other` | 1 / 1 | 100.0% |
| `partial` | 2 / 2 | 100.0% |
| `plain` | 3 / 3 | 100.0% |
| `popular` | 4 / 4 | 100.0% |
| `popular_user` | 4 / 5 | 80.0% |
| `preset` | 2 / 2 | 100.0% |
| `refine_shrink` | 2 / 3 | 66.7% |
| `scoped_brand` | 8 / 8 | 100.0% |
| `scoped_category` | 2 / 2 | 100.0% |
| `text` | 1 / 1 | 100.0% |
| `value` | 2 / 2 | 100.0% |
| `value_compare` | 2 / 2 | 100.0% |

## 3. 실패 사례 (9건)

- **scenario-g-0021** `S2_SEARCH` `env budget_tight info_sufficient` 요즘 날씨에 무너지지 않는 쿠션
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: []
- **scenario-g-0033** `S2_SEARCH` `env popular_user info_sufficient` 요즘 날씨에 맞는 선크림
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: ['TREND']
- **scenario-g-0042** `S2_SEARCH` `env no_inventory info_sufficient` 요즘 날씨에 무너지지 않는 쿠션
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: []
- **scenario-g-0050** `S2_SEARCH` `env info_sufficient` 요즘 날씨에 맞는 선스틱
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: []
- **scenario-g-0059** `S2_SEARCH` `env info_sufficient` 요즘 날씨에 맞는 선크림
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: ['TREND']
- **scenario-g-0156** `S2_SEARCH` `contradicts_profile info_sufficient` 보송한 매트 선크림
  - `top5_all`: 6742e682-2fe8-4ef6-ace0-f64ad4578712 finish 촉촉, 722c9d9b-2228-4986-88df-e89fb1513abc finish 촉촉, cda4c17a-5ca8-4aea-9a10-6914eacb8b17 finish 촉촉, c4a16ee3-cfab-4c90-92eb-ace60209138d finish 촉촉
- **scenario-g-0158** `S2_SEARCH` `contradicts_profile info_sufficient` 웜톤용 틴트 골라줘
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d personal_color 뉴트럴, 2bbe6ff7-c06a-4c7a-8fd5-2ed86f95091b personal_color 뉴트럴, 6977764d-0830-4f47-a4a6-c59e68ff3d48 personal_color 뉴트럴, 72efff10-402a-465a-9c76-0c75b8a7651d personal_color 뉴트럴, 36ce5d4f-3717-484f-bf93-98ac7113a4e4 personal_color 뉴트럴
- **scenario-g-0161** `S2_SEARCH` `contradicts_profile info_sufficient` 매트한 선크림 찾아줘
  - `top5_all`: c4a16ee3-cfab-4c90-92eb-ace60209138d finish 촉촉, cee0acd9-b896-4ccf-8632-f5a29dcab8b3 finish 촉촉, c8e9d0bf-4d70-4701-9efc-0c694e46cb5e finish 촉촉, cda4c17a-5ca8-4aea-9a10-6914eacb8b17 finish 촉촉
- **scenario-g-0139** `S7_REFINE` `cheaper CHEAPER refine_shrink info_sufficient` 더 저렴한 제품으로
  - `top5_all`: 95245000-6064-4074-8a40-b6c0c37873b0 제품 종류 None

원인 추정:

- 환경(`0021`, `0033`, `0042`, `0050`, `0059`): 기준선(12월 3일)과 같은 5건이다. 겨울 날씨에는 선케어와 베이스에 필요한 기능이 없다
- 상반된 질의(`0156`, `0158`, `0161`): dev 의 실패 7건과 같은 유형이다
- 데이터(`0139`): 기준선 뒤에 들어온, 머리에 바르는 세럼이 상위에 올랐다

## 4. 다음 조치

- 전체 정리와 다음 조치는 [final_20261213.md](final_20261213.md)에 있다
