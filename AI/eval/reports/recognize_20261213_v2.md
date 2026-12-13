# 사진 인식 골든셋 평가 (2026-12-13)

## 1. 데이터

- 파일: `name_v1.jsonl`
- 매칭 방식: `both`
- 모델의 답을 받은 커밋: `417989d`, 매칭을 잰 커밋: `417989d`
- `dev`: 마스터에 있는 제품 10장, 없는 제품 1장
- `test`: 마스터에 있는 제품 9장, 없는 제품 1장

## 2. 핵심 지표

Top-1, Top-3, 후보 없음은 마스터에 있는 제품 중 비율이다.

### `dev`

| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |
| --- | --- | --- | --- | --- |
| 전체 | 6 / 10 (60.0%) | 7 / 10 (70.0%) | 3 / 10 (30.0%) | 1 / 1 (100.0%) |
| `en_only` | 5 / 7 (71.4%) | 5 / 7 (71.4%) | 2 / 7 (28.6%) | - |
| `hard_photo` | 1 / 2 (50.0%) | 1 / 2 (50.0%) | 1 / 2 (50.0%) | - |
| `mixed` | 1 / 3 (33.3%) | 2 / 3 (66.7%) | 1 / 3 (33.3%) | 1 / 1 (100.0%) |
| `not_in_master` | - | - | - | 1 / 1 (100.0%) |

### `test`

| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |
| --- | --- | --- | --- | --- |
| 전체 | 7 / 9 (77.8%) | 7 / 9 (77.8%) | 2 / 9 (22.2%) | 0 / 1 (0.0%) |
| `en_only` | 3 / 5 (60.0%) | 3 / 5 (60.0%) | 2 / 5 (40.0%) | 0 / 1 (0.0%) |
| `hard_photo` | 2 / 2 (100.0%) | 2 / 2 (100.0%) | 0 / 2 (0.0%) | - |
| `mixed` | 4 / 4 (100.0%) | 4 / 4 (100.0%) | 0 / 4 (0.0%) | - |
| `not_in_master` | - | - | - | 0 / 1 (0.0%) |

## 3. 실패 사례

1위가 정답이 아니거나, 마스터에 없는 제품에 후보를 낸 사진이다.

### `dev` (5건)

- **recognize-g-0003** `en_only` 정답: SKIN1004 마다가스카르 센텔라 앰플
  - 읽은 값: brand='CENTELLA', brand_en='CENTELLA', product_name='AMPOULE Sérum' / 정답 영문 제품명 'MADAGASCAR CENTELLA AMPULE'
  - 후보 없음
- **recognize-g-0013** `en_only` 정답: TORRIDEN 토리든 다이브인 저분자 히알루론산 세럼
  - 읽은 값: brand='Torriden', brand_en='Torriden', product_name='DIVE IN Serum' / 정답 영문 제품명 'DIVE-IN LOW MOLECULAR HYALURONIC ACID SERUM'
  - 후보 없음
- **recognize-g-0017** `mixed` 정답: ROUND LAB 라운드랩 자작나무 수분 클렌저 (3위 안에 있다)
  - 읽은 값: brand='ROUND LAB', brand_en='ROUND LAB', product_name='BIRCH JUICE CLEANSER', product_name_ko='자작나무 수분클렌저' / 정답 영문 제품명 'BIRCH JUICE MOISTURIZING CLEANSER'
  - 1위 ROUND LAB 자작나무 수분크림, BIRCH JUICE MOISTURE CREAM (0.76, ko)
  - 2위 ROUND LAB 라운드랩 자작나무 수분 클렌저, BIRCH JUICE MOISTURIZING CLEANSER (0.74, ko)
  - 3위 ROUND LAB 라운드랩 자작나무 수분 드롭 세럼, BIRCH JUICE MOISTURE DROP SERUM (0.50, ko)
- **recognize-g-0019** `mixed hard_photo` 정답: MAKEPREM 메이크프렘 세이프 미 릴리프 모이스처 클렌징 밀크
  - 읽은 값: brand='p:rem', brand_en='p:rem', product_name='A daily cleansing milk to gently cleanse the skin', product_name_ko='촉촉 보습 클렌징 밀크' / 정답 영문 제품명 'SAFE ME RELIEF MOISTURE CLEANSING MILK'
  - 후보 없음
- **recognize-g-0021** `mixed not_in_master` 정답: UNKNOWN
  - 읽은 값: brand='ROUND LAB', brand_en='ROUND LAB', product_name='BIRCH JUICE MOISTURIZING TONER', product_name_ko='자작나무수분토너'
  - 1위 ROUND LAB 라운드랩 자작나무 수분 클렌저, BIRCH JUICE MOISTURIZING CLEANSER (0.75, en)
  - 2위 ROUND LAB 자작나무 수분크림, BIRCH JUICE MOISTURE CREAM (0.66, ko)
  - 3위 ROUND LAB 라운드랩 자작나무 수분 선크림, BIRCH JUICE MOISTURIZING SUNSCREEN (0.66, en)

### `test` (2건)

- **recognize-g-0004** `en_only` 정답: SKIN1004 마다가스카르 센텔라 히알루-시카 워터핏 선세럼 기획(50ml+50ml+15ml)
  - 읽은 값: brand='CENTELLA', brand_en='CENTELLA', product_name='HYALU-CICA WATER-FIT SUN SERUM' / 정답 영문 제품명 'MADAGASCAR CENTELLA HYALU-SIKA WATER FIT SUN SERUM'
  - 후보 없음
- **recognize-g-0008** `en_only` 정답: DIOR 디올 포에버 스킨 글로우 래디언트 파운데이션
  - 읽은 값: brand='Dior', brand_en='Dior', product_name='FOREVER SKIN GLOW', product_name_ko='粉底液' / 정답 영문 제품명 'FOREVER SKIN GLOW RADIANT FOUNDATION'
  - 후보 없음

원인 추정:

- 한글 이름 앞의 브랜드를 떼지 못함(0017): 이번 프롬프트는 포장에 한글 브랜드가 없으면 `brand_ko`를 비운다. 그래서 "라운드랩 자작나무 수분 클렌저"에서 "라운드랩"을 떼지 못해 일치도가 1.0에서 0.74로 낮아졌고, 브랜드가 붙지 않은 "자작나무 수분크림"이 1위가 됐다. 이름은 기준선과 똑같이 읽었다.
- 라인 이름을 브랜드로 읽음(0003, 0004): 로고 SKIN1004 대신 크게 적힌 CENTELLA를 브랜드로 적었다. 0003은 기준선에서는 브랜드를 맞게 읽었다.
- 떨어져 적힌 말을 여전히 모으지 않음(0008, 0013): 읽은 글자에는 RADIANT FOUNDATION, Low Molecular Hyaluronic Acid가 있는데 제품 이름에는 없다.
- 설명 문장을 이름으로 읽음(0019): SAFE ME. RELIEF MOISTURE CLEANSING MILK를 읽고도 큰 글씨의 설명 문장을 이름으로 적었다.
- 마스터에 없는 제품(0021): 같은 라인의 다른 제품과 이름이 비슷해 후보가 나왔다. 기준선과 같다.

## 4. 다음 조치

- 기준선과 비교(Top-1, 마스터에 있는 제품 19장)

| 모델의 답 | 매칭 | `dev` | `test` | 합계 |
| --- | --- | --- | --- | --- |
| v1 (기준선) | `ko` | 7 / 10 | 5 / 9 | 12 / 19 |
| v1 | `both` | 7 / 10 | 6 / 9 | 13 / 19 |
| v2 (새 프롬프트) | `both` | 6 / 10 | 7 / 9 | 13 / 19 |

- 프롬프트를 바꿔 새로 맞힌 사진은 0018, 새로 틀린 사진은 0017이다. 합계는 같다. 마스터에 없는 제품의 오답은 세 조건 모두 2장 중 1장이다.
- 한 번씩만 받은 답이고 사진이 적어, 한두 장 차이는 우연일 수 있다.
- `brand_ko`는 포장에 없어도 한국에서 부르는 이름을 받도록 되돌린다. 제품 이름의 한글 표기는 지금처럼 포장에 있을 때만 받는다.
- `dev`의 0003을 보고, 라인 이름을 브랜드로 적지 않게 프롬프트를 고친다.
