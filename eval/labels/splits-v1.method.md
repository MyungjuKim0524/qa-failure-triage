# split 방법 (T-206, splits-v1)

대상 파일: `eval/labels/splits-v1.json` · 연결: EVALUATION_PLAN §2(v0.9), INJECTION_CATALOG §2 결정 2, DEC-042, `src/qa_agent/eval/dataset.py`

`parse_splits`는 `dev`와 `test` 두 키만 받는다. 그래서 시드와 방법은 JSON 안이 아니라 이 파일에 적는다.

## 방법
1. 단위: GT-INJ 27건. **같은 split에 둘 묶음**은 카탈로그 결정 2의 쌍(P05–P06, N02–N04, F01–F03)과, 규칙 경로 클러스터의 test_key가 하나라도 같은 주입(DEC-042)이다. 겹침은 이어서 묶는다.
   - 규칙 경로(LLM 없음)로 수집 run을 읽은 클러스터 test_key 전체에서 겹치는 쌍: E02–E04(같은 단계 `Run Alembic migrations …`), P01–P02(`test_student_attendance_rows_cover_period_rules`), P01–T01(`test_class_attendance_counts_match_hand_calculation`), P05–P06(`test_a_naive_datetime_is_refused`), N02–N04(같은 단계 `Verify required PostgreSQL test modules actually ran`). F01–F03은 test_key가 겹치지 않지만 카탈로그 쌍이다.
   - 묶음 5개: {P05, P06}, {N02, N04}, {F01, F03}, {E02, E04}, {P01, P02, T01}
2. 분류별 dev 건수(1/3, 반올림): PRODUCT 3, TEST 3, ENVIRONMENT 1, FLAKY 1, NOT_RUN 1 = **9**. 나머지 18은 test.
3. authored_by: dev는 OWNER 6 · INDEPENDENT 3(전체 18:9와 같은 비율).
4. 위 조건을 모두 만족하는 dev 후보를 **전수 열거**한다: **504개**(묶음 확대 전 초안은 3,744개). 항목 ID 오름차순으로 정렬한 dev 집합의 목록에서 `random.Random(20261226).randrange(504)` = **499번째**를 고른다(0부터).
5. GT-REAL(REAL-01~06)은 모두 test.
6. 시드: **20261226**(준비 초안과 같은 값). 같은 입력·같은 코드면 같은 결과다. 아래 코드가 전부다(외부 의존 없음, Python 3.12).
7. 이 split은 LLM 평가 결과를 보기 전에 만들었다(T-207b 실행 전, 동결 전).

## 결과 (시드 20261226)
| 분류 | dev | test | 합계 |
|---|---|---|---|
| PRODUCT_DEFECT | 3 (P05, P06, P08) | 5 (P01, P02, P03, P04, P07) | 8 |
| TEST_DEFECT | 3 (T03, T05, T07) | 5 (T01, T02, T04, T06, T08) | 8 |
| ENVIRONMENT | 1 (E03) | 3 (E01, E02, E04) | 4 |
| FLAKY | 1 (F02) | 2 (F01, F03) | 3 |
| NOT_RUN | 1 (N03) | 3 (N01, N02, N04) | 4 |
| **GT-INJ 합계** | **9** | **18** | **27** |
| GT-REAL | 0 | 6 | 6 |

| authored_by | dev | test(INJ) | INJ 합계 |
|---|---|---|---|
| OWNER | 6 (P05, T03, T05, E03, F02, N03) | 12 | 18 |
| INDEPENDENT | 3 (P06, P08, T07) | 6 (P07, T06, T08, E04, F03, N04) | 9 |

| 묶음 | 결과 |
|---|---|
| P05–P06 | 둘 다 dev |
| N02–N04 | 둘 다 test |
| F01–F03 | 둘 다 test |
| E02–E04 | 둘 다 test |
| P01–P02–T01 | 셋 다 test |

## 검증
- `parse_labels`(33행)·`parse_splits` 통과: dev 9, test 24, REAL 6건 모두 test
- 묶음 5개가 각각 한 split, 분류별 dev 건수와 INDEPENDENT 3건은 위 표와 같다(스크립트로 확인).

## 재현 코드
```python
import itertools, random, json
CAT={}
for c,o,i in [("P",["P01","P02","P03","P04","P05"],["P06","P07","P08"]),("T",["T01","T02","T03","T04","T05"],["T06","T07","T08"]),
              ("E",["E01","E02","E03"],["E04"]),("F",["F01","F02"],["F03"]),("N",["N01","N02","N03"],["N04"])]:
    for x in o: CAT[x]=(c,"OWNER")
    for x in i: CAT[x]=(c,"INDEPENDENT")
# catalog pairs (decision 2) + injections sharing a rule-path cluster test_key (DEC-042), merged transitively
GROUPS=[("P05","P06"),("N02","N04"),("F01","F03"),("E02","E04"),("P01","P02","T01")]
DEV_QUOTA={"P":3,"T":3,"E":1,"F":1,"N":1}
SEED=20261226
ids=sorted(CAT)
grouped={i for g in GROUPS for i in g}
units=[tuple(sorted(g)) for g in GROUPS]+[(i,) for i in ids if i not in grouped]
feas=[]
for r in range(len(units)+1):
    for sel in itertools.combinations(units,r):
        dev=[i for u in sel for i in u]
        if len(dev)!=9: continue
        cnt={c:0 for c in DEV_QUOTA}
        for i in dev: cnt[CAT[i][0]]+=1
        if cnt!=DEV_QUOTA: continue
        if sum(CAT[i][1]=="INDEPENDENT" for i in dev)!=3: continue
        feas.append(tuple(sorted(dev)))
feas=sorted(set(feas))
idx=random.Random(SEED).randrange(len(feas))
dev=feas[idx]
```
