# split 초안 방법 (T-206 준비, 초안)

대상 파일: `eval/labels/splits-v1.draft.json` · 연결: EVALUATION_PLAN §2(분할), INJECTION_CATALOG §2(결정 2), `src/qa_agent/eval/dataset.py`

`parse_splits`는 `dev`와 `test` 두 키만 받는다(`set(raw) != set(SPLITS)`이면 거부). 그래서 시드와 방법은 JSON 안이 아니라 이 파일에 적는다. 최종 `splits-v1.json`을 만들 때도 같은 이유로 JSON에는 키를 더하지 않는다.

## 방법
1. 단위: 항목 27개(GT-INJ). 카탈로그 §2 결정 2의 쌍 **P06–P05, N04–N02, F03–F01은 나눌 수 없는 한 단위**다.
2. 분류별 dev 건수(1/3, 반올림): PRODUCT 3, TEST 3, ENVIRONMENT 1, FLAKY 1, NOT_RUN 1 = **9**. 나머지 18은 test.
3. authored_by 비율: dev는 OWNER 6 · INDEPENDENT 3(약 1:2에 해당, 전체 18:9와 같은 비율).
4. 위 조건(분류별 dev 건수, 쌍 단위, dev의 INDEPENDENT 3)을 모두 만족하는 dev 후보를 **전수 열거**한다: 3,744개. 항목 ID 오름차순으로 정렬한 dev 집합의 목록에서 `random.Random(20261226).randrange(3744)` = **655번째**를 고른다(0부터).
5. GT-REAL(REAL-01~06)은 모두 test. `splits-v1.draft.json`의 test 목록에 포함했다.
6. 시드: **20261226**(작성일). 같은 입력·같은 코드면 같은 결과다. 아래 코드가 전부다(외부 의존 없음, Python 3.12).

쌍이 한 단위라서 분류별 dev 건수와 부딪히는 곳이 있다. NOT_RUN과 FLAKY는 dev 1건이라 쌍(2건)이 dev에 들어갈 수 없고, 그 분류의 dev는 쌍이 아닌 항목(FLAKY는 F02, NOT_RUN은 N01·N03 중 하나)이 된다. 건수 규칙(1/3)을 쌍 규칙보다 먼저 정했다. 쌍 규칙을 우선하려면 dev 건수를 바꿔야 하므로 오너 결정이다.

## 결과 (시드 20261226)
| 분류 | dev | test | 합계 |
|---|---|---|---|
| PRODUCT_DEFECT | 3 (P02, P07, P08) | 5 (P01, P03, P04, P05, P06) | 8 |
| TEST_DEFECT | 3 (T02, T04, T08) | 5 (T01, T03, T05, T06, T07) | 8 |
| ENVIRONMENT | 1 (E01) | 3 (E02, E03, E04) | 4 |
| FLAKY | 1 (F02) | 2 (F01, F03) | 3 |
| NOT_RUN | 1 (N03) | 3 (N01, N02, N04) | 4 |
| **GT-INJ 합계** | **9** | **18** | **27** |
| GT-REAL | 0 | 6 | 6 |

| authored_by | dev | test(INJ) | INJ 합계 |
|---|---|---|---|
| OWNER | 6 (P02, T02, T04, E01, F02, N03) | 12 | 18 |
| INDEPENDENT | 3 (P07, P08, T08) | 6 (P06, T06, T07, E04, F03, N04) | 9 |

## 쌍 규칙 결과
| 쌍 | 결과 |
|---|---|
| P06–P05 | 둘 다 test |
| N04–N02 | 둘 다 test |
| F03–F01 | 둘 다 test |

## 규칙 밖 겹침의 결과 (정보)
규칙 경로 클러스터의 `test_key`가 같은 다른 쌍(`gt-v1.inj-draft.notes.md` §4 #7):
| 쌍 | 같은 것 | 결과 |
|---|---|---|
| E02–E04 | 같은 단계 `Run Alembic migrations …` | 둘 다 test |
| P01–T01 | 같은 테스트 `test_class_attendance_counts_match_hand_calculation` | 둘 다 test |
| P01–P02 | 같은 테스트 `test_student_attendance_rows_cover_period_rules` | **P01 test / P02 dev로 갈림** |

P01–P02가 갈린 것은 카탈로그 규칙이 이 쌍을 다루지 않기 때문이다. 이 쌍도 같은 split에 두려면 규칙을 늘리고 다시 뽑아야 한다(E02–E04, P01–T01, P01–P02를 모두 같은 split에 두는 후보는 3,744개 중 504개). 규칙 변경이므로 오너 결정으로 두고, 이 초안은 문서 규칙만 따랐다.

## 검증
- `parse_splits`: GT-REAL 라벨이 없는 INJ 초안만 읽으면 `splits names unknown case_id 'REAL-01'`로 거부된다(예상된 차이). REAL 행 6개가 들어간 라벨과 함께 읽으면 통과한다. 결과는 준비 보고서에 있다.
- 쌍 규칙, 분류별 건수, authored_by 건수는 위 표와 같다(스크립트로 확인).

## 재현 코드
```python
import itertools, random, json
CAT={}
for c,o,i in [("P",["P01","P02","P03","P04","P05"],["P06","P07","P08"]),("T",["T01","T02","T03","T04","T05"],["T06","T07","T08"]),
              ("E",["E01","E02","E03"],["E04"]),("F",["F01","F02"],["F03"]),("N",["N01","N02","N03"],["N04"])]:
    for x in o: CAT[x]=(c,"OWNER")
    for x in i: CAT[x]=(c,"INDEPENDENT")
PAIRS=[("P06","P05"),("N04","N02"),("F03","F01")]
DEV_QUOTA={"P":3,"T":3,"E":1,"F":1,"N":1}
SEED=20261226
ids=sorted(CAT)
def units(cat):
    items=[i for i in ids if CAT[i][0]==cat]
    done=set(); us=[]
    for a,b in PAIRS:
        if a in items: us.append((a,b)); done|={a,b}
    us+= [(i,) for i in items if i not in done]
    return us
per_cat={}
for c in DEV_QUOTA:
    opts=[]
    us=units(c)
    for r in range(len(us)+1):
        for sel in itertools.combinations(us,r):
            dev=[i for u in sel for i in u]
            if len(dev)==DEV_QUOTA[c]: opts.append(tuple(sorted(dev)))
    per_cat[c]=opts
feas=[]
for combo in itertools.product(*[per_cat[c] for c in "PTEFN"]):
    dev=sorted(i for part in combo for i in part)
    if sum(CAT[i][1]=="INDEPENDENT" for i in dev)==3: feas.append(tuple(dev))
feas=sorted(set(feas))
idx=random.Random(SEED).randrange(len(feas))
dev=feas[idx]
```
