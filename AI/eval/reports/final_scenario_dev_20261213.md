# 시나리오 골든셋 평가 (2026-12-13)

## 1. 데이터

- split: `dev`, 레코드 115건
- 파일: `home_env_v1.jsonl`, `home_routine_v1.jsonl`, `s1_evaluate_v1.jsonl`, `s2_search_v1.jsonl`, `s2_search_v2.jsonl`, `s2_search_v4.jsonl`, `s7_refine_v1.jsonl`, `s7_refine_v2.jsonl`, `s7_refine_v3.jsonl`, `s7_refine_v4.jsonl`

## 2. 핵심 지표

| 시나리오 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `HOME_ENV` | 6 / 6 | 100.0% |
| `HOME_ROUTINE` | 5 / 5 | 100.0% |
| `S1_EVALUATE` | 14 / 14 | 100.0% |
| `S2_SEARCH` | 57 / 67 | 85.1% |
| `S7_REFINE` | 22 / 23 | 95.7% |

| 성질 | 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `alternatives_min_score` | 14 / 14 | 100.0% |
| `badge_any` | 8 / 11 | 72.7% |
| `brand_all` | 11 / 11 | 100.0% |
| `breakdown_has` | 30 / 33 | 90.9% |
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
| `top5_all` | 98 / 106 | 92.5% |

| 난이도 | 모든 성질 통과 / 전체 | 통과율 |
| --- | ---: | ---: |
| `easy` | 64 / 68 | 94.1% |
| `hard` | 40 / 47 | 85.1% |

쉬움인데 실패 (4건): `scenario-g-0002`, `scenario-g-0027`, `scenario-g-0039`, `scenario-g-0085`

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
| `budget_tight` | 14 / 15 | 93.3% |
| `cheaper` | 7 / 8 | 87.5% |
| `conflict_pending` | 18 / 20 | 90.0% |
| `contradicts_profile` | 9 / 16 | 56.2% |
| `covered` | 1 / 1 | 100.0% |
| `env` | 1 / 4 | 25.0% |
| `feature` | 5 / 5 | 100.0% |
| `info_sufficient` | 93 / 104 | 89.4% |
| `mixed` | 2 / 2 | 100.0% |
| `most_avoid` | 2 / 2 | 100.0% |
| `multi` | 1 / 1 | 100.0% |
| `no_avoid` | 1 / 1 | 100.0% |
| `no_inventory` | 5 / 6 | 83.3% |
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

## 3. 실패 사례 (11건)

- **scenario-g-0002** `S2_SEARCH` `env conflict_pending info_sufficient` 요즘 날씨에 맞는 선크림
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: ['CONFLICT_SEPARATE', 'TREND']
- **scenario-g-0027** `S2_SEARCH` `env budget_tight info_sufficient` 요즘 날씨에 맞는 선스틱
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: ['TREND']
- **scenario-g-0039** `S2_SEARCH` `env no_inventory info_sufficient` 요즘 건조한 날씨에 쓸 크림
  - `breakdown_has`: 점수 항목이 없다: ['env_fit']
  - `badge_any`: 상위 5개의 배지: []
- **scenario-g-0153** `S2_SEARCH` `contradicts_profile info_sufficient` 리치하고 진한 크림 추천해줘
  - `top5_all`: ae59eb1a-140d-44ae-8d21-74a02df2a223 texture 가벼운
- **scenario-g-0154** `S2_SEARCH` `contradicts_profile info_sufficient` 꾸덕하고 진한 영양 크림
  - `top5_all`: b6a18ae9-7a86-46a6-b7b4-88518643f193 texture 가벼운
- **scenario-g-0155** `S2_SEARCH` `contradicts_profile info_sufficient` 매트한 파운데이션 찾아줘
  - `top5_all`: 80125cf6-e38e-4540-b47a-c8ce310926ba finish 글로우, 1d280d30-4323-4e3b-ac0c-ac0a10fc74c0 finish 글로우, c09962df-8c6d-4f96-8b65-587bc55f7046 finish 글로우
- **scenario-g-0157** `S2_SEARCH` `contradicts_profile info_sufficient` 웜톤한테 어울리는 틴트 추천
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d personal_color 뉴트럴, 6977764d-0830-4f47-a4a6-c59e68ff3d48 personal_color 뉴트럴, 72efff10-402a-465a-9c76-0c75b8a7651d personal_color 뉴트럴, 36ce5d4f-3717-484f-bf93-98ac7113a4e4 personal_color 뉴트럴
- **scenario-g-0159** `S2_SEARCH` `contradicts_profile info_sufficient` 촉촉하고 광나는 쿠션 추천
  - `top5_all`: 951379ee-dfda-4378-8758-b0c379a5df99 finish 매트, 26a49be0-2bbd-4cb5-82e7-e65d0cc9ea0c finish 세미매트, 6a4eec4d-d707-4cce-ab28-23371c630fca finish 세미매트, 676868cd-b2cc-4b96-bbc9-8fe23c185efc finish 세미매트, 3532c39e-b549-4e96-a406-988a14e8594d finish 세미매트
- **scenario-g-0160** `S2_SEARCH` `contradicts_profile info_sufficient` 진한 영양 크림 추천
  - `top5_all`: d32dc46c-6b2b-4657-98ab-d65efe0eb07e texture 가벼운
- **scenario-g-0162** `S2_SEARCH` `contradicts_profile info_sufficient` 매트한 틴트 추천
  - `top5_all`: 4a7c8511-2b29-4130-8248-ada8abea481d finish 글로우, 6977764d-0830-4f47-a4a6-c59e68ff3d48 finish 글로우, 83846582-2781-457f-a397-2a85026ca74c finish 글로우, 72efff10-402a-465a-9c76-0c75b8a7651d finish 글로우
- **scenario-g-0085** `S7_REFINE` `cheaper CHEAPER conflict_pending info_sufficient` 더 저렴한 제품으로
  - `top5_all`: 95245000-6064-4074-8a40-b6c0c37873b0 제품 종류 None

원인 추정:

- 환경(`0002`, `0027`, `0039`): 최근 4주 날씨에 그 카테고리에 필요한 기능이 없어 환경 점수가 붙지 않았다. 문제가 실제 날씨를 그대로 읽는다
- 상반된 질의(`0153`, `0154`, `0155`, `0157`, `0159`, `0160`, `0162`): 조건 일치 점수에서 특징이 달라도 종류만 맞으면 절반을 받고, 특징을 두 개 말하면 어떤 상품과도 맞지 않는다
- 데이터(`0085`): 머리에 바르는 세럼이 스킨케어로, 제품 종류 없이 들어 있다

## 4. 다음 조치

- 전체 정리와 다음 조치는 [final_20261213.md](final_20261213.md)에 있다
