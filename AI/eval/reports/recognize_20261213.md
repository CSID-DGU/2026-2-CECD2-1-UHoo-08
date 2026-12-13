# 사진 인식 골든셋 평가 (2026-12-13)

## 1. 데이터

- 파일: `name_v1.jsonl`
- 매칭 방식: `ko`
- 모델의 답을 받은 커밋: `a7a1047`, 매칭을 잰 커밋: `a7a1047`
- `dev`: 마스터에 있는 제품 10장, 없는 제품 1장
- `test`: 마스터에 있는 제품 9장, 없는 제품 1장

## 2. 핵심 지표

Top-1, Top-3, 후보 없음은 마스터에 있는 제품 중 비율이다.

### `dev`

| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |
| --- | --- | --- | --- | --- |
| 전체 | 7 / 10 (70.0%) | 7 / 10 (70.0%) | 3 / 10 (30.0%) | 1 / 1 (100.0%) |
| `en_only` | 5 / 7 (71.4%) | 5 / 7 (71.4%) | 2 / 7 (28.6%) | - |
| `hard_photo` | 1 / 2 (50.0%) | 1 / 2 (50.0%) | 1 / 2 (50.0%) | - |
| `mixed` | 2 / 3 (66.7%) | 2 / 3 (66.7%) | 1 / 3 (33.3%) | 1 / 1 (100.0%) |
| `not_in_master` | - | - | - | 1 / 1 (100.0%) |

### `test`

| 구분 | Top-1 | Top-3 | 후보 없음 | 마스터에 없는 제품 오답 |
| --- | --- | --- | --- | --- |
| 전체 | 5 / 9 (55.6%) | 5 / 9 (55.6%) | 4 / 9 (44.4%) | 0 / 1 (0.0%) |
| `en_only` | 2 / 5 (40.0%) | 2 / 5 (40.0%) | 3 / 5 (60.0%) | 0 / 1 (0.0%) |
| `hard_photo` | 1 / 2 (50.0%) | 1 / 2 (50.0%) | 1 / 2 (50.0%) | - |
| `mixed` | 3 / 4 (75.0%) | 3 / 4 (75.0%) | 1 / 4 (25.0%) | - |
| `not_in_master` | - | - | - | 0 / 1 (0.0%) |

## 3. 실패 사례

1위가 정답이 아니거나, 마스터에 없는 제품에 후보를 낸 사진이다.

### `dev` (4건)

- **recognize-g-0003** `en_only` 정답: SKIN1004 마다가스카르 센텔라 앰플
  - 읽은 값: brand='SKIN1004', brand_en='SKIN1004', brand_ko='스킨1004', product_name='CENTELLA AMPOULE Sérüm', product_name_ko='센텔라 앰플 세럼' / 정답 영문 제품명 'MADAGASCAR CENTELLA AMPULE'
  - 후보 없음
- **recognize-g-0013** `en_only` 정답: TORRIDEN 토리든 다이브인 저분자 히알루론산 세럼
  - 읽은 값: brand='Torriden', brand_en='Torriden', brand_ko='토리덴', product_name='DIVE IN Serum', product_name_ko='다이브 인 세럼' / 정답 영문 제품명 'DIVE-IN LOW MOLECULAR HYALURONIC ACID SERUM'
  - 후보 없음
- **recognize-g-0019** `mixed hard_photo` 정답: MAKEPREM 메이크프렘 세이프 미 릴리프 모이스처 클렌징 밀크
  - 읽은 값: brand='p:rem', brand_en='p:rem', brand_ko='피렘', product_name='촉촉 보습 클렌징 밀크', product_name_ko='촉촉 보습 클렌징 밀크' / 정답 영문 제품명 'SAFE ME RELIEF MOISTURE CLEANSING MILK'
  - 후보 없음
- **recognize-g-0021** `mixed not_in_master` 정답: UNKNOWN
  - 읽은 값: brand='ROUND LAB', brand_en='ROUND LAB', brand_ko='라운드랩', product_name='BIRCH JUICE MOISTURIZING TONER', product_name_ko='자작나무수분토너'
  - 1위 ROUND LAB 라운드랩 자작나무 수분 클렌저, BIRCH JUICE MOISTURIZING CLEANSER (0.72, ko)
  - 2위 ROUND LAB 라운드랩 자작나무 수분 드롭 세럼, BIRCH JUICE MOISTURE DROP SERUM (0.67, ko)
  - 3위 ROUND LAB 자작나무 수분크림, BIRCH JUICE MOISTURE CREAM (0.66, ko)

### `test` (4건)

- **recognize-g-0002** `en_only` 정답: ISNtree 이즈앤트리 어니언 뉴페어 겔크림
  - 읽은 값: brand='Isntree', brand_en='Isntree', brand_ko='인스트리', product_name='ONION NEWPAIR GEL CREAM', product_name_ko='온ion 뉴페어 젤 크림' / 정답 영문 제품명 'ONION NEWFAIR GEL CREAM'
  - 후보 없음
- **recognize-g-0004** `en_only` 정답: SKIN1004 마다가스카르 센텔라 히알루-시카 워터핏 선세럼 기획(50ml+50ml+15ml)
  - 읽은 값: brand='CENTELLA', brand_en='CENTELLA', brand_ko='센텔라', product_name='HYALU-CICA WATER-FIT SUN SERUM', product_name_ko='하이알루-시카 워터핏 선 세럼' / 정답 영문 제품명 'MADAGASCAR CENTELLA HYALU-SIKA WATER FIT SUN SERUM'
  - 후보 없음
- **recognize-g-0008** `en_only` 정답: DIOR 디올 포에버 스킨 글로우 래디언트 파운데이션
  - 읽은 값: brand='Dior', brand_en='Dior', brand_ko='디올', product_name='FOREVER SKIN GLOW', product_name_ko='포에버 스킨 글로우' / 정답 영문 제품명 'FOREVER SKIN GLOW RADIANT FOUNDATION'
  - 후보 없음
- **recognize-g-0018** `mixed hard_photo` 정답: MEDIHEAL 메디힐 티트리 에센셜 마스크 진정 수분
  - 읽은 값: brand='MEDIHEAL', brand_en='MEDIHEAL', brand_ko='메디힐', product_name='TEATREE', product_name_ko='티트리' / 정답 영문 제품명 'TEA TREE ESSENTIAL MASK SOOTHING MOISTURE'
  - 후보 없음

원인 추정:

- 포장에서 이름의 일부만 읽음(0003, 0008, 0013, 0018): 브랜드는 맞았지만 마스터 이름보다 짧아 일치도가 0.5 아래다. 0003은 MADAGASCAR, 0013은 Low Molecular Hyaluronic Acid가 읽은 글자에는 있는데 제품 이름에서 빠졌다.
- 영문을 한글로 옮기다 어긋남(0002): ONION NEWPAIR GEL CREAM은 맞게 읽었는데 한글로는 "온ion 뉴페어 젤 크림"이 됐다.
- 브랜드를 잘못 읽음(0004, 0019): 0004는 제품 라인 이름 CENTELLA를, 0019는 로고 일부인 p:rem을 브랜드로 읽었다. 0019는 제품 이름 대신 광고 문구를 읽었다.
- 마스터에 없는 제품(0021): 이름은 맞게 읽었다. 같은 라인의 클렌저, 세럼, 크림과 앞부분이 같아 일치도가 0.72까지 나왔다.

## 4. 다음 조치

- 같은 답을 영문 비교를 더한 방식(`both`)으로 다시 재면 Top-1은 `dev` 7/10으로 같고, `test`는 5/9에서 6/9가 된다(0002를 맞힘). 마스터에 없는 제품의 오답은 그대로다(`dev` 1/1, `test` 0/1).
- 사진 모델 프롬프트를 고쳐 한글 표기는 포장에 한글이 있을 때만 받고, 답을 새로 받아 이 기준선과 견준다.
- 프롬프트와 매칭 기준값은 `dev`의 실패(0003, 0013, 0019, 0021)만 보고 고친다.
