# 라우터 골든셋 평가 (2026-12-13)

- split: `test`
- 질의 360건

## 항목별 일치율

| 항목 | 맞음 / 전체 | 일치율 |
| --- | ---: | ---: |
| `base_product_ref_present` | 94 / 94 | 100.0% |
| `budget_max` | 22 / 22 | 100.0% |
| `budget_total` | 72 / 72 | 100.0% |
| `category` | 255 / 258 | 98.8% |
| `needs_clarification` | 333 / 360 | 92.5% |
| `request_type` | 292 / 300 | 97.3% |
| `scenario` | 313 / 314 | 99.7% |
| `target` | 10 / 10 | 100.0% |
| `use_env` | 10 / 10 | 100.0% |
| `value_seeking` | 7 / 7 | 100.0% |

## 틀린 사례 (37건)

- **router-g-2409** `ambiguous` — 생일 선물 뭐가 좋을까
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2410** `ambiguous` — 무난한 거
  - `needs_clarification` 기대 `True` · 실제 `False`
- **router-g-2413** `ambiguous` — 지난주에 산 거 계속 써도 돼?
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
  - `needs_clarification` 기대 `False` · 실제 `True`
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
- **router-g-1537** `confusing` — 기초 다 떨어졌는데 7만원으로 한꺼번에 사려고
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1023** — 주름 개선 아이크림 괜찮은 거 없나
  - `category` 기대 `'skincare'` · 실제 `'eye'`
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
- **router-g-1204** — 20만원으로 기초 라인 한 번에 맞추고 싶어
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1208** — 지성 피부인데 10만원으로 스킨케어 세트 짜줘
  - `needs_clarification` 기대 `False` · 실제 `True`
- **router-g-1213** — 3만원으로 틴트랑 립밤 조합
  - `category` 기대 `'lip'` · 실제 `None`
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

## 실패 분류

37건을 원인별로 나눴다. 한 문제는 한 곳에만 넣었다. 37건 모두 12월 3일 리포트([router_20261203.md](router_20261203.md))에도 있던 실패이고, 새로 생긴 실패는 없다.

| 분류 | 건수 | 문제 | 무엇이 문제인가 |
| --- | ---: | --- | --- |
| 구성을 말하지 않은 예산 세트를 되물음 | 16 | `1202`, `1204`, `1208`, `1214`, `1215`, `1218`, `1222`, `1537`, `2204`, `2208`, `2214`, `2215`, `2218`, `2222`, `2227`, `2537` | 문제의 기대값 |
| 막연한 질문을 되묻지 않음 | 10 | `1409`, `1410`, `1413`, `1415`, `1418`, `2409`, `2410`, `2413`, `2418`, `2419` | 되묻기 규칙 |
| 새 검색과 조건 수정을 바꿔 읽음 | 7 | `1304`, `1522`, `1523`, `2305`, `2310`, `2522`, `2523` | 질의 해석. 가는 경로는 맞다 |
| 아이크림을 눈 화장으로 읽음 | 2 | `1023`, `2525` | 질의 해석 |
| 종류를 묻는 말을 상품 평가로 읽음 | 1 | `2518` | 질의 해석 |
| 틴트와 립밤 세트의 카테고리가 비어 있음 | 1 | `1213` | 질의 해석 |

- **구성을 말하지 않은 예산 세트**: 예산 세트는 예산과 구성이 둘 다 있어야 하고, 구성이 없으면 되묻는 것이 지금 규칙이다(`contracts/query_spec.py`의 `REQUIRED_FIELDS`). 기대값은 예산과 카테고리만 있으면 되묻지 않는 것으로 적었다. 불필요하게 되물은 것으로 세었지만 규칙대로 움직인 결과다
- **막연한 질문**: 6건은 "유튜브에서 본 건데 좋아?"처럼 어떤 제품인지 알 수 없는 평가이고, 4건은 "예쁜 거"처럼 찾을 것이 분명하지 않은 검색이다. 규칙은 칸이 비었는지로 되물을지 정하므로, "유튜브에서 본 거"나 "예쁜" 같은 말이 칸에 들어가면 되묻지 않는다
- **새 검색과 조건 수정**: 이전 결과가 없으면 새 검색으로, 있으면 조건 수정으로 보내므로 7건 모두 시나리오는 맞았다
- **아이크림**: 카테고리로 상품을 좁혀 찾는데 눈 화장에는 아이크림이 없다. 제품 종류도 카테고리와 맞지 않아 필터에서 빠지고 검색 문장에만 남으므로, 아이크림 대신 아이 프라이머와 섀도 팔레트가 검색 앞자리에 나온다

## 다음 조치

1. 아이크림처럼 제품 종류와 카테고리가 어긋나면 제품 종류에 맞춰 카테고리를 바로잡는다. 이 리포트를 낸 뒤 고쳤고, 위 수치에는 들어 있지 않다
2. 구성을 말하지 않은 예산 세트 16건은 다음 버전 골든셋에서 기대값을 되묻는 것으로 고친다. 브랜드 문제 `3039`도 함께 고친다
3. 막연한 질문 10건과 `2518`, `1213`은 dev 에 같은 실패가 있는지 먼저 보고 고칠지 정한다. 되묻기를 늘리면 지금 잘 되는 질문까지 되물을 수 있다
4. 새 검색과 조건 수정을 바꿔 읽은 7건은 경로가 맞으므로 고치지 않는다
