# 사진 인식 골든셋 평가 (2026-12-13)

## 1. 데이터

- 파일: `name_v1.jsonl`
- 매칭 방식: `both`
- 모델의 답을 받은 커밋: `6a7e1ec`, 매칭을 잰 커밋: `36deb1d`
- `dev`: 마스터에 있는 제품 10장, 없는 제품 1장
- `test`: 마스터에 있는 제품 9장, 없는 제품 1장

## 2. 핵심 지표

Top-1, Top-3, 후보 없음은 마스터에 있는 제품 중 비율이다.

### `dev`

| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |
| --- | --- | --- | --- | --- |
| 전체 | 8 / 10 (80.0%) | 8 / 10 (80.0%) | 2 / 10 (20.0%) | 1 / 1 (100.0%) |
| `en_only` | 6 / 7 (85.7%) | 6 / 7 (85.7%) | 1 / 7 (14.3%) | - |
| `hard_photo` | 1 / 2 (50.0%) | 1 / 2 (50.0%) | 1 / 2 (50.0%) | - |
| `mixed` | 2 / 3 (66.7%) | 2 / 3 (66.7%) | 1 / 3 (33.3%) | 1 / 1 (100.0%) |
| `not_in_master` | - | - | - | 1 / 1 (100.0%) |

### `test`

| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |
| --- | --- | --- | --- | --- |
| 전체 | 7 / 9 (77.8%) | 7 / 9 (77.8%) | 2 / 9 (22.2%) | 0 / 1 (0.0%) |
| `en_only` | 4 / 5 (80.0%) | 4 / 5 (80.0%) | 1 / 5 (20.0%) | 0 / 1 (0.0%) |
| `hard_photo` | 1 / 2 (50.0%) | 1 / 2 (50.0%) | 1 / 2 (50.0%) | - |
| `mixed` | 3 / 4 (75.0%) | 3 / 4 (75.0%) | 1 / 4 (25.0%) | - |
| `not_in_master` | - | - | - | 0 / 1 (0.0%) |

## 3. 실패 사례

1위가 정답이 아니거나, 마스터에 없는 제품에 후보를 낸 사진이다.

### `dev` (3건)

- **recognize-g-0013** `en_only` 정답: TORRIDEN 토리든 다이브인 저분자 히알루론산 세럼
  - 읽은 값: brand='Torriden', brand_en='Torriden', brand_ko='토리덴', product_name='DIVE IN Serum' / 정답 영문 제품명 'DIVE-IN LOW MOLECULAR HYALURONIC ACID SERUM'
  - 후보 없음
- **recognize-g-0019** `mixed hard_photo` 정답: MAKEPREM 메이크프렘 세이프 미 릴리프 모이스처 클렌징 밀크
  - 읽은 값: brand='p:rem', brand_en='p:rem', brand_ko='피렘', product_name='A daily cleansing milk to gently cleanse the skin', product_name_ko='촉촉 보습 클렌징 밀크' / 정답 영문 제품명 'SAFE ME RELIEF MOISTURE CLEANSING MILK'
  - 후보 없음
- **recognize-g-0021** `mixed not_in_master` 정답: UNKNOWN
  - 읽은 값: brand='ROUND LAB', brand_en='ROUND LAB', brand_ko='라운드랩', product_name='BIRCH JUICE MOISTURIZING TONER', product_name_ko='자작나무수분토너'
  - 1위 ROUND LAB 라운드랩 자작나무 수분 클렌저, BIRCH JUICE MOISTURIZING CLEANSER (0.75, en)
  - 2위 ROUND LAB 라운드랩 자작나무 수분 드롭 세럼, BIRCH JUICE MOISTURE DROP SERUM (0.67, ko)
  - 3위 ROUND LAB 자작나무 수분크림, BIRCH JUICE MOISTURE CREAM (0.66, ko)

### `test` (2건)

- **recognize-g-0004** `en_only` 정답: SKIN1004 마다가스카르 센텔라 히알루-시카 워터핏 선세럼 기획(50ml+50ml+15ml)
  - 읽은 값: brand='SKIN1004', brand_en='SKIN1004', brand_ko='스킨1004', product_name='HYALU-CICA WATER-FIT SUN SERUM' / 정답 영문 제품명 'MADAGASCAR CENTELLA HYALU-SIKA WATER FIT SUN SERUM'
  - 후보 없음
- **recognize-g-0018** `mixed hard_photo` 정답: MEDIHEAL 메디힐 티트리 에센셜 마스크 진정 수분
  - 읽은 값: brand='MEDIHEAL', brand_en='MEDIHEAL', brand_ko='메디힐', product_name='TEATREE', product_name_ko='티트리' / 정답 영문 제품명 'TEA TREE ESSENTIAL MASK SOOTHING MOISTURE'
  - 후보 없음

원인 추정:

- 떨어져 적힌 말을 모으지 않음(0004, 0013, 0018): 글자는 읽었지만 제품 이름에는 일부만 적었다. 0004는 MADAGASCAR CENTELLA, 0013은 Low Molecular Hyaluronic Acid, 0018은 "에센셜 마스크 진정 수분"이 빠졌다.
- 설명 문장을 이름으로 읽음(0019): SAFE ME. RELIEF MOISTURE CLEANSING MILK를 읽고도 큰 글씨의 설명 문장을 이름으로 적었다. 브랜드도 로고 일부인 p:rem으로 읽었다.
- 마스터에 없는 제품(0021): 이름은 맞게 읽었다. 같은 라인의 다른 제품과 이름이 비슷해 후보가 나왔다.

## 4. 다음 조치

- 단계별 비교(Top-1, 마스터에 있는 제품 19장)

| 모델의 답 | 매칭 | `dev` | `test` | 합계 |
| --- | --- | --- | --- | --- |
| v1 (기준선) | `ko` | 7 / 10 | 5 / 9 | 12 / 19 |
| v1 | `both` | 7 / 10 | 6 / 9 | 13 / 19 |
| v2 | `both` | 6 / 10 | 7 / 9 | 13 / 19 |
| v3 | `both` | 8 / 10 | 6 / 9 | 14 / 19 |
| v3 (이 리포트) | `both`, 소수 계산 오차 수정 | 8 / 10 | 7 / 9 | 15 / 19 |

- 마스터에 없는 제품의 오답은 모든 단계에서 2장 중 1장이다.
- 소수 계산 오차는 `test`의 0008을 보고 찾았다. 마지막에 `test`가 한 장 오른 것은 처음 보는 사진에서의 성적으로 보기 어렵다.
- 사진이 적고 답도 한 번씩만 받아, 한두 장 차이는 우연일 수 있다. 한글만 적힌 포장(`ko_only`)은 골든셋에 없어 재지 못했다.
- 더 올리려면 제품 이름에서 빠진 말을 모델이 읽은 글자(`read_text`)에서 찾아 매칭에 쓰는 방법을 검토한다.
