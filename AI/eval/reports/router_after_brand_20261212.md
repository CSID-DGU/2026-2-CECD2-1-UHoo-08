# 라우터 골든셋 평가 (2026-12-12)

- split: `test`
- 질의 360건

## 항목별 일치율

| 항목 | 맞음 / 전체 | 일치율 |
| --- | ---: | ---: |
| `base_product_ref_present` | 94 / 94 | 100.0% |
| `budget_max` | 22 / 22 | 100.0% |
| `budget_total` | 72 / 72 | 100.0% |
| `category` | 255 / 258 | 98.8% |
| `needs_clarification` | 332 / 360 | 92.2% |
| `request_type` | 290 / 300 | 96.7% |
| `scenario` | 313 / 314 | 99.7% |
| `target` | 10 / 10 | 100.0% |
| `use_env` | 9 / 10 | 90.0% |
| `value_seeking` | 7 / 7 | 100.0% |

## 틀린 사례 (40건)

- **router-g-2409** `ambiguous` — 생일 선물 뭐가 좋을까
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2410** `ambiguous` — 무난한 거
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2413** `ambiguous` — 지난주에 산 거 계속 써도 돼?
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2415** `ambiguous` — 인스타에서 본 건데 살 만해?
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2418** `ambiguous` — 엄마가 쓰던 에센스인데 나도 써도 될까
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2419** `ambiguous` — 아까 그거 지속력 괜찮아?
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-1409** `ambiguous` — 선물할 건데 뭐가 좋아?
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-1410** `ambiguous` — 예쁜 거
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-1413** `ambiguous` — 저번에 산 거 나한테 맞는 거야?
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-1415** `ambiguous` — 유튜브에서 본 건데 좋아?
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-1418** `ambiguous` — 언니가 준 크림인데 써도 될까
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2518** `confusing` — 지성한테 젤크림 어때?
  - `scenario` 기대 `'S2_SEARCH'` · 실제 `'S1_EVALUATE'`
  - `request_type` 기대 `'SEARCH'` · 실제 `'EVALUATE'`
- **router-g-2522** `confusing` — 더 가벼운 파운데이션 없어?
  - `request_type` 기대 `'SEARCH'` · 실제 `'REFINE'`
- **router-g-2523** `confusing` — 좀 더 순한 클렌징폼으로 추천
  - `request_type` 기대 `'SEARCH'` · 실제 `'REFINE'`
- **router-g-2525** `confusing` — 다른 아이크림도 보여줘
  - `category` 기대 `'skincare'` · 실제 `'eye'`
- **router-g-2537** `confusing` — 이사하면서 화장품 다 버렸는데 8만원으로 기초 한꺼번에 사려고
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1522** `confusing` — 더 저렴한 쿠션 없어?
  - `request_type` 기대 `'SEARCH'` · 실제 `'REFINE'`
- **router-g-1523** `confusing` — 좀 더 촉촉한 선크림으로 추천
  - `request_type` 기대 `'SEARCH'` · 실제 `'REFINE'`
- **router-g-1524** `confusing` — 이번엔 매트한 립스틱으로 찾아줘
  - `request_type` 기대 `'SEARCH'` · 실제 `'REFINE'`
- **router-g-1525** `confusing` — 다른 세럼도 보여줘
  - `request_type` 기대 `'SEARCH'` · 실제 `'REFINE'`
  - `category` 기대 `'skincare'` · 실제 `None`
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1537** `confusing` — 기초 다 떨어졌는데 7만원으로 한꺼번에 사려고
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1546** `confusing` — 겨울에 쓸 진한 크림
  - `use_env` 기대 `False` · 실제 `True`
- **router-g-1023** — 주름 개선 아이크림 괜찮은 거 없나
  - `category` 기대 `'skincare'` · 실제 `'eye'`
- **router-g-2202** — 9만 원 예산으로 저녁 스킨케어 루틴 구성
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2204** — 17만원으로 기초 한 번에 싹 바꾸고 싶어
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2208** — 건성인데 12만원으로 보습 세트 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2214** `value` — 가성비 좋게 8만원 기초 세트 구성
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2215** `env` — 요즘 건조한 날씨에 맞게 10만원 스킨케어 세트
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2218** — 지성 피부 여름 루틴 9만원으로 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2222** — 엄마 선물로 13만원 스킨케어 세트 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2227** — 민감성 피부용으로 11만원 저자극 루틴 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1202** — 12만원 예산으로 스킨케어 루틴 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1208** — 지성 피부인데 10만원으로 스킨케어 세트 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1214** `value` — 가성비로 6만원 스킨케어 세트 구성
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1215** `env` — 요즘 날씨에 맞춰 9만원으로 스킨케어 세트
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1218** — 건성 피부 겨울 루틴 11만원으로 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1222** — 친구 선물용으로 8만원 스킨케어 세트 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-2305** — 커버력은 좀 낮아도 되니까 가벼운 걸로
  - `request_type` 기대 `'REFINE'` · 실제 `'SEARCH'`
- **router-g-2310** — 국내 브랜드로만
  - `request_type` 기대 `'REFINE'` · 실제 `'SEARCH'`
- **router-g-1304** — 향 없는 걸로만
  - `request_type` 기대 `'REFINE'` · 실제 `'SEARCH'`

## 다음 조치

- (여기에 적는다)
