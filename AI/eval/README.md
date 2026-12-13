# 합성 데이터와 골든셋

각자 자기 기능을 테스트하면서 직접 만든다. 형식만 맞추면 나중에 한 리포트로 합칠 수 있다.

PR 을 올리기 전에 검증을 통과시킨다.

```bash
cd AI
python -m eval.validate            # 형식만 본다. DB 없이 돈다
python -m eval.validate --db       # 상품 마스터에 있는 product_id 인지까지 본다
```

## 어디에 두나

폴더는 **만드는 사람이 아니라 무엇을 만들고 무엇을 평가하는지**로 나눈다. 담당이 바뀌어도 자리가 그대로고, 같은 대상을 두 사람이 만들어도 한곳에 모인다.

```
data/synthetic/
  personas/   페르소나와 보유 제품
  queries/    검색 질의
  feedback/   피드백·조건 수정 세션
  env/        환경 기록 백필
  trend/      트렌드 지수 계산 검증용 게시물 언급

eval/golden/
  router/         질의 → 시나리오·QuerySpec
  scenario/       페르소나 + 질의 → 추천 결과
  compose/        추천 결과 카드 → 추천 이유 문장
  weight/         점수 가중치와 조건 → 가중치 보정 배수
  recognize/      제품 사진 → 인식 필드
  compatibility/  성분 쌍 → 충돌 등급
  env/            4주 환경 → 제품 조건
  bundle/         예산 요청 → 조합
  trend/          인스타 캡션 → 제품 식별·광고 판별

eval/prompts/   생성에 쓴 프롬프트 원문
eval/assets/    JSONL 에 넣을 수 없는 원본 (인식용 사진 등)
eval/reports/   평가 결과
  experiments/  성능 실험 리포트. 실험마다 폴더를 따로 둔다
```

파일 이름은 `<종류>_v<n>.jsonl` 이다. **기존 파일은 고치지 않는다.** 내용이 바뀌면 `v2`, `v3` 으로 새 파일을 만든다. 그래야 "전보다 나아졌는지"를 비교할 수 있다.

시나리오처럼 종류가 여럿이면 폴더를 더 만들지 말고 파일 이름으로 나눈다.
`eval/golden/scenario/s2_search_v1.jsonl`

**생성 프롬프트는 반드시 남긴다.** 2차 멘토링에서 "합성 데이터를 어떻게 만들었는지"가 질문 항목이다.

## 형식

한 줄에 레코드 하나인 JSONL, UTF-8, 키는 snake_case.

### 모든 레코드가 갖는 것

```json
{
  "id": "persona-0001",
  "split": "dev",
  "source": "claude",
  "tags": ["conflict"],
  "note": ""
}
```

- **`id`** — 접두어는 그 파일이 든 폴더 이름이다. 골든셋은 `-g` 를 붙인다.
  `data/synthetic/personas/` → `persona-0001` · `eval/golden/router/` → `router-g-0001`
  `env` 는 양쪽에 다 있어서, 붙이지 않으면 id 가 겹친다.
- **`split`** — 레코드마다 `dev` 또는 `test` 를 직접 적는다. 프롬프트나 규칙은
  **dev 를 보고만** 고치고, 리포트 수치는 **test** 로 낸다. 골든셋에 맞춰 튜닝한
  결과를 성능이라고 부르지 않기 위해서다.
  한 번 `test` 로 정한 줄은 나중에 질의를 덧붙여도 `dev` 로 바꾸지 않는다. 바꾸면
  이전 리포트와 같은 기준으로 비교할 수 없다. 새로 넣는 질의는 기본이 `dev` 다.
- **`source`** — `claude` | `manual` | `real`
- `tags`, `note` 는 없어도 된다.

누가 만들었는지는 적지 않는다. git 이 이미 알고 있다.

### 골든셋 레코드

```json
{
  "id": "scenario-g-0007", "split": "test", "source": "claude",
  "input": {"persona_id": "persona-0003", "scenario": "S2_SEARCH",
            "query_spec": {"category": "skincare"}},
  "expected": {"must_exclude": ["<보유 레티놀 세럼 ID>"], "top5_all": {"category": "skincare"}},
  "check": "property"
}
```

`check` 는 세 가지다.

| 값 | 뜻 |
| --- | --- |
| `exact` | 값이 정확히 같아야 한다 |
| `contains` | 기대 항목이 결과에 들어 있어야 한다 |
| `property` | 결과가 조건을 만족해야 한다 |

**추천 결과는 순위를 맞추게 하지 않는다.** 합성 데이터에는 "정답 1위"가 사실상 없다. 대신 성질로 본다 — 보유·충돌 제품이 빠졌는지, 상위 다섯 개가 조건을 만족하는지, 피드백 뒤 순위가 올라갔는지.

### 시나리오 골든셋의 난이도와 태그

시나리오 골든셋(`scenario/`, 피드백 파일 제외) 레코드는 `difficulty` 를 갖는다. 값은 `easy` 또는 `hard` 이고, `python -m eval.validate` 가 검사한다. 정하는 규칙은 `eval/prompts/scenario_difficulty_v1.md` 에 있다. 평가 리포트는 난이도별 통과율과 "쉬움인데 실패" 목록을 따로 낸다.

**기존 파일에 덧붙이는 예외.** 골든셋은 한 번 쓰면 고치지 않고 새 버전 파일을 만드는 것이 원칙이다. 난이도와 아래 태그는 입력과 기대를 바꾸지 않는 분류 라벨이라 `*_v1.jsonl` 같은 기존 레코드에 덧붙인다. 그래야 이전 결과와 그대로 비교된다. 기존 레코드의 `input`, `expected`, `split` 은 바꾸지 않는다.

태그는 자유 문자열이라 검사하지 않는다. 리포트는 태그별 통과율을 낸다. 많이 쓰는 태그:

| 태그 | 뜻 |
| --- | --- |
| `info_sufficient` | 카테고리나 제품 종류에 조건 1~2개가 있어 질의 정보가 충분하다 |
| `info_ambiguous` | 질의 정보가 모호하다 |
| `contradicts_profile` | 질의가 프로필, 보유 제품, 최근 검색과 상반된다 |
| `scoped_brand` | 브랜드를 정해 그 안에서 찾는다 |
| `scoped_category` | 제품 종류를 정해 그 안에서 찾는다 |
| `refine_shrink` | 조건 수정으로 후보가 크게 줄어든다 |
| `value_compare` | 같은 예산에서 일반 요청과 가성비 요청을 견준다 |

최근 검색과 상반된 질의는 `input.recent_queries` 에 최근 검색 문장을 적는다. 평가 러너는 그 레코드를 도는 동안 최근 검색을 이 목록으로 고정한다. 적지 않으면 빈 목록이다.

환경을 묻는 조건 탐색 질의는 `input.env_summary` 에 환경 요약을 적는다. 적지 않으면 실제 최근 4주 날씨를 읽어, 같은 문제가 계절에 따라 통과하기도 실패하기도 한다.

**예전 문제를 새 문제로 바꿀 때.** 예전 레코드는 그대로 두고, 새 버전 파일의 레코드에 `replaces` 로 예전 레코드의 id 를 적는다. 전체(`all`)를 돌리면 예전 레코드를 빼고 새 레코드만 센다. `--version` 이나 `--only` 로 고르면 예전 레코드도 그대로 돈다. split 은 예전 레코드와 같아야 하고, `python -m eval.validate` 가 검사한다.

`--version` 으로 파일 버전을 고른다(`v1`, `v2` 등, 기본 `all`). 기준선과 견줄 때 `--version v1` 을 쓴다.

### 페르소나

페르소나와 보유 제품은 PreFilter 와 성분 충돌이 함께 쓴다. 필드를 통일한다.

```json
{
  "id": "persona-0001", "split": "dev", "source": "claude", "tags": ["conflict"],
  "skin_type": "DRY", "skin_concerns": ["주름", "건조"], "personal_color": "WARM",
  "age_group": "30s", "region": "서울", "price_sensitivity": "high",
  "inventory": [
    {"product_id": "…", "opened_at": "2026-08-01", "remaining_pct": 60,
     "usage_type": "USING", "rating": 4}
  ]
}
```

**`product_id` 는 실제 상품 마스터의 ID 여야 한다.** 없는 ID 를 쓰면 적재까지는 되지만, PreFilter 가 그 제품을 찾지 못해 보유 제품이 없는 것처럼 동작한다. `--db` 검증이 이걸 잡는다.

`region` 은 `services/iot/weather.py` 의 `REGIONS` 키와 같은 값을 쓴다.

## DB 에 넣고 빼기

```bash
python -m eval.load_synthetic            # 페르소나를 users·user_products 에 넣는다
python -m eval.purge_synthetic           # 넣은 것을 전부 지운다
```

적재한 사용자는 `users.is_synthetic = true` 로 표시된다. 삭제는 이 표시를 기준으로 하므로 실제 사용자는 건드리지 않는다.

## 광고 판별 정기 표본 검수

운영 중에 판정된 게시물을 2주에 한 번 20~30건씩 뽑아, 판정을 숨긴 채 라벨을 붙이고 맞춰 본다. 골든셋 한 번으로는 표본이 작고, 새 계정의 처음 보는 표기를 놓친다.

```bash
python -m eval.run_ad_audit sample --out ~/ad_audit.jsonl    # 1차 확정 15 + 2차 15건, 판정은 숨겨 저장
python -m eval.run_ad_audit label ~/ad_audit.jsonl           # 터미널에서 1/0 으로 라벨링. 끊어도 이어서 한다
python -m eval.run_ad_audit finalize ~/ad_audit.jsonl        # eval/golden/trend/ad_audit_<날짜>.jsonl 로 옮긴다
python -m eval.run_ad_audit score --out eval/reports/ad_audit_<날짜>.md
```

라벨링 파일은 저장소 밖에 둔다. 다 붙인 뒤 `finalize` 로 골든셋에 옮긴다. `sample` 은 `--out` 파일이 이미 있으면 멈춘다. 라벨을 붙이던 파일을 덮어쓰지 않기 위해서다.

라벨링 중인 파일은 아직 골든셋에 없어서, 그 사이에 다시 뽑으면 같은 게시물이 또 나올 수 있다. 이때는 그 파일을 `--exclude` 로 넘긴다(여러 개면 반복).

```bash
python -m eval.run_ad_audit sample --out ~/ad_audit_2.jsonl --exclude ~/ad_audit.jsonl
```

검수 회차의 split 은 `test` 이고, 위 split 규칙대로 나중에 `dev` 로 바꾸지 않는다. 한 회차는 뽑을 때 쓰던 규칙 · 프롬프트 버전(`audit.prediction.version`)의 성능 기록이다. 그 회차를 보고 규칙이나 프롬프트를 고쳤으면, 고친 버전의 수치는 다음 회차로 낸다.

## 2차 멘토링 전 최소 개수

| 대상 | 최소 |
| --- | --- |
| router | 시나리오당 30개 이상, 모호한 질의 20% 포함 |
| scenario | 페르소나 20명, 페르소나당 질의 3개, 충돌 보유자 5명 이상 |
| recognize | 실제 사진 20장 |
| compatibility | 성분 쌍 30개 |
| env | 환경 시나리오 5개 |
| bundle | 예산 요청 10개 |
| trend | 캡션 100건 수작업 라벨 |

## 리포트

`eval/reports/<대상>_<YYYYMMDD>.md` 에 쓴다.

여러 조건을 견주는 성능 실험은 리포트가 많이 나오므로 실험마다 폴더를 따로 둔다.
조건별 리포트는 `<조건>_<YYYYMMDD>.md`, 종합은 `summary_<YYYYMMDD>.md` 로 쓴다.

```
eval/reports/experiments/
  a_router/      시나리오 결정 (Normalize → Router)
  b_normalize/   Normalize 모델 비교. 모델 하나가 조건 하나다
  b_compose/     Compose 모델 비교. 모델 하나가 조건 하나다
  b_weight/      Weight 모델 비교. 모델 하나가 조건 하나다
```

모델 비교에서 연습용 문제로 한 번씩 돌려 본 결과(훑어보기)는 `<모델>_dev_<YYYYMMDD>.md` 로 쓴다.
같은 모델을 설정을 바꿔 다시 잰 결과는 `<모델>_<설정>_<YYYYMMDD>.md` 로 쓴다(예: `claude-haiku-5-5_schema_20261120.md`).

1. 데이터 개수와 파일 버전
2. 핵심 지표 (test split 기준)
3. 실패 사례 5개 이상과 원인 추정
4. 다음 조치

## 사용자 맥락 골든셋 평가

성분 궁합(`compatibility/`) · 4주 환경(`env/`) · 예산 세트(`bundle/`)를 한 번에 돈다. 생성 기록은
`eval/prompts/context_golden_v1.md` 다.

```bash
python -m eval.run_context_eval                                   # 셋 다, 화면에만
python -m eval.run_context_eval --out eval/reports/context_<날짜>.md
python -m eval.run_context_eval --only compatibility             # 하나만 (compatibility · env · bundle)
```

`compatibility` 는 실제 별칭 사전과 충돌 규칙(DB)을, `bundle` 은 실제 S6 경로(DB · 임베딩 · LLM)를 쓴다.
`bundle` 은 합성 사용자가 적재돼 있어야 한다(`python -m eval.load_synthetic`).

## 사진 인식 골든셋 평가

제품명 면 사진 한 장이 레코드 하나다. 사진은 `eval/assets/recognize/0001_name.jpg` 처럼 번호를 붙여
두고, 레코드는 `eval/golden/recognize/name_v1.jsonl` 에 쓴다.

```json
{"id": "recognize-g-0001", "split": "dev", "source": "real", "tags": ["en_only"],
 "input": {"image": "eval/assets/recognize/0001_name.jpg"},
 "expected": {"product_id": "<상품 id>"}, "check": "contains"}
```

- `tags`: `en_only`(포장에 영문만), `ko_only`, `mixed`, `not_in_master`, `hard_photo`(반사, 기울기)
- 마스터에 없는 제품은 `expected.product_id` 를 `UNKNOWN` 으로, 태그에 `not_in_master` 를 적는다
- 저장소가 공개라 제품만 찍는다. 얼굴, 주소, 영수증이 찍힌 사진은 넣지 않는다

```bash
python -m eval.shrink_photos ~/Downloads/*.HEIC          # 긴 변 1280px, EXIF 제거, 번호 붙이기, 줄 틀 출력
python -m eval.run_recognize_eval --find "네오 쿠션"      # 정답 상품 id 찾기 (DB 읽기만)
python -m eval.run_recognize_eval --live --split all --dump eval/reports/recognize_answers_v1.json --matcher ko
python -m eval.run_recognize_eval --load eval/reports/recognize_answers_v1.json --split all --out -
```

`--live` 는 사진 모델을 실제로 부르고, `--load` 는 저장한 답으로 매칭만 다시 잰다.
지표는 Top-1, Top-3, 후보 없음 비율(마스터에 있는 제품), 엉뚱한 후보를 낸 비율(마스터에 없는 제품)이다.

## Compose 평가 묶음

추천 이유 문장을 쓰는 모델을 견줄 때 모델에 주는 입력이다(`eval/golden/compose/`). 사람이 쓰지 않고,
시나리오 골든셋을 실제 추천 경로로 돌려 이유 문장 LLM 에 들어가는 입력을 받아 적어 만든다.
생성 프롬프트가 없으므로, 만든 날짜와 커밋, 건수를 `eval/prompts/compose_reason_v<n>.md` 에 남긴다.

```bash
python -m eval.make_compose_cases                                   # 전부 만들어 저장한다
python -m eval.make_compose_cases --only scenario-g-0004 --out -    # 한 건만 화면에 낸다
python -m eval.make_compose_cases --check                           # 만든 묶음에서 모델 입력이 같은 건을 찾는다
```

실제 키와 DB 를 쓰고, 합성 사용자가 적재돼 있어야 한다(`python -m eval.load_synthetic`).
이유 문장 LLM 은 부르지 않는다. `--check` 는 파일만 읽는다.

조건 탐색, 조건 수정, 상품 평가 문제만 쓴다. 문제 하나가 묶음 한 건이고, split 과 번호는 원래 문제의
것을 따른다(`scenario-g-0004` → `compose-g-0004`). 정답 문장은 없다. 모델이 쓴 문장을 근거에 대어 본다.

사용자에 따라 달라지지 않는 추천은 문제가 달라도 모델 입력이 같아진다. 시험용의 건이 연습용의 건과
입력이 같으면 연습용과 독립이 아니므로, 만들고 나면 그런 건을 알린다.

| 칸 | 내용 |
| --- | --- |
| `input.conditions`, `input.cards` | LLM 에 그대로 보내는 입력 |
| `input` 의 나머지 | 사람이 읽을 맥락. 어느 문제인지, 질의 요약, 채점에 쓴 프로필 |
| `expected.evidence` | 문장이 사실인지 견줄 근거. 카드의 상품마다 점수 항목과 상품 정보 |

모델 비교는 이 묶음으로 돈다. DB 와 추천 경로는 쓰지 않고, 서비스와 같은 프롬프트와 제한 시간으로 모델만 부른다.

```bash
python -m eval.run_compose_eval --model claude-haiku-5-5 --split dev --runs 1    # 연습용으로 한 번
python -m eval.run_compose_eval --model claude-haiku-5-5 --dump haiku.json \
    --out eval/reports/experiments/b_compose/claude-haiku-5-5_<날짜>.md           # 시험용 3번, 실행 결과도 남긴다
python -m eval.run_compose_eval --load haiku.json --out ...                      # 모델을 부르지 않고 다시 채점만
python -m eval.run_compose_eval --rule --runs 1                                  # LLM 없이 규칙 문장으로 잰다 (기준선)
```

카드마다 문장이 실제로 쓰였는지, 쓰인 문장에 근거와 다른 가격, 수치, 성분이 있는지, 시간과 비용을
잰다(`eval/compose_metrics.py`). 측정 규칙은 연습용(dev)을 보고만 고치고, 리포트 수치는 시험용(test)으로 낸다.

문장이 더 나은지는 사람이 본다. 저장해 둔 실행 결과로, 모델 이름을 가리고 문장을 나란히 놓은 시트를 만든다.

```bash
python -m eval.compose_sheet make                                    # 시트(sheet.md)와 답 양식(answers_template.csv)을 만든다
python -m eval.compose_sheet tally <폴더>/answers_*.csv              # 평가자들이 채운 답을 모아 표로 낸다
```

평가자는 답 양식을 `answers_<이름>.csv` 로 복사해 채운다. 빈 답 양식은 채운 답과 같은 폴더에 있어도
모을 때 뺀다. 어느 글자가 어느 모델인지는 추천마다 섞고,
그 순서는 묶음 id 와 씨앗 값으로 정해진다. 글자와 모델을 잇는 표는 파일로 두지 않는다.

## Weight 평가 묶음

점수 가중치 보정 모델을 견줄 때 쓰는 파일이다(`eval/golden/weight/`). 만든 방법과 건수는
`eval/prompts/weight_adjust_v<n>.md` 에 남긴다.

| 파일 | 내용 |
| --- | --- |
| `adjust_v1.jsonl` | 시나리오 문제를 실제 추천 경로로 돌려 받아 적은 보정 LLM 입력과, 그때 채점한 후보 목록 |
| `inputs_v1.jsonl` | 모델에 묻는 입력. 실제 경로의 입력에 Claude 가 쓴 변형을 더했다. `input.base` 가 후보 목록을 가리킨다 |

```bash
python -m eval.make_weight_cases                                   # 실제 경로 묶음을 만들어 저장한다
python -m eval.make_weight_cases --only scenario-g-0004 --out -    # 한 건만 화면에 낸다
python -m eval.make_weight_cases --check                           # 만든 묶음에서 모델 입력이 같은 건을 찾는다
```

실제 키와 DB 를 쓰고, 합성 사용자가 적재돼 있어야 한다(`python -m eval.load_synthetic`).
보정 LLM 은 부르지 않는다. 합성 사용자로 돌리면 모델 입력이 몇 가지로 몰려서, 모델에 묻는 입력은
`inputs_v1.jsonl` 에 따로 둔다. 검색 목적은 두 파일에 없고 평가 도구가 바꿔 끼운다.

모델 비교는 이 두 파일로 돈다. DB 와 추천 경로는 쓰지 않고, 서비스와 같은 프롬프트와 제한 시간으로 모델만 부른다.

```bash
python -m eval.run_weight_eval --model claude-haiku-5-5 --split dev --runs 1    # 연습용으로 한 번
python -m eval.run_weight_eval --model claude-haiku-5-5 --dump haiku.json \
    --out eval/reports/experiments/b_weight/claude-haiku-5-5_<날짜>.md           # 시험용 5번, 실행 결과도 남긴다
python -m eval.run_weight_eval --load haiku.json --out ...                      # 모델을 부르지 않고 다시 채점만
```

입력마다 검색 목적 다섯 가지(없음, DAILY, GIFT, TRAVEL, SPECIAL)를 끼워 묻는다. 형식을 지켰는지, 프롬프트의
판단 기준(목적별로 올리고 내릴 항목, 후기를 찾는 조건)을 지켰는지, 같은 입력을 반복했을 때 비중과 상위 5개가
흔들리는지, 시간과 비용을 잰다(`eval/weight_metrics.py`). 측정 규칙은 연습용(dev)을 보고만 고치고,
리포트 수치는 시험용(test)으로 낸다.
