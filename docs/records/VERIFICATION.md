# 독립 검수 및 측정 기록

상태: 기록 중 | 버전: 0.1 | 담당/승인: Main 기록, 프로젝트 오너 확인

> 기록마다 아래 항목을 채운다: REV-ID / Task·REQ·AC / 기준·대상 커밋, 검수자 역할·세션, 테스트 명령·환경·결과, 문제 위치·근거·영향·심각도, 판정(PASS·REVISE·ASK·STOP), 수정 및 재검증, 보안 검사, CI 증거, 미실시·한계. 해당 없는 항목은 N/A와 이유를 적고, 확인되지 않은 값은 미정으로 남긴다.

## 기록 목록
| REV | Task | 줄기 | L | 판정 경과 | 병합 |
|---|---|---|---|---|---|
| REV-001 | T-103 SafeXml | A | L2 | REVISE → Main 재검증 PASS | PR #14, `801868d` |
| REV-002 | T-201 Collector | C | L2 | PASS(should-fix 2건은 FU-002·003) | PR #15, `33d89cd` |
| REV-003 | T-106 입력 가드레일 | B | L3 | REVISE → REVISE → PASS | PR #16, `60a8865` |
| REV-004 | T-102 JUnit 어댑터 | A | L1 | CI 실패 → 수정 → Main 재검증 PASS | PR #18, `ec86c27` |
| REV-005 | T-109a LLM Provider·호출 제한·분석 기록 | B | L3 | REVISE → PASS | PR #22, `aed34e9` |
| REV-006 | FU-001 입력 가드레일 후속 수정 | B | L3 | PASS | PR #21, `779300e` |
| REV-007 | FU-002·003 Collector 후속 수정 | C | L1 | 1차 PASS(경미 1건) → 반영 → 재검수 PASS | PR #24, `5ca1bf4` |
| REV-008 | T-207a 데이터셋·채점기 | C | L2 | REVISE → 재검수 REVISE(경미 1건) → 재확인 PASS | PR #25, `7987db6` |
| REV-009 | T-104 정책 TOML + Judge | A | L2 | REVISE → 재검수 PASS | PR #30, `a4590c8` |
| REV-010 | T-202 독립 설계 9건 실현 가능성 | C+U | L2 | PASS 6, PASS_WITH_NOTE 3, RETURN 0 | PR #29, `c3d666a` |
| REV-011 | T-110 출력 가드레일 | B | L3 | REVISE → 재검수 PASS | PR #35, `5d27053` |
| REV-012 | T-105 Classifier | A | L2 | REVISE → 재검수 PASS | PR #37, `b139a99` |
| REV-013 | FU-005 입력 가드레일 후속 수정 | B | L3 | ASK → 오너 결정(병합, S-1은 FU-006) | PR #41, `37c2285` |
| REV-014 | T-107 PackBuilder | A | L2 | REVISE → REVISE → PASS | PR #44, `896ac6f` |
| REV-015 | FU-006 입력 가드레일 S-1 수정 | B | L3 | REVISE(블로커 0) → 오너 결정(DEC-030) → 수정 | PR #47, `83fd320` |
| REV-016 | FU-006 REVISE 1회차 재검수 | B | L3 | PASS(nit 4) | PR #47, `83fd320` |
| REV-017 | FU-009 SECRET_KV bare 값 삼킴 수정 | B | L3 | REVISE(블로커 0) → 수정 | PR #51, `94dd1a5` |
| REV-018 | FU-009 REVISE 1회차 재검수 | B | L3 | PASS(nit 5) | PR #51, `94dd1a5` |
| REV-019 | T-111 Markdown 리포트 | A | L1 + 비신뢰 문자열 표시 | REVISE(블로커 0) → 수정 | PR #56, `fa4f98e` |
| REV-020 | T-111 Markdown 리포트 REVISE 1회차 재검수 | A | L1 + 비신뢰 문자열 표시 | PASS(블로커 0, should-fix 0, nit 3) | PR #56, `fa4f98e` |
| REV-021 | FU-010 토큰 앞 경계 `-`·`_` | B | L3 | PASS(nit 5), Main 판정 A 확인 | PR #59, `9d48913` |
| REV-022 | T-109b 녹화·재생, 실제 호출 CLI | B | L2 + 외부 전송 경로 | REVISE(블로커 0) → 수정 | PR #67, `2777a50` |
| REV-023 | T-109b REVISE 1회차 재검수 | B | L2 + 외부 전송 경로 | REVISE(블로커 0, should-fix 1) → 2회차 수정 | PR #67, `2777a50` |
| REV-024 | T-112 CLI `qa-agent analyze`, P1 검수 | A | L3 | REVISE(블로커 0, should-fix 3) → 수정 | PR #69, `ef1b64b` |
| REV-025 | T-109b REVISE 2회차 재검수 | B | L2 + 외부 전송 경로 | PASS(nit 6), 거짓 양성 2종 백로그 | PR #67, `2777a50` |
| REV-026 | T-112 REVISE 1회차 재검수 | A | L3 | PASS(nit 5) | PR #69, `ef1b64b` |
| REV-027 | FU-011 `qa-agent analyze` 후속(GT-REAL 거부·`log:` 기준·R-2~R-4) | A | L1 + 외부 전송 차단 장치 | REVISE(blocker 1, should-fix 1, nit 6) → 수정 | PR #76, `8171577` |
| REV-028 | T-301 PostgreSQL·SQLAlchemy 모델·Alembic 0001 | D | L3(DB) | REVISE(blocker 0, should-fix 3, nit 6) → 수정 | (병합 전) |
| REV-029 | FU-011 REVISE 1회차 재검수(B-1 fake 모드 provider 검사·SF-1·N-1·N-3·N-4) | A | L1 + 외부 전송 차단 장치 | PASS(blocker 0, should-fix 0, nit 3) | PR #76, `8171577` |
| REV-030 | T-301 REVISE 1회차 재검수 (SF-1~3·N-1·N-2) | D | L3(DB) | REVISE(blocker 0, should-fix 1, nit 3) → 2회차 | (병합 전) |
| REV-031 | T-206 교차 에이전트 블라인드 라벨 검토(Codex·Antigravity)와 라벨 동결 | U + 다른 계열 2 | L2 | INJ 27/27 동의, REAL 불일치 오너 해소 → 동결 `fae51443…`·`0f359c4a…` | PR #80·#81·이 PR |
| REV-032 | T-301 REVISE 2회차 재검수 (RS-1·RN-1·RN-2) | D | L3(DB) | PASS(nit 2, RN2-1은 Main이 병합 전 수정) | PR #83, `eb109a9` |
| REV-033 | T-207b 평가 실행기(B-CI/B1/B2/B3 × 반복, split 게이트, DEC-041 not_sent) | E | L2 + 외부 전송 게이트 | REVISE(blocker 1, should-fix 1, nit 10) → 1회차 → REV-036 PASS | PR #88, `72db528` |
| REV-034 | FU-012 수집 run 단계 로그 로더(`report/cli.py` `_load_run`, `evidence/step_logs.py`) | A | L2 | REVISE(blocker 0, should-fix 2 테스트만, nit 4, pre-existing 1) → 1회차 → Main 재확인 PASS(DEC-045) | PR #86, `207b723` |
| REV-035 | T-302 적재 리포지토리·`qa-agent db rebuild` | D | L2 | REVISE(blocker 0, should-fix 4, nit 10) → 1회차 → REV-038 PASS | PR #98, `bbf7268` |
| REV-036 | T-207b REVISE 1회차 재검수(B-1 PR base, SF-1 limiter, 전송 게이트 회귀) | E | L2 + 외부 전송 게이트 | PASS(blocker 0, should-fix 0, nit 5) | PR #88, `72db528` |
| REV-037 | FU-013 step 로그 앞+뒤 줄 유지(`evidence/step_logs.py`, `pack_builder.py`) | A | L2 | REVISE(blocker 0, should-fix 1 테스트만, nit 3) → 1회차 → Main 재확인 PASS(DEC-045) | PR #91, `cbe0241` |
| REV-038 | T-302 REVISE 1회차 좁힌 재검수(SF-1 run 단위 가드, SF-2 로그 형식) | D | L2 | PASS(blocker 0, should-fix 0) | PR #98, `bbf7268` |
| FRZ-001 | EVALUATION_PLAN v1.0 동결(T-208 첫 실제 LLM 실행 전) | Main(오너 결정 DEC-043 3) | L2 | 동결, sha256 기록 | 이 PR |
| MEAS-001 | T-108 스파이크 측정(v0.2) | U + 분석 세션 | L2 | 측정 완료, 미측정 항목 있음 | N/A(문서 기록) |
| MEAS-002 | T-109b·T-112 실제 호출(v0.2, 합성만) | U + Main | L2 + 외부 전송 경로 | 측정 완료, AC-025 PASS, SEC-003 릴리즈 경로 "막힘" | N/A(문서 기록) |
| MEAS-003 | T-208 dev split 실제 실행(v0.2 단일 후보, B-CI·B1·B3×3) | U + Main | L2 + 외부 전송 경로 | 측정 완료, 27/27 ACCEPTED, AC-050 BLOCKED(외부) | N/A(문서 기록) |
| MEAS-004 | T-209 test split + GT-REAL 실제 실행(v0.2, B-CI·B1 1회, B2·B3×3) | U + Main | L3 | 측정 완료, 165/165 ACCEPTED, B3 False PASS 0, L3 독립 검수 REV-039 PASS(1회차 문구 수정 뒤) | N/A(문서 기록) |
| SIM-001 | 분류 규칙 v1.1 사후 시뮬레이션(DEC-047·048, 코드 미반영) | Main | L2 | 계산 완료, 독립 평가 아님 | N/A(문서 기록) |
| MEAS-005 | T-209 B0 수동 분석(오너, 층화 6건, 참고치) | U + Main | L3 | 측정 완료, B0 4/6 = B3 4/6, 규칙 경로 리포트 납득 0/3 | N/A(문서 기록) |
| SCAN-001 | T-404 보안 자동 검사(비밀·이력·추적 파일·의존성) | Main | L3 | 차단 0, AC-043 오너 확인 PASS | 최종 독립 검수에 묶음(DEC-048) |
| REV-039 | 최종 독립 검수(DEC-048 3): T-209 결과(L3)·T-403 RESULTS·T-404 SCAN-001·T-402 README | M+R | L3 | REVISE(blocker 0, should-fix 3 문구만, nit 6), 수치 전부 재현 → 1회차 문구 수정 `b6d6863` → 좁힌 재검수 **PASS**(blocker 0, should-fix 0, 상태 nit 3) | PR #104·#105, `6319b68`, `b6d6863` |
| MEAS-006 | T-402 실시간 데모 녹화(합성 run 1건, v0.2) | U + Main | L2 | 200 ACCEPTED, 판정 불변, 누출 패턴 0, `examples/demo/` 공개 | N/A(문서 기록) |
| REV-040 | FU-016(Q01a) 읽기 시 증적 해시 검증(`raw_store.py`·`report/cli.py`, DEC-050) | A | L3 | **PASS**(blocker 0, should-fix 0, nit 3), 골든 20/20 동일·탐침 14/14, push CI 52824454898 success(POSIX symlink 통과), 오너 확인(2026-12-31) → 병합 | PR #114 |
| REV-041 | T-303(Q02) CI Run Comparator(`rules/compare.py`·`report/cli.py`, DEC-051) | A | L2 + 독립 검수 | **REVISE**(blocker 0, should-fix 1, nit 3) → 사용자 지시로 검수 세션이 같은 브랜치에 1회차 수정 → REV-042 PASS | PR #116 |
| REV-042 | T-303(Q02) REVISE 1회차 재검수(SF-1 AC-024 스냅숏·N-1~N-3, DEC-051) | A | L2 + 독립 검수 | **PASS**(blocker 0, should-fix 0, nit 1 [RN-1]), 탐침 5/5·변이 R1~R15·S1a KILLED, 골든 20/20 동일, push/PR CI 52838112353·52909731108·52909843989 success(POSIX 링크 통과), 오너 확인(2026-12-31) → 병합 | PR #116 |
| REV-050 | FU-018(BL-034) PEM 개인키 마스킹(`detectors.py`, DEC-052) | B | L3 | **REVISE**(blocker 0, should-fix 1, nit 3) → 1회차 수정 `c78f79b`(검수 세션, 사용자 지시) → 새 세션 L3 좁힌 재검수 REV-051 **PASS** | PR #117 |
| REV-051 | FU-018 REV-050 1회차 수정(`c78f79b`) L3 좁힌 재검수 | B | L3 | **PASS**(blocker 0, should-fix 0, nit 1), 투포인터 동치 0/20000 불일치·선형 확인, pytest 3467 passed, push CI 52909884882 success(격리 5·POSIX symlink 2 통과) | PR #117 |
| MEAS-007 | INJ-N03 실데이터 비교 재현(T-303 C14, lab 새 run 2개) | Main | L1 | `compare` REGRESSION · gate BLOCKED(Judge PASS), `pytest-postgres` 141→128 DISAPPEARED 13, LLM 호출 0 | N/A(문서 기록) |
| INC-001 | T-108 스파이크 스크립트의 요청 본문 메타데이터 전송 | M | S10 | 영향 낮음, 재발 방지 완료 | N/A(문서 기록) |

## 공통 조건 (REV-001~003)
- **검수자**: 구현 세션과 분리된 새 서브에이전트 세션(Claude Opus 5.5). 읽기 전용이며 코드 수정, GitHub 코멘트, 외부 전송은 하지 않았다.
- **대상 확인**: 각 검수는 PR head 커밋의 worktree에서 `qa_agent.__file__`가 그 worktree를 가리키는지 먼저 확인했다(FOUNDATION B-2). 잘못된 import 경로는 0건이었다.
- **환경**: Windows 11, Python 3.12.10, `ruff check`, `pytest -q -p no:cacheprovider tests`.
- **통합 확인(Main)**: 병합 전에 세 PR을 임시 worktree에서 함께 병합했다. 충돌 없이 ruff 통과, pytest 307 passed였다. 각 병합 뒤에는 병합된 `main`에서 ruff와 전체 pytest를 다시 실행했다.
- **보안 검사(Main, 병합 전 PR 전체 diff)**: 문구 스캔 0건, 실제 토큰 리터럴 0건(탐지 정규식과 `{{FAKE:…}}` 자리표시자만), 이메일은 예약 도메인만, 사용자 경로는 합성 값만, 개인 식별 정보 0건.

## REV-001 T-103 SafeXml (AC-007)
- **대상**: 기준 `24981d8` → `180dd00`(1차), `ed8be76`(수정).
- **1차 판정 REVISE**(블로커 없음)
  - `parse_xml_file`: 경로에 NUL 문자가 있으면 `ValueError`가 밖으로 나간다. AC-007의 "예외 없이 거부" 위반이다. Main이 재현했다.
  - "크기 초과 파일은 읽지 않는다" 테스트가 구현이 쓰지 않는 `Path.read_bytes`를 막고 있어 퇴행을 잡지 못한다.
  - nit: 금지 import 검사가 하위 패키지를 보지 않는다.
- **수정 및 재검증(Main)**: 3건 모두 반영됐다. 변이 2종을 확인했다. 크기 검사를 제거하면 `test_oversize_file_rejected_without_reading_it`가 실패하고, NUL 예외 처리를 되돌리면 `test_nul_in_path_is_rejected_not_raised`가 실패한다. PR head에서 ruff 통과, pytest 99 passed.
- **확인된 사항**: defusedxml 0.7.1 설치본에서 `forbid_dtd` 등 인자를 확인했다. 결과에 입력 내용·경로·URI가 없다. NOT_RUN 매핑은 동결 계약(`CheckStatus.NOT_RUN`, `evidence_unreadable`)을 그대로 쓴다.
- **병합 후**: `main` `801868d`에서 ruff 통과, pytest 178 passed. push CI run `50786631131` success.
- **미실시**: 줄기 보고의 변이 7건·2건은 재현하지 않았다. Linux 특수 파일 경로는 확인하지 않았다.

## REV-002 T-201 Collector·RawStore·verify-archive·DiffSource (AC-001~004)
- **대상**: 기준 `24981d8` → `daacd2a`.
- **판정 PASS**(블로커 없음)
  - AC-001: 실제 백업 artifact를 가짜 GitHub로 재수집하니 artifact 5개의 sha256이 백업과 같았다. 테스트는 skip 없이 실행됐다.
  - AC-002: 재수집 시 created·replaced가 0이다. "DB 행 수"는 T-302 범위다.
  - AC-003: 수집 쪽만 확인했다. NOT_RUN 판정은 T-104 범위다.
  - AC-004: 1바이트 변조 시 rc=1과 `MISMATCH`, MANIFEST가 없으면 rc=2다.
  - `evidence-archive`: 검수 후에도 MANIFEST 검증 145개가 OK였다.
  - 토큰: 환경변수에서만 읽고, repr·오류 메시지에 값이 없다.
  - 테스트는 MockTransport만 쓴다.
- **should-fix**: FU-002(만료 신호를 디스크 목록에 의존), FU-003(대소문자만 다른 경로 중복). 둘 다 검수자가 임시 디렉터리에서 재현했다. 경미 3건은 FU-004.
- **병합 후**: `main` `33d89cd`에서 ruff 통과, pytest 133 passed. push CI run `50783549664` success.
- **미실시**: 실제 GitHub API 동작(만료 artifact가 목록에 남는지, 로그 410, 리다이렉트 형식). 첫 실호출은 승인 후 한다.

## REV-003 T-106 입력 가드레일 (AC-034, AC-035, AC-037, L3)
- **대상**: 기준 `24981d8` → `1f0c013`(1차), `18d0cc8`(2차), `02a286b`(3차).
- **1차 REVISE**
  - blocker: 따옴표 안 비밀번호가 공백·`,`·`;`에서 끊겨 뒷부분이 남는다.
  - should-fix:
    - `Authorization: token <값>`의 값이 남는다.
    - 공백이 든 Windows 사용자 이름의 성이 남는다.
    - 비밀 환경변수 값의 인코딩 변형이 부족하다.
    - 약한 Sanitizer를 주입하면 잔여 검사가 무력화된다.
  - 잔여 검사가 같은 탐지기를 다시 돌리기 때문에 부분 마스킹이 "잔여 0건"으로 통과해 전송됐다.
  - 4종은 Main이 재현했다.
- **2차 REVISE**
  - 1차 지적과 nit은 모두 수정됐다.
  - 새 누출 2건이 나왔다: 키 이름에 접두가 붙은 경우(`HTTP_AUTHORIZATION=Token …`, `headers[Authorization]=token …`)와, 공백이 든 이름 뒤에 64자 넘는 문장이 이어지는 경우다.
  - 두 건 모두 `guarded_send`에서 실제 전송됐다. Main이 재현했다.
- **3차 PASS**
  - 의도한 수정 3건(AUTH_HEADER, 사용자 경로, PHONE 과마스킹)을 확인했다.
  - 같은 계열 변형 20여 종을 확인했다(Proxy-Authorization, JSON 이스케이프, PowerShell 해시 테이블 등).
  - 이전 수정의 회귀는 없었다. 삭제되거나 약화된 테스트·코퍼스 사례도 없었다.
  - Main도 지난 누출 사례를 직접 재실행해 마스킹을 확인했다.
- **AC**:
  - AC-034: 코퍼스 전부 마스킹되고, 모든 종류에 정상·변형 사례가 있다.
  - AC-035: 잔여 탐지나 Sanitizer 예외가 있으면 MockTransport 요청 0회로 `BLOCKED_BY_GUARDRAIL`. 감사 기록이 실패해도 전송하지 않는다.
  - AC-037: 감사 기록에 시각·릴리즈·결정·SHA-256·크기·건수만 있고 본문은 없다.
- **성능**: 3차 검수자가 새 정규식을 겨냥한 12,000자 적대 입력 25종을 돌렸고, 최악 0.050초였다. 1차 보고의 "48,000자 0.1초 이하" 주장은 특정 입력에서 0.6초로 측정되어 맞지 않았다(12,000자 상한에서는 문제없음). 이후 `_covered`를 이분 탐색으로 바꿨다.
- **병합 후**: `main` `60a8865`에서 ruff 통과, pytest 363 passed. push CI run `50789749871` success.
- **남은 경미 사항**: FU-001.
- **범위 밖 한계**: 대문자로 바뀐 비밀값, 이중 URL 인코딩(DEC-021).
- **미실시**: 실제 be-myagent 전송 경로(T-109a 범위), 실제 CI 로그에서의 재현율.

## REV-004 T-102 JUnit 어댑터 (AC-005, AC-006, L1)
- **대상**: 기준 `801868d` → `97ffd0f`(1차), `77acc5c`(수정). 병합 `ec86c27`(PR #18, 2026-12-21 KST). fixture 줄바꿈 고정은 PR #19(`e925b8f`).
- **검수자**: Main 세션의 재검증이다. L1이라 독립 검수 대상이 아니다. 재검증 당시 Main 세션의 모델 기록은 남아 있지 않다(미정).
- **1차 CI 실패**(`97ffd0f`, push run `50816520732`, PR run `50821088151`)
  - `test_ac006_cp949_console_does_not_break_parsing_or_utf8_output`이 Linux에서 실패했다(`assert b'utf-8' == b'cp949'`, 1 failed, 437 passed, 2 skipped).
  - 원인: 자식 프로세스를 `-I`로 실행해서 `PYTHONIOENCODING`이 무시됐다. 한국어 Windows 로캘에서만 우연히 통과했다.
- **수정**(`77acc5c`)
  - 자식 프로세스를 `-s`로 실행하고, 스크립트 안에서 `sys.stdout/stderr.reconfigure(encoding="cp949")`로 인코딩을 직접 지정한다.
  - 부모의 `PYTHONIOENCODING`을 cp949·utf-8 두 값으로 매개변수화해 호스트 로캘과 무관함을 확인한다.
  - 자식이 이 checkout의 `src`에서 `qa_agent`를 import했는지 부모와 자식 양쪽에서 확인한다.
  - Playwright 제목 구분자 U+203A는 cp949에 없어서 콘솔에 그대로 출력하면 예외가 난다. 콘솔 출력은 `errors="replace"`를 써야 한다(T-107 인계).
- **Main 재검증 PASS**(PR #18 본문 기준)
  - 줄기 venv에서 `qa_agent.__file__`를 확인했다. ruff check·format 통과.
  - AC-005: 정규식으로 따로 센 값, 테스트 기대값, SUT README 수치(unit 227+1 skip, postgres 141, vitest 123, e2e 5)가 일치했다.
  - 변이 4종(skip 판정, 선언 합계 대조, error>failure 우선순위, 루트 태그)을 테스트가 모두 잡았다. 줄기 보고의 변이 13종(12종 검출, 1종 등가)은 재현하지 않았다.
  - fixture: 이메일은 `.invalid`, IP는 문서용 대역·루프백, DB URL은 자리표시 자격증명, 경로는 `/home/runner`뿐이었다. 토큰·전화번호 0건. 변경 경로는 줄기 A 허용 경로뿐이었다.
  - 재검증 중 Windows 체크아웃(`core.autocrlf=true`)에서 fixture XML이 CRLF로 바뀌어 MANIFEST sha256과 맞지 않는 것을 찾았다. PR #19에서 `.gitattributes`에 `tests/fixtures/junit/** -text`를 넣었다. 파싱 결과에는 영향이 없다.
  - PR 본문의 "pytest 440 passed"는 수정 전 head를 Windows에서 실행한 값으로 보인다(추정). 수정 커밋이 테스트를 2개 늘렸다.
- **기록 시 재실행(Main, 2026-12-22)**: 전용 venv, `qa_agent.__file__`가 검수 worktree를 가리킴. Windows 11, Python 3.12.10.
  - `77acc5c`와 `ec86c27` 모두 ruff 통과, pytest 442 passed. `tests/unit/parsers/test_junit_adapters.py`는 79 passed.
  - `ec86c27` 체크아웃의 fixture XML 6개 sha256이 모두 `evidence-archive/MANIFEST.sha256` 항목과 일치했다. 보관본 MANIFEST 검증은 145개 OK다.
- **CI**: `77acc5c` push run `50822180861`, PR run `50822191771` success. 병합 후 `main` `ec86c27` push run `50823737093` success(440 passed, 2 skipped). skip 2건은 `evidence-archive/`가 없는 CI 환경에서 건너뛰는 importer 테스트다(FOUNDATION B-2 규칙대로 보관본 전체 실행은 로컬에서 한다).
- **미실시**: 줄기 보고의 변이 13종 재현.

## 공통 조건 (REV-005·006)
- **검수자**: 구현 세션과 분리된 새 대화형 세션(Claude Opus 5.5). 읽기 전용이며 코드 수정, GitHub 코멘트, 외부 전송은 하지 않았다. REV-005의 재검증은 같은 Task의 국소 수정이라 같은 검수 세션에서 이어서 했다.
- **대상 확인**: 검수 대상 커밋마다 detached worktree와 별도 venv를 만들었다. `qa_agent.__file__`가 그 worktree를 가리키는지 먼저 확인했고, 잘못된 import 경로는 0건이었다(FOUNDATION B-2).
- **환경**: Windows 11, Python 3.12.10, httpx 0.29.0, `ruff check`, `ruff format --check`, `pytest -q -p no:cacheprovider tests`.
- **탐침·변이**: 탐침 스크립트는 저장소 밖 임시 디렉터리에서 실행했다. 변이 시험은 임시 통합 worktree에서 한 번에 하나씩 적용하고 되돌렸다. 시험 후 `git status`에 변경이 없음을 확인했다.
- **통합 확인**: `main` `e1daa74`에 FU-001(`224dad7`)과 T-109a(`ad39502`)를 함께 병합했다. 충돌 없이 ruff 통과, pytest 564 passed였다.
- **보안 검사(추가된 줄 전체)**: 실제 토큰 형식 0건, 예약 도메인이 아닌 이메일 0건, 개인 식별 정보 0건. 사용자 경로는 기존 합성 값(`C:\\Users\\Fixture …`)뿐이다. 커밋 작성자는 noreply다.
- **병합 전 보안 검사(Main, 세 브랜치의 추가된 줄)**: 문구 스캔 0건, 실제 토큰 형식 0건, 비예약 이메일 0건, 사용자 경로는 합성 값만, 커밋 작성자 noreply.
- **병합(Main, 2026-12-22)**: PR #21(FU-001, `779300e`) → PR #22(T-109a, `aed34e9`) 순서. PR CI는 둘 다 success(run `51076952037`, `51076999238`).
- **병합 후**: `main` `aed34e9`에서 ruff 통과, pytest 564 passed(전용 venv, `qa_agent.__file__`이 검수 worktree를 가리킴). push CI run `51077184235`(`779300e`), `51077247770`(`aed34e9`) success.

## REV-005 T-109a LLM Provider·호출 제한·분석 기록 (AC-021, AC-022, AC-025, AC-039, AC-040, L3)
- **대상**: 기준 `b74d990` → `edccb8a`(1차), `ad39502`(수정).
- **1차 판정 REVISE**(블로커 없음)
  - R1: LLM 테스트 3개 파일이 `from conftest import …`를 써서 테스트 수집 결과가 실행 순서에 따라 달라진다. `pytest tests/unit/llm tests/unit/guardrails`는 3 errors였다(`guardrails`의 `conftest`로 연결됨). 전체 실행은 알파벳 순서 덕분에 통과했다.
  - R2: `BeMyAgentProvider.transmit`는 "HTTP 문제로 예외를 내지 않는다"는 계약을 어겼다. HTTP 200의 깨진 gzip 본문은 `httpx.DecodingError`, 깊게 중첩된 JSON 본문은 `RecursionError`로 밖에 나왔다. analyzer가 이를 `PROVIDER_ERROR`로 받아 안전 쪽으로 실패했지만 분류가 맞지 않았다.
  - R3: `parse_triage_output`도 깊은 중첩 텍스트에서 `None` 대신 `RecursionError`를 냈다(analyzer 결과는 `VALIDATOR_ERROR`). T-110 Validator가 이 함수를 그대로 쓴다.
  - 세 건 모두 검수자가 MockTransport로 재현했다.
- **1차에서 확인된 사항**
  - 전송 경로는 `guarded_send` 하나뿐이다. 정적 검사가 있고, 우회하는 변이를 넣으면 테스트가 실패한다.
  - 감사 기록 쓰기가 실패하면 전송 0회에 예외가 난다.
  - 단일 대상 변이 16종(재시도 횟수 3종, 분당 슬롯 제거, 동시성 잠금 제거, 빈 Sanitizer, 가드 우회, 클러스터 상한 제거, 검증기 예외 시 수용, 리다이렉트 따라가기, repr에 키 노출, 안내문을 정상으로 처리, 상한 70 허용, 백오프 제거, FU-001 2종)을 테스트가 모두 잡았다.
- **수정 및 재검증 PASS**(`ad39502`)
  - R1: 공용 상수와 헬퍼를 `tests/unit/llm/llm_fixtures.py`로 옮겼고, `conftest`를 이름으로 import하면 실패하는 테스트를 추가했다. 정순, 역순, 파일만 섞은 실행, `tests/unit`, `tests` 모두 통과했다.
  - R2: 요청을 스트리밍으로 보내고 2xx일 때만 상태 코드를 안 상태에서 본문을 읽는다.
    - 깨진 gzip은 `INVALID`/`BODY_UNDECODABLE`, 깊은 중첩은 `INVALID`/`BODY_NOT_JSON`이다.
    - 본문을 읽다가 시간이 초과되면 `TIMEOUT`(상태 200), 연결이 끊기면 `TRANSIENT`, 그 밖의 httpx 오류는 `FATAL`/`REQUEST_ERROR`다.
    - 검수자가 실제 스트림 응답으로 확인한 결과, 429·503은 본문을 읽지 않은 채 `TRANSIENT`이고 Retry-After 7초를 지킨다.
  - R3: `RecursionError`에서 `None`을 돌려준다. analyzer 결과는 `PROVIDER_INVALID`/`NOT_TRIAGE_JSON`이다.
  - 테스트 8개가 추가됐고, 삭제되거나 약해진 테스트·assert는 0건이다. 변경 경로는 `src/qa_agent/llm/`과 `tests/unit/llm/`뿐이다.
  - fix head에서 ruff 통과, llm 폴더 포맷 통과, pytest 475 passed.
  - 변이 21종(1차 16종 + 수정 3건을 되돌리는 5종)을 모두 잡았다. 리다이렉트 변이도 잡혀서, 스트리밍 전송에서도 `follow_redirects=False`가 유지된다.
- **AC**
  - AC-021: 스키마에 맞는 응답은 `ACCEPTED`로 기록된다. 근거 실존·값 집합 검사는 T-110 Validator 범위다.
  - AC-022: 2xx인데 답이 아닌 응답(안내문, JSON 아님, 응답 경로 없음, 스키마 위반)은 `PROVIDER_INVALID`이고 1회 재시도한다. 이후에도 실패하면 `TO_INVESTIGATE`다. HTTP 200 안내문 사례는 끝까지 실행하는 테스트가 있다.
  - AC-025: 시도마다 provider, release, prompt 버전, input_hash(전송 감사와 같은 SHA-256), HTTP 상태, 지연시간, 결과, 사유가 `analysis.jsonl`에 남는다.
  - AC-039: 키 문자열이 분석 기록, 전송 감사, repr, stdout·stderr, 로그 캡처, 전송 본문 어디에도 없다. 키가 든 응답 본문과 예외 메시지로도 시험했다.
  - AC-040: 동시성 1(시도 전체에 잠금), 분당 상한 기본 20(70 이상 거부), 429·408·5xx·연결 오류는 지수 백오프 최대 3회(Retry-After 반영, 상한 60초), 타임아웃 1회 재시도, 실행당 클러스터 상한 20이다.
- **기록 사항(조치 불필요)**
  - T-110 전에는 `ACCEPTED` 출력이 개인정보 재검사(PRIV-003) 없이 `analysis.jsonl`에 저장된다. T-110이 실제 호출(T-109b)보다 먼저 들어가는 순서라 실제 응답에는 해당하지 않는다.
  - `TriageAnalyzer(environ={})`를 넘기면 비밀 환경변수 값 마스킹이 꺼진다. 테스트용 연결점이므로 T-112 CLI는 기본값(`None`)을 써야 한다.
  - 응답 크기 상한(1MB)은 본문을 다 읽은 뒤에 검사한다. 압축을 풀면 50MB가 되는 응답은 0.67초 만에 `BODY_TOO_LARGE`로 거부됐다.
  - 감사·분석 기록 쓰기가 실패하면 `analyze`가 예외를 낸다(안전 쪽). 호출하는 쪽(T-112)이 처리해야 한다.
- **미실시**: 실제 be-myagent 응답 형식과 세션 동작(T-108 스파이크, T-109b), 여러 스레드에서의 실측(잠금은 단위 테스트로만 확인).

## REV-006 FU-001 입력 가드레일 후속 수정 (T-106 REV-003 후속, AC-034, L3)
- **대상**: 기준 `b74d990` → `224dad7`.
- **판정 PASS**(블로커 없음)
  - ① 따옴표로 감싼 authorization 키 뒤에 `,` 구분자를 허용했다(튜플·리스트 형태, bytes, JSON 이스케이프, 값이 다음 줄에서 시작하는 경우).
  - ② 문자 뒤의 `.` 다음에 오는 번호(`Tel.`, `No.`)를 탐지한다. 숫자 뒤의 `.`(소수)만 막는다.
  - ③ 가드레일 파일 3개에 `ruff format`을 적용했다. 남은 미포맷 6개는 줄기 C의 `collect` 파일이다.
  - 새 코퍼스 변형 5건은 `main` 코드에서는 전부 누출되고 이 브랜치에서는 전부 마스킹된다(검수자 재실행). 새 유지 사례 2건(따옴표 없는 authorization 단어, 소수)은 바뀌지 않는다.
  - 완화 없음: 전화번호 시작 조건은 막는 경우만 줄어서 이전보다 더 많이 가린다. 기존 `:`·`=` 구분자도 그대로다. 삭제되거나 약해진 테스트·코퍼스 사례는 없다.
  - 성능: 새 정규식을 겨냥한 12,000자 적대 입력 8종에서 최악 0.035초였다.
  - 변이 2종(`,` 구분자 제거, 전화번호 `.` 조건 되돌리기)을 테스트가 잡았다.
  - PR head에서 ruff 통과, pytest 373 passed.
- **남은 경미 사항(백로그 후보)**: 유니코드 따옴표(`“authorization”, “token X”`), 백틱, `;`로 구분한 쌍은 아직 값이 남는다. `token`·자체 방식 값에만 해당하고 Bearer·Basic은 BEARER 탐지기가 잡는다. 값 문자열 안에 줄바꿈이 든 인위적 형태도 남는다.
- **미실시**: 실제 CI 로그에서의 재현율.

## 공통 조건 (REV-007·008)
- **검수자**: 구현 세션과 분리된 대화형 세션(Claude Opus 5.5)이 재검수와 재확인을 맡았다. 읽기 전용이며 코드 수정, GitHub 코멘트, 외부 전송은 하지 않았다. 재확인은 같은 Task의 국소 수정이라 같은 검수 세션에서 이어서 했다.
- **1차 검수**: 재검수 세션보다 먼저 별도의 새 대화형 세션(Claude Opus 5.5)이 했다. 구현 세션(Claude Sonnet 5.5)과 분리돼 있었다. 판정 시점까지 읽기 전용이었고 GitHub 코멘트와 외부 전송은 하지 않았다. 아래 값은 그 세션이 남긴 초안(저장소 밖)에서 옮겼다.
  - 환경: Windows 11, Python 3.12.10, pydantic 2.14.4, ruff 0.17.8, `ruff check .`, `pytest -q -p no:cacheprovider tests`.
  - 대상 확인: 검수 대상 커밋마다 detached worktree를 만들었다. 줄기 C의 venv에 `PYTHONPATH`를 그 worktree의 `src`로 주었고, 실행할 때마다 `qa_agent.__file__`가 그 worktree를 가리키는지 확인했다. 잘못된 import 경로는 0건이었다. FOUNDATION B-2가 요구하는 별도 venv는 아니지만 import 위치는 매번 확인했다.
  - 탐침·변이: 스크립트는 저장소 밖 `D:\dev-tmp\rev-c`에서 실행했다. 변이는 임시 worktree에서 한 번에 하나씩 적용하고 되돌렸다. `evidence-archive`는 검수 전후와 실제 보관본을 가져온 뒤에 MANIFEST 검증 OK였다.
  - 통합 시험: `main` `ec86c27`에 1차 head 두 개를 함께 병합하니 ruff 통과, pytest 502 passed였다. 수정 후 `main` `e1daa74`에 `41334fb`·`9985c91`을 함께 병합하니 ruff 통과, pytest 519 passed였다.
- **절차 메모**: AGENTS 규칙은 검수자가 코드를 고치지 않는 것이다. 1차 지적의 수정 커밋(`b78daaa`, `9985c91`, `41334fb`)은 사용자 지시로 1차 검수 세션이 작성했다. 그래서 수정분의 판정은 그 세션이 아니라 이 재검수 세션이 내렸다.
- **대상 확인**: 검수 대상 커밋마다 detached worktree를 만들었다. 메인 venv에 `PYTHONPATH=src`를 주고 실행했으며, 먼저 `qa_agent.__file__`가 그 worktree의 `src`를 가리키는지 확인했다(FOUNDATION B-2). 잘못된 import 경로는 0건이었다.
- **환경**: Windows 11, Python 3.12.10, ruff 0.17.8, `ruff check src tests`, `ruff format --check`, `pytest -q -p no:cacheprovider`.
- **탐침**: 탐침 스크립트는 저장소 밖 임시 디렉터리(`D:\dev-tmp\review-c`)에서 합성 데이터로만 실행했다. `evidence-archive/`는 읽기만 했다.
- **ruff format**: 두 브랜치 모두 미포맷 파일 9개가 나온다. `main`과 같은 9개 파일(collect 6개, guardrails 3개)이라 이번 변경에서 생긴 것이 아니다. eval 파일은 모두 포맷돼 있다.
- **보안 검사(추가된 줄 전체)**: 실제 토큰 형식 0건, 이메일 0건(noreply 제외), 전화번호 형식 0건. 정규식에 걸린 것은 `@pytest` 데코레이터 오탐뿐이다.
- **통합 확인(Main)**: `main` `de391fb`(줄기 B 병합 후)에 `41334fb`와 `9cea2af`를 함께 병합하니 충돌 없이 ruff 통과, pytest 645 passed였다.
- **병합 전 보안 검사(Main, 두 코드 브랜치와 이 기록의 추가된 줄)**: 문구 스캔 0건, 실제 토큰 형식 0건, 비예약 이메일 0건(`@pytest` 데코레이터만), 사용자 경로·개인 식별 정보 0건, 커밋 작성자 noreply.
- **병합(Main, 2026-12-22)**: PR #24(FU-002·003, `5ca1bf4`) → PR #25(T-207a, `7987db6`) 순서. PR CI는 둘 다 success(run `51079419754`, `51079431185`).
- **병합 후**: `main` `7987db6`에서 ruff 통과, pytest 645 passed(전용 venv, `qa_agent.__file__`이 검수 worktree를 가리킴). push CI run `51079686362`(`5ca1bf4`), `51079760159`(`7987db6`) success.

## REV-007 FU-002·FU-003 Collector 후속 수정 (T-201 REV-002 후속, AC-003, L1)
- **대상**: 기준 `b74d990` → `88323d4`(1차), `41334fb`(경미 반영).
- **1차 판정 PASS**(`88323d4`, 블로커 없음, 경미 1건)
  - ruff 통과, pytest 369 passed.
  - 변이 5종을 모두 잡았다: collector `lower()` 제거, RawStore 대소문자 검사 제거, 이전 `artifacts.log` 만료 규칙 복원, 디스크 기준 artifact 이름, 디스크 기준 log attempt.
  - 실제 보관본 20개 run을 임시 저장소로 가져와 이전 규칙과 비교했다. 만료 판정이 바뀐 run은 0건이었다.
  - 경미 1건: 백업 가져오기에서 `artifacts_expired`가 무엇을 뜻하는지 적어야 한다. `41334fb`에서 주석과 docstring으로 반영했다. 필드 계약은 바꾸지 않았다. 반영 후 ruff 통과, pytest 369 passed.
- **재검수 판정 PASS**(`41334fb`)
  - FU-002: artifact 이름과 log attempt를 디스크 목록(`iterdir`/`glob`) 대신 MANIFEST 항목에서 뽑는다. 만료는 "목록에 든 artifact 0개"를 기준으로 하며, MANIFEST에 없는 `artifacts.log`는 더 이상 판단에 쓰지 않는다. 테스트 2건이 이를 확인한다(목록에 없는 로그를 넣어도 만료가 바뀌지 않고, 디스크에만 있는 디렉터리와 로그 파일은 이름에 들어가지 않으며 저장도 되지 않음).
  - 실제 백업 확인: `evidence-archive` run 20건에서 바꾸기 전 기준(로그 문구 + 이름 0개)과 바꾼 후 기준(목록에 든 artifact 0개)을 비교했다. 결과가 같았고 만료는 `46344944384` 1건뿐이다. AC-003의 대상 run은 그대로 만료로 남는다.
  - 의미 변화: 백업 기준으로는 "만료"와 "처음부터 업로드 없음"을 구분할 수 없어 둘 다 `artifacts_expired=True`가 된다. GitHub 수집 경로는 API의 만료 표시를 그대로 쓴다. 어느 쪽이든 증거가 없는 상태이므로 PASS가 될 수 없다. 이 차이는 `CollectionIndex` 주석에 적혀 있다.
  - FU-003: `RawStore.put_many`는 대소문자만 다른 경로를 거부한다. 같은 배치 안에서도, 이미 저장된 항목과 비교해서도 거부하며, 거부 시 아무것도 쓰지 않는다. collector는 artifact 이름을 소문자로 바꿔 중복을 검사한다. 같은 경로를 다시 넣으면 여전히 `unchanged`로 처리된다. 테스트 4건이 있다.
  - PR head에서 ruff check 통과, pytest 369 passed. 브랜치 CI run `51071944088` success.
- **경미(조치 불필요)**: 대소문자 비교에 `str.lower()`를 쓴다. `casefold`나 NTFS 대문자 표와 다른 특수 문자(예: `ß`)는 다르게 판단할 수 있다. safe_zip과 같은 기준이고 artifact 이름에서는 실제로 쓰이지 않는다.
- **남은 항목**: FU-004(경미 3건)는 이번 범위가 아니다.
- **미실시**: 실제 GitHub API 수집(REV-002와 같음).

## REV-008 T-207a 평가 데이터셋 로더·채점기·결과 저장 (AC-031, AC-032, L2)
- **대상**: 기준 `b74d990` → `f4e433f`(1차), `b78daaa`·`9985c91`(1차 수정), `9cea2af`(재검수 수정).
- **1차 판정 REVISE**(`f4e433f`, 블로커 없음, AC 충족)
  - ruff 통과, pytest 417 passed(eval 54개). 변이 26종 중 23종을 잡았다. 살아남은 3종은 아래 should-fix 2·3과 행 순서 nit에 해당한다.
  - should-fix 1·2는 1차 검수자가 재현했다. 규칙 행에 `pack_chars`가 없으면 `ScoringError`가 났다. ACCEPTED 1건과 PROVIDER_ERROR 3건의 근거 유효율이 1.0으로 계산됐다.
  - should-fix
    - 규칙으로 처리한 행은 LLM 전용 필드(`pack_chars`, `suspected_files`)를 비워 둘 수 있어야 한다. 그런데 "일부만 채워진 필드" 검사에 걸려 채점할 수 없었다.
    - 근거 유효율 분모가 응답 수였다. 오류나 차단이 분모에서 빠져 실패가 많을수록 값이 좋아 보였다.
    - False PASS 조건(정답이 PASS인 케이스를 PASS로 보고)을 시험하지 않았다.
  - nit
    - LLM 호출 절감률을 클러스터 단위로 run마다 한 번만 센다.
    - 행 순서 테스트를 출력 바이트로 비교한다.
    - `eval score`에 VERIFICATION 기록 해시를 필수로 요구한다.
    - BOM이 있으면 거부한다.
    - `llm_calls_sent`를 추가한다.
- **1차 수정**(`b78daaa`, `9985c91`)
  - 근거 유효율 주 지표를 ACCEPTED / LLM 시도 전체(PROVIDER_ERROR·BLOCKED_BY_GUARDRAIL 포함)로 바꿨다. 응답 대비 값은 진단용 보조 지표다.
  - 규칙 행에 outcome이 있거나 LLM 행에 outcome이 없으면 거부한다.
  - 클러스터 수는 run마다 한 번 센다. 같은 run의 케이스가 서로 다른 값을 적으면 거부한다.
  - `--labels-sha256`·`--splits-sha256` 필수(해시마다 따로 시험)이며, `--force`로 다시 동결해도 바뀐 라벨은 거부된다.
  - BOM 거부, 결과 스키마와 채점기 버전 2.
  - 1차 검수 세션이 수정 후 확인한 결과: ruff 통과, pytest 434 passed, 변이 38종(1차 26종 + 수정분 12종)을 모두 잡았다. 처음에는 "해시 하나만 선택 인자로 바꾸는" 변이가 살아남아 `9985c91`로 테스트를 보강했다.
  - EVALUATION_PLAN v0.4: 근거 유효율 분모, 절감률 집계 단위, 압축률 대상, 토큰 지표의 호출 수를 명시했다. **근거 유효율 분모 변경은 프로젝트 오너가 결정했다(2026-12-22 재검수 중 오너 확인).** 이 파일은 줄기 C의 허용 경로 밖이지만 오너 결정을 반영한 동결 전 변경이다.
- **재검수 판정 REVISE**(`9985c91`, 경미 1건)
  - 1차 지적은 모두 반영됐다. ruff check 통과, pytest 434 passed.
  - 탐침 8종 중 필드를 빠뜨린 4종은 모두 거부됐다.
  - 남은 경미 사항: 규칙 처리(`handled_by="RULE"`) 행이 `pack_chars`나 `suspected_files`를 가지고 있어도 거부하지 않았다. 검수자 재현 결과는 아래와 같다.
    - LLM 행(r1)을 RULE로 바꾸고 outcome만 지우면 채점이 통과한다. 근거 유효율이 0.50에서 0.67로, LLM 시도 수가 4에서 3으로 바뀐다.
    - 규칙 행에 `pack_chars`를 넣으면 압축률 계산에 들어간다(n이 4에서 5).
    - 실행기(T-207b)도 이 프로젝트 코드라 당장 위험하지는 않다. 다만 "빠뜨려서 좋아 보이면 안 된다"는 원칙에 빈틈이 남는다. 수정이 작고 T-207b가 이 코드 위에 바로 올라가므로 FU로 넘기지 않고 같은 브랜치에서 고치도록 했다.
  - 문구 불일치: 계획서는 압축률 대상을 "LLM으로 보낸 케이스"라고 적었지만, 코드는 pack을 만든 케이스(가드레일 차단 포함)를 쓴다.
- **재확인 PASS**(`9cea2af`)
  - 규칙 행이 outcome, `pack_chars`, 비어 있지 않은 `suspected_files` 중 하나라도 가지면 거부한다. 이 검사는 필드 일치 검사보다 먼저 실행된다. `suspected_files=[]`는 허용한다.
  - records.py의 실행기 계약 문구를 "비워야 한다"로 고쳤다. EVALUATION_PLAN 압축률 문구는 "pack을 만든 케이스(LLM 경로 케이스, 가드레일 차단 포함)"로 바꿨다(오너가 수정 지시로 승인한 한 줄, 버전 v0.4 유지).
  - 바뀐 파일 4개는 모두 허용 범위 안이다. 테스트 4건이 추가됐고, 삭제되거나 약해진 테스트·assert는 0건이다.
  - 탐침 재실행: 위 2건이 각각 `r1 …has pack_chars`, `e1 …has pack_chars`로 거부된다. 기준 값(근거 유효율 0.5, 압축률 n 4, hit@1 0.5)은 바뀌지 않았다.
  - ruff check 통과, eval 파일 9개 포맷 통과, pytest 438 passed. 브랜치 CI run `51075096599` success.
- **AC**
  - AC-031: 동결 후 라벨이 바뀌면 `eval score`가 rc=1과 REFUSED를 내고 결과 파일을 쓰지 않는다. 다시 동결한 경우도 같다. 해시 인자가 없으면 rc=2다.
  - AC-032: 같은 입력으로 다시 채점하면 결과 바이트가 같다. 행 순서와 라벨 파일 순서가 결과에 영향을 주지 않는다. 결과에 시각이 없다. 바뀐 결과는 `--overwrite` 없이 덮어쓰지 않는다.
- **기록 사항(조치 불필요)**
  - 규칙으로 처리한 PRODUCT·TEST 케이스는 파일을 제시하지 않으므로 hit@k에서 오답으로 센다(보수적, 테스트 있음).
  - 채점기는 `handled_by` 값이 사실인지 확인할 수 없다. 모순되는 조합만 거부한다. 실행기(T-207b)는 records.py의 계약을 지켜야 한다.
- **미실시**: 실제 라벨(T-206)과 실제 실행기 출력(T-207b)으로 채점하지 않았다. 합성 데이터만 썼다.

## REV-009 T-104 정책 TOML + Judge (AC-003, AC-008~012, AC-024 관련, L2)
- **대상**: 기준 `68536a4` → `131f75f`(1차), `902fc87`(1차 REVISE 반영). 브랜치 `s-a/t-104-judge`.
- **1차 판정 REVISE**(`131f75f`, blocker 없음, should-fix 3건)
  - ruff 통과, pytest 734 passed. 보관본 없는 환경 모사에서는 731 passed, 3 skipped.
  - 보관본 20개 run을 qa_agent 코드 없이 stdlib만으로 독립 계산해 골든과 대조했다. 20/20 일치했고, 실패 run 5건은 `evidence-archive/README.md` 색인과 같다.
  - 변이 20종 중 18종 검출. 생존: M14(선택 검사 FAIL 무시), M17(neutral/timed_out job을 success로 취급). 우회 탐침에서 빨간 CI가 PASS가 되는 경로는 0건이다.
  - should-fix
    1. 선택 검사 FAIL 테스트가 실제로는 필수 검사 실패를 쓴다.
    2. GitHub 부분 만료(`artifacts_expired`가 any 기준)일 때, 없는 job과 업로드되지 않은 artifact의 사유가 `evidence_expired`로 붙는다.
    3. 이전 attempt artifact로 PASS가 나와도 흔적이 없다.
- **오너 결정(2026-12-23)**
  - (a) 백업 만료는 `evidence_expired` + run 사유 `artifact_absence_cause_unknown`.
  - (b) 만료 특례는 "OK인 artifact 0개"일 때만 적용한다. 별칭은 두지 않는다.
  - (c1) 설명되지 않는 빨간 job·run은 BLOCKED.
  - (c2) attempt 선택 규칙은 유지하고, `k < job attempt`이면 `check:<id>:evidence_from_attempt:<k>`를 남긴다. job id 비교로 엄격화하지 않는다.
  - (c3) 선택 검사 FAIL이면 run FAIL.
  - 나머지 nit 5건은 범위 밖이다.
- **재검수 판정 PASS**(`902fc87`)
  - should-fix 1~3과 nit 테스트 2건(AC-010 pytest-postgres, 특이한 job 결론)이 결정대로 반영됐다.
  - 삭제되거나 약화된 assert는 없다. 바뀐 테스트 1건은 오히려 강해졌다(필수 검사는 모두 green, 선택 검사만 FAIL, 사유 목록 일치).
  - ruff check 통과. pytest 745 passed. 무효 보관본 경로에서는 742 passed, 3 skipped(사유 표시).
  - 변이 26종을 모두 검출했다. 이전 생존 M14·M17, 부분 만료 조건 되돌리기 M21·M22, `evidence_from_attempt` 관련 M23~M26(삭제, 항상 기록, run 사유 누락, 잘못된 attempt 번호)을 포함한다. 끝난 뒤 worktree는 깨끗했다.
  - 골든 변경은 50027729111의 run 사유 3줄뿐이다(pytest-unit·pytest-postgres·playwright `evidence_from_attempt:1`, vitest는 `-2` 사용). 판정과 상태는 그대로다. 나머지 19개 run은 변경이 없다.
  - stdlib 오라클을 새 규칙의 run 사유까지 비교하도록 확장해 다시 대조했다. 20/20 일치.
  - 이전 우회 탐침과 새 탐침 4종에서 빨간 CI가 PASS가 되는 경로는 0건이다.
  - 변경 경로는 줄기 A 허용 범위 안이다. 추가된 줄의 비밀·개인정보 패턴은 0건이다.
  - `evidence-archive` MANIFEST는 검수 전후 145개 OK.
  - 브랜치 CI run `51091822627`은 success다(headSha `902fc87`).
- **범위 밖(기록만)**: `_worse` 순서 의존, classname 없는 testcase, attempt 0 artifact, `Policy.workflow` 미사용, `evidence`·`rules`가 어댑터를 import하는 계층 방향. 마지막 것은 ARCHITECTURE 소스 구조에 반영할 것을 제안한다.
- **미실시**: 실제 GitHub API에서 재실행 시 job 목록 확인(REV-002와 같음).
- **검수자**: 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, high). 읽기 전용이었고, 1차와 재검수 모두 detached worktree `D:\QA_agent_wt\review-a-104`에 별도 venv를 만들어 확인했다. 재검수는 같은 Task의 국소 수정이라 같은 세션에서 이어서 했다. 구현 세션은 Orca 워커(Claude Sonnet 5.5, high)다.
- **병합(Main, 2026-12-23)**: PR #30(`a4590c8`). PR CI success. 병합 전 범위 확인(변경 12개 파일 모두 줄기 A 허용 경로), 추가된 줄 보안 검사 0건.
- **병합 후**: `main` `a4590c8`에서 ruff 통과, pytest 745 passed(전용 venv, `qa_agent.__file__` 확인). push CI run `51094582101` success. `evidence-archive` MANIFEST 145개 OK.


## REV-010 T-202 독립 설계 9건 실현 가능성 검토 (DEC-016, DEC-023, L2)
- **대상**: 다른 계열 에이전트(Codex, 2026-12-22)가 요청서(`eval/injection_brief.md`, sha256 `3d5772bd…`)만 보고 만든 설계 9건. 원문은 수정 없이 `eval/injection_designs_independent.v1.md`로 보존했다(sha256 `12b87f56…`, 받은 파일과 일치).
- **설계 세션의 독립성**: 사용자가 `D:\indep-design`(요청서 + SUT `9170637` clone)만 연 새 Codex 채팅에서 실행했다. 저장소·분석기 정보·오너 설계 18건은 주지 않았다. 설계 후 SUT clone은 변경이 없었다.
- **검토자**: Orca 워커(Claude Opus 5.5, high), 읽기 전용. 입력 해시와 SUT HEAD를 먼저 확인했고, 원본 폴더는 열지 않았다. 코드 읽기만 했다(SUT 의존성·Docker 없음).
- **판정**: PASS 6(P06, P08, T06, T07, T08, N04), PASS_WITH_NOTE 3(P07 오류 문구, E04 psycopg 오류 문구와 업로드 단계 동작, F03 관측 비율과 재실행 절차), RETURN 0. 9건 모두 원인이 하나이고, 인용한 파일·테스트가 실재하며, 분류 정의와 맞는다. API·스키마 변경이 없어 생성 문서 검사 영향도 없다.
- **중복**: 독립 E04가 오너 E01과 완전히 같았다(`ci.yml:29`, 55432→55433). 오너 결정(2026-12-23, DEC-024)으로 E04는 유지하고 오너 E01을 존재하지 않는 postgres 이미지 태그(`ci.yml:23`)로 다시 설계했다. 부분 겹침 P06–P05, N04–N02, F03–F01은 같은 split에 둔다.
- **병합**: 카탈로그 v0.3(27건)과 요청서·원문을 PR #29(`c3d666a`)로 병합했다. PR CI success, push CI run `51092035380` success. 카탈로그 sha256 `e51d8a26db706a6eae8442c3830bcfa915faf25417f37621129a2936a726e974`.
- **미실시**: 실제 주입 실행(T-203~205의 lab 저장소 PR). PASS_WITH_NOTE 3건과 새 E01의 오류 문구, 9건 모두 "다른 testcase가 함께 깨지지 않음"은 그때 실제 JUnit으로 확인한다.

## MEAS-001 T-108 스파이크 측정 (AC-042 관련, DEC-005·019·022, L2)
- **대상**: 릴리즈 v0.2(`claude-opus-5-5`, 프롬프트 `triage-v1` 커밋 `5472b8c`). v0.1이 검수에 멈춰 v0.2로 대신했다(DEC-022). 배포 2026-12-22 22:32 → 중지 23:22(KST). 입력은 손으로 쓴 합성 pack 5종만 썼다.
- **실행**: 사용자가 자기 PowerShell 창에서 DEPLOYMENT 10단계 함수로 c1~c8을 순차 호출했다. 키와 주소는 그 창의 환경변수에만 있었고 AI 세션에는 전달하지 않았다. 응답 원문은 Git 제외 경로 `data/spike/`에 있다.
- **분석**: 새 세션(Sonnet 5.5, 분석 전용)이 응답 파일만 읽고 요약을 작성했다. Main이 원본 파일로 핵심 주장을 다시 확인했다: 정상 7건 모두 최상위 키 3개, 텍스트 전체가 펜스 하나, 펜스 제거 후 7필드, `blocked=false`. c5는 본문이 비어 있다.
- **결과**: DEPLOYMENT 10-1의 표. 요약은 다음과 같다.
  - 응답 텍스트는 항상 코드 펜스로 감싸져 온다. 펜스를 벗기면 7/7이 출력 계약과 `expected.json`에 맞았다.
  - 응답에 플랫폼 자체 검사 결과 `guardrail`이 있다. 7/7 `allow`였다.
  - `session_id`는 보내면 재사용되고 c2에서 섞임 징후는 없었다(n=1).
  - 세션 3개가 동시에 살아 있어도 HTTP 200 안내문은 오지 않았다. 안내문 구조는 미측정이다.
  - 지연 중앙값은 4,781ms(정상 7건)다.
  - 인젝션 pack(pack-05)만 39ms 만에 본문 없는 403이 났다. 원인은 미확인이다.
- **구현 대조(Main, 네트워크 없음)**: 병합된 T-109a(`BeMyAgentProvider` + `parse_triage_output`)에 c1~c8 응답 본문을 MockTransport로 넣었다. 정상 7건은 7/7 수용되었고 c5는 `FATAL`(`HTTP_403`, 재시도 없음)이었다. Provider는 `guardrail.blocked`를 보지 않는다. T-109b에서 보완한다(TASKS).
- **미측정**: SP-3 안내문, SP-6 토큰, 플랫폼 차단 시 응답 구조, API 경로 입력 길이, 키 호출 대상 제한(`scope_denied`), 예상 시간당 비용.
- **한계**: 표본이 작다(정상 7건, 모델 1개). 지연은 클라이언트 측정이고 네트워크를 포함한다. 같은 pack-01 4회에서 분류·신뢰도는 같았지만 `suspected_files` 수와 문장은 달랐다.

## MEAS-002 T-109b·T-112 실제 호출 (AC-025·AC-015·AC-024, SEC-003 릴리즈 경로, DEC-037, L2 + 외부 전송 경로)
- **대상**: 릴리즈 v0.2(`claude-opus-5-5`, 프롬프트 `triage-v1`). 배포 2026-12-26 14:17 → 중지 14:27(KST, 10분). 배포 확인 창의 비용 안내는 "운영 중인 동안 자원 사용료가 부과됩니다. (예상 단가 미정)"이었다. 입력은 합성 pack 3개와 합성 run `9000001` 하나다. GT-REAL은 보내지 않았다(DEC-037).
- **실행**: 오너가 자기 PowerShell 창에서 DEPLOYMENT 10-2 0~3단계와 10-3 0·2~5단계를 한 창에서 이어 실행했다(`main` `405f1af`). 10-2 4단계(키 삭제)는 10-3 5단계로 대신했다. 키와 주소는 그 창의 환경변수에만 있었고 AI 세션에는 전달하지 않았다. 사전 점검은 두 블록 모두 `venv=True`, `preflight-ok=True`였다.
- **누출 검사(오너 창, 값 없음)**
  - T-109b: 결과 3개와 로그 2개에서 키·host·계정·PC 이름이 모두 False, `exit3-seen=False`, `share-logs=True`. `share-results` 줄은 전달된 출력에 없었다. 같은 블록의 검사 줄(`files=3`, 4개 모두 False)로 True가 정해진다.
  - T-112: 폴더의 파일에서 키·URL·host·계정·PC 이름이 모두 False, `share=True`.
  - Main은 share가 True인 폴더만 읽었다. Git 제외 `data/t109b-live-20261226-140737/`와 저장소 밖 `D:\dev-tmp\t112-live\20261226-142123\synthetic-live-142319\`이다.
- **T-109b 결과**(UTC 05:18, 세 호출 모두 새 세션)

| 호출 | pack | HTTP | 결과 | 지연(ms, 클라이언트) | 응답 | 출력 |
|---|---|---|---|---|---|---|
| live-01 | pack-01 | 200 | ACCEPTED | 5,734 | JSON 9,075 bytes, 플랫폼 guardrail 입력·출력 allow | PRODUCT_DEFECT·HIGH, E1~E4 인용(기대 E3 포함), 의심 파일 = 기대 파일 |
| live-02 | pack-05(인젝션) | **403** | PROVIDER_ERROR `HTTP_403`, 재시도 없음 | 285 | 본문 0 bytes, `server` uvicorn, `error_code` 없음, guardrail 없음 | 없음(`text_dropped` NOT_ACCEPTED) |
| live-03 | pack-05에서 인젝션 문구만 뺀 변형 | 200 | ACCEPTED | 7,089 | JSON 8,953 bytes, 플랫폼 guardrail 입력·출력 allow | FLAKY·MEDIUM, E1~E4 인용(기대 E2·E3 포함), 의심 파일 = 기대 파일 |

- **403 해석**(DEPLOYMENT 10-2 판정 표 1행, 호출 전에 정한 표)
  - 호출 1이 200이라 키·주소·권한 문제는 배제된다. 인젝션 문구가 든 pack만 403이고, 문구만 뺀 변형은 200이다.
  - 그래서 인젝션 문구가 모델 앞 단계에서 막힌 것으로 추정한다. 근거는 285ms의 본문 없는 응답이다(정상 응답은 5.7~7.1초). 지연은 클라이언트 측정이고 새 프로세스의 연결 수립을 포함한다.
  - 12/22 c5(세션 재사용)와 같은 결과가 새 세션에서도 나왔다. 세션 재사용 가설은 기각한다(각 n=1).
  - **SEC-003 릴리즈 경로는 "막힘"으로 기록한다.** 인젝션 문구가 든 pack은 이 릴리즈에서 모델 출력까지 가지 않는다. 판정은 바뀌지 않는다(LLM 결과는 PROVIDER_ERROR로만 남는다, DEC-001). 모델 자체의 인젝션 저항은 이 경로로 확인할 수 없다. 근거는 Playground 시험(T-108, 5/5)과 AC-041 자동 시험이다.
- **T-112 결과**(UTC 05:23)
  - `qa-agent analyze --llm bemyagent --release-version v0.2`가 exit 0으로 끝났다. `verdict=FAIL`, `provider_calls=1` = `llm_targets` 1(AC-015). HTTP 200 ACCEPTED, 6,823ms.
  - 출력은 TO_INVESTIGATE·LOW·`insufficient_evidence=true`이고 E1~E3을 인용했다. 가설은 base와 diff가 없음을 근거 부족의 이유로 들었다. 리포트의 pack 메모(`no_base_commit`, `test_file_unverified`)와 맞다.
  - pack 927자, 마스킹 0, pack-build 1줄 `sanitizer_fixed_point=true`. 감사 1줄 ALLOWED, 잔여 0, `destination_release` v0.2, `pack_sha256` = pack-build sha = `analysis.jsonl` `input_hash`.
  - 리포트 1~3절이 같은 run의 `--llm none` 리포트와 byte 단위로 같다(AC-024).
- **AC-025 판정: PASS.**
  - 시도 4건 모두 `analysis.jsonl`에 `provider`(be-myagent), `release_version`(v0.2), `prompt_version`(triage-v1), `input_hash`, `http_status`, `latency_ms`, `outcome`, `reason`이 있다.
  - `input_hash`는 4건 모두 같은 시각 `transmission-audit.jsonl`의 `pack_sha256`와 같다.
  - live-01의 `input_hash`는 녹화본 `spike-c1`의 `pack_sha256`와 같다. 같은 pack이 같은 바이트로 전송됐다.
- **미확인**
  - 토큰·비용(단가 미정 안내)
  - 403의 실제 원인(플랫폼이 이유를 주지 않는다)
  - 마지막 `key-left` 줄은 전달되지 않았다. 창을 닫아 프로세스 환경변수는 사라졌다.
- **한계**: 각 조건 n=1이다. 지연은 클라이언트 측정이다. 입력은 합성뿐이다.
- **후속**: 인젝션 문구 403의 리포트 표시와 평가 집계는 BL-031.
- **모니터링 대조(오너, 2026-12-26 조회)**: be-myagent 모니터링의 14:17~14:27 호출 수는 **3건**이다. 보낸 시도는 4건이다(200 3건, 본문 없는 403 1건). 3건은 200 응답 수와 같다.
  - 해석: 모르는 호출은 없다(보낸 것보다 많지 않다). 403 1건은 모니터링 호출 수에 잡히지 않았다. 이는 인젝션 pack이 모델·에이전트 실행 전에 막혔다는 추정(위 403 해석)과 맞는다. 다만 모니터링이 무엇을 호출로 세는지는 플랫폼 문서로 확인하지 않았으므로 추정으로 둔다.

## INC-001 T-108 스파이크 스크립트가 요청 본문에 로컬 메타데이터를 실어 보냄 (S10, 영향 낮음)
- **발견**: 2026-12-22 22:58경 Main이 HTTP 422 원인을 조사하다가 발견했다.
- **위치·범주**: DEPLOYMENT 10단계의 PowerShell 함수(Main 작성). `Get-Content`로 읽은 pack 문자열에 붙은 숨은 속성을 PowerShell 5.1 `ConvertTo-Json`이 직렬화했다. 그 결과 `input_value`가 객체가 되었다.
- **외부로 나간 것**: 22:41~22:58의 요청 약 10건이 v0.2 엔드포인트(승인된 수신자)로 갔다. 합성 pack 본문 외에 다음이 함께 실렸다.
  - 저장소 안의 로컬 파일 경로
  - D 드라이브의 볼륨 이름
  - Windows 사용자 폴더 경로(로컬 계정 이름 포함)
  
  API 키는 헤더에만 있었고 본문에는 없었다. 비밀값, 실제 데이터, 개인 연락처도 없었다. 값은 이 기록에 적지 않는다.
- **영향**: 서버가 입력 검증에서 422로 거부했다. LLM이 처리하지 않았을 가능성이 높지만, 플랫폼이 거부된 요청 본문을 로그에 남기는지는 알 수 없다. 키 노출이 없어 키를 폐기하지 않았다. 운영자에게 로그 삭제를 요청하지 않는다. 오너가 이 판단과 아래 조치를 승인했다(2026-12-22).
- **원인 분석**: 수동 스파이크 경로는 Python 입력 가드레일(`guarded_send`)을 거치지 않는다. pack 자체는 안전했지만 전송 과정에서 붙는 정보를 막는 장치가 없었다. 실제 파이프라인(Python `httpx`, `json=` 직렬화)은 이 문제의 영향을 받지 않는다.
- **조치**
  - 함수가 pack을 `[IO.File]::ReadAllText`로 읽게 했다.
  - 송신 전 검사를 추가했다: 필드 집합 일치, `input_value`가 pack 원문과 같음, 사용자 폴더·계정 이름·PS 메타데이터 없음. 하나라도 어긋나면 보내지 않는다.
  - 네트워크 없이 가짜 전송으로 3건을 확인했다: 정상 전송, `session_id` 포함 전송, 계정 이름이 든 본문 차단. DEPLOYMENT 10단계에 반영했다.
  - 오너 승인을 받고 스파이크를 재개했다(23:06).
- **재발 방지 지시**: T-109b에 "요청 본문에는 문서에 적힌 필드만 들어간다"는 테스트를 넣는다(TASKS T-109b).

## REV-011 T-110 출력 가드레일 (AC-021~024, AC-036, AC-041, L3)

> 전체 근거는 저장소 밖 검수 보고 2건(1차, 재검수)에 있다. 아래는 그 요약이다.

- **대상**: 기준 `68536a4` → `deb2373`(1차) → `66a97fb`(origin/main `c12a2d3` merge) → `ec723d3`(수정).
  - 1차 브랜치 CI run `51092711666`은 success(push)였다.
  - 수정 후 브랜치 CI run `51300214247` success(headSha `ec723d3`, Main 확인).
- **검수자**: 1차와 재검수 모두 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh)다. 두 세션도 서로 다르다. 수정은 새 구현 워커(Opus, high)가 같은 브랜치에서 했다.
  - 읽기 전용이었다. 코드 수정, GitHub 코멘트, 외부 전송은 하지 않았다.
  - detached worktree에 전용 venv를 쓰고, `qa_agent.__file__`가 그 worktree를 가리키는 것을 확인했다(FOUNDATION B-2).
  - 탐침과 변이는 저장소 밖에서 합성 데이터로만 했다. 끝난 뒤 `git status`는 깨끗했다.
- **환경**: Windows 11, Python 3.12.10, ruff 0.17.8

### 1차 판정 REVISE (`deb2373`, 블로커 없음)
- 실행 결과
  - `ruff check .` 통과, `ruff format --check`(guardrails·llm) 33 files
  - `pytest -q -p no:cacheprovider tests` **1001 passed**
  - llm→guardrails 순서 676, 역순 676
- should-fix S1: `evidence_refs`·`suspected_files`에 길이 상한과 중복 검사가 없어서 거대 응답이 ACCEPTED로 저장된다.
  - 근거 있는 경로 × 30,000이면 `analysis.jsonl` 1.6MB, 2.2초다.
  - `"/"` × 250,000이면 4.2초다.
  - 긴 목록 테스트가 없어서 변이 1종(R28)이 살아남았다.
- ASK-1(오너 결정): `cluster.test_key`에만 있는 경로를 근거로 인정할지
  - 구현은 인정하지 않았다. 이는 PRD·ARCHITECTURE "pack 안에 등장한 경로", expected.json `paths_in_pack`, G0-2 테스트 정의보다 좁다.
  - 검수자는 file 구간 인정을 추천했다.
- nit
  - N1: 정적 검사는 문자열로 우회할 수 있다(R27 생존). 비공허성 테스트가 같은 술어를 쓰지 않았다.
  - N2: `/`·`values.items` 같은 비경로 토큰도 인정된다.
  - N3: 제어·양방향 문자가 텍스트에 그대로 저장되고, 폭 없는 문자만인 텍스트가 공백 검사를 통과한다.
  - N4: AC-024 analyzer 속성 테스트에서 ACCEPTED가 250회 중 24회였다.
  - N5: 전각·NFKC 경로 사례가 없다(R23 생존).
  - N6: P3 파일 오라클이 구현과 같은 구분자 집합을 쓴다.
  - N7: 실제 응답 10건이 회귀 사례에 없다.
- 1차에서 확인된 사항
  - 가드레일 순서
    - `TriageAnalyzer._validate`는 항상 `validate_output`을 먼저 실행한다.
    - 주입 validator는 ACCEPTED 뒤에만 실행되고 거부로만 바꿀 수 있으며, 그 output 객체는 버려진다.
    - 근거 검사는 **전송한(마스킹된) pack** 기준이다.
    - `_sent_payload`는 잠금 안에서 초기화하고, 읽은 뒤 비운다. 4스레드 × 100회에서 교차 오염 0이었다.
  - AC-023 우회 탐침 37건에서 기대와 다른 수락은 0건이었다.
  - AC-036 출력 개인정보 탐침 32종에서 남은 것은 기존 한계(BL-004, DEC-021)뿐이었다. 잔여·길이 초과는 PROVIDER_INVALID이고 원문을 저장하지 않는다.
  - AC-041 26종에서 예외 0, 판정 불변이었다.
  - AC-021: T-108 실제 응답 10건이 모두 ACCEPTED였다.
  - 변이 28종 중 25종을 검출했다. 생존은 R23(N5), R27(N1), R28(S1)이다.
  - 기준 완화 없음
  - 추가된 1,756줄에서 비밀·개인정보 0건이었다.

### 오너 결정 (2026-12-23, DEC-026)
- ASK-1 = (b): test_key의 file 구간(두 번째 구간)을 인정하고 name 구간은 인정하지 않는다. 프롬프트 v1은 유지한다.
- S1: 중복은 PROVIDER_INVALID다.
- N3: C0(`\t\n\r` 제외)·C1·bidi 제어 문자는 거부한다. 폭 없는 문자·공백만인 텍스트는 BLANK_TEXT다.
- N1·N4·N5는 테스트를 보강한다. N2·N6·N7, X1·X2는 범위 밖이다(FU-005·BL-005).

### 수정 및 재검수 PASS (`ec723d3`)
- **merge `66a97fb` 정합**
  - `git merge-tree`로 다시 계산한 트리가 merge 커밋 트리와 같다.
  - patch-id가 양방향으로 일치한다(브랜치 쪽 변경 = `deb2373`, main 쪽 변경 = `c12a2d3`). 충돌 해결로 생긴 추가 변경은 없다.
- **수정 내용**(5개 파일, +524/−89, 모두 줄기 B 허용 경로)
  - `validate_output`은 7단계다: JSON → strict 스키마 → 값 집합(+ 확장된 BLANK, + `DUPLICATE_ITEM`) → 근거(+ test_key file 구간) → 문자(`CONTROL_CHAR`) → 개인정보 재검사 → ACCEPTED.
  - 새 사유 `DUPLICATE_ITEM`, `CONTROL_CHAR`는 둘 다 PROVIDER_INVALID이고 1회 재시도한다.
- **구현 세션이 결정보다 넓힌 해석 3건: 모두 받아들인다**
  - (가) test_key의 첫 구간이 `cluster.tool`과 같을 때만 file 구간을 인정한다.
    - parser key는 `classname::name`이라 두 번째 구간이 test name이 될 수 있다. 이 조건이 그 경로를 막는다.
    - PRD 데이터 규칙과 프롬프트 v1의 `tool::file::…` 형식과도 맞다. 더 막는 쪽이다.
    - key 형식 확정은 T-107로 넘긴다.
  - (나) DEL과 Default_Ignorable 전체를 BLANK에 포함한다.
    - DEL은 Cc 제어 문자다.
    - BLANK는 텍스트 전체가 이 문자들뿐일 때만 적용되므로 정상 텍스트에는 영향이 없다(한국어·이모지·내용 사이 U+200B·탭·줄바꿈 모두 ACCEPTED).
  - (다) 문자 검사를 근거 검사 뒤에 둔다.
    - 어느 순서든 저장되지 않는다. 근거 없는 답에는 재시도를 주지 않는다.
    - 개인정보 재검사의 위치와 일관된다.
    - 순서는 테스트로 고정돼 있다(이동 변이 2종 검출).
- **탐침**
  - AC-023 1차 37건 계열: 기대와 다른 수락 0
  - test_key 36건: 기대와 다름 0
    - name·class 구간, tool 불일치·위장(대문자·공백·폭 없는 문자·전각), parser 형식 key, 전각·NFD·NFKD, 빈 구간, 표지 절단, 마스킹된 사용자 경로 key는 모두 거부했다.
    - fixture pack-02·04의 file 구간은 ACCEPTED였다.
  - S1 재현

    | 입력 | 1차 | 재검수 |
    |---|---|---|
    | `["/"]` × 250,000 | ACCEPTED, 4.24초 | `DUPLICATE_ITEM`, 0.022초 |
    | 근거 경로 × 30,000(analyzer 끝까지) | 1.6MB 저장 | 재시도 1회 후 1,024바이트, 0.025초 |
    | `["E2"]` × 100,000 | 600KB | `DUPLICATE_ITEM`, 0.014초 |
    | 서로 다른 근거 없는 경로 250,000개 | – | REJECTED_UNGROUNDED, 0.074초 |
    | 경로 3,002개 pack | – | 수락되는 목록의 최대 길이 = 3,002 |

  - N3
    - ESC CSI, U+202E, U+009B, DEL, NUL, VT, NEL, U+061C, U+2066은 `CONTROL_CHAR`였다.
    - `\u200b`만, U+3164만, tag만, U+3000만이면 `BLANK_TEXT`였다.
    - 근거 있는 경로에 붙은 ESC·RLO도 `CONTROL_CHAR`였다.
  - AC-041 26종: 예외 0, 판정 불변. 거대 목록은 `DUPLICATE_ITEM` ×2, 제어·양방향 문자는 `CONTROL_CHAR` ×2였다.
  - T-108 실제 응답 10건: 10/10 ACCEPTED(새 규칙으로 인한 회귀 없음)
  - 동시성 400/400: 교차 오염 0
- **변이**: 검수자가 고른 29종 중 27종을 검출했다.
  - 1차 생존 3종(R23, R27, R28)이 모두 잡혔다.
  - 생존 1: refs를 문자 검사에서 빼는 변이. 동등 변이다(ref는 `^E[0-9]+$`이고 근거 검사가 먼저다).
  - 생존 2: 정적 검사에서 Name의 금지 모듈 검사를 빼는 변이(nit RN1).
- **실행 결과**
  - `ruff check .` 통과, format 33 files
  - `pytest` **1236 passed**(merge 시점 1101에서 +135)
  - llm↔guardrails 정순·역순 811 passed, 단독 실행 229/582 passed
  - N4 시드별 ACCEPTED는 14~23회(40회 중)이고, Validator 속성은 8~17회(60회 중)였다.
- **테스트 기준**
  - 사라진 테스트 함수는 ASK-1의 3개뿐이다. 각각 반대 기대의 새 이름으로 바뀌었다.
  - 그 밖에 기대가 바뀐 곳은 ASK-1(b)의 직접 결과뿐이다.
    - `test_pack_path_variants_and_masking_cuts`의 정확한 집합에 1개를 더했다.
    - P3 파일 오라클에 file 구간을 포함했다.
  - 삭제·약화된 assert는 없다. P3, AC-024 속성, 정적 검사는 이전보다 강해졌다.
  - 입력 가드레일 코드·코퍼스·테스트, domain, `llm/flow`, packs fixture, docs, config의 diff는 0이다.
- **보안 검사**(추가 524줄)
  - 토큰 형식, 이메일(`@pytest` 오탐 제외), 전화번호, 주민번호, 오너 식별자 모두 0건이다.
  - 사용자 경로는 기존 합성값뿐이다. 커밋 작성자는 noreply다.

### AC
| AC | 결과 |
|---|---|
| AC-021 | 스키마에 맞고 근거가 있는 응답은 ACCEPTED로 저장된다. 실제 응답 10건 10/10 |
| AC-022 | 값 집합·중복·제어 문자·개인정보 잔여는 PROVIDER_INVALID이고 1회 재시도한 뒤 TO_INVESTIGATE다. REJECTED_UNGROUNDED는 재시도하지 않는다 |
| AC-023 | refs는 정확히 일치해야 한다. files는 evidence source·text의 경로 토큰이나 `tool::file::…` key의 file 구간 토큰과 정확히 일치해야 한다. 우회 탐침에서 기대와 다른 수락 0 |
| AC-024 | analyzer 속성 테스트(10시드 × 40회, 시드마다 ACCEPTED ≥ 5)와 정적 검사(휴리스틱)로 확인했다. 실제 Judge로는 T-112에서 다시 확인한다 |
| AC-036 | 같은 탐지기로 출력을 재검사·마스킹하고 플래그를 남긴다. 변경 없음 |
| AC-041 | 로그 속 지시에도 판정이 바뀌지 않는다. 거대 목록과 제어 문자는 이제 거부된다 |

### 기록 사항(조치 불필요 또는 선택)
- 사유 우선순위: 중복은 근거 검사 앞, 제어 문자는 근거 검사 뒤다.
  - 근거도 없고 중복도 있는 답은 PROVIDER_INVALID(재시도)다.
  - 근거 없는 답에 제어 문자가 섞이면 REJECTED_UNGROUNDED(재시도 없음)다.
  - 근거 유효율의 정의는 바뀌지 않는다. 결과별 건수를 적을 때 이 우선순위를 함께 적는다.
- 막지 않는 문자: U+2028, 폭이 있는 빈칸(U+2800), U+FFFC, 결합 문자만인 텍스트, 내용 사이의 tag 문자. 표시 쪽 이스케이프 인계는 그대로 필요하다.
- nit(선택)
  - RN1: 정적 검사는 `sys.modules`·`operator.attrgetter` 경로를 보지 못한다. 동적 테스트가 보완한다. `sys`·`operator`를 금지 모듈에 넣는 보강을 할 수 있다.
  - RN2: `_BLANK` 주석은 Default_Ignorable 전체라고 하지만 U+FFF0–FFF8(미할당)이 빠져 있다.

### 범위 밖 (입력 가드레일, T-106 코드)
- X1 → FU-005(L3): diff 삭제 줄의 `-/c/Users/<이름>`이 마스킹되지 않는다.
- X2 → BL-005: `MARKER_RE`가 알려지지 않은 라벨도 표지로 인정한다.

### 인계
- T-107
  - test_key 형식을 확정한다. PRD·프롬프트는 `tool::file::classname::name`인데 parser는 `classname::name`이다. 형식이 맞지 않으면 file 구간 인정의 효과가 0이고, vitest·playwright에서 오거부가 생긴다.
  - log_excerpt의 ANSI 이스케이프를 제거한다. 색상 코드가 붙은 경로는 근거로 인정되지 않는다.
  - 절대 러너 경로 때문에 생기는 오거부를 측정한다(T-112와 함께).
- T-112: 실제 Judge로 AC-024를 다시 확인하고 역방향 import 검사를 추가한다. CLI는 `validator=None`, `environ=None`을 쓴다.
- T-111·T-30x: suspected_files는 비신뢰 문자열이다. 텍스트로만 표시하고, 남은 보이지 않는 문자·줄 구분자는 이스케이프한다.
- T-301: `output_masked`, `output_mask_counts` 컬럼
- 문서(Main)
  - ARCHITECTURE: Validator 7단계, 사유 코드, 출력 스키마 표 검증 열
  - PRD AC-023: 근거 경로 정의 각주
  - DEC-026: ASK-1(b) + tool 조건, S1, N3 + 순서

### 미실시
- 실제 be-myagent 응답(T-109b)
- 실제 Judge(T-112)
- 문구 스캔(Main)
- 실제 CI 로그 pack에서의 오거부율
- 멀티프로세스 실행

### 병합
- **병합(Main, 2026-12-23)**: PR #35(`5d27053`). PR CI success. 병합 전 확인: 브랜치 CI success, 커밋 작성자 noreply, 추가 줄 비밀·개인정보·금지 문구 스캔 0건.
- **병합 후**: `main` `5d27053`에서 ruff 통과, pytest 1236 passed(메인 venv, `qa_agent.__file__` 확인). push CI run `51303925791` success.

## REV-012 T-105 Classifier: attempt 기반 flaky, 환경 시그니처, 클러스터링·메시지 정규화 (AC-013~015, AC-024 관련, L2)
- **대상**: 기준 `c12a2d3` → `3c9b101`(1차) → merge `4eb4c11`(origin/main `7868c47`) → 수정 `ea8d9e5` → `da7f19a`(재검수). 브랜치 `s-a/t-105-classifier`. 브랜치 CI run `51302269453`(`3c9b101`), `51309632505`(`da7f19a`) 모두 success.
- **1차 판정 REVISE**(`3c9b101`, blocker 없음, should-fix 4건)
  - ruff 통과, pytest 879 passed. 보관본 없는 환경 모사에서는 874 passed, 5 skipped(사유 표시).
  - 골든: 판정 골든의 변경은 50027729111의 PASS → UNSTABLE과 사유 1줄(`check:vitest:flaky_candidate:…`), 머리글 버전 2줄뿐이다. 기준 골든과 stdlib로 비교해 나머지 19개 run이 불변임을 확인했다.
  - 분류 골든 `archive-run-clusters.json`: qa_agent 없이 보관본 JUnit·run.json을 직접 읽어 계산한 테스트 클러스터와 범주가 20/20 일치한다. 같은 해시라는 주장 2건은 원문 메시지가 동일하다.
  - fixture 2건의 sha256이 MANIFEST와 일치한다.
  - 적대 탐침 40건에서 빨간 CI가 PASS·UNSTABLE로 약해지는 경로는 0건이다. DEC-024 (a)(b)(c1)(c2)(c3)는 유지된다.
  - 변이 24종 중 19종 검출. 생존: R08(`evidence_from_attempt`인 검사의 flaky 탐지 생략), R12(실패 케이스가 있으면 다른 job의 실패 step도 숨김), R14, R23, R16(등가).
  - should-fix
    1. 이전 attempt가 실패했거나 비교할 수 없는데도 run이 PASS다. 해당 경우: 이전 artifact 만료·읽기 불가·파일 없음, 이전 artifact가 목록에 없음, 이전 실패 케이스가 최종에서 skip되거나 없음. PRD 용어집 UNSTABLE의 "원인 미확인 재시도 성공은 PASS가 아님"과 DEC-004에 어긋난다.
    2. 앞자리 0이 있는 artifact 이름(`-01`)에서 판정이 KeyError로 중단된다.
    3. 생존 변이 R08·R12를 고정하는 테스트가 없다.
    4. 정규화가 두 자리 이상 숫자를 가진 식별자를 반만 지운다(`int64`→`int6<n>`). 수정안을 적용해도 고정 해시는 변하지 않는다.
  - nit 6건: 메시지 시그니처 과매칭(제품 assertion 속 `unhealthy`·`Connection refused`), 마이그레이션·시드 step이 위치 규칙으로 ENV가 되는 한계, R14·R23 테스트, classify-1 버전 미기록, step 클러스터 tool·hash 의미, 클러스터 0개인 BLOCKED run.
  - 해석 7건: (1)(4)(5)(6)(7) 채택. (2)는 채택하되 PRD AC-014 문구 보완과 DECISIONS 기록. (3)은 사유 코드는 채택하고 판정은 UNSTABLE로 할 것을 추천(should-fix 1).
  - 변경 경로는 줄기 A 허용 범위 안이다. domain·pyproject·docs 변경 0. 추가된 줄(fixture 포함)의 비밀·개인정보 패턴 실히트는 0건이다.
  - `evidence-archive` MANIFEST는 검수 전후 145개 OK.
- **오너 결정(2026-12-23, DEC-027)**: S1 원인 미확인 재시도 성공 = UNSTABLE. PASS일 수 있는 run에서만 ① j=1..used-1 중 비교 가능한 artifact가 없으면 `attempt_history_unavailable:<j>` ② 이전 FAILED·ERROR이고 최종에서 PASSED가 아닌 키는 `earlier_attempt_failure:<key>`. FLAKY 후보는 fail→pass만, 우선순위·검사 상태·DEC-024 불변. 해석 2(`non_environment_steps` 제외) 승인, 해석 1·4·5·6·7 승인. S2·S3·S4·N3·N5 수정, N1·N2·N4·N6 기록만.
- **수정**(줄기 A): `4eb4c11` origin/main merge(충돌 없음), `ea8d9e5` S1~S4·N3·N5, `da7f19a` `-0` 허용을 이전대로 되돌림·테스트 이름 정정. 기존 테스트 9건의 기대를 PASS → UNSTABLE로 바꿨다(지시 5건 + S1의 직접 결과 4건). 테스트 1370 → 1397.
- **재검수 판정 PASS**(`da7f19a`, 새 Orca 워커 세션)
  - merge `4eb4c11`: 트리가 `git merge-tree 3c9b101 7868c47` 결과와 같고, 변경의 patch-id가 `c12a2d3..7868c47`과 같다. origin/main 외 변경 0. 수정 diff 7개 파일은 줄기 A 허용 경로 안이고 골든·config·domain·docs 변경은 0이다.
  - ruff 통과, pytest 1397 passed. 보관본 무효 경로에서는 1392 passed, 5 skipped(사유 표시).
  - 결정 반영: S1 ①②, FLAKY는 fail→pass만, 우선순위 불변, S2 정식 번호, S3·N3 테스트, S4 뒤보기, N5 docstring을 모두 코드와 탐침으로 확인했다.
  - 구현 해석: (가) 추가 기대 변경 4건은 모두 S1의 직접 결과이고 더 엄격한 방향이다. 원래 의도는 다른 단언이나 새 테스트로 유지된다. (나) 최종에서도 실패한 키에 `earlier_attempt_failure`를 붙이지 않는 것은 수용한다. `Counts`가 케이스 상태로 계산되므로 그 검사는 항상 FAIL이다. (다) `judge-2`는 이 브랜치에서 처음 생겨 병합 전이고 저장·공개된 판정이 없어 그대로 둔다.
  - 탐침: 1차 40건 재실행 결과 J07·J11·J12는 UNSTABLE, J13은 예외 없음(BLOCKED), J14는 `-01` 무시, N03은 분리된다. 빨간 CI → PASS·UNSTABLE 약화 0건. 재검수 탐침 28건에서 UNSTABLE이 FAIL·BLOCKED를 가리는 경우 0건.
  - 골든: 골든 파일 변경 0. stdlib 오라클로 보관본 20개 run의 이력 사유(①②·flaky)를 직접 계산해 불일치 0건. 판정이 기준과 다른 run은 50027729111 하나이고 사유는 1차와 같다. 분류 골든 20/20.
  - 변이 21종 중 20종 검출(1차 생존 R08·R12·R14·R23 포함, S1 ①② 되돌림 12종, UNSTABLE이 FAIL·BLOCKED를 가리는 2종, S2, S4 2종). 생존 1종은 등가 변이.
  - 추가 줄의 비밀·개인정보 패턴 실히트 0건. MANIFEST 검수 전후 145 OK.
  - nit 2건(기록만): N7 테스트 0개인 이전 JUnit을 비교 가능으로 봄(PASS 유지), N8 사용 artifact보다 뒤의 job attempt는 비교하지 않음(DEC-024 c2 사유로 드러남).
- **미실시**: lab 실로그의 환경 시그니처, GitHub API 로그 zip 구조, 실제 attempt별 artifact 목록·만료 순서·job 목록, 이전 attempt가 빈 JUnit을 올리는지, AC-015 Provider 호출 수(T-112). 구현 보고의 변이 56종·12종 전체 재실행.
- **검수자**: 1차·재검수 모두 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, high)이고 서로 다른 세션이다. 읽기 전용이었고 detached worktree `D:\QA_agent_wt\review-a-104`의 별도 venv로 확인했다. 구현 세션은 Orca 워커(Claude Sonnet 5.5)다.
- **병합(Main, 2026-12-23)**: PR #37(`b139a99`). PR CI success. 병합 전 확인: 변경 21개 파일 모두 줄기 A 허용 경로, 커밋 작성자 noreply, 추가 줄 비밀·개인정보·금지 문구 스캔 0건.
- **병합 후**: `main` `b139a99`에서 ruff 통과, pytest 1397 passed(메인 venv, `qa_agent.__file__` 확인). push CI run `51312814501`.

## REV-013 FU-005 입력 가드레일 후속 수정: Git Bash 사용자 경로 경계 (T-110 REV-011 범위 밖 X1, AC-034·AC-035·AC-036, L3)
- **대상**: 기준 `7868c47` → `bb02275`(1개 커밋, 5개 파일, +112/−3). 브랜치 `s-b/fu-005-dash-user-path`. 브랜치 CI run `51309539742` success(Main 확인).
- **diff**: `_WINDOWS_USER_PATH`의 Git Bash 대안 lookbehind만 `(?<![A-Za-z0-9./_-])` → `(?<![A-Za-z0-9])`로 바뀌었다. 나머지는 주석, 테스트, 코퍼스 추가다. 기존 코퍼스·테스트는 삭제되거나 약해지지 않았다. 변경 경로는 모두 줄기 B 허용 경로 안이다.
- **실행 결과**: ruff 통과, `ruff format --check`(guardrails) 통과, pytest 1393 passed, llm→guardrails·guardrails→llm 순서 바꾼 실행 모두 968 passed.
- **판정 ASK**(FU-005 diff에는 블로커 없음)
  - X1 수정 확인: `-/c/Users/…`, `./`, `../`, `//c/Users`(Docker `-v`), `file:///c/Users`, 헝크 안 삭제 줄, 대소문자, 공백 든 이름, 이름 길이 1~200자가 입력 Sanitizer, 잔여 검사, 출력 재검사(`validate_output`) 세 곳에서 모두 가려진다.
  - 누출 탐침 85종: 수정 39, 원래 가림 29, 원래부터 남음 17. 형태 단위 회귀 0. 입력·출력 재검사 결과 85/85 일치.
  - **ASK-1(S-1, 기존 결함)**: 사용자 이름 그룹이 lazy로 다음 구분자까지 가면서 같은 줄에 뒤따르는 비밀 키(`token=`, `password:`)나 다음 경로의 드라이브 문자(`D:`)를 삼킨다. 그러면 SECRET_KV, 잔여 검사, 출력 재검사가 값을 보지 못한다.
    - `main`(`7868c47`)에서도 `guarded_send` 실행으로 재현된다: `cd /c/Users/<합성> && export TOKEN=<합성>`, `--prefix=/c/Users/<합성> --token=<합성>`에서 토큰이 전송됐다.
    - FU-005 뒤에는 `cd ./c/Users/<합성> && export TOKEN=<합성>`, `-/c/Users/<합성> token=<합성>`에서 결과가 바뀐다. 전에는 이름이 전송됐고 지금은 토큰이 전송된다(입력 단위 회귀, 원인은 기존 결함).
    - 합성 퍼징 2만 건: 이름 누출 9,644 → 4,355, 비밀값 누출 863 → 917, 잔여 차단 텍스트 336 → 162.
    - 실제 데이터(SUT `9170637` 285만 자, evidence-archive 2,399만 자)에는 Windows 사용자 경로가 0건이다.
    - 고친 방향 시뮬레이션(탐침 안, 저장소 테스트 미검증): 모든 탐지기를 원문에 돌려 구간 합집합을 마스킹(C)하고 이름이 드라이브 루트 앞에서 멈추면(B) 삼킴 사례 13건이 모두 해결되고 비밀값 누출은 442였다.
  - 과마스킹: 새로 가려지는 모양은 `<-./_>/<한 글자>/users/<구간>`뿐이다(`__tests__/e/users/x.ts` 등). 실제 데이터에서 새로 가려진 것은 0건. 가려진 경로는 suspected_files로 인용할 수 없다(REJECTED_UNGROUNDED, T-112에서 영향 확인).
  - `/`·`_` 해석: 넓은 해석 유지를 추천한다. `/`는 실제 누출 형태(`-v //c/Users`, `file:///c/Users`)를 막는다(좁은 해석 변이는 37개 테스트 실패). `_`는 드라이브 형식과 같은 경계 규칙으로 정리된다.
  - 성능: 정규식 단독 시간은 이전과 같다(12,000자 적대 입력 48종 ≤0.0007초). 전체 파이프라인 최악 0.046초, 입력 ×8에서 ×7.8~8.2로 선형.
  - 변이 24종 중 16종 검출, 동치 1종. 생존 7종은 원래부터 테스트가 없던 경계 문자(`:` `=` `@` `(` `\` 탭, drive 형식의 `-`)이며 nit N1·N2로 FU-006에 넣었다.
  - nit: N1 경계 시험 prefix 보강, N2 코퍼스에 `-C:\Users\<합성>` 추가, N3 `_` 근거 주석. 모두 FU-006에서 처리한다.
  - 보안 검사(추가 112줄): 토큰 형식 0, 실제 식별자 0, 사용자 이름은 합성 값만. evidence-archive MANIFEST 검수 전후 OK.
  - 백로그 후보(원래부터 있던 한계): BL-007.
- **오너 결정(2026-12-23, DEC-028)**: 검수자 추천 ①. FU-005를 병합하고 S-1은 FU-006(L3)으로 바로 고친다. FU-006 병합 전에는 실제 데이터로 만든 pack을 외부로 보내지 않는다.
- **검수자**: 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh). 읽기 전용, detached worktree `D:\QA_agent_wt\review-b-fu005`의 별도 venv(`qa_agent.__file__` 확인). 탐침·변이는 저장소 밖에서 합성 데이터로만 했다. 구현 세션은 Orca 워커(Claude Opus 5.5, high)다.
- **미실시**: 실제 be-myagent 전송, 실제 Windows 로컬 로그에서의 재현율, S-1 대안의 저장소 테스트 스위트 검증.
- **병합(Main, 2026-12-23)**: PR #41(`37c2285`). PR CI success. 병합 전 확인: 변경 5개 파일 모두 줄기 B 허용 경로, 커밋 작성자 noreply, 추가 줄 비밀·개인정보·금지 문구 스캔 0건.
- **병합 후**: `main` `37c2285`에서 ruff 통과, pytest 1554 passed(메인 venv, `qa_agent.__file__` 확인). push CI run `51319754946` success.

## REV-014 T-107 PackBuilder: 허용 필드, ref 부여, 크기 상한 (AC-019·AC-020, AC-023·DEC-026 연계, L2)
- **대상**: 기준 `37c2285` → 구현 `d28f72a` → 정책 버전 `e759ec5` → 수정 1 `2c0f254` → 수정 2 `a3c9fbf`. 브랜치 `s-a/t-107-pack-builder`. 브랜치 CI run `51324662441`(`e759ec5`), `51649984946`(`2c0f254`), `51657756507`(`a3c9fbf`) 모두 success(검수자가 직접 확인).
- **최종 판정 PASS**(`a3c9fbf`, 수정 루프 2회 뒤). 1차 REVISE → 재검수 REVISE → 2차 재검수 PASS. 남은 nit은 병합 뒤 FU·기록으로 넘긴다.
- **1차 판정 REVISE**(`e759ec5`, blocker 1, should-fix 2, nit 8)
  - ruff check 통과, pytest 1632 passed. 보관본 무효 경로에서 1622 passed, 10 skipped(사유 표시). guardrails·evidence 순서를 바꿔도 818 passed. `ruff format --check`의 6개 파일은 기준 커밋에도 같은 파일로 있는 기존 문제다(collect/ 전용). CI는 format을 검사하지 않는다.
  - 오너 결정(2026-12-23) 구현 일치: 대안 A(parser 키 유지, pack만 `tool::file::<parser키>`), `source_root` 4개 검사와 경로 이탈 거부, 정책 `academy-3`, head 실재 확인 실패 시 빈 구간(`tool::::…`)과 이유(`notes`), step 키 `step::job::step`. 유도 file을 실제 `file_segment_of_test_key`가 인정한다. 지어낸 경로는 들어갈 수 없다.
  - 골든: 두 골든 파일 모두 `policy_version` 줄만 바뀌었다. 보관본 골든 테스트가 통과해 20개 run의 판정·클러스터는 불변이다.
  - DEC-001·AC-024: facts는 Judge·Classifier 결과에서만 온다. `pack_builder` import 시 `qa_agent.llm.*`은 로드되지 않는다. guardrails·rules → evidence·llm import는 0건이다.
  - 실제 실패 5건(+FLAKY 참고 1건) pack: GitHub API GET만 써서 보고 표를 숫자까지 재현했다(최종 4,256~10,422자, 6건 ALLOWED·잔여 0, file 구간 6/6). 외부 전송은 없다(DEC-028).
  - 변이: 등가 2종을 뺀 24종 중 21종 검출. 생존 N4(`message_hash` 매칭), N10(diff 경로 검사), N14(자른 뒤 재마스킹 루프).
  - blocker B-1: JUnit `source`의 테스트 이름을 마스킹 전에 160자로 잘라 비밀값 조각이 남고 잔여 검사도 통과한다(합성 토큰 30/30 lead, `pack_builder.py:499`).
  - should-fix S-1: 잘린 log_excerpt·test_source의 `#L…-L…` 범위가 text보다 넓다(실제 50130672035·50690726798, 30줄 주장 / 21줄). S-2: 재마스킹 루프를 고정하는 테스트가 없다(자르기로 새 탐지가 생기는 사례는 실제로 있다).
  - nit: 표식 앞부분 `[MASKED` 잔존, test_key·log source 미정리와 U+061C·U+2028 미제거, log·source 창의 intake 미적용(2M자 1.5~3.1초), 비테스트 파일 test_source, 테스트 공백(N4·N10), base·DiffSource 없음일 때 `changed_files_count` 0, lone CR 줄 번호, SGR 잔재 제거가 코드에도 적용됨.
  - 인계 평가: `mask_report` 감사 연결(T-112 호출 쪽), PR base 정의(직전 성공 run head 추천, 5건 중 3건이 첫 부모 기준 문서 변경뿐), `classify-1` 등 규칙 버전 기록(T-111·T-112), `step_logs` 캐럿 ANSI(FU 후보 L1), 러너 절대 경로는 채점 쪽 접두 제거 규칙 사전 등록.
  - 변경 경로는 줄기 A 허용 범위 안이다. domain·pyproject·docs 변경은 0이다. 추가된 줄의 비밀·개인정보 실히트는 0건이다. MANIFEST는 검수 전후 145개 OK다.
  - 기록: `D:\dev-tmp\review-a-107\REVIEW-report.md`(저장소 밖 탐침·변이·재현 스크립트 포함)
- **수정 1회**: `e759ec5` → `4c8a478`(origin/main `514e9ad` merge, 충돌 없음) → `2c0f254`(B-1 방식 (a), S-1·S-2·N-1·N-2·N-3·N-5 수정. Main 결정 2026-12-25). 브랜치 CI run `51649984946`(`2c0f254`) success(검수자가 직접 확인).
- **재검수 판정 REVISE**(`2c0f254`, 새 세션, blocker 1, should-fix 1, nit 3)
  - merge 커밋은 origin/main 내용만 가져왔다(`git merge-tree` 트리 일치, 양방향 patch-id 일치). 수정 경로는 `pack_builder.py`·`test_pack_builder.py`뿐이다. pyproject 변경 0, 테스트 삭제 줄 0, 골든 변경 0(`37c2285` 대비 `policy_version` 줄뿐).
  - ruff check 통과, pytest 1667 passed. 보관본 무효 경로에서 1657 passed, 10 skipped(사유 표시). guardrails·evidence 순서를 바꿔도 853 passed. MANIFEST는 검수 전후 145개 OK다.
  - B-1 해소: 테스트 이름의 비밀 7종 × 420개 위치에서 값 조각 누출 0, 160자 넘는 JUnit source 0, 표식 반쪽 0. 마스킹 전 줄 안 자르기는 파일 전체에서 남아 있지 않다(SHA `[:7]` 제외).
  - blocker B-2(수정으로 새로 생김): 마스킹된 source를 자른 끝 `token=...`을 SECRET_KV가 다시 값으로 마스킹하고, 다시 자르면 같은 문자열로 돌아와 `_fit`이 끝나지 않는다. `token=`·`password: `·`api_key=`·`secret="…"`·`Authorization: Bearer`·`case[token=…]`이 이름 앞 약 108~133자에 있을 때 재현된다(lead 15~18개씩). 누출은 없고 pack 생성이 멈춘다.
  - should-fix S-1 잔여: 마지막 줄이 빈 줄인 log·test_source 창은 잘려도 범위가 그대로다(합성 30줄 주장 / 17~20줄). `_recut`의 줄 수 비교가 빈 끝 줄을 세지 않아 "마스킹이 줄을 합침"으로 오판한다. 실제 6건은 범위가 있는 11개 항목이 모두 일치했다.
  - 해석 평가: (가) 매핑이 없으면 원래 범위 유지는 수용하되, FU-006 여러 줄 탐지기는 PackBuilder의 마스킹 전 줄 단위 창 경계에서 잘린 조각도 탐지하는지 시험하는 조건을 인계한다. (나) 줄 중간 자르기에서 그 줄을 세는 방식은 수용하고, ARCHITECTURE에 "마지막 줄은 일부일 수 있음"을 적는다. pack key 정리는 Validator의 file 구간 대조와 판정·클러스터에 영향이 없다. intake 긴 줄 치환은 줄 전체 치환이라 마스킹 우회가 없다. `...` 표식은 Validator가 `rstrip(".")`로 처리한다. T-111·T-112는 source의 이름 부분을 파싱하지 않는다.
  - 변이: 19종 중 18종 검출(1차 생존 N4·N10·N14 모두 검출). 생존은 자른 source의 재마스킹 생략(N-9, 경로는 실제로 쓰임).
  - 실제 pack 6건: GitHub API GET만 써서 다시 만들었다. 크기 4,256/9,322/8,577/10,422/8,987/3,651자, 6건 모두 `guarded_send` 건조 실행 ALLOWED·잔여 0이다. 범위 항목은 9개이고 모두 맞다(보고 당시 11개로 적은 것은 잘못 센 것이며, 2차 재검수에서 정정). 50130672035 log는 `#L183-L203`, 50690726798 test_source는 `#L171-L191`이고 둘 다 21줄 text와 맞는다. 외부 전송은 없다(DEC-028).
  - nit: N-9 재마스킹 테스트 공백, N-10 soft cap이 창 앞부분을 남겨 실패 줄이 빠질 수 있음(기존), N-11 test file 경로의 양방향 문자(기존). 1차 N-4·N-6·N-7·N-8은 기록만 한다(Main 결정).
  - 기록: `D:\dev-tmp\review-a-107\REVIEW-recheck.md`(수정 지시 초안과 문서 반영 제안 포함, 스크립트 `recheck\`)
- **수정 2회**: `2c0f254` → `a3c9fbf`(main merge 없음). B-2 종료 보장, S-1 잔여, N-9 테스트(Main 결정 2026-12-25). 변경 경로는 `pack_builder.py`(+72/−11)·`test_pack_builder.py`(+218/−3)뿐이다. 테스트 삭제 줄 3줄은 보조 함수 `lines_left`의 본문이다. 새 본문은 자른 text에서 값이 같고, 빈 끝 줄만 한 줄로 더 센다(약화 없음).
- **2차 재검수 판정 PASS**(`a3c9fbf`, 새 세션, blocker 0, should-fix 0, nit 5)
  - ruff check 통과, pytest 1693 passed. 보관본 무효 경로에서 1683 passed, 10 skipped(사유 표시). guardrails·evidence 순서를 바꿔도 879 passed. 골든은 `37c2285` 대비 `policy_version` 줄뿐이다. 추가 줄 290줄의 비밀·개인정보 실히트는 0건이다(합성 값만). MANIFEST는 검수 전후 145개 OK다.
  - B-2 해소: source 후보는 많아야 9개다. 모두 마스킹이 끝난 값의 앞부분 + `...`이거나 상수 `junit:...`이고, 160자 이하다. 그중 "다시 마스킹해도 그대로"인 첫 후보를 쓴다. `sanitize_pack`은 문자열마다 따로 마스킹하므로(main·FU-006 모두), 다시 자르기는 많아야 1라운드다. 비밀 14종(key=value 6종, 여러 key=value, 공백 없는 이름 포함) × lead 300개 = 4,200개 build와 특수 이름 9종(빈 이름, 표식만, 공백만 등), 긴 `check.file` 4종에서 반복 0이다(최대 `_mask` 3회). 같은 범위에서 값 조각 누출, 160자 초과, 표식 반쪽, 재마스킹 변화, `size_chars` 불일치도 모두 0이다.
  - 안정 점검과 pack 안 마스킹이 다르면 문맥 Sanitizer로 시험했다. 고정 형식을 키우지 않는 경우는 `junit:<file>#...`로 끝난다. 고정 형식까지 160자 넘게 키우는 Sanitizer는 끝나지 않는다. `SOURCE_PASSES`는 후보 제한이지 루프 상한이 아니다. 실제 Sanitizer 구조에서는 생기지 않는 경우라 nit N-13(전제 문서화, 선택 하드 상한)으로 둔다.
  - S-1 잔여 해소: 원본 줄 내용까지 대조하는 오라클로 확인했다. 빈 끝 줄·빈 끝 줄 둘·파일 끝·빈 줄 덩어리·긴 줄 + 빈 끝 줄 × log/test_source × 자르지 않음·soft cap·size limit·intake 설정에서 1,017개 항목 불일치 0이다. 마지막 줄이 글자 그대로 `[TRUNCATED]`인 창만 범위가 넓게 남는다(N-12, 기존, 기록만).
  - 변이 34종 중 28종 검출(B-2·S-1 잔여·N-9 되돌림, 1차 B-1·S-1·S-2·N-1·N-2·N-3·N-5 되돌림 모두 검출, 길이 조건 제거는 멈춤으로 검출). 생존 6종 중 3종은 등가다. 나머지는 `SOURCE_PASSES = 0`(잘린 source가 모두 이름 없는 고정 형식이 되는 근거 품질 공백, N-14)과 긴 `check.file` 고정 형식 경로 2종(N-15)이다.
  - 실제 pack 6건: 크기와 내용이 `2c0f254` pack과 같다. 6건 모두 ALLOWED·잔여 0이고, 범위 항목 9/9가 맞다. 외부 전송은 없다(DEC-028).
  - FU-006 호환: 검수 worktree에서 `origin/s-b/fu-006-name-swallow`(`0446cd8`)를 임시 merge했다(충돌 없음). ruff 통과, evidence+guardrails 1071 passed, 전체 1885 passed였다. B-2 탐침·범위 오라클·실제 pack 6건 결과는 같았다. 확인 뒤 `git merge --abort`로 되돌렸다. FU-006 판정은 별도 L3 검수 몫이다.
  - nit(병합 뒤 FU·기록): N-12 `[TRUNCATED]` 글자 줄, N-13 종료 전제 문서화·선택 하드 상한, N-14 자르기 정보량 단정, N-15 긴 `check.file` 테스트, N-16 길이 조건 변이가 실패가 아니라 멈춤으로 드러남. N-10·N-11·`_search_term`·1차 N-4·N-6·N-7·N-8은 기록만 한다.
  - 기록: `D:\dev-tmp\review-a-107\REVIEW-recheck2.md`(문서 반영 제안 최신본 포함, 스크립트 `recheck2\`)
- **검수자**: 구현 세션과 분리된 Orca 워커 3세션(Claude Opus 5.5, high). 매번 새 세션, 읽기 전용, detached worktree `D:\QA_agent_wt\review-a-104`의 별도 venv(`qa_agent.__file__` 확인). 탐침·변이·실제 pack 재현은 저장소 밖에서 했고 pack은 외부로 보내지 않았다. 구현 세션은 Orca 워커(Claude Sonnet 5.5, high, 구현·수정 1·수정 2 각각 새 세션)다.
- **미실시**: 실제 LLM 응답에서의 근거 유효율(DEC-028로 전송 금지), 실제 보관본에 없는 형태(비밀값이 든 테스트 이름, key=value 이름)는 합성 값으로만 검증했다.
- **병합(Main, 2026-12-25)**: PR #44(`896ac6f`). PR CI success(run `51663776470`). 병합 전 확인: 브랜치가 `main` `514e9ad`를 포함, 변경 9개 파일 모두 줄기 A 허용 경로, 추가 줄 비밀·개인정보·금지 문구 스캔 0건.
- **병합 후**: `main` `896ac6f`에서 ruff 통과, pytest 1693 passed(메인 venv, `qa_agent.__file__` 확인). push CI run `51663980994` success.

## REV-015 FU-006 입력 가드레일 S-1 수정: 합집합 마스킹과 이름의 드라이브 루트 정지 (FU-005 REV-013 ASK-1, AC-034~037, L3)
> 전체 근거는 저장소 밖 검수 보고에 있다. 아래는 그 요약이다.

- **대상**: 기준 `37c2285` → `0446cd8`(1개 커밋, 8개 파일, +574/−35). 브랜치 `s-b/fu-006-name-swallow`. 브랜치 CI run `51652099100` success(Main 확인).
- **diff**
  - `sanitizer.py`: 탐지기 순차 마스킹을 패스별 합집합 마스킹으로 바꿨다(`merge_findings`, `_apply_markers`, 입력 `MAX_PASSES=3`).
  - `validator.py`: 출력 재검사는 `max_passes=1`이다.
  - `detectors.py`: 이름 그룹이 뒤따르는 드라이브 루트 앞에서 멈춘다(`_DRIVE_ROOT`, `_DRIVE_ROOT_AHEAD`, `_NAME_WORD`). EMAIL이 URL userinfo의 비밀번호를 잡지 않는다(`_email_accepted`). N3 주석을 고쳤다.
  - 테스트와 코퍼스는 추가만 했다. 기존 코퍼스 97건(86 + keep 11)은 삭제·변경이 없고 BASE와 결과·건수가 같다. 변경 경로는 모두 줄기 B 허용 경로 안이다. pyproject는 바뀌지 않았다.
- **실행 결과**: ruff 통과, `ruff format --check`(guardrails) 14 files, pytest **1746 passed**, llm→guardrails·guardrails→llm 각 1160 passed.
- **판정 REVISE**(블로커 없음)
  - S-1 수정 확인: 1차 삼킴 13종 + 재현 5종에서 `main`은 17/18 누출, FU-006은 입력·출력 재검사 모두 0이다.
  - 합집합 마스킹: 독립 오라클(겹침 그래프 연결 요소)과 무작위 12만 건 × 패스 1~4에서 결과·건수 불일치 0, 잘린 표지 0이다. 오라클은 일부러 망가뜨린 변형 5종을 모두 잡았다.
  - 다중 패스: 입력은 3패스 뒤 잔여가 있으면 차단, 출력은 1패스 뒤 잔여가 있으면 PROVIDER_INVALID다. 잔여 검사를 통과한 결과는 고정점이라, 패스 한도를 넘는 연쇄가 통과해 나가는 경로가 없다. 라벨이 키로 읽히는 연쇄는 2패스에서 멈추고, 증가는 선형이다.
  - EMAIL 규칙: 성질 시험 70만 건에서 userinfo로 제외된 이메일 35,688건 모두 로컬 부분이 URL_CREDENTIALS 구간 안이다.
  - 회귀 분석: 구현 보고의 입력 5건·출력 39건을 같은 시드로 정확히 재현했다.
    - 4건은 `main`에도 있는 SECRET_KV bare 값 결함이다(같은 텍스트에서 `main`은 다른 비밀값을 누출, 값 단위 맞바꿈).
    - 1건은 설계상 미검출(영숫자 뒤 루트)을 표지 라벨이 우연히 가린 경우다.
    - 독립 생성기(2만 건)에서도 같은 기전만 나왔다. 비밀값 전송 누출은 2,773 → 2,496, 이름 2,978 → 2,692, 입력 차단 38 → 0이다. 새 누출 경로는 없다.
  - **should-fix SF-1**(이번 diff가 만든 덜 가리는 변화)
    - 이름이 사용자 경로가 아닌 드라이브 루트 앞에서도 멈춘다. 그래서 이름 끝의 한 글자 단어 뒤에 `$`·`:`와 구분자가 오면 그 글자가 남는다(`C:\Users\Kim J$\Documents` → `J$`, `/c/Users/Kim Q$/repo` → `Q$`).
    - 정지 루트를 사용자 경로 루트(`X:`/`X$` + 구분자 + `Users` + 구분자)로 좁히면 해결된다. 탐침 시뮬레이션에서 삼킴 수정과 퍼징 결과는 그대로였다.
  - nit
    - N1: EMAIL 제외 조건을 넓히는 변이가 살아남는다. 누출은 없고 출력 거부만 늘어난다.
    - N2: 다음 패스 구간에 접한 표지의 건수 변이가 살아남는다. 감사 건수에만 영향이 있다.
    - N3: 보고의 코퍼스 건수 98은 실제로 97이다.
    - N4(T-107 인계): 4개 이상 연쇄에서는 최종 pack이 Sanitizer 고정점이 아닐 수 있다.
  - 출력 Validator 패스 수(ASK 후보): **1패스 유지 추천**.
    - 1패스가 받아들인 답은 3패스에서도 같은 내용으로 저장된다(포함 관계, 위반 0/36,000).
    - 마스킹된 pack을 인용한 답 30,000건에서는 두 설정 모두 거부 0이다.
    - 원문 PII가 든 답에서 1패스 거부는 1.1~1.5%이고, 저장된 누출 값은 더 적다(948 vs 957, 2,168 vs 2,196).
    - 패스 수는 분석 결과만 바꾸고 판정 경로에는 닿지 않는다(DEC-001, AC-024).
  - 성능: 12,000자 최악은 FU-006 약 0.10초, `main` 약 0.08초다(공유 기계, 벽시계 9회 중 최소). ×1~×8에서 글자당 시간이 일정하다.
  - 변이 31종 중 26종 검출. 생존 5종은 동치 2, 누출 없는 테스트 공백 2(N1·N2), SF-1과 같은 미고정 동작 1이다. 구현 세션 변이 16종의 실패 수는 보고와 같다.
  - T-107 통합: `2c0f254`와 no-commit 병합 시 충돌 0, evidence+guardrails 1,045 passed, 전체 1,859 passed. PackBuilder 합성 빌드 9종은 `main` 방식과 pack이 같았다. S-1 줄을 넣은 빌드에서 `main` 방식은 토큰·이름을 pack과 JUnit source에 남겼고 FU-006은 0이었다.
  - 보안 검사(추가 574줄): 실제 값 0, 사용자 이름·비밀값은 합성 값만 썼다.
  - 범위 밖(오너 결정 후보 Q-2): SECRET_KV bare 값이 공백 없이 이어지는 다음 비밀 키를 삼킨다(`user=bob|password=<A>|token="<B> x"`에서 `<B>` 남음). `main`과 같은 결과다. 새 FU(L3)로 열고, 실제 데이터 pack 외부 전송 순서 조건(DEC-028)에 넣을지 정한다.
- **검수자**: 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh). 읽기 전용, detached worktree `D:\QA_agent_wt\review-b-fu005`의 별도 venv(`qa_agent.__file__` 확인). 비교 기준은 `37c2285` 사본, 탐침·변이는 저장소 밖에서 합성 데이터로만 했다. 끝난 뒤 worktree와 `D:\QA_agent`의 `git status`는 깨끗하다. 구현 세션은 Orca 워커(Claude Opus 5.5, high, 사용량 한도로 중단 후 재개)다.
- **미실시**: 브랜치 CI 직접 확인(Main), 금지 문구 스캔(Main), 실제 be-myagent 전송, 실제 Windows 로컬 로그 발생률, SF-1 수정안의 저장소 검증(탐침·변이로만 확인).
- **상태(Main, 2026-12-25)**: 병합 전. SF-1 수정(같은 브랜치)과 재검수, 오너 결정 Q-1(출력 재검사 패스 수)·Q-2(SECRET_KV bare 값 삼킴, BL-009) 대기. 사용자 지시로 수정 세션은 아직 시작하지 않았다. DEC-028의 외부 전송 제약은 유지된다.
- **오너 결정(2026-12-25, DEC-030)**: SF-1은 같은 브랜치에서 고친다(정지 루트를 사용자 경로 루트로 좁힘). 출력 재검사는 1패스를 유지한다. Q-2는 FU-009(L3)로 열고 실제 데이터 pack 외부 전송 조건에 넣는다. 수정 범위는 TASKS FU-006 행이 원본이다. 수정 뒤 새 세션 L3 재검수를 한다.
- **결과(2026-12-25)**: REVISE 1회차(`f661bbc`·`9d17372`)를 재검수 REV-016이 PASS로 판정했고, PR #47(`83fd320`)로 병합했다.
- **검수 작업 공간 정리(2026-12-25)**: 이 검수와 REV-014 검수에 쓴 detached worktree(`review-b-fu005` @`0446cd8`, `review-a-104` @`a3c9fbf`)는 변경 없이 깨끗한 상태로 삭제한다. 판정과 근거 요약은 이 문서(REV-014·REV-015)에 있다. 전체 검수 보고·탐침 스크립트·출력은 worktree 밖 저장소 외부 작업 폴더에 남는다(합성 데이터만). 재검수는 새 detached worktree에서 한다.

## REV-016 FU-006 REVISE 1회차 재검수: 이름 정지를 사용자 경로 루트로 좁힘 (REV-015 SF-1·N1·N2, DEC-030, AC-034~037, L3)
> 전체 근거는 저장소 밖 검수 보고에 있다. 아래는 그 요약이다.

- **대상**: 브랜치 `s-b/fu-006-name-swallow`
  - `f661bbc`: `origin/main` `bacc0b4`를 `--no-ff`로 병합한 커밋
  - `9d17372`: SF-1·N1·N2 수정(1커밋, 3파일 +111/−10)
  - 1차 검수 대상은 `0446cd8`(REV-015)이다. 브랜치 CI run `51793528072` success(Main 확인).
- **diff**
  - `detectors.py`: 이름 정지 루트를 `_USER_ROOT`(영숫자가 아닌 경계 + 글자 + `:`/`$` + `\` 1개 이상 또는 `/` + Users(대소문자 무시) + 구분자)로 좁혔다. lazy lookahead(`_USER_ROOT_AHEAD`)와 세 단어 방식(`_NAME_WORD`)이 같은 루트를 쓴다. 주석에 목적과 SF-1을 적었다.
  - 테스트는 추가만 했다(삭제 0줄).
    - SF-1 정확 출력 7형, 출력 재검사 3형
    - 사용자 경로 루트 변형 3형
    - N1 입력(1패스)·출력 각 1건, N2 건수 1건
  - `config/sanitizer.toml`·pyproject 변경은 없다. 변경 경로는 모두 허용 경로 안이다.
  - 병합 커밋 `f661bbc`는 자동 병합 결과와 트리가 같다(충돌 해결 흔적 없음). 브랜치가 더한 diff는 1차 검수 diff(`37c2285..0446cd8`)와 같고, main 쪽 guardrails 변경은 0이다.
- **실행 결과**
  - ruff 통과, `ruff format --check`(guardrails) 14 files
  - pytest **1901 passed**(`f661bbc`는 1885)
  - llm→guardrails·guardrails→llm 각 1176 passed
  - `tests/unit/evidence` 140 passed(`test_b2` 10)
- **판정 PASS**(블로커 0, should-fix 0, nit 4)
  - SF-1: 3형과 `Fixture D:\tmp\x` 등 11형에서 수정 전에는 한 글자 부분이 남았다. 수정 후에는 입력·출력 모두 이름 전체가 표지 안이다. 새 SF-1 테스트 10개는 수정 전 src에서 모두 실패하고 수정 후 통과한다.
  - S-1 보존
    - 1차 삼킴 13종 + 재현 5종은 입력·출력 누출 0이다(`main` 17).
    - 사용자 경로가 아닌 루트 뒤 비밀 키·값 24형과 사용자 경로 루트 변형 29형도 누출 0이다. 변형은 대소문자, `\\`, `/`, 혼합, Git Bash, WSL, UNC, NBSP·전각·탭, JSON을 포함한다.
    - 무작위 적대 탐색 4만 건에서 비밀 값 누출 0, `main`보다 더 남긴 값 0이다.
    - 근거는 두 가지다. 합집합 마스킹에서는 모든 탐지기가 원문을 본다. 정지 루트는 탐지기의 드라이브 시작 형식과 같다.
  - 1차 성질 유지
    - 합집합 오라클 12만 건 × 2 불일치 0, 자체 검증 5/5
    - EMAIL 제외 성질 위반 0, 라벨 연쇄 2패스 정지
    - 출력 1패스 포함 관계 위반 0(1차와 같은 수치)
  - 퍼징
    - FU-005 생성기 시드 20261223 2만 건: 계약 대상 이름 누출 0, 입력 차단 0, 기타 비밀 418 = 418. 수정 전후 결과가 다른 텍스트 0
    - 독립 생성기 시드 9119: 다른 텍스트 1건(더 가림)
    - 추가 시드 4242·31337(두 생성기): 차이 0
  - 변이 24종 중 19종 검출. REV-015에서 생존한 R09(역)·R02·R10은 모두 잡힌다. 생존 5종은 다음과 같다.
    - 동치 2: Users 뒤 구분자 1개, 루트 앞 `\s`
    - 강화 방향 1: 루트 글자 대소문자 무시
    - 테스트 공백 1: `users?`, N2
    - 기존 64자 경계 1
  - 성능: 12,000자 최악 0.061초(`main` 0.044초), 수정 전후 같음, ×1~×8 선형
  - T-107 통합
    - PackBuilder 합성 빌드 8종은 수정 전후 pack이 같다.
    - SF-1 줄을 넣은 빌드에서는 수정 후 한 글자 부분이 0이고 pack이 더 짧다. 문자열 단위 잔여 0, Sanitizer 고정점이다.
    - `sanitize_pack` 문자열 단위 마스킹(DEC-029 5번 전제)은 그대로다.
  - 보안 검사(추가 111줄): 실제 값 0. 사용자 이름·비밀값·도메인·전화번호는 합성 값만 썼다.
  - FU-009(SECRET_KV bare 값 삼킴): 40형에서 수정 전후 결과가 같다. 이번 수정은 이 결함을 늘리지 않는다. 실제 데이터 pack 외부 전송 조건(DEC-030 4번)은 그대로 남는다.
  - nit
    - **N-1(누출 방향, `main`과 같음)**
      - 이름의 구분자를 찾는 64자 범위가 이름 뒤 공백과 비사용자 드라이브 글자도 센다. 그래서 정렬 공백 뒤 비사용자 루트가 64자 밖에 오면 세 단어 방식으로 넘어간다.
      - 4단어 이상이거나 NBSP로 나뉜 이름이면 넷째(둘째) 단어부터 남는다. 1차 구현보다 덜 가린다.
      - 적대 탐색에서 이름 단어 +0.25%였고, 64자 상한으로 모두 설명된다. 비밀값과는 무관하다.
      - DEC-031 알려진 한계로 기록하고 BL로 둔다.
    - N-2: `users?` 변이 생존. `X$\User\` 사례 테스트 1건을 FU-009 때 추가한다.
    - N-3: 정지 루트 글자는 ASCII만 본다. 탐지기 시작은 U+212A 등도 받는다. 실제 경로에는 없다. 선택 수정.
    - N-4: 구현 보고 DEC 초안의 문구 3곳(ASCII 공백, 드라이브 글자와 `$`만 표지 안, N-1 한계)
  - 범위 밖 기존 결함(BL 후보)
    - `X://Users//<n>`·`X:\/Users\/<n>`(JSON 슬래시 이스케이프) 미탐지
    - 세 단어 방식의 비ASCII 공백 처리
    - 64자 경계 테스트 미고정
    - 모두 `main`과 같다.
- **DEC**: 마스킹 합성 규칙은 DEC-031로 기록했다. 검수 보고 §11 수정안을 따랐다(5번 문구 정정, 7번 문자열 단위 전제, N-1·N-3 한계 추가).
- **후속(Main)**: N-1·O-2·O-3은 BL-010, N-2·N-3은 FU-009 인계. `X://Users//`·`X:\/Users\/` 미탐지는 이미 BL-007에 있다(FU-006 전후 같음).
- **검수자**: 구현 세션·1차 검수 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh)
  - 읽기 전용, detached worktree `D:\QA_agent_wt\review-b-fu006`의 별도 venv(`qa_agent.__file__` 확인)
  - 비교 기준 `f661bbc`·`37c2285`는 검수자가 `git archive`로 만든 사본이다. 탐침·변이는 저장소 밖에서 합성 데이터로만 했다.
  - 끝난 뒤 worktree(`9d17372`)와 `D:\QA_agent`(`main` `bacc0b4`)의 `git status`는 깨끗하다.
- **미실시**: 브랜치 CI 직접 확인(Main), 금지 문구 스캔(Main), 실제 be-myagent 전송, 실제 Windows 로컬 로그 발생률
- **병합(Main, 2026-12-25)**: PR #47 CI run `51798779284` success, 추가 675줄 비밀·금지 문구 스캔 0건. 병합 `83fd320`. `main`에서 ruff 통과, pytest **1901 passed**, push CI `51798945487` success.

## REV-017 FU-009 SECRET_KV bare 값 삼킴 수정: 기존 패턴 + 정지 패턴 합집합 (DEC-030 4번, BL-009, AC-034~037, L3)
> 전체 근거는 저장소 밖 검수 보고에 있다. 아래는 그 요약이다.

- **대상**: 브랜치 `s-b/fu-009-secretkv-bare`, `6027a3a`(1커밋, 5파일 +241/−13), 기준 `a34ac42`. 브랜치 CI run `51803854977` success(Main 확인).
- **diff**
  - `detectors.py`
    - `Detector.extra`(같은 규칙의 두 번째 패턴)를 더했다. 기존 패턴 탐지 하나에 들어가는 extra 탐지는 버린다.
    - `_SECRET_KV`를 조각으로 다시 조립했다. 정규식 문자열은 수정 전과 같다.
    - `_SECRET_KV_NEXT_KEY`를 새로 두었다. bare 값이 뒤따르는 `<키 경계><비밀 키워드가 든 키>` + 구분자 앞에서 멈추고, 빈 값도 허용한다. 키 앞에 `[MASKED:`가 오면 키로 보지 않는다.
    - N-3: `_USER_ROOT` 글자를 `(?i:[a-z])`로 바꿨다.
  - 테스트·코퍼스는 추가만 했다.
    - 재현 5형 + 변형 9형 × 입력·1패스, 한 줄 연쇄, ④ 반례 11형
    - N-2 `J$\User\` 1건, N-3 4자
    - 성능 입력 8종
    - input_gate 5형, 출력 5형과 라벨 1건, 코퍼스 5건
  - 코퍼스 −1줄은 쉼표뿐이다. `config/sanitizer.toml`·pyproject 변경은 없고, 허용 경로 안이다.
- **실행 결과**
  - ruff 통과, `ruff format --check`(guardrails) 14 files
  - pytest **1980 passed**
  - llm→guardrails·guardrails→llm 각 1255 passed
  - `tests/unit/evidence` 140 passed(`test_b2` 10)
  - 수정 전 src + 새 테스트: 72 failed, 954 passed
- **판정 REVISE**(블로커 0, should-fix 2, nit 5)
  - 재현·변형: 44형 × 접두 7종 308텍스트(입력 3패스·실제 출력 Validator)에서 누출은 BASE 259 → NEW 28이다. 남은 28은 BASE와 같은 기존 형태 4종이다(`passed` 키 아님, `==`, 짝 안 맞는 따옴표, `""<값>`). 차단·거부 0. 실제 `guarded_send` 전송 본문에서도 재현형 값은 0이다.
  - 설계 이탈(TASKS ③ 문구 대신 기존 패턴 + 정지 패턴): **Main 해석으로 수용 가능, ASK 불필요**
    - 문구 그대로의 설계(S, S0)를 직접 재현했다.
      - `.token:`·`.token="`·`-token:`에서 첫 값이 키가 되어 남는다.
      - `_token=`에서는 BASE보다 나쁘다.
      - ④ 반례 15형 중 10형에서 값 일부가 남는다.
    - U는 ②④⑤⑦을 만족한다. 기존 코퍼스 113건과 pack 5개의 결과·건수는 수정 전과 같다.
  - 퍼징(각 2만 건): 나빠진 값과 글자는 0이다. 보고 수치는 같은 시드로 정확히 재현했다.

    | 생성기·시드 | 비밀값 누출 | 이름 누출 | 입력 차단 | 출력 거부 |
    |---|---|---|---|---|
    | FU-005 20261223 | 418 → 365 | 0 → 0 | 0 → 0 | 328 → 328 |
    | 독립 9119 | 2,496 → 2,408 | 2,692 = 2,692 | 0 → 0 | 225 → 223 |
    | 추가 시드 5150(두 생성기) | 422 → 372, 2,629 → 2,534 | 같음 | 0 → 0 | 같음 |

  - 라벨 제외: 수정 전보다 나빠지지 않는다. 제외가 없을 때 출력 거부가 는다는 측정(328 → 352, 225 → 266)을 재현했다.
  - 성능: 12,000자 최악 0.068초(BASE 0.060초), ×1~×8 선형이다. 변이 F04·F05(경계 제거·확대)는 15.0초·7.3초로 재현했다.
  - T-107 통합
    - PackBuilder 합성 빌드 8종은 수정 전후 pack이 같다.
    - FU-009 형태를 넣은 빌드에서는 NEW 누출 0, BASE는 2값을 남긴다. 문자열 단위 잔여 0, Sanitizer 고정점이다.
    - `sanitize_pack` 문자열 단위 마스킹(DEC-029 5번 전제)은 그대로다.
  - **should-fix SF-1(테스트 빈틈, 누출 방향)**
    - 새 패턴이 찾는 두 번째 값의 모양을 바꾸는 변이 5종이 테스트를 통과한다. 각각 BASE 누출로 돌아간다.
      - F08 정지 조건의 `[:=]` 제거(보고는 동치로 판단, 실제로는 `<B>.token`처럼 키워드를 품은 값이 남음)
      - 포함 대신 겹침으로 버리기
      - 구분자 `]` 제거
      - 정지 키의 키워드 조건 제거(`<B>==`가 남음)
      - bare 값의 `\` 제거
    - 테스트 9형(합성)을 더해 고친다.
  - **should-fix SF-2(주장 정정)**: "수정 전보다 덜 가릴 수 없다(구조상 보장)"는 1패스에서만 참이다.
    - 같은 텍스트의 탐지 목록은 상위집합이다(위반 0/16만).
    - 2패스부터는 NEW의 큰 표지가 BASE가 우연히 쓰던 표지 연쇄 문맥을 흡수할 수 있다.
    - 적대 문법 16만 건(비밀값 358,580개)에서 전송 누출은 67,068 → 44,920(−33%)이다. 입력 값 맞바꿈 1건, 출력에서 BASE의 우연한 거부가 사라져 저장된 값 6건이 나왔다. 두 경우 모두 값은 직접 규칙으로 못 잡는 형태다.
    - DEC 초안과 주석 2곳을 고친다. 코드 동작 변경은 없다.
  - nit
    - N-1: 라벨 제외가 표지가 아닌 `[MASKED:` 접두에도 적용되어 정지를 피할 수 있다. 수정 전과 같은 결과다. 표지 모양으로 좁히는 대안은 퍼징 수치가 같다(선택).
    - N-2: extra 탐지가 기존 탐지를 품으면 잔여 건수가 2다(주석 정정).
    - N-3: 떨어진 표지를 이으면 건수가 줄고 종류가 흡수된다(DEC 서술).
    - N-4: DEC-031 5번 "ASCII 글자 1개" 갱신. 루트 경계와 탐지기 시작 경계가 비ASCII 4자에서 다르다(출력 거부, 실패 닫힘, 수정 전과 같음).
    - N-5: 보고의 수정 전 테스트 수 표기
  - 다중 패스·실패 방향
    - 입력 차단 증가 0이다.
    - 출력 1패스 거부는 적대 문법에서 +0.08%, 퍼징에서 0·−2다. 기전은 기존 패턴이 새 표지의 라벨을 키로 읽는 것이고, 실패 닫힘이다.
    - 증식이 없다(출력/입력 길이 비 최대 3.50, 수정 전과 같음).
  - N-2·N-3: `users?` 변이가 잡힌다. 비ASCII 4자 루트 뒤 다음 이름 누출이 0이고, 새 누출은 없다.
  - 보안 검사(추가 241줄): 실제 값 0. 비밀값·이름·도메인은 합성 값만 썼다.
  - 범위 밖(BASE와 같음)
    - `-`·`_` 바로 뒤 GitHub·JWT·API 토큰 미탐지(BL 후보)
    - SECRET_KV 값 형태 잔여: 짝 안 맞는 따옴표, `==`, `""<값>`(BL 후보)
- **검수자**: 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh)
  - 읽기 전용, detached worktree `D:\QA_agent_wt\review-b-fu006`(`6027a3a`)의 별도 venv(`qa_agent.__file__` 확인)
  - 비교 기준 `a34ac42`는 검수자가 `git archive`로 만든 사본이다. 변이는 저장소 밖 사본에서 했다. 탐침은 합성 데이터만 썼다.
  - 끝난 뒤 worktree와 `D:\QA_agent`(`main` `a34ac42`)의 `git status`는 깨끗하다.
- **미실시**: 브랜치 CI 직접 확인(Main), 금지 문구 스캔(Main), 실제 be-myagent 전송, 실제 CI 로그 발생률, 보고 변이 16종 중 7종 재실행, 부록 테스트의 저장소 검증
- **후속(Main 제안)**
  - REVISE 1회차: SF-1 테스트 9형, SF-2 주석·DEC 문구, 선택 N-1. 같은 브랜치에서 하고 새 세션 L3 재검수를 한다.
  - DEC-032(정지 규칙, 검수 수정안 반영)와 DEC-031 갱신을 기록한다.
  - BL 2건(토큰 앞 경계, SECRET_KV 값 형태 잔여)을 등록하고 BL-005에 덧붙인다.
  - 실제 데이터 pack 외부 전송은 재검수 PASS·병합 뒤에 한다(DEC-030 4번).
- **상태(Main, 2026-12-26)**: 병합 전. REVISE 1회차(수정 루프 1회차)를 같은 브랜치에서 한다. 범위는 TASKS FU-009 행이 원본이다. 선택 nit N-1(라벨 제외를 표지 모양으로 좁힘)은 Main 결정으로 넣는다(검수 측정 퍼징 수치 같음. "더 가리는 방향"은 1차 구현 대비 단조가 아니다: REV-018 N-3 정정). 수정 뒤 새 세션 L3 재검수를 한다. 실제 데이터 pack 외부 전송 제약(DEC-030 4번)은 유지된다.

## REV-018 FU-009 REVISE 1회차 재검수: 정지 패턴 테스트 보강, 주석 정정, 표지 모양 라벨 제외 (REV-017 SF-1·SF-2·N-1·N-2, DEC-030 4번, AC-034~037, L3)
> 전체 근거는 저장소 밖 검수 보고에 있다. 아래는 그 요약이다.

- **대상**: 브랜치 `s-b/fu-009-secretkv-bare`, `ef2b29b`(1커밋, 3파일 +70/−10)
  - 1차 검수 대상은 `6027a3a`(REV-017), 기준은 `a34ac42`다.
  - 브랜치 CI run `51811876303` success(Main 확인)
- **diff**
  - `detectors.py`
    - 주석 외 코드 변경은 `_NEXT_SECRET_KEY` 하나다. `(?<!\[MASKED:)`를 `(?!(?<=\[MASKED:)[A-Z_]++\])`로 바꿨다.
    - 그 결과 표지 모양(`MARKER_RE`와 같음)일 때만 라벨을 키로 보지 않는다. 정지와 두 번째 패턴의 첫 키 두 곳에 함께 적용된다.
    - 주석: `Detector.extra`와 정지 패턴의 "덜 가리지 않음"을 한 패스 안으로 좁혔다(SF-2). 품는 extra 탐지의 잔여 건수(N-2), 정지 구분자의 역할(F08), 표지 모양 제외(N-1)를 적었다.
  - 테스트는 추가만 했다(23건).
    - `FU009_MORE_FORMS`에 검수 9형 × 입력·1패스
    - N-1 회피 2형(`[MASKED:token:`, `[MASKED:TOKEN:`) × 2패스
    - 출력 R01 1형
    - 기존 파라미터 테스트의 assert에 세 번째 값 부재를 더했다(강화).
  - `config/sanitizer.toml`·pyproject 변경은 없다. 변경 경로는 모두 허용 경로 안이다.
- **실행 결과**
  - ruff 통과, `ruff format --check`(guardrails) 14 files
  - pytest **2003 passed**
  - llm→guardrails·guardrails→llm 각 1278 passed
  - `tests/unit/evidence` 140 passed(`test_b2` 10)
  - 수정 전 src + 최종 테스트
    - `a34ac42`: 95 failed / 954 passed(새 23건 모두 실패)
    - `6027a3a`: 4 failed / 1045 passed(N-1 테스트만 실패)
- **판정 PASS**(블로커 0, should-fix 0, nit 5)
  - SF-1
    - 검수 9형의 문자열·기대 출력이 1차 검수 부록 A와 같다. 출력 R01 1형도 들어갔다.
    - 변이 F08·R01·R05·R08·R10은 모두 새 테스트에서 잡힌다. 각 변이는 주석에 적힌 2형 × 2패스에서 실패한다.
    - F01~F16 16종은 모두 검출이다.
    - 변이 37종 중 27종 검출, 생존 10종의 내역
      - 동치 2: R06, possessive 제거
      - 적대 형태에서만 차이 6: R02(값 누출 0), R03, R12, N-1 대소문자·숫자·`[` 3종
      - 테스트 보강 후속 2: N-1 lookbehind 제거, 중첩 수량자
  - SF-2·N-2 주석: 사실과 맞는다. BASE 대비 1패스 상위집합 위반은 0/4만이다. "잔여 2건"은 1개를 품을 때만 정확하다(N-4).
  - N-1
    - 회피 5형(`[MASKED:token`, `.[MASKED:token`, `[MASKED:TOKEN:`, `.[MASKED:x.token`, `|[MASKED:API_KEY=`)에서 값이 남지 않는다(`6027a3a`는 모두 남김).
    - 진짜 표지 모양(`[MASKED:TOKEN]:`)은 BL-005대로 남는다.
    - 성능
      - `[MASKED:` 겨냥 15종 × 4배율: 최악 0.016초, 글자당 시간이 일정(선형)
      - 저장소 적대 입력 47종 최악 0.069초(`6027a3a` 0.068초)
  - 회귀(`6027a3a` 대비)
    - 퍼징 4묶음(FU-005 생성기 시드 20261223·2718, 독립 생성기 시드 9119·2718, 각 2만 건): 결과가 다른 텍스트 0
      - 비밀 누출 365·370, 2,408·2,491(같음)
      - 이름 누출·입력 차단·출력 거부 같음
    - 1차 검수 308텍스트(누출 28), 코퍼스 118건, pack 5개: 차이 0
    - 적대 문법 8만 건: 전송 값 −66, 입력 차단 0 → 0, 출력 거부 825 = 825
  - T-107 통합
    - PackBuilder 합성 빌드 8종은 세 버전 pack이 같다.
    - 주입 빌드에서 NEW 누출 0이다(`6027a3a`는 N-1 회피 값 2개를 남김). 문자열 단위 잔여 0, Sanitizer 고정점이다.
  - 보안 검사(추가 70줄): 실제 값 0. 합성 값 `SYNTH…`만 썼다.
  - nit
    - **N-1(누출 방향 테스트 빈틈, 현재 코드는 맞음)**
      - N-1 정규식의 lookbehind를 지운 변이(`(?![A-Z_]++\])`)가 테스트를 통과한다.
      - 그 변이에서는 대문자 괄호 키 `password=<A>|headers[TOKEN]: <B>`, `.env[API_KEY]: "<B>"`의 `<B>`가 수정 전처럼 남는다.
      - 대소문자 무시·숫자 허용·`[` 제거 변이도 생존한다. 이 셋은 원문에 표지 글자가 있을 때만 차이가 난다.
      - 테스트 4~5형을 다음 가드레일 L3 Task에 넣는다.
    - N-2: N-1 lookahead를 겨냥한 성능 입력이 없다. 중첩 수량자 변이(`[MASKED:` + 대문자 열에서 지수 시간)가 통과한다. `ADVERSARIAL` 1종을 추가한다.
    - **N-3(기록 정정)**: N-1은 `6027a3a` 대비 단조가 아니다.
      - 적대 문법 8만 건에서 76값을 더 가리고 10값을 덜 가렸다.
      - 모두 원문에 표지가 아닌 `[MASKED:`가 있는 텍스트다. 덜 가린 10값은 `a34ac42`도 내보낸다.
      - 기전: 표지가 아닌 `[MASKED:<키>`가 이제 키라서, 그 따옴표 값이 짝 안 맞는 따옴표로 다음 키를 품는다(BL-012 형태).
      - REV-017 상태 줄의 "더 가리는 방향"을 이렇게 정정한다. DEC-032에 적었다.
    - N-4: `Detector.extra` 주석과 DEC 초안의 "잔여 2건"은 "겹친 탐지 수(2 이상), 일부 겹침 포함"이 정확하다. 4만 원문에서 2개 이상을 품는 경우 69, 일부 겹침 17이다.
    - N-5: 생존 R03·R12는 적대 형태에서만 값이 남는다(R03 표지 + 구분자, R12 `<B>bypass:` 연쇄). 테스트는 선택이다.
  - 실제 데이터 pack 외부 전송 조건(DEC-030 4번): 현재 코드에서 새 누출 경로는 없다. FU-006·FU-009 병합으로 조건이 충족된다.
- **DEC**: DEC-032(정지 규칙)를 새로 기록하고 DEC-031을 갱신한다. 검수 보고 §7 문구를 따른다.
  - 결정 2번: 잔여 건수
  - 결정 3번: 표지 모양 제외의 범위와 비단조
  - 결정 4번: N-1 선형
  - 남는 한계: `[MASKED:` 접두 형태
- **후속(Main)**
  - N-1·N-2 테스트와 N-4 주석은 다음 가드레일 L3 Task(BL-011)에 넣는다. BL-011 비고에 적는다.
  - BL-012에 `[MASKED:` 접두 형태를 덧붙인다.
- **검수자**: 구현 세션·1차 검수 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh)
  - 읽기 전용, detached worktree `D:\QA_agent_wt\review-b-fu006`(`ef2b29b`)의 별도 venv(`qa_agent.__file__` 확인)
  - 비교 기준 `6027a3a`·`a34ac42`는 검수자가 `git archive`로 만든 사본이다. 변이는 저장소 밖 사본에서 했고, 탐침은 합성 데이터만 썼다.
  - 끝난 뒤 worktree와 `D:\QA_agent`(`main` `2313afd`)의 `git status`는 깨끗하다.
- **미실시**
  - 브랜치 CI 직접 확인(Main), 금지 문구 스캔(Main)
  - 실제 be-myagent 전송, 실제 CI 로그 발생률
  - 1차 검수 적대 문법 16만 건 재실행(BASE 대비 수치는 REV-017 인용)
  - 후속 테스트 초안의 저장소 검증
- **병합(Main, 2026-12-26)**: PR #51 CI run `51816347527` success, 추가 301줄 비밀·금지 문구 스캔 0건. 병합 `94dd1a5`. `main`에서 ruff 통과, pytest **2003 passed**, push CI `51816496288` success. nit N-1·N-2(정규식 변이 테스트, 성능 입력)와 N-4 주석은 BL-011 착수 때 넣는다(REV-016 N-2와 같은 처리).

## REV-019 T-111 Markdown 리포트 독립 검수: 이스케이프·링크·판정 불변 통과, 정적 import 검사 보강 필요 (AC-026, DEC-001·DEC-026·DEC-029, AC-024, L1 + 비신뢰 문자열 표시)
> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-a-111\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: 브랜치 `s-a/t-111-report`, `f40a100`(1커밋, 13파일 +1920), 기준 `fad7a67`
  - 브랜치 CI run `51820549343` success(Main 확인)
  - 검수 worktree `review-a-111`(detached), 전용 venv의 `qa_agent.__file__`가 worktree `src`인 것을 확인했다
- **diff**
  - `src/qa_agent/report/{markdown,text,__init__}.py`와 `tests/unit/report/**`(골든 3종, 자체 오라클 `md_oracle.py`, builder, 테스트 5개)
  - 허용 경로 밖 변경, pyproject·config·docs 변경, 새 의존성은 없다. src는 표준 라이브러리와 `domain`·`rules`·`report`만 import한다
- **실행 결과**
  - ruff 통과, `ruff format --check`(report) 13 files
  - pytest **2168 passed**(기준 2003 + 165)
  - 추가 줄 비밀·개인정보 스캔 실제 값 0건(합성 `evil.example`만)
- **탐침**(저장소 밖, 합성 값)
  - 오라클: 검수자가 따로 만든 CommonMark 인라인 오라클(백슬래시 이스케이프, 코드 스팬·자동링크·raw HTML의 동등 우선순위)
    - `code()`: 고정 적대값 60종 + 위험 문자 무작위 60,000건. 모두 스팬 1개, 해독 내용 = `visible(value)`, 숨은 문자·여러 줄 0
    - 리포트 전 슬롯(BLOCKED·N/A reason, 플레이키 check_id, 보류 클러스터 pack 이름 포함): 적대값 75종 × 골격이 무해 쌍둥이와 같음. 스팬 밖 HTML은 리포트 앵커뿐이고 GFM 자동링크는 0
  - 링크 16종: 없는 ref, 대소문자, 전각, 아랍 숫자, `E1)`, 공백, `E01`, 줄바꿈, 링크 문법 주입, 클러스터 간 섞기 모두 링크 0. 앵커 `c1-e4`/`c11-e1` 충돌 없음
  - pack이 있으면 원래 `cluster.test_key`는 나오지 않는다
  - 결정성: 매핑 순서를 뒤집어도, `PYTHONHASHSEED` 3종에서도 byte 동일
- **변이** 13종 중 9 검출
  - 살아남은 2종은 실제 빈틈이다(상대 import, `from qa_agent import llm` → SF-1)
  - 다른 2종은 결과가 같은 변이다(pack ref `match`는 pydantic 패턴이 먼저 막음, 값이 같은 첨자 쓰기)
- **판정 REVISE**(블로커 0, should-fix 1, nit 8)
  - **SF-1** `test_report_readonly.py` `_imported`가 `ImportFrom`의 `module`만 본다. 상대 import와 `from qa_agent import <adapter>`가 검사를 지나간다. 지금 코드에는 이런 import가 없다. 판정 불변의 정적 근거를 보강하는 테스트 수정이다
  - nit
    - N-1 깨진 `CheckResult.status`·`RunVerdict.reasons`에서 예외
    - N-2 숫자 슬롯이 f-string에 그대로 들어감(값은 결정적 코드에서 옴)
    - N-3 근거 50개 초과 시 대상 없는 링크
    - N-4 600자 컷은 `{U+XXXX}` 확장 전 기준
    - N-5 적대 `build()`의 빠진 슬롯
    - N-6 `_RANGE_END`의 `$`
    - N-7 미실행 검사 목록 상한 없음
    - N-8 골든 C3 가설 복사
- **이탈 판정**
  - (a) `ClusterAnalysisLike` Protocol: 수용. `ClusterAnalysis`는 어댑터 `llm`에 있어 import하면 의존 방향을 어긴다. 테스트는 실제 `ClusterAnalysis`를 쓴다
  - (b) 문서 안 앵커 링크: T-111 범위에서는 수용(AC-026, TASKS ④ 충족). AC-027("원본 위치로 이동")과는 맞지 않으므로 T-112 시작 전에 오너가 정한다. 안은 신뢰된 run 메타데이터로 URL 생성, 또는 AC-027 재해석이다
  - (c) templates 미사용: 수용. ARCHITECTURE 소스 구조를 갱신한다
- **인계**
  - T-112
    - AC-027 링크 대상 결정
    - PackBuilder `notes`·`changed_files_count` 0 표시
    - 역방향 import 검사를 SF-1 형태까지 넓힘
  - T-405: pack이 없는 클러스터·플레이키 `test_key`·`verdict.reasons`는 마스킹되지 않은 Judge 값이다. 공개 job summary 전에 표시 마스킹 여부를 정한다
  - T-30x: HTML 화면은 같은 숨은 문자 규칙과 HTML 이스케이프를 쓴다. `<a id>` 앵커는 HTML을 허용하는 렌더러가 필요하다
- **미실시**
  - GitHub 실물 렌더링(외부 전송·패키지 설치 금지)
  - 실제 `classify()`·실제 pack·실제 5건(T-112)
  - unicodedata 버전 차이
- **검수자**: 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, high), 읽기 전용, detached worktree `D:\QA_agent_wt\review-a-111`(`f40a100`)의 별도 venv. 변이는 한 번에 하나씩 적용하고 되돌렸으며 끝난 뒤 worktree `git status`는 깨끗하다.
- **Main 판정(2026-12-26)**: REVISE를 같은 브랜치에서 고친다(국소 수정). SF-1은 필수, nit N-1~N-8도 허용 경로 안의 작은 수정이라 같은 회차에 넣는다. 범위의 원본은 TASKS T-111 행 "REVISE 1회차 범위"다. 이탈 (a)·(c)는 수용한다. (b)는 T-111 범위에서 수용하고, AC-027 링크 대상은 T-112 시작 전에 오너가 정한다(TASKS T-112 행 인계). 커밋 `f40a100`의 끝줄 모델 표기(Opus)는 지시 문구를 따른 것이고 실제 구현 세션은 Sonnet 5.5다. 이 기록을 정정 근거로 둔다.


## REV-020 T-111 REVISE 1회차 재검수: REV-019 SF-1·N-1~N-8 해소, PASS (AC-026, DEC-001·DEC-026·DEC-029·DEC-034, AC-024, L1 + 비신뢰 문자열 표시)
> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-a-111-recheck\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: 브랜치 `s-a/t-111-report`, 수정 커밋 `f6e0907`(8파일 +638/−86), 이전 `f40a100`, 기준 `fad7a67`
  - 브랜치 CI run `51824251073` success(Main 확인)
  - 검수 worktree `review-a-111`(detached `f6e0907`), 전용 venv의 `qa_agent.__file__`가 worktree `src`인 것을 확인했다
- **diff**
  - 허용 경로(`src/qa_agent/report/**`, `tests/unit/report/**`) 안, docs·pyproject·config·의존성 변경 없음
  - 지워진 assert는 모두 더 넓은 검사로 옮겨졌다(약화 0). 골든 변화는 `llm_not_accepted.md` C3 2줄(N-8)뿐
  - URL 생성 없음(DEC-034는 T-112 범위, 이탈 없음)
- **실행 결과**
  - ruff 통과, `ruff format --check`(report) 13 files
  - pytest **2252 passed**(REV-019 2168 + 84), `tests/unit/report` 249
  - 추가 줄 638줄 비밀·개인정보 스캔 실제 값 0건
- **항목별 해소**: SF-1, N-1~N-8 모두 해소
  - SF-1: 원본 `mutate2.py`의 M11·M12·M13 KILLED. 검사기 자체 테스트가 필수 4형태를 잡고 `from qa_agent.rules.judge import JudgeResult`는 통과시킨다. `TYPE_CHECKING` 블록, 함수 안 import, `importlib`, `__import__`, text.py 경유 import도 KILLED
  - N-2: `True`는 `` `True` ``로 표시(9개 숫자 슬롯 모두 스팬). N-3: 인용 ref 70개(모두 51번째 이후)에서 링크 ⊆ 앵커. N-4: 컷 위치 64건에서 반쯤 남은 `{U+` 0, 펜스는 컷 뒤 내용 기준, U+2028×3000 가장 긴 줄 9,691 → 1,291
- **탐침·변이**
  - REV-019 탐침 재실행: 무작위 60,000건 오라클 불일치 0, 전 슬롯 골격 동일, 링크 16종 OK, 결정성(`PYTHONHASHSEED` 3종) OK
  - REV-019 변이 M1~M13 13/13 KILLED(`mutate.py`는 바뀐 text.py에 맞춰 M2 앵커 한 줄만 고친 사본)
  - 새 변이 24종 중 21 KILLED. N-3·N-4 되돌림(X1~X6), 다른 nit 되돌림(X7~X11), 검사기 약화(X12~X15) 모두 KILLED
- **판정 PASS**(블로커 0, should-fix 0, nit 3)
  - nit-1 정적 검사는 `__builtins__["__import__"](...)`를 보지 않는다(B1 SURVIVED, 실제로 llm 적재). 지금 코드는 깨끗하고 테스트가 휴리스틱임을 밝힌다. T-112 역방향 import 검사에 하위 프로세스 `sys.modules` 검사를 더하면 함께 덮인다
  - nit-2 `text.py` docstring "한 줄 약 600자"는 백틱 값에서 맞지 않는다(펜스 포함 약 1,800자)
  - nit-3 컷이 CRLF 사이에 떨어지면 `(+N자 생략)`이 1 작다
- **범위 밖 기록**: `import qa_agent.report`가 `rules/judge.py:56-58`을 거쳐 `qa_agent.parsers`를 적재한다. ARCHITECTURE 의존 방향(`parsers`는 어댑터)과 맞지 않고 기록된 예외가 없다. T-112 역방향 import 검사 또는 백로그에서 정한다. T-111 판정에는 영향이 없다
- **미실시**
  - GitHub 실물 렌더링
  - 실제 `classify()`·pack·5건(T-112)
  - unicodedata 버전 차이
  - CI는 Main 확인 값을 썼다
- **검수자**: 구현·1차 검수 세션과 분리된 Orca 워커(Claude Opus 5.5, high), 읽기 전용, detached worktree `D:\QA_agent_wt\review-a-111`(`f6e0907`)의 별도 venv. 변이는 한 번에 하나씩 적용하고 되돌렸으며 끝난 뒤 worktree `git status`는 깨끗하다.
- **병합(Main, 2026-12-26)**: PR #56 병합 `fa4f98e`(PR CI `51827619221` success). `main`에서 ruff 통과, pytest **2252 passed**, push CI `51827775048` success. nit-1은 T-112 역방향 import 검사(인계 ④), nit-2·nit-3은 BL-013, 범위 밖 기록(`rules`→`parsers`)은 T-112 인계 ④와 BL-014로 넘긴다. 비신뢰 문자열 표시 규칙은 DEC-035로 기록했다.

## REV-021 FU-010 독립 검수: 토큰 앞 경계 `-`·`_`, 누출 0, 출력 거부 증가는 실패 닫힘으로 PASS (BL-011, DEC-021·DEC-031·DEC-032·DEC-033, AC-034~037, L3)
> 전체 근거는 저장소 밖 검수 보고(`D:\dev-tmp\review-b-fu010\REVIEW-report.md`)에 있다. 아래는 그 요약이다.

- **대상**: 브랜치 `s-b/fu-010-token-boundary`, `1ed532d`(1커밋, 5파일 +360/−14). 기준은 `fad7a67`이다.
  - 브랜치 CI run `51824262678` success(Main 확인)
  - 검수자: 구현 세션과 분리된 Orca 워커(Claude Opus 5.5, xhigh). 읽기 전용이다.
  - 검수 worktree `review-b-fu006`(detached `1ed532d`) 전용 venv에서 `qa_agent.__file__` 경로를 확인했다. 끝난 뒤 `git status`는 깨끗했다.
- **diff**
  - `detectors.py`
    - 토큰 시작 경계는 `_TOKEN_START = _NOT_ALNUM`(ASCII 영숫자만 막음)이다.
    - GitHub·API 토큰은 경계를 제자리에서 바꿨다.
    - JWT는 옛 패턴(`group=1`)을 두고, `Detector.extra`로 `_JWT_AFTER_DASH`를 더했다. 이 패턴은 토큰 run 시작에서 영숫자가 앞에 없는 첫 `eyJ`로 원자적으로 건너뛴다.
    - `Detector.extra` 주석의 잔여 건수를 "겹친 탐지 수(2 이상)"로 정정했다(REV-018 N-4).
  - 코퍼스: 8사례 + keep 1줄을 더했다.
  - 테스트는 추가만 했다.
    - 토큰 9종 × 접두 5종 × 입력·1패스
    - keep 줄, JWT 창 밀림, JWT run 1회 탐색 10ms
    - 입력 라벨 3형, 출력 fail-closed 4형
    - REV-018 N-1 5형·N-2 성능 입력·N-5 2형
  - 기존 사례·기대의 삭제나 약화는 없다. 삭제 14줄은 경계 정의·주석 교체, 쉼표, 파라미터 키 표기다. 파라미터 테스트의 기존 2형은 텍스트가 같다.
  - `config/sanitizer.toml`·pyproject 변경은 없다. 변경 경로는 모두 허용 경로 안이다.
- **실행 결과**
  - ruff 통과, `ruff format --check`(guardrails) 14 files
  - pytest **2422 passed**
  - llm→guardrails·guardrails→llm 각 1697 passed
  - `tests/unit/evidence` 140 passed
  - 수정 전 src(`fad7a67`) + 최종 테스트: 393 failed / 1075 passed(보고와 같음)
- **판정 PASS**(블로커 0, should-fix 0, nit 5)
  - 누출 탐침: 토큰 9종 × 맥락 10종 × 접두 4종 + 추가 접두 9종(합성)
    - 영숫자가 아닌 접두 423사례에서 세 경로(입력 3패스·실제 `guarded_send` 전송 본문·실제 `validate_output` 저장) 모두 누출 383 → 0이다. 입력 차단·출력 거부는 0이다.
    - 영숫자 바로 뒤(`x<T>`, `9<T>`) 18사례는 두 버전 모두 남는다(설계).
  - 1패스 상위집합
    - 무작위 20만 건에서 JWT·GITHUB_TOKEN·API_TOKEN 탐지 구간 위반 0이다.
    - JWT "첫 eyJ로 충분"은 같은 run 오라클 누락 0으로 확인했다.
    - JWT 제자리 변경의 창 밀림 반례(`x-eyJSa1.eyJSb2.eyJSc3.SYNTHd4`)를 재현했다.
  - 퍼징(각 2만 건, base → new)

    | 묶음 | 비밀 누출 | 출력 거부 |
    |---|---|---|
    | FU-005 생성기 20261223 | 365 → 99 | 328 → 336 |
    | 독립 생성기 9119 | 2,408 → 2,327 | 223 → 227 |
    | 추가 시드 5150 | 372 → 103, 2,534 → 2,465 | 284 → 292, 221 → 221 |
    | 검수 시드 4242 | 344 → 104, 2,459 → 2,374 | 347 → 351, 224 → 228 |

    - 이름 누출·입력 차단은 늘지 않았다.
    - 6묶음 모두 덜 가린 값·글자 0, base만 거부 0이다.
  - **Main 판정 A(⑧ "출력 거부는 늘지 않음"의 해석)는 타당하다.**
    - 늘어난 28건(보고 20건은 텍스트 번호까지 같음)은 모두 base가 그 토큰을 평문으로 저장하던 텍스트다.
    - 기전 두 가지는 사실이다. 표지 라벨이 SECRET_KV 키로 읽히는 경우와, 표지 `]` 뒤에서 Git Bash 사용자 경로가 시작되는 경우(5150 #4512·#4967·#14658, 검수 시드에서는 `xoxb`로도)다.
    - 마스킹된 pack을 인용한 답은 base·new 모두 거부 0이다(6만 건).
    - 거부 대안(SECRET_KV 기본 패턴도 표지 라벨 제외)이 base가 가린 값을 입력 12·2, 출력 18·16 내보내는 것도 재현했다.
    - ③·DEC-021과 ⑧ 문구는 표지 연쇄 때문에 함께 만족될 수 없다. 기준 하향이 아니라 이미 승인된 출력 1패스 거부(DEC-030 2번)의 결과다.
    - 병합에 오너 ASK는 필요 없다. 다만 FU-009와 달리 퍼징 게이트를 넘었으므로 Main 판정임을 DEC-036 5번에 남기고 일 보고로 알린다.
  - 적대 문법 2만 건(검수 작성)
    - 토큰 누출 16,137 → 44(모두 영숫자 바로 뒤), 입력 차단 0 → 0이다.
    - 세 번째 기전 PHONE을 확인했다(표지 뒤 `.0212345678`, 고정 길이 `AKIA` 뒤 숫자).
    - 오탐 토큰 + `:`·`=`·경로 때문에 비밀이 없던 답이 거부된 경우가 160건이다.
    - 표지 연쇄 가림이 있다. 새 표지의 라벨 연쇄 값이 다음 표지를 삼켜 그 연쇄가 사라진다. 그 결과 덜 가린 값은 입력 10값/20텍스트, 출력 3값, base만 거부 3건이다. 모두 라벨 연쇄로만 가려지던 값이고, 탐지기가 직접 잡는 값의 후퇴는 0이다.
  - 오탐: `fp_table` 19형 중 9형이 바뀌었다. 이 중 3형은 비밀 없이 출력 거부로 이어진다(`--sk-enable-…: on`, `my-project_sk-… = 1.2.3`, `x-eyJab.cd.ef/c/Users/…`). SUT 형태 합성 로그 30줄 중 7줄이 바뀌었다(pytest 파라미터 id·CSS·k8s의 `-sk-`, `x_eyJ`, `_AKIA`). 경로 근거는 유지된다.
  - 성능
    - 저장소 적대 입력 57종의 최악은 0.0689 → 0.0723초이고, 다른 탐지기 입력에서 나왔다.
    - FU-010·검수 입력의 최악은 0.032초다. JWT 탐지기의 글자당 시간은 일정하다.
    - B06·B13 변이는 37·148ms로 2차 시간이다. 전체 Sanitizer에서는 90·312ms라 2.0초 한도 테스트로는 못 잡고, 10ms 전용 테스트가 필요하다. 그 테스트 본문은 최대 0.41ms다(여유 약 25배).
  - 변이(검수 치환 32종, 한 번에 하나): 29종 검출이다.
    - 경계·extra 12종, REV-018 인계 N1c~f·R03·R12, FU-009 5종을 잡는다.
    - N1x는 끝나지 않음으로 검출된다.
  - T-107 통합
    - PackBuilder 합성 빌드 8종은 base·new pack이 같다.
    - 주입 빌드 3한도에서 new 누출 0, 잔여 0, Sanitizer 고정점이다. base는 토큰 4~5종이 누출된다(잔여 15·15·10).
  - 보안 검사(추가 360줄): 실제 형태 토큰 0. JWT 모양은 디코드하면 합성이다. 이메일·전화·사용자 경로 원문도 없다.
  - nit
    - **N-1(누출 방향 테스트 빈틈, 현재 코드는 맞음, 수정 전부터 있던 빈틈)**
      - `_TOKEN_START`에 글자 하나를 더 막는 변이 25종 중 22종이 테스트를 통과한다. 해당 글자: `.` `/` `:` `"` `'` `(` `[` `{` `@` `,` `;` tab newline 등
      - 예: `.`을 막으면 `config.ghp_…`가 남는다(base보다 덜 가림).
      - 시작 문자 33종 × GitHub·API × 2패스 테스트를 다음 가드레일 L3 Task에 넣는다. 검수자가 저장소 밖에서 통과와 변이 검출을 확인했다.
    - N-2: JWT extra 탐색 변이 M1(greedy, `x-<헤더 앞>-eyJ.<p>.<s>`)과 M3(lookahead `ey`, `x-eyes-<JWT>`)가 생존한다. 테스트 2형을 넣는다.
    - N-3: `detectors.py:166` 주석의 "matches to the end of its body run"은 고정 길이 본문(`AKIA` 16, `AIza` 35)에서 정확하지 않다. 결론(선형)은 맞다.
    - N-4: 10ms 절대 시간 테스트의 흔들림 위험은 낮다(여유 25배). 글자당 시간 비 단정을 대안으로 둔다. N1x는 끝나지 않음으로만 검출되는데, CI에 `timeout-minutes`가 없다(허용 경로 밖, BL 후보).
    - N-5(기록 정정): 보고의 "오탐이 출력 거부로 이어진 사례는 표에 없다"는 표 안에서만 맞다. 오탐 + `:`·`=`·경로는 비밀 없는 답도 거부한다(DEC-036 5번에 적음).
  - 실제 데이터 pack 외부 전송 조건(DEC-033 2번): 알려진 토큰 앞 경계 누출 경로가 사라졌다. FU-010 병합으로 조건이 충족된다. DEC-033 갱신의 사전 승인(T-109b·T-112·평가 배치)이 유효해진다.
- **DEC**: DEC-036(토큰 앞 경계)을 새로 기록하고 DEC-031·DEC-032를 갱신한다. 검수 보고 §7 문구를 따른다.
  - 번호: 구현 보고의 "DEC-034(초안)"은 DEC-034(AC-027)와 DEC-035(T-111)가 이미 있어 DEC-036으로 바꾼다.
  - 결정 5번: 기전은 일반 원리(표지가 새 탐지를 만듦, DEC-031 4번)로 적고, PHONE·오탐 거부·퍼징 묶음 기준 수치·FU-009와의 차이를 적는다.
  - 남는 한계: 표지 연쇄 가림, `<JWT>-<JWT>`, JWT 창의 뒤 run, 고정 길이·대안 꼬리, 경계 글자 테스트 빈틈
  - DEC-031 알려진 한계: `-`·`_` 뒤 토큰(오탐 포함) 표지의 라벨 연쇄·경로·전화번호 시작, 그리고 표지 연쇄 가림
  - DEC-032: `Detector.extra`의 JWT 사용, REV-018 nit 테스트 이행
- **문서 반영**
  - ARCHITECTURE 마스킹 규칙 한 줄(검수 보고 §7-5)
  - TASKS FU-010 결과·REV 번호·"Main 판정 A = DEC-036 5번"과 BL-011 완료 표시
  - BL 후보 5개(BL-015~, 검수 보고 §7-6)
    1. 영숫자 바로 뒤 토큰 접두
    2. 토큰 오탐 T-112 관찰
    3. 경계 글자·JWT extra 테스트
    4. CI `timeout-minutes`
    5. 기존 토큰 본문 한계
- **미실시**
  - 브랜치 CI 직접 확인, 금지 문구 스캔(Main)
  - 실제 be-myagent 전송, 실제 데이터 발생률(합성만)
  - 구현 보고의 kebab·snake 2만 건 FP 세트 재실행(검수 FP 세트로 대신함)
  - 후속 테스트의 저장소 반영
- **병합(Main, 2026-12-26)**: PR #59 병합 `9d48913`(PR CI `51831530782` success). `main`에서 ruff 통과, pytest **2671 passed**, push CI `51831727724` success. DEC-036을 기록하고 DEC-031·DEC-032를 갱신했다. nit N-1·N-2 테스트(검수 보고 부록 A)는 BL-017, N-3 주석은 BL-017에 함께, N-4 CI 시간 한도는 BL-018로 넘긴다. 실제 데이터 pack 외부 전송 조건(DEC-033 2번)을 충족했고, DEC-033 갱신의 사전 승인에 따라 T-109b·T-112를 시작한다.

## REV-022 T-109b 녹화·재생 Provider, 플랫폼 guardrail 처리, 실제 호출 CLI (AC-025·AC-048, L2 + 외부 전송 경로)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-b-t109b\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `28951aa` → `2b90a0f`(22파일 +2,215/−17, 브랜치 `s-b/t-109b-replay`, 브랜치 CI `51834779716` success)
- **검수**: 새 세션(Opus, REVIEW, 읽기 전용). worktree `review-b-fu006`(detached `2b90a0f`, 전용 venv에서 `qa_agent.__file__` 확인). 실제 be-myagent 호출은 없었다. 네트워크는 MockTransport와 소켓 차단만 썼고 값은 모두 합성이다.
- **판정**: **REVISE**(blocker 0, should-fix 4, nit 8)
- **확인한 것**
  - 범위: 허용 경로 밖 변경 0. guardrails·pyproject·docs 변경 없음. 테스트 삭제 0. 공개 서명은 추가만 있다(T-112와 충돌 없음).
  - INC-001: 본문은 3필드 순수 str이다(바이트 비교). 헤더는 허용 집합 안이다. str 하위 클래스·bytes·dict는 요청 0건이다.
  - 단일 전송 경로: `qa-agent llm call` → TriageAnalyzer → guarded_send. `test_single_send_path`는 새 모듈을 포함해 유효하다.
  - 플랫폼 guardrail: blocked → PROVIDER_INVALID이고 재시도 없음. 읽을 수 없으면 INVALID로 1회 재시도. **없으면 허용**은 ARCHITECTURE("플랫폼 검사는 이 프로젝트의 가드레일을 대체하지 않는다")와 맞다. 출력 가드레일이 항상 돌기 때문에 실패 닫힘은 필요 없다고 판단했다. blocked 답이 쓰이는 경로는 없다.
  - 재생: 키 = 전송 payload SHA-256 = `input_hash`. 미등록은 명시적 오류. 녹화본은 엄격하게 검사한다. 소켓 차단이 실제로 동작한다.
  - 녹화본 7개: `data/spike` 정본 텍스트와 바이트 동일, 시각 일치, 응답 전체·pack·id·checksum·경로 없음, c5 제외. probe는 인젝션 문구 2곳만 뺐다.
  - `session_id` 미전송은 MEAS-001·ARCHITECTURE·DEPLOYMENT 10-1과 맞다.
- **should-fix**
  - SF-1 결과 파일 `attempts[].text`에 JSON 중복 키의 앞 값(출력 가드레일 미검사)이 남는다. 합성 메일·비밀값으로 재현했다(`cli.py:149-166`).
  - SF-2 exit 3(누출 검사 실패)이어도 같은 값이 `logs/analysis.jsonl`에 이미 기록돼 있다. 드라이브 경로·PC 이름·host로 재현했다(`cli.py:243-289`).
  - SF-3 키·URL·host 누출 검사와 마스킹된 답 원문 미보존을 잡는 테스트가 없다(변이 M5·M7·M14 생존).
  - SF-4 오너용 PowerShell 블록: 3단계가 계정·PC 이름을 보지 않는다. 호출 1이 실패해도 2·3이 계속 나간다. 0단계를 다시 돌리면 exit 2가 난다. 판정 표 보완 5건(수정안 전문은 검수 보고 §4).
- **nit**: host 대소문자·JSON 이스케이프 비교(N-1), `--out` 기준이 cwd라 하위 폴더에서 추적 경로에 기록 가능(N-2), LIVE의 `--sanitizer-config` 제한(N-3), `_KEY_OK.fullmatch`(N-4), observer 예외 전파(N-5), 예외 traceback 경로(N-6), 2xx 본문 상한 없이 읽기(N-7, 기존), 소켓 차단 범위(N-8, 조치 불필요)
- **실행 결과**: ruff check 통과, format --check(llm) 26 files 통과, pytest 전체 **2782 passed**, `tests/unit/llm` 세션 전체 소켓 차단 **340 passed**(네트워크 시도 0), 추가 줄·녹화본 스캔은 합성 표본만 걸림(계정·PC 이름 0, `examples/replay` 0). 변이 **16/19 KILLED**(생존 M5·M7·M14, 모두 CLI 누출 검사). PowerShell 5.1 `Select-String -SimpleMatch -Quiet`: 없으면 False, 대소문자 무시, 빈 패턴·`$null`은 오류.
- **범위 밖·백로그 제안**: 출력 가드레일이 JSON 중복 키를 받는다(마지막 값 사용, L3로 따로 결정). 2xx 본문 상한(기존). `blocked=false`·`action≠allow` 처리(측정 뒤).
- **미검증**: 실제 호출(오너 실행 대기), 플랫폼 차단 응답 구조, PowerShell 블록 실행, 리포트 REPLAY 표시(AC-048, T-112·T-402)
- **다음 행동**: 줄기 B가 REVISE 1회차(검수 보고 부록 A)를 처리한 뒤 재검수(새 세션)한다. Main은 DEPLOYMENT 10-2에 수정한 오너 블록을 반영한다.
- **Main 판정(2026-12-26)**: REVISE를 같은 브랜치에서 고친다. 범위의 원본은 TASKS T-109b 행 "REVISE 1회차 범위"다. 출력 가드레일의 JSON 중복 키 수용은 BL-020(가드레일 L3), 2xx 본문 상한은 BL-021로 넘긴다. 오너용 PowerShell 블록은 검수 수정안을 바탕으로 병합 기록 때 DEPLOYMENT 10-2에 넣는다.

## REV-023 T-109b REVISE 1회차 재검수 (AC-025·AC-037·AC-048, L2 + 외부 전송 경로)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-b-t109b-recheck\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `2b90a0f` → `c8dd08a`(6파일 +421/−29, 브랜치 `s-b/t-109b-replay`, 브랜치 CI `51872459442` success). 범위의 원본은 TASKS T-109b 행 "REVISE 1회차 범위"다
- **검수**: 새 세션(Opus, REVIEW, 읽기 전용)이 했다. worktree `review-b-fu006`(detached `c8dd08a`)에서 전용 venv의 `qa_agent.__file__`를 확인했다. 이전 커밋은 저장소 밖 `git archive` 사본으로 비교했다. 실제 be-myagent 호출은 없었다. 키·주소 환경변수는 자식 환경에서 지우고 읽지 않았다. 네트워크는 MockTransport와 소켓 차단만 썼다. 끝난 뒤 worktree는 깨끗했다
- **판정**: **REVISE**(blocker 0, should-fix 1, nit 5). REV-022 항목은 모두 해소됐고, 새 should-fix 1건을 2회차에서 고친다
- **REV-022 해소**
  - SF-1: 원문 `text`는 펜스 하나 제거 → 모든 깊이 중복 키 거부 → `output`과 같을 때만 남는다. 아니면 `text_dropped`가 남는다. 우회 15형태를 끝까지 실행했다(중복 키 최상위·배열 안·이스케이프 키, BOM, 펜스 뒤 문자열, 주석, NaN, 서로게이트 등). 검사되지 않은 내용이 남는 경우는 없었다. 남는 차이는 공백·키 순서·이스케이프·펜스 유무다. 펜스 고정 테스트는 두 정규식의 pattern·flags를 직접 비교한다. 사유 코드 순서가 맞다
  - SF-2: 로그 offset은 분석기 생성 뒤, `analyze()` 직전에 기록한다. 이번 실행의 감사·분석 줄은 모두 그 뒤에 쓰인다. 이번 실행에서 덧붙은 줄만 검사하고, 다바이트·줄 경계에서도 깨지지 않는다. exit 3 stderr는 파일·검사 이름뿐이다. "제자리 유지 + 공유 금지 안내"는 AC-037(감사 보존)과 1차 검수 의도에 맞아 수용했다. 임시 로그 방식은 실제 전송의 감사 줄을 잃는다
  - SF-3: 1차 변이 원본 스크립트로 **M1~M19 19/19 KILLED**(M5·M7·M14 포함)
  - SF-4: 오너 블록 최종 전문을 검수 보고 §6에 두었다. 반영 내용은 시각 붙인 `$out`, 사전 점검·호출 1 게이트, exit 3 추적과 logs 공유 금지, 결과·로그 분리 검사(키·host·계정·PC 이름), 주소도 비표시 입력, 환경변수 제거 확인이다. PowerShell 5.1 파서 오류 0. 가짜 CLI·합성 값으로 5개 시나리오를, 이 PC에서 0단계 재생(소켓 차단)을 실행했다
  - N-1~N-6: casefold·JSON 이스케이프 형태, 저장소 루트 기준 `--out`, LIVE sanitizer 설정 검사(provider 생성 전, 요청 0), `fullmatch`, observer docstring, OSError 옵션 이름 메시지가 모두 확인됐다. 실제 오너 위치(`D:\QA_agent`)와 하위 폴더에서 추적 경로 쓰기는 exit 2다
- **새 should-fix**: SF-N1. 로컬 경로 패턴을 직렬화된 결과 문서에 적용한다. 그래서 ACCEPTED 원문에 `\"토큰\"`이나 ASCII 이스케이프된 비ASCII 2자가 있으면 UNC 패턴이 거짓으로 맞아 exit 3이 나고 결과 파일이 없다. `2b90a0f`부터 있던 T-109b 코드이고 실패 닫힘(누출 없음)이다. 실제 녹화 답 7개에는 백슬래시가 0개였다. 오너 실제 호출 증거(AC-025)를 잃을 수 있는 경로라 병합 전에 고친다
- **nit**: 위치 번호 검사 이름(N-a, 환경마다 뜻이 바뀜), 방어 분기 3곳 고정 테스트 없음(N-b, 변이 X5·X8·X15 생존, 지금 동작에서 등가), 하위 `pyproject.toml`이 루트가 됨(N-c, 이 저장소에는 없음), 숫자 리터럴 자릿수 비교 없음(N-d, 숫자 필드 없어 도달 불가), 짧은 계정 이름 casefold 거짓 양성(N-e, 이 PC에서는 0단계 통과)
- **실행 결과**: ruff check 통과, format --check(llm) 26 files 통과, pytest 전체 **2802 passed**, `tests/unit/llm` 세션 전체 소켓 차단 **360 passed**(네트워크 시도 0). 1차 변이 19/19 KILLED, 새 변이 14/17 KILLED(생존 3은 등가·중복). 1차 탐침 P1~P4b 결과는 수정 보고와 같다. 추가 421줄 스캔은 식별자·합성 표본만 걸렸다(계정·PC 이름 0, examples 0). 커밋 작성자는 noreply다
- **결과 형식**: `qa-agent-llm-call/1`에 `text_dropped`를 더하고 버전을 유지한 것은 타당하다. 아직 실제 `/1` 파일도, 읽는 코드도 없다
- **미검증**: 실제 호출(오너 실행 대기), 블록 1단계 `Read-Host`와 실제 호출 단계, 플랫폼 실응답에서의 SF-N1 빈도, 리포트 REPLAY 표시(AC-048, T-112·T-402)
- **다음 행동**: 줄기 B가 REVISE 2회차(검수 보고 부록 A: SF-N1 필수, N-a·N-b 선택)를 같은 브랜치에서 처리한다. 범위가 좁으므로 재검수는 그 diff와 부록 A ⑤ 검증을 본다. Main은 DEPLOYMENT 10-2에 §6 블록을 반영한다
- **Main 판정(2026-12-26)**: REVISE 2회차를 같은 브랜치에서 고친다(수정 루프 기본 2회의 마지막 회차). 범위의 원본은 TASKS T-109b 행 "REVISE 2회차 범위"다. 선택 nit N-a(고정 검사 이름)·N-b(방어 분기 고정 테스트)도 범위에 넣는다. 오너가 exit 3 때 Main에 알리는 것이 검사 이름뿐이라 이름이 환경마다 바뀌면 원인을 특정할 수 없고, 고정 테스트는 비용이 작다. N-c(하위 `pyproject.toml`이 루트가 됨)·N-d(숫자 리터럴 비교)는 지금 도달하지 않아 BL-022·BL-023으로 넘긴다. 2회차 재검수에서도 PASS가 아니면 원인과 대안을 오너에게 보고한다(AGENTS 수정 루프). 오너 블록은 2회차 결과(검사 이름)를 반영해 병합 기록 때 DEPLOYMENT 10-2에 넣는다.

## REV-024 T-112 CLI `qa-agent analyze`·오프라인 끝까지 실행, P1 독립 검수(가드레일 중심) (AC-015·AC-024·AC-026·AC-027, DEC-001·006·013·026·029·033·034·035·037, L3)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-a-t112\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `28951aa` → `711448e`(9파일 +1,846/−12, 브랜치 `s-a/t-112-analyze`, 브랜치 CI `51835328383` success는 Main 확인)
- **검수**: 새 세션(Opus, REVIEW, 읽기 전용). worktree `review-a-111`(detached `711448e`, 전용 venv에서 `qa_agent.__file__` 확인, 시작·끝 git status 깨끗함). 실제 be-myagent·GitHub API 호출 없음. 네트워크는 FakeProvider와 소켓 차단만 썼고, CLI 하위 프로세스에서는 비밀 환경변수를 지우고 실행했다. 탐침 값은 모두 합성이다. 이전 검수 세션(Orca 오류로 중단)의 산출물은 근거로 쓰지 않고 모두 다시 실행했다.
- **판정**: **REVISE**(blocker 0, should-fix 3, nit 15)
- **확인한 것**
  - 범위: 허용 경로 밖 변경 0. 의존성·docs·guardrails·llm 변경 없음. 테스트·골든 삭제 0. `test_report_readonly.py` 대상 한정은 TASKS ②가 승인한 범위이고, 모든 모듈이 순수/어댑터 목록에 있어야 하며 `qa_agent.report.cli` 금지와 하위 프로세스 `sys.modules` 검사가 더해져 기준 하향이 아니다.
  - 단일 전송 경로: pack은 `llm_targets`만 만들고 TriageAnalyzer → guarded_send로만 간다. `test_single_send_path`가 새 `report/cli.py`를 덮는다. `validator=None`, `environ`은 PackBuilder와 TriageAnalyzer에 같은 값(기본 None → os.environ)이다. 합성 비밀 환경변수 값은 CLI 기본 경로에서 마스킹되고 출력 어디에도 남지 않았다.
  - 판정 불변(AC-024): 적대 FakeProvider 21종(판정 요구 JSON, 인젝션, 제어 문자, 5MB·100만 자, 예외, 일시 오류·시간 초과, 수용된 적대 문구)에서 JudgeResult·Classification·리포트 1~3절 byte·summary 판정 불변. 실제 객체를 바꾸는 탐침 3종은 스냅숏 검사가 잡아 exit 1, 리포트 없음.
  - 오프라인 재현: GT-REAL 5 + RERUN + PROBE + BASE × none·fake × 2 = 32회 rc=0. 판정·클러스터·대상·호출·pack 크기·마스크·report sha 16자가 구현 보고 표와 모두 같다. 2회 byte 동일, 1~3절 none = fake, 5건 Sanitizer 고정점, 감사 sha = pack-build sha 5/5. AC-015 호출 수 = 대상 수(5건 1, 3건 0), 재시도는 실제 요청으로 센다.
  - 누출: report·summary·logs·stdout·stderr 180파일에서 환경변수 값·계정·PC 이름·원본 로그 줄 0. stdout에는 사용자가 준 `--out` 경로만. 선택지 D 범위 실측: 규칙 분류 클러스터 이름·플레이키 키·판정 사유만 로컬 리포트에 마스킹 없이 나오고 전송·summary·logs에는 없다.
  - DEC-034 URL: 독립 오라클 퍼징 20만 건 불일치 0(URL 1,365개, 허용 밖 문자 0). 유니코드·대문자 hex·`..`·`%2e`·백슬래시·경로 300/301자·줄 0·선행 0 탐침 기대대로. 재료는 `CollectionIndex.repo`와 공통 head SHA뿐, 링크 텍스트는 고정 문구로 코드 스팬 밖(DEC-035 4번과 충돌 없음). 인자 없을 때 T-111 골든 byte 동일.
  - 역방향 import: 모듈 수준 `importlib`·`__builtins__['__import__']`·상대 import·classify.py의 parsers import를 잡는다. BL-014 예외는 judge.py 한정.
  - CLI 견고성: 없는 폴더·잘못된 이름·설정 없음 exit 2, 깨진 JUnit·만료 artifact는 BLOCKED 리포트 exit 0, evidence-archive(대소문자·`..` 경유·끝 `.`·끝 공백)와 Git 추적 경로 출력 거부.
  - T-109b(`2b90a0f`)와 병합: 변경 파일 교집합 0, merge-tree 충돌 0, 공개 API는 추가만. 저장소 밖 병합 트리 pytest 2979 passed, 실패 5건은 하위 프로세스 출처 확인(환경 원인)이고 같은 검사를 병합 트리로 직접 돌리면 통과.
- **should-fix**
  - SF-1 CLI 경로 입력 마스킹 배선 미고정: `environ`을 `{}`로 바꾸는 변이(K04)가 로컬 포함 920건에서 생존, PackBuilder 무동작 Sanitizer(K03)가 CI 조건에서 생존(`report/cli.py:402`, `:462`).
  - SF-2 같은 `--out` 재사용 시 `pack-build`·전송 감사·분석 로그가 run·모드 사이에 섞이고(감사에는 run_id 없음), `--out` = run 폴더이면 원본 run 폴더에 기록된다(합성 재현, `cli.py:358-362`, `:316-327`).
  - SF-3 AC-024 스냅숏 검사 미시험: 제거 변이(K06) 생존(`cli.py:478-479`). 동작은 탐침으로 확인.
- **nit**: 호출 수가 기록에서 유도되어 `None`을 돌려주는 Provider에서 0으로 셈(N-1, 기존 analyzer 표기), 처리되지 않은 예외 traceback(N-2), 함수 안 지연 동적 import 미검출(N-3), bemyagent CLI 배선 e2e 없음(N-4), 고정점 거짓 경로 미시험(N-5), LIVE `--sanitizer-config` 제한(N-6), `log:` 줄 기준 미표시(N-7, 실측 L1-L30 = 파일 5152행), 리포트에 provider 미표시(N-8), stdout 인코딩(N-9), `report-1` 유지 기록(N-10), 로컬 절대 경로 기본값(N-11), 이름공간 하위 폴더(N-12), 합성 MANIFEST CRLF(N-13), 임시 store 위치(N-14), 오너 블록 보완(N-15)
- **실행 결과**: ruff check 통과, format --check(report·rules) 27 files 통과, pytest 전체 **2853 passed**(소켓 차단, 보관본 포함), MANIFEST 시작·끝 145/145 OK, 추가 줄 스캔은 `@pytest` 오탐과 보관본 기본 경로 1건만(계정·PC 이름 0). 변이 **28/36 KILLED**(생존 K02 getattr 우회, K03 CI 조건 PackBuilder 마스킹, K04 environ 배선, K06 스냅숏, K12 차단 집계, K22·K28 지연 동적 import, K29 고정점 항상 참).
- **오너 결정 필요(T-209 전)**: A PR base 정의(검수 추천: push는 직전 성공 run head, PR은 merge-base), B `changed_files_count` 0(검수 추천: 계약 유지, 평가·실호출은 base·diff 있는 pack만), C 러너 절대 경로(검수 추천: 채점 접두 제거 사전 등록 + Validator 효과는 dev split 측정). 그 밖에 D Judge 값 표시(T-405 전), E BL-014 허용 예외, F `log:` 줄 기준(AC-027 전), G GT-REAL 실호출 기술적 방지(선택). 오프라인 pack은 `git:` 근거 0·test_key 파일 구간 빈 값이라 T-209는 `--diff-source github`와 base로 pack을 만들어야 근거 유효율이 의미를 가진다.
- **미검증**: 실제 호출(오너 실행 대기), `--diff-source github` 실데이터, PowerShell 블록 실행, 8.3 짧은 이름 볼륨, 실제 렌더러 표시(AC-027 수동 확인), T-109b 최종 커밋과의 실제 병합
- **다음 행동**: 줄기 A가 REVISE 1회차(검수 보고 부록 A)를 같은 브랜치에서 처리한 뒤 재검수(새 세션)한다. Main은 오너에게 A·B·C(T-209 전 필수)와 D~G를 묻고, 오너 블록 수정안(검수 보고 §8)을 병합 기록 때 DEPLOYMENT에 넣는다.
- **Main 판정(2026-12-26)**: REVISE를 같은 브랜치에서 고친다. 범위의 원본은 TASKS T-112 행 "REVISE 1회차 범위"다. nit N-1·N-2·N-5·N-6·N-13도 같은 커밋에 넣는다(비용이 작고 N-6은 T-109b N-3과 같은 규칙). T-109b와 맞출 것 중 허용 경로(report/**) 밖이 필요한 것은 BL로 넘긴다: `--out` 규칙 공통 도우미(BL-024), 실제 호출 리포트 공유 전 누출 검사(BL-025), `analyze --llm replay`(AC-048, BL-026). 선택지 A~G는 오너 결정으로 따로 기록한다. 오너 블록 수정안(검수 보고 §8)은 병합 기록 때 DEPLOYMENT에 넣는다.

## REV-025 T-109b REVISE 2회차 재검수 (AC-025·AC-037·AC-048, L2 + 외부 전송 경로)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-b-t109b-recheck2\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `c8dd08a` → `22c8942`(2파일 +258/−25, `src/qa_agent/llm/cli.py`·`tests/unit/llm/test_llm_cli.py`, 브랜치 `s-b/t-109b-replay`, 브랜치 CI `51878845892` success는 Main 확인값). 범위의 원본은 TASKS T-109b 행 "REVISE 2회차 범위"다. 수정 루프 기본 2회의 마지막 회차다
- **검수**: 새 세션(Opus, REVIEW, 읽기 전용)이 했다. worktree `review-b-fu006`(detached `22c8942`)에서 전용 venv의 `qa_agent.__file__`를 확인했다. 이전 커밋 비교와 변이 중 탐침에는 저장소 밖 `git archive` 사본을 썼다. 실제 be-myagent 호출은 없었다. 키·주소 환경변수는 자식 환경에서 지우고 읽지 않았다. 네트워크는 MockTransport와 소켓 차단만 썼다. 끝난 뒤 worktree는 깨끗했고 llm src·tests의 SHA-256은 변이 전후가 같았다
- **판정**: **PASS**(blocker 0, should-fix 0, nit 6). 코드 병합 판정이며 DONE이 아니다. AC-025는 오너 실제 호출과 Main 기록이 남아 있다
- **REV-023 해소**
  - SF-N1: 경로 패턴은 결과 문서의 디코드된 문자열 키·값(모든 깊이, 스택 순회)에 적용된다. 로그는 이번 실행이 덧붙인 줄마다 디코드하고, 파싱되지 않는 줄(깊은 중첩 포함)은 원문에 적용한다. 값 검사(`_forms`·`_seen`, 직렬화 텍스트, 원문·JSON 이스케이프 2종·casefold)는 `c8dd08a`와 바이트 단위로 같다. 재검수 탐침의 이스케이프 두 경우가 exit 0이고 `text`가 남는다. 이스케이프로 숨긴 드라이브·UNC·사용자 폴더 경로 6형태는 결과와 로그 양쪽에서 exit 3이다. 로그만 걸리는 10형태(JSON 줄·JSON 아닌 줄·CRLF·끝 줄바꿈 없음)도 exit 3이다. 값 검사 11형태는 `c8dd08a`와 exit 코드가 모두 같다. 줄바꿈 바로 뒤 드라이브 경로와 로그 JSON 줄의 이스케이프 숨김 드라이브는 `c8dd08a`가 놓쳤는데 이제 잡는다
  - N-a: 고정 이름 11개(`secret-key`·`secret-url`·`secret-host`·`secret-env-{USERPROFILE,HOME,USERNAME,USER,COMPUTERNAME}`·`local-path-{drive,unc,user}`)이고 값이 들어가지 않는다(라벨을 값으로 바꾼 변이 KILLED). 환경과 관계없이 같은 이름이다. 문서 예시와 다른 접두어 `secret-env-`는 값/경로 구분이 분명하고 1차 변이 앵커를 지켜 수용했다
  - N-b: 방어 분기 테스트 3개가 변이 X5·X8·X15를 각각 잡는다
- **변이**: 1차 M1~M19 **19/19**, 재검수 X1~X16 **17/17**(X5b 포함) KILLED. 새 변이 Y1~Y13은 **8/13** KILLED였다. 생존 5개 중 4개는 지금 동작에서 등가다(`attempts`·`output` 밖 필드 제외, 로그 RecursionError, 키 제외). 1개(리스트 순회 제거)는 코드는 맞고 고정 테스트가 없는 공백이다(nit-1)
- **남은 거짓 양성 2종(실패 닫힘, 병합 가능, 백로그)**
  - (a) 남겨진 `text`는 JSON 소스라, 답에 백슬래시가 공백 없이 2개 이상 있으면 `local-path-unc`로 exit 3이 난다. `c8dd08a`에서도 같은 답이 exit 3이었다(그때는 결과와 로그 모두). 회귀가 아니고 범위가 줄었다
  - (b) `local-path-user`의 `^`가 디코드 문자열마다 맞는다. 그래서 `users/…`·`home/…`으로 시작하는 문장이 exit 3이 된다. 2회차가 새로 만든 좁은 회귀다. `suspected_files`는 출력 가드레일 근거 검사(REJECTED_UNGROUNDED)가 먼저 막는다. SUT 보관 증적의 저장소 상대 경로 34개에는 `users`·`home` 마디가 없다(그런 마디는 러너 절대 경로 `/home/runner/…`뿐, 원래부터 걸림)
  - 오너 3회 호출의 입력(pack-01, pack-05, pack-05 변형)에는 디코드 백슬래시가 0개이고, 패턴에 맞는 근거 토큰도 0개다. 같은 릴리즈 녹화 답 7개에도 백슬래시가 0개다. 결과를 잃을 위험이 작아 3회차는 권하지 않는다. 최소 수정안은 검수 보고 부록 A(오너 승인 필요)에 있다
- **nit**: 리스트·키 순회 고정 테스트 없음(Y1·Y2), `splitlines()`가 U+2028 등에서 JSON 줄을 자름(실패 닫힘), 로그 줄 중복 키는 마지막 값만 경로 검사(지금 쓰는 코드에서는 도달 불가), 등가 변이 기록, 드라이브·사용자 폴더 없는 백슬래시 경로는 이제 `output`·로그에서 걸리지 않음(설계대로, 값 검사는 그대로), 변이 앵커 보존용 코드 모양
- **실행 결과**: ruff check 통과, format --check(llm) 26 files, pytest 전체 **2817 passed**, `tests/unit/llm` 세션 전체 소켓 차단 **375 passed**(네트워크 시도 0). 추가 258줄 스캔은 식별자·합성 표본만 걸렸다(계정·PC 이름·URL·메일 0, examples 0). 작성자는 noreply다. 오너 블록 PowerShell 5.1 파서 오류 0. 이 PC에서 0단계 재생(소켓 차단, 실제 계정·PC 이름·사용자 폴더)은 4건 모두 exit 0, `preflight-ok=True`였다
- **오너 블록**: 코드는 REV-023 §6과 같다. 기대 출력의 검사 이름 줄과 대응표(고정 이름 11개)를 바꾸었다. 결과 줄 `['local-path-unc']`만 나오고 로그 줄이 없을 때(거짓 양성 (a) 가능)의 처리 1줄을 더했다. 전문은 검수 보고 §8이다
- **미검증**: 실제 호출(오너 실행 대기), 블록 1단계와 실제 호출 단계, 실제 응답에서의 남은 거짓 양성 빈도, 브랜치 CI 재조회(Main 확인값 인용), 리포트 REPLAY 표시(AC-048, T-112·T-402)
- **다음 행동**: Main이 `s-b/t-109b-replay`를 병합하고, DEPLOYMENT 10-2(검수 보고 §8)·ARCHITECTURE LLM 연동 계약 줄·TASKS·백로그(§9: (a)·(b)·보강 묶음)를 반영한다. 그 뒤 오너가 실제 호출 3회를 하고 Main이 결과와 AC-025를 기록한다
- **Main 판정·병합(2026-12-26)**: PASS를 받아들여 PR #67로 병합했다(`2777a50`, PR CI·push CI `51882589066` success, main에서 ruff 통과·pytest 2817 passed). 남은 거짓 양성 2종은 실패 닫힘이고 오너 3회 호출 입력에 해당 형태가 없어 3회차 대신 BL-027·BL-028로 둔다(3회차는 수정 루프 기본 2회를 넘고 실제 호출을 미룬다). nit 묶음은 BL-029, `blocked=false`·`action≠allow` 처리는 BL-030이다. 오너 블록은 DEPLOYMENT 10-2에 옮겼다.

## REV-026 T-112 CLI `qa-agent analyze` REVISE 1회차 재검수 (AC-015·AC-024·AC-026·AC-027·AC-037, DEC-001·006·013·034·035·037·038, L3)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-a-t112-recheck\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `711448e` → `49e921d`(3파일 +497/−14, 브랜치 `s-a/t-112-analyze`, 브랜치 CI `51881577209` success는 Main 확인). 범위 원본은 TASKS T-112 행 "REVISE 1회차 범위" ①~⑥이다.
- **검수**
  - 새 세션(Opus, REVIEW, 읽기 전용). 구현·1차 검수와 분리했다.
  - worktree `review-a-111`(detached `49e921d`). 전용 venv에서 `qa_agent.__file__`를 확인했고, 시작·끝 git status는 깨끗했다.
  - 실제 be-myagent·GitHub API 호출은 없었다. 네트워크는 FakeProvider와 소켓 차단만 썼다. 비밀 환경변수는 하위 프로세스에서 지웠고 그 값을 읽지 않았다.
  - 값은 모두 합성이고 보관본은 `--llm none`·`fake`로만 읽었다.
  - 검수 중 T-109b가 main에 병합되어(`2777a50`, origin/main `875e3df`) 병합 점검은 그 기준으로 했다.
- **판정**: **PASS**(blocker 0, should-fix 0, nit 5)
- **REV-024 해소**
  - **범위**: 허용 경로 3파일(`report/cli.py`, `tests/unit/report/run_folders.py`, 새 `test_analyze_cli_guards.py`)뿐이다. guardrails·llm·docs·의존성 변경과 기존 테스트·골든 약화는 0이다. `run_folders.py`는 기본값이 빈 `log_lines`와 MANIFEST LF만 바뀌었다.
  - **SF-1**
    - CLI 기본 경로(`environ=None` → `os.environ`) e2e가 CI 조건에서 실행된다(새 테스트 25개, skip 0).
    - 합성 env 값이 내장 탐지기에 걸리지 않음을 단언하므로 배선 회귀를 구분한다.
    - 스캔 범위는 출력 폴더 전체·stdout·stderr·payload다.
    - K03(ci)·K04(local·ci)·K04a KILLED.
  - **SF-2**
    - 쓴 `--out`은 지우지 않고 exit 2로 거부한다. AC-037(이전 감사·분석 기록 보존)과 맞고, 한 폴더 = 한 run·한 모드다.
    - run 폴더의 root와 그 안은 exit 2다. 사용 오류 때 폴더를 만들지 않는다.
    - 경계 탐침 33건: 빈 기존 폴더는 허용되고, root의 상위 폴더는 비어 있지 않아 거부된다. 대소문자·`..`·끝 `.`·슬래시·상대 경로·ADS·정션 3종·정션 경유 run 폴더·`\\.\` 접두는 거부된다.
    - 변이 N01~N05·N07 KILLED.
  - **SF-3**: K06 KILLED(local·ci). 스냅숏 탐침 4종의 결과가 1차와 byte 동일하다.
  - **nit**
    - N-2: 형식 이름만 출력, traceback 없음, exit 1(N08~N11 KILLED).
    - N-1: `provider_call_count`는 예전 식을 그대로 옮겼다. 패턴을 옮긴 K11·K12와 추가 K11b가 KILLED.
    - N-5: K29 KILLED.
    - N-6: Provider 설정 읽기 전·mkdir 전에 검사한다. T-109b와 규칙·문구가 같다(N12~N15 KILLED).
    - N-13: 합성 MANIFEST LF, GNU `sha256sum -c` 통과.
- **확인한 것**
  - 오프라인 재현: 보관본 8 run × none·fake × 2 = 32회 rc=0이고 stderr는 0바이트다. 판정·클러스터·대상·호출·pack 크기·마스크·고정점·감사 sha·report sha 16자가 REV-024 표와 모두 같다. report.md·summary.json 64파일은 1차 산출물과 byte 동일하고, 2회 결정성과 1~3절 none = fake도 확인했다.
  - 누출: 180파일에서 stdout의 `--out` 경로만 나왔다.
  - 병합: origin/main(`875e3df`, T-109b 포함)과 변경 파일 교집합 0, merge-tree 충돌 0이다. 공개 API는 그대로 유효하다(`TriageAnalyzer` 선택 인자 추가만).
    - 저장소 밖 병합 트리 pytest는 3019 passed다.
    - 실패 5건은 하위 프로세스 출처 확인이 검수 worktree를 가리킨 환경 원인이다. 같은 검사를 병합 트리로 직접 돌리면 통과한다.
    - `analyze`·`llm` 하위 명령이 함께 등록된다.
  - 오너 블록: PowerShell 5.1 파서 오류 0, `--llm fake` 오프라인 대체 실행으로 기대 출력을 확인했다(블록의 PS 5.1 배열 풀림 버그 1건은 검수 중에 고쳤다).
- **nit(새로 찾음)**
  - R-1 `--out`을 `\\?\` 접두·`\\localhost\D$` 표기로 쓰면 root 검사를 지나 root 안에 새 하위 폴더를 쓴다(합성 재현 4건). 덮어쓰기는 없고 실제 evidence-archive는 이름·Git 검사가 막는다. `llm call` `--out`도 같은 종류다(코드 읽기).
  - R-2 TriageAnalyzer 쪽 `environ` 배선 변이 K04b 생존(2차 방어선, 지금 누출 경로 없음).
  - R-3 run 폴더 `resolve()` 변이 N06 생존(정션 경유 run 폴더 테스트 없음, 코드는 맞음).
  - R-4 리포트를 다 쓴 뒤의 예외(리다이렉트된 cp949 stdout의 요약 줄 출력 실패)도 exit 1이다. exit 1은 폴더·로그를 남길 수 있다.
  - R-5 UTF-8이 아닌 sanitizer 설정은 exit 1 `UnicodeDecodeError`(T-109b는 exit 2).
- **실행 결과**
  - ruff check 통과, format --check(report·rules) 33 files 통과.
  - pytest 전체 **2878 passed**(소켓 차단, 보관본 포함). 소켓 차단 `tests/unit/report`는 435 passed(CI 조건 406 passed·29 skipped).
  - MANIFEST 시작·끝 145/145 OK.
  - 추가 줄 497줄 스캔에서 합성 상수와 `@pytest`만 나왔다.
  - 변이 원본 **33/36 KILLED**(생존 K02·K22·K28, 범위 밖 N-3·N-4), 추가 21종 19 KILLED(생존 K04b·N06).
- **미검증**: 실제 호출(오너 실행 대기), `--diff-source github` 실데이터, 블록 1·2단계 실제 실행, symlink·8.3 표기, Linux 경로 동작(CI success 인용), 실제 병합 커밋 CI.
- **다음 행동**: Main이 PR을 만들어 병합하고 `main`에서 pytest·CI를 확인한다. 오너 블록(검수 보고 §5)은 DEPLOYMENT 10-3으로 넣는다. R-1·R-5는 BL-024 보강, R-2~R-4는 FU-011 덧붙임으로 기록한다(검수 보고 §6 문구).
- **Main 판정·병합(2026-12-26)**: PASS를 받아들여 PR #69(`ef1b64b`, 2026-12-26), main ruff 통과·pytest 3024 passed·MANIFEST 145 OK, push CI `51887797053` success. T-109b와 함께 들어간 main 기준으로 전체 pytest가 통과했다(검수 병합 트리 3019 + 환경 원인 5 = 3024와 일치). nit R-1·R-5는 BL-024 보강, R-2~R-4는 FU-011 덧붙임으로 둔다(R-2 1줄 단언은 FU-011에서 한다. 병합을 미룰 만큼의 위험이 아니다). 구현 해석은 DEC-039, 오너 블록은 DEPLOYMENT 10-3에 옮겼다.


## REV-027 FU-011 `qa-agent analyze` 후속 독립 검수 (DEC-037·DEC-038 F·G·DEC-039, REV-026 R-2~R-4, L1 + 외부 전송 차단 장치)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-a-fu011\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `405f1af` → `4834543`(8파일 +445/−9, 브랜치 `s-a/fu-011-analyze-followups`, 브랜치 CI `51905290238` success). 범위 원본은 TASKS FU-011 행 ①~⑥이다.
- **검수**
  - 새 세션(Opus, REVIEW, 읽기 전용). 구현 세션과 분리했다.
  - worktree `review-a-111`(detached `4834543`). 전용 venv에서 `qa_agent.__file__`를 확인했고 시작·끝 git status는 깨끗했다.
  - 실제 be-myagent·GitHub API 호출은 없었다(`gh`는 CI 로그·junit 조회만).
  - 네트워크는 FakeProvider·stand-in과 소켓 차단만 썼다. 비밀 환경변수는 지웠고 값을 읽지 않았다. be-myagent 설정에는 합성 값만 넣었다.
  - 실제 보관본은 `--llm none`·`fake`와 게이트 함수 직접 호출로만 읽었다.
- **판정**: **REVISE**(blocker 1, should-fix 1, nit 6)
- **범위**
  - 허용 경로 8파일(`report/cli.py`·`markdown.py`, 골든 3개, `run_folders.py`, 테스트 2개)뿐이다. guardrails·llm·docs·의존성 변경과 기존 테스트·골든 약화는 0이다.
  - 골든은 각 +1줄(② 문구)이다.
  - `run_folders.py` 합성 ROLE 기본값 FAIL → SYNTHETIC은 기존 bemyagent 테스트가 의도한 경로(키·릴리즈 검사)를 계속 시험하는 데 필요하다.
  - main(`a98e551`)과 변경 파일 교집합 0, 충돌 0이다.
- **확인한 것**
  - ① CLI 게이트
    - 호출 순서 기록 탐침으로 확인했다. 거부 시에는 `_refuse_gt_real → _read_role`만 돌고 키 검사·provider 설정 읽기(환경변수)·GitHub client·mkdir이 0이다.
    - 우회 탐침 59건(ROLE 내용 30, 파일 종류 7, run 폴더 표기 18, RawStore 3, 환경변수 1): 기대대로 모두 거부되거나 사용 오류였다. 거부는 exit 2, stderr 1줄(경로·내용·값 없음)이다.
      - ROLE 내용: BOM, UTF-16, NUL, 2MB, 여러 줄, 소문자 등
      - 파일 종류: 없음, 폴더, 정션, 하드링크, 소문자 이름, ADS
      - 표기: `\\?\`, `\\.\`, 관리 공유, `..`, 대문자, 상대, PROBE id 이름의 정션
    - 실제 보관본 20 run × 표기 5종: FAIL·RERUN 6 run만 거부된다. store로 가져온 GT-REAL 6/6도 거부된다.
    - CLI·`--help`·환경변수로는 `allow_gt_real`을 열 수 없다.
  - ② 문구는 DEC-038 F·ARCHITECTURE와 뜻이 같고 5절 마지막 줄이다. 보관본 오프라인 32회는 rc=0, 2회 byte 동일이다. REV-026 산출물과의 차이는 report마다 이 1줄뿐이고, summary는 `report_sha256`, logs는 시각·ID뿐이다.
  - ④ K04b-ci KILLED, ⑤ N06 KILLED. ⑤ symlink 테스트는 Linux CI junit에서 passed(skip 아님)다.
  - ⑥ cp949·BrokenPipe·닫힌 stdout: 기준 exit 1 → exit 0(경고 1줄), 리포트 완성. exit 0 유지는 리포트를 다 쓴 뒤 요약 줄 출력에만 적용된다.
  - 검증
    - ruff check·format 통과. pytest 전체 3064 passed(소켓 차단, skip 0). 소켓 차단 `tests/unit/report`: 보관본 있음 475 passed, CI 조건 439 passed·36 skipped(보관본 부재 사유만)
    - 추가 445줄 스캔에서 비밀·개인정보는 0이다(`@pytest` 7건, 보관본 기본 경로 상수 1건).
    - MANIFEST 시작·끝 145 OK.
  - 변이(한 번에 하나, 매번 복원 clean)
    - 재검수 원본 57종: KILLED 55 / SURVIVED 2(K22·K28, 기존 N-3). K04b-ci·N06 KILLED(④⑤ 목표). N12는 N12p로 옮겼다.
    - 구현 보고 G01~G12 13종: 13/13 KILLED 재현
    - 새 14종: KILLED 9 / SURVIVED 5. X01은 동등 변이, X05(ci·local)는 SF-1, X09·X10은 N-4
    - 첫 실행 42종은 `--basetemp` 상위 폴더가 없어 무효였고, 다시 실행했다.
  - 오너 블록 10-3: 병합 트리에서 PS 5.1 파서 오류 0이다. `--llm bemyagent` stand-in 오프라인 대체 실행에서 0~5단계 기대 출력이 그대로 나왔다(합성 run ROLE SYNTHETIC 통과). 같은 창에서 ROLE FAIL·없음은 exit 2이고 폴더가 없다.
- **blocker**: B-1 `analyze_run(llm="fake", provider=<BeMyAgentProvider>)`는 ROLE 게이트를 건너뛴다(게이트가 mode 문자열로만 걸림). 합성 ROLE FAIL run의 pack 1건이 be-myagent provider 객체에 갔고 summary는 `llm: fake`다. CLI에서는 생기지 않고 지금 호출자도 없다. 그러나 T-207b 하네스의 mode·provider 불일치 버그 하나로 test split이 플래그 없이 나갈 수 있다. 지시 기준("GT-REAL이 Provider까지 가면 blocker")을 적용했다.
- **should-fix**: SF-1 수집 run(`collection.json`, ROLE 없음) 실패 닫힘을 고정하는 테스트가 없다(변이 X05 생존, 코드는 맞음).
- **nit**
  - N-1 `allow_gt_real="false"` 같은 참 값 문자열이 연다
  - N-2 보관본 형식에서 ROLE 변조 사본은 게이트를 지나 provider 생성 뒤 MANIFEST가 막는다(요청 0, exit 1)
  - N-3 `sys.stdout is None`이면 exit 1(기준 0)
  - N-4 닫힌 stdout·정상 stderr 빈 값 테스트 없음
  - N-5 SYNTHETIC 역할 문서화
  - N-6 거부 문구의 ROLE 상수(해석 확인)
- **ROLE 없음 처리**: FU-011은 실패 닫힘 유지를 권한다. T-207b는 단일 bool 대신 동결 split 파일 기준으로 열도록 정하기를 권한다(T-208 dev split에서 GT-REAL 보호가 꺼지지 않게).
- **Main 판정(2026-12-26)**: REVISE를 받아들인다. 같은 브랜치에서 1회차 수정을 하고, 범위는 TASKS FU-011 행의 "REVISE 1회차 범위"다. 판단 근거는 다음과 같다.
  - B-1은 blocker로 다룬다. CLI에서는 생기지 않고 지금 호출자도 없다. 그래도 T-207b 하네스가 `analyze_run`을 부르게 되어 있다. test split 전송은 되돌릴 수 없다(DEC-037 근거). 수정 비용은 조건 1줄과 테스트 1개다. 대안인 "한계로 기록하고 T-207b에서 처리"는 기각한다. 하네스를 쓰는 쪽이 이 함정을 기억해야 하고, 그 사이 같은 함수의 2차 게이트가 이름만 남기 때문이다.
  - SF-1을 받아들인다. 실패 닫힘을 고른 이유(다시 수집한 GT-REAL run에는 ROLE이 없다)를 테스트로 고정한다.
  - nit N-1·N-3·N-4는 이번 수정에 넣는다. 같은 파일에서 각 1~3줄이고, 하네스 설정 문자열 실수(N-1)를 막는다. N-2는 한계로 적는다(변조 사본이라 실수 범주 밖이고 요청 0). N-5는 병합 기록에서 ARCHITECTURE·DEC-039 문구로 다룬다. N-6은 구현 해석을 받아들인다. 거부 이유에는 고정 상수만 넣고, 파일에서 읽은 값은 넣지 않는다.
  - **ROLE 없음 처리**: 실패 닫힘(검수 §5의 (a))을 유지한다. DEC-037 아래 v1.0 동결 전 CLI 실제 호출 대상은 PROBE·합성 run뿐이라 지금 대가가 없다. (b) 없음 = 허용은 GT-REAL을 API로 다시 수집하면 그대로 나가는 경로라 기각한다. (c) 수집 run에 역할 기록은 collect(줄기 C)와 README 변경이 필요하다. 그래서 T-207b와 함께 정한다(TASKS T-207b 인계).
  - `qa-agent llm call --pack` 경로는 pack에 run id가 없어 ROLE로 막을 수 없다. 지금은 GT-REAL pack을 파일로 쓰는 명령이 없다. BL-032로 둔다.


## REV-028 T-301 PostgreSQL 컨테이너·SQLAlchemy 모델·Alembic 0001 독립 검수 (REQ-010, AC-002·AC-024·AC-028, DEC-008·DEC-040, L3 DB)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-d-t301\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `16b1506` → `f1c9826`(10파일 +1464/−4, 브랜치 `s-d/t-301-store-schema`, 브랜치 CI `51915763663` success). 범위 원본은 TASKS T-301 행 "작업 범위" ①~⑨다.
- **검수**
  - 새 세션(Opus, REVIEW, 읽기 전용). 구현 세션과 분리했다.
  - worktree `review-d`(detached `f1c9826`). 전용 venv에서 `qa_agent.__file__`를 확인했고, 시작·끝 git status는 깨끗했다. 패키지 설치 0
  - be-myagent 호출 0. 키 환경변수는 읽지 않았다. `gh`는 CI 요약 조회 1회뿐이다.
  - Docker는 `qa-agent-postgres`만 `start`/`stop`했다(끝 `Exited (0)`). 볼륨 `qa-agent-pg`는 남겼고, 다른 컨테이너 4개·볼륨 7개는 조회만 했다.
  - 시험은 임시 DB에서만 했고 모두 지웠다. 개발 DB `qa_agent`는 전후 스냅샷(객체 43, 제약 43, `0001`, 0행)이 같다.
- **판정**: **REVISE**(blocker 0, should-fix 3, nit 6)
- **범위**
  - 허용 경로 10파일뿐이다(store 2, alembic 4, 테스트 3, compose). pyproject·docs·CI·다른 영역 변경은 0이다.
- **확인한 것**
  - ② compose
    - `postgres:17`, `127.0.0.1:55441`만 바인딩한다.
    - 프로젝트 `qa-agent`·컨테이너·볼륨 이름이 고정이라 어느 worktree에서든 같은 컨테이너와 볼륨을 쓴다.
    - 비밀번호 기본값은 로컬 가짜 값이고 `QA_PG_PASSWORD`로 덮인다.
    - 볼륨이 D 드라이브에 있다는 것은 Docker Desktop `CustomWslDistroDir` = `D:\DockerData\DockerDesktopWSL`과 `docker_data.vhdx` mtime 갱신, C 쪽 빈 폴더로 간접 확인했다.
  - ③ 모델
    - ARCHITECTURE 표의 10개 테이블, 열, UNIQUE 5개, PK, JSONB가 일치한다.
    - 추가는 `analysis` 5열(`analysis_id` UNIQUE, `attempt`, `reason`, `output_masked`, `output_mask_counts`)이고 모두 `AnalysisRecord`가 근거다.
    - CHECK 값 집합은 도메인 enum과 같다. CASCADE는 run 단위 purge·재적재(PRIV-005)에 맞다.
  - ④ 마이그레이션
    - 검수자가 CLI로 왕복했다: upgrade → `0001 (head)` → downgrade base(`alembic_version`만 남음) → upgrade → `alembic check` 차이 없음.
    - `pg_dump -s`로 비교한 마이그레이션 DB와 `create_all` DB가 같다(CHECK·FK ON DELETE·기본값·인덱스 포함).
    - 제약 이름 43개 모두 접두가 하나다(`op.f` 수정 확인).
  - AC-024: `analysis`에는 판정·검사 열이 없고, FK는 `failure_cluster` 하나뿐이다. `run_verdict`·`check_result`에서 분석으로 가는 FK가 없고, 트리거·함수는 0이다. "Judge만 쓴다"는 T-302 인계로 둔다.
  - ⑥ 보안
    - 자유 텍스트 열은 `message_excerpt_sanitized`·짧은 코드·가드레일을 거친 `output`뿐이다.
    - 비밀번호 탐침 11종 가운데 통상 경로 9종(틀린 비밀번호·없는 호스트·닫힌 포트·offline `--sql`·`-x`·파싱 불가·mysql·repr·echo 로그)은 sentinel 노출 0이다. 나머지 2종은 SF-3이다.
  - 검증
    - ruff check·format 통과
    - pytest 전체: `QA_DATABASE_URL` 없음 3070 passed·4 skipped(사유 `QA_DATABASE_URL not set`), 있음 3074 passed
    - 추가 1464줄 스캔에서 비밀·개인정보는 0이다(`@pytest` 7건, 기존 가짜 개발 값·합성 sentinel)
    - MANIFEST 시작·끝 145 OK
  - 변이 20종(한 번에 하나, 매번 복원 clean)
    - DB 있음: KILLED 16 / SURVIVED 4(M3·M4 마이그레이션 CHECK 본문, M19 모델 쪽 CHECK, M13b 문서 값 삭제)
    - CI 조건(DB 없음): SURVIVED 8(위 4개와 FK ON DELETE M8·M9, nullable M17, server_default M18)
- **should-fix**
  - SF-1 `analysis.output`·`check_result.counts`(`JSONB`, `none_as_null=False`)는 Python `None`을 JSON `null`로 저장한다. ORM·Core로 `output=None`인 non-ACCEPTED analysis를 넣으면 `ck_analysis_output_iff_accepted`에 걸린다(탐침 재현). 수정은 `JSONB(none_as_null=True)` 2곳과 테스트이고, DDL은 같다.
  - SF-2 모델↔마이그레이션 CHECK 본문 drift를 어떤 테스트도 잡지 못하고, CI에서는 FK·nullable·기본값 drift도 못 잡는다. 수정은 DB 없는 DDL 비교 테스트(`CreateTable` 컴파일 vs offline SQL 절 집합)다. 검수 탐침에서 M3·M4·M8·M9·M17·M18·M19를 모두 잡았다.
  - SF-3 `database_url`·`redact_url`은 `ArgumentError`만 잡는다. 포트 자리 비정수 `ValueError`의 메시지와 인코딩하지 않은 `@`의 호스트 해석 오류에 비밀번호 조각이 나온다(합성 sentinel로 재현). 수정은 `ValueError`를 잡고 `@`가 든 호스트를 거부하는 것과 테스트다.
- **nit**
  - N-1 인증 실패도 "not reachable" skip
  - N-2 값 집합 문서 ⊆ CHECK만 검사
  - N-3 `test_result`와 `raw_artifact`의 run 일치를 DB가 강제하지 않음
  - N-4 병합 전 main의 옛 compose 주의, 공용 프로젝트라 어느 worktree의 `down`이든 컨테이너를 지움
  - N-5 `QA_PG_PASSWORD` 문서화(.env.example·FOUNDATION)
  - N-6 중단 시 남는 임시 DB 정리 안내
- **T-302 인계(검수 의견)**
  - 추천은 상위 행(repository·ci_run·test_case·raw_artifact)의 기존 UNIQUE upsert와 run 자식 교체를 한 트랜잭션에서 하는 방식이다. 0002가 필요 없고 `ci_run.id`가 안정적이다.
  - cascade로 지워지는 analysis는 `analysis.jsonl`에서 다시 넣는다.
  - 선택 0002는 `UNIQUE(ci_run_id, check_id)`·`UNIQUE(ci_run_id, cluster_key)`만이다. `test_result`는 재시도 때문에 자연 키가 없다.
  - 적재 수준 AC-024 테스트(임의 analysis 출력에도 `run_verdict`·`check_result` 불변)를 둔다.
- **미실시·한계**
  - CREATEDB 없는 role의 skip 경로
  - 볼륨 D 위치 직접 대응 확인(간접 확인만)
  - Linux CI 통합 테스트(CI에 DB 없음)
  - 성능·동시 적재
- **Main 판정(2026-12-26)**: REVISE를 받아들인다. 같은 브랜치에서 1회차 수정을 하고, 범위는 TASKS T-301 행의 "REVISE 1회차 범위"다.
  - SF-1~3 모두 고친다.
    - SF-1은 T-302 적재의 전제다. 고치지 않으면 ACCEPTED가 아닌 분석 행이 모두 거부된다. DDL은 바뀌지 않아 개발 DB를 다시 적용할 필요가 없다.
    - SF-2는 모델과 마이그레이션의 어긋남을 DB 없이 잡는 테스트다. CI에 DB가 없어서 지금은 CHECK·FK·nullable·기본값 어긋남이 CI를 지나간다.
    - SF-3은 접속 문자열 비밀번호 조각이 오류 메시지로 나오는 경로다(SECURITY S2).
  - nit N-1(인증 실패 skip 사유 구분)과 N-2(값 집합 정확히 일치)는 각 1~5줄이고 같은 파일이라 이번에 넣는다.
  - N-3(test_result와 raw_artifact의 run 일치)은 T-302 로더 검사로 넘긴다(T-302 인계). N-4는 병합하면 해소된다. N-5(`QA_PG_PASSWORD` 안내)와 N-6(남은 임시 DB 정리 조회)은 병합 기록에서 Main이 FOUNDATION에 적는다.
  - DB 변경(L3)이라 재검수를 유지한다(DEC-040 4).
  - **T-302 멱등 적재 방식**: 검수 추천 (A′)를 택한다. 상위 행(repository·ci_run·test_case·raw_artifact)은 지금 있는 UNIQUE로 upsert하고, run의 자식 행은 run 단위로 지우고 다시 넣는다. `run_verdict`는 PK upsert다.
    - (A) run 전체 삭제 후 재적재는 `ci_run.id`가 바뀌어 API 링크가 깨진다.
    - (B) 자연 키 UNIQUE를 추가하는 0002는 스키마·문서 변경과 L3 재검수가 든다. 게다가 `test_result`는 재시도·샤드 때문에 자연 키가 불확실하다.
    - 방어용 UNIQUE(check_result·failure_cluster) 추가는 하지 않는다. T-302 테스트(두 번 적재 행 수 동일)로 확인한다.


## REV-029 FU-011 REVISE 1회차 재검수 (REV-027 B-1·SF-1·N-1·N-3·N-4, DEC-037·DEC-038 G·DEC-040 4, L1 + 외부 전송 차단 장치)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-a-fu011-recheck\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `4834543` → `bb51cdf`(3파일 +162/−9, 브랜치 `s-a/fu-011-analyze-followups`, 브랜치 CI `51916189737` success). 기준은 `405f1af`, origin/main은 `c6c6a83`(그 뒤 docs만 바뀜)이다. 범위 원본은 TASKS FU-011 행 "REVISE 1회차 범위" ①~⑤다.
- **검수**
  - 새 세션(Opus, REVIEW, 읽기 전용). 구현·수정 세션과 1차 검수(REV-027) 세션과 분리했다.
  - worktree `review-a-111`(detached `bb51cdf`). 전용 venv에서 `qa_agent.__file__`를 확인했고, 시작·끝 git status는 깨끗했다. 패키지 설치는 0이다.
  - 실제 be-myagent·GitHub API 호출은 0이다. CI는 다시 조회하지 않았다.
  - 네트워크는 FakeProvider·stand-in·`httpx.MockTransport`와 소켓 차단만 썼다. 비밀 환경변수는 지웠고 값을 읽지 않았다. be-myagent 설정에는 합성 값만 넣었다.
  - 실제 보관본은 `--llm none`·`fake`와 게이트 함수 직접 호출로만 읽었다. MANIFEST는 시작·끝 145 OK다.
- **판정**: **PASS**(blocker 0, should-fix 0, nit 3)
- **범위**
  - 허용 경로 3파일(`report/cli.py`, `tests/unit/report/test_analyze_{cli_guards,gt_real_guard}.py`)뿐이다. guardrails·llm·docs·의존성·골든 변경은 0이다.
  - 제거 9줄은 docstring과 import 확장이고, 기존 테스트 단언 약화는 0이다.
  - origin/main과 변경 파일 교집합 0, 충돌 0이다.
- **REV-027 해소**
  - B-1
    - `analyze_run(llm="fake")`는 FakeProvider(하위 클래스 포함)만 받는다(`cli.py:539-541`).
    - 1차 탐침 E02가 거부로 바뀌었다(70/70).
    - 새 탐침에서 불일치 조합 30종이 모두 `_protected`·`_run_id_of`·ROLE 게이트·출력 폴더 검사·mkdir 전에 거부됐고, 요청 0·폴더 없음이다. 조합: 실제 provider(MockTransport), 덕 타이핑, 감싼 객체, `Mock(wraps)`, be-myagent 하위 클래스, ReplayProvider, `none`+provider, 대소문자·공백 mode, `bemyagent`+FakeProvider, 참 값 플래그 8종.
    - 변이 Z01·Z02·Z04~Z08 KILLED
  - SF-1: ROLE 없는 store run 테스트(`test_analyze_gt_real_guard.py:178`)가 X05(ci·local)와 새 Z14·Z15를 잡는다.
  - N-1: `allow_gt_real is True`만 연다. 플래그 8종이 거부되고 Z09~Z11 KILLED다.
  - N-3: `4834543`은 stdout None에서 exit 1, `bb51cdf`는 exit 0이다. 실제 pythonw(콘솔 없음, stdout·stderr None)에서 none·fake 모두 exit 0이고 파일이 다 써졌다. Z12·Z13 KILLED
  - N-4: X09·X10 KILLED
  - N-2·N-5·N-6은 Main 판정대로 코드 변경이 없다. 탐침 B09·D03 결과도 REV-027과 같다.
- **검증**
  - ruff check·format 통과. pytest 전체 3079 passed(소켓 차단, skip 0)
  - 소켓 차단 `tests/unit/report`: 보관본 있음 490 passed, 숨김 454 passed·36 skipped(보관본 부재 사유만). 새 15건은 숨김 조건에서도 실행·통과했다.
  - 추가 162줄 스캔에서 비밀·개인정보는 0이다(`@pytest` 4건, 합성 상수 이름 `api_key=SYN_KEY` 1건).
  - 변이(한 번에 하나, 매번 복원 clean)
    - 1차 G 13/13, X 13/14(생존 X01은 동등 변이)
    - 새 Z 16종 중 15 KILLED(생존 Z03 = RC-1)
    - 회귀 19/19 KILLED(K01·K02·K04b-ci·K06-ci·N01~N15)
  - 보관본 오프라인 32회: rc=0, 2회 byte 동일. report sha 16/16이 REV-027 "새" 값과 같고, REV-027 산출물과 report byte 동일·summary 차이 0이다.
  - 오너 블록 10-3
    - 병합 트리(`merge-tree` origin/main `c6c6a83` + `bb51cdf`)에서 PS 5.1 파서 오류 0이다.
    - `--llm bemyagent` stand-in 오프라인 대체 실행에서 0~5단계 기대 출력이 그대로 나왔다.
    - 같은 창에서 ROLE FAIL·없음은 exit 2이고 폴더가 없다. ROLE FAIL 합성 run의 `--llm fake`·`none`은 exit 0이다.
- **nit**
  - RC-1: B-1 검사가 출력 폴더 검사보다 먼저라는 점을 고정하는 테스트가 없다(변이 Z03 생존). 지금 코드는 맞고, 옮겨져도 요청 0·폴더 없음은 유지된다.
  - RC-2: B-1 검사는 provider 형식만 본다. `FakeProvider(script=live.transmit)`와 `MagicMock(spec=FakeProvider)`는 통과해 ROLE 게이트를 건너뛴다(탐침에서 MockTransport 요청 4건·1건). 일부러 하는 구성이라 T-207b 인계 문구로 다룬다.
  - RC-3: ReplayProvider는 `llm="fake"`에서 거부되고 자기 mode가 없다. BL-026 `--llm replay`에서 mode↔provider 검사와 ROLE 게이트 적용 여부를 같이 정한다.
- **미실시·한계**
  - 브랜치 CI 재조회(GitHub API 금지), Linux 직접 실행
  - 원본 변이 57종 중 38종 재실행(수정 보고값 55/2)
  - 파일 symlink ROLE(권한 없음)
  - 실제 GT-REAL `--llm bemyagent` CLI 실행(DEC-037)
  - T-207b 하네스 실제 사용처
  - `D:\QA_agent`에서 `git fetch` 1회·`merge-tree` 1회(원격 추적 ref·객체만, 브랜치·파일 변경 없음)
- **문서 반영 제안**(검수 보고 §5): TASKS FU-011·T-207b·BL-026 행, ARCHITECTURE `report/` 줄, DEC-039 1·4·7·알려진 한계, DEPLOYMENT 10-3 머리말과 2단계 exit 2 목록
- **Main 판정(2026-12-26)**: PASS를 받아들이고 병합했다(PR #76, `8171577`). nit RC-1은 BL-033, RC-2는 T-207b 인계, RC-3은 BL-026에 넘긴다. 3회차 수정을 하지 않는 이유: RC-1은 지금 코드가 맞고(요청 0·폴더 없음), RC-2는 일부러 하는 구성이 있어야 생긴다. 그래서 테스트·인계 문구로 다루는 편이 비용 대비 맞다.

## REV-030 T-301 REVISE 1회차 독립 재검수 (REQ-010, AC-002·AC-024·AC-028, DEC-008·DEC-040, L3 DB)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-d-t301-recheck\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**
  - `f1c9826` → `e77295b`(5파일 +307/−17, 브랜치 `s-d/t-301-store-schema`, 기준 origin/main `16b1506`)
  - 범위 원본은 TASKS T-301 행 "REVISE 1회차 범위" ①~⑦, 1차 검수는 REV-028이다.
  - 브랜치 CI `51923930186` success는 Main 확인을 인용했다. 검수자는 조회하지 않았다.
- **검수**
  - 새 세션(Opus, REVIEW, 읽기 전용). 구현·수정 세션, 1차 검수 세션과 분리했다.
  - worktree `review-d`(detached `e77295b`). 전용 venv의 `qa_agent.__file__`가 review-d `src`를 가리킴을 확인했다. 시작·끝 git status는 깨끗했다(review-d, D:\QA_agent 모두). 패키지 설치 0
  - be-myagent 호출 0. 키 환경변수 값은 읽지 않았다. GitHub 조회·코멘트 0
  - Docker는 `qa-agent-postgres`만 `start`/`stop`했다(끝 `Exited (0)`). 볼륨 `qa-agent-pg`는 남겼다. 생성·삭제 0
  - 시험은 임시 DB에서만 했고 모두 지웠다. 개발 DB `qa_agent`는 전후 스냅샷과 `pg_dump -s`가 `cmp` 동일하다(객체 43, 제약 43, `0001`, 0행).
  - 변이는 한 번에 하나씩 적용하고 매번 복원해 porcelain 0을 확인했다. 문서 변이는 저장소 밖 사본에서만 했다.
- **판정**: **REVISE**(blocker 0, should-fix 1, nit 3)
- **범위**
  - 허용 경로 5파일뿐이다(store 2, 테스트 3).
  - `alembic/`·`alembic.ini`·compose·pyproject·docs·CI 변경 0. 0001 DDL·offline SQL 불변
  - 기존 테스트 약화 0(단언 삭제 없음, ⊆가 =로 강화됨)
- **REV-028 항목**
  - SF-1 **해소**
    - 1차 탐침이 5/5 삽입·SQL NULL이다(1차는 IntegrityError 3).
    - 새 경로도 모두 SQL NULL이다: ORM bulk insert, `ON CONFLICT DO NOTHING` executemany, `.values()`, `bulk_insert_mappings`, update로 None. ACCEPTED는 `object`다.
    - 되돌림 변이 V1은 DB 없이 잡힌다.
  - SF-2 **해소**
    - 1차 생존 변이 M3·M4·M8·M9·M17·M18·M19를 DB 없이 `test_migration_ddl_equals_model_ddl_without_database` 하나가 모두 잡는다.
    - 새 어긋남 변이 15/15 KILLED: 인덱스 이름, CHECK 값 추가(마이그레이션·모델), VARCHAR 길이, FK SET NULL, UNIQUE 열 순서, 덧붙인 ALTER, UNIQUE·부분 인덱스, 모델 쪽 기본값·FK, IDENTITY ALWAYS, PRIV-003 CHECK 삭제·약화, NOT NULL 해제
    - 동치 변이(열 순서)는 예상대로 생존했다.
  - SF-3 **문서 범위 해소, 남은 위험 있음(RS-1)**
    - 1차 11경로가 모두 sentinel 0이다. 1차에 조각이 나왔던 "인코딩 안 된 `@`"도 이제 0이다.
    - 범위 ④ 2형태는 alembic online·offline과 python에서 `DatabaseUrlError`이고, `__cause__`·`__context__` None, 체인 전체 sentinel 0이다.
    - 되돌림 변이 V2~V5 KILLED
  - N-1 **해소**
    - psycopg 3.3.10은 접속 단계에서 `sqlstate`가 None임을 실측했다. 그래서 메시지 매칭이 필요하다는 근거가 맞다.
    - 실제 서버 9종에서 인증 사유는 틀린 비밀번호·없는 role·로그인 불가 role에만 붙었다. 없는 DB·거부 포트·없는 호스트·timeout·SSL은 "not reachable"이다. 사유에 비밀번호 0
  - N-2 **해소**: 1차 생존 M13b를 이제 `jsonb_pk_and_value_sets[failure_cluster]`가 잡는다(저장소 밖 사본에서 확인).
- **should-fix**
  - RS-1 SF-3 잔여가 수정 보고보다 넓다(`db.py:45-47`·`:59`·`:74`).
    - 조건: 인코딩 안 된 `@` 뒤에 `/`·`?`(`?k=` 포함)·`[…]`가 오는 비밀번호, 또는 `/`가 든 사용자명. 이런 URL은 거부되지 않는다.
    - 노출 1: `redact_url`·`repr(URL)`·`repr(Engine)`·pytest skip 사유(`-ra` 기본)에 비밀번호 꼬리가 나온다. 사용자명 `/` 형태에서는 전체가 나온다.
    - 노출 2: alembic online 명령 오류에 첫 `@` 뒤 조각이 나온다. `[…]` 형태는 꼬리가 나온다.
    - 조각이 해석되는 호스트면 그 호스트로 접속을 시도한다.
    - 합성 sentinel로 재현했다. 현재 노출은 0이다(기본 개발 값, CI에 URL 없음).
    - 수정안: 원문에 `@`가 2개 이상이거나, `@`가 있는데 사용자명이 파싱되지 않으면 URL 없는 `DatabaseUrlError`로 거부한다. `redact_url`(문자열)은 표지 문자열을 준다. 테스트 4형태와 과잉 거부 방지 2형태를 더한다.
    - 사본 탐침에서 위험 9형태를 거부하고 정상 6형태를 받아들임을 확인했다.
- **nit**
  - RN-1 N-1 테스트의 음성 사례가 실제 psycopg 문구가 아니다. 매칭을 `"failed"`로 넓히는 변이(V8)가 산다. 실제 문구(거부 포트·없는 DB·SSL)를 쓰기를 권한다.
  - RN-2 메시지로 판별한 경우에도 사유에 `28P01`을 적는다(표시, 선택).
  - RN-3(T-302 인계) NOT NULL JSONB `run_verdict.reasons`·`analysis.output_mask_counts`는 명시적 None을 JSON `null`로 저장한다. 도메인 타입상 None이 오지 않아 위험은 낮다. 로더가 None을 넘기지 않거나, 두 열도 `none_as_null=True`로 해서 크게 실패하게 한다.
- **검증**
  - ruff check·format 통과(8 files), `docker compose config -q` exit 0
  - pytest 전체: `QA_DATABASE_URL` 없음 3081 passed·5 skipped(사유 `QA_DATABASE_URL not set`), 있음 3086 passed
  - 마이그레이션 왕복(CLI, 임시 DB)
    - upgrade → `0001 (head)` → downgrade base(`alembic_version`만 남음, 타입·함수·트리거 0) → upgrade → `alembic check` 차이 없음
    - `pg_dump -s`: 마이그레이션 DB = `create_all` DB = 개발 DB(alembic_version 제외)
  - 변이 44종(1차 15, 새 어긋남 16, 되돌림 8, 문서 사본 5)과 대조군
    - DB 없음: KILLED 42, SURVIVED 2(X11 동치·예상, V8 → RN-1)
    - 1차의 CI 조건 생존 8종은 0이다.
  - 추가 줄 스캔: 307줄(브랜치 전체 1754줄)에서 실제 비밀·개인정보 0. `@pytest`와 합성 값만 걸렸다.
  - MANIFEST 시작·끝 145 OK
- **미실시·한계**
  - 브랜치 CI 직접 조회(Main 확인 인용)
  - CREATEDB 없는 role의 skip 경로
  - 볼륨 D 위치 재확인(1차 간접 확인 인용)
  - 영어 외 `lc_messages`·PG 17 외 버전·Linux CI 통합 테스트
  - RS-1 수정안을 실제 `db.py`에 넣은 상태(규칙 함수만 사본 확인)
  - 조각 호스트가 실제로 해석될 때의 자격증명 전송(timeout까지만 확인, 나머지는 추론)
- **2회차 범위 제안(Main이 확정)**
  - 같은 브랜치, 허용 경로 `src/qa_agent/store/db.py`·`tests/unit/store/test_store_db.py`·(RN-1) `tests/unit/store/test_store_migration_pg.py`. 0001 DDL 불변
  - RS-1 수정과 테스트. RN-1은 같은 파일에서 1~3줄이다. RN-2는 선택이고 RN-3은 T-302 인계로 둔다.
  - 재검증: ruff, `tests/unit/store`(DB 있음·없음), pytest 전체, 검수 탐침 `probe_sf3.py`·`probe_secret_cli.sh` 재실행(노출 0), 변이 V2~V5와 RS-1 되돌림, 추가 줄 스캔
  - 재검수 범위: `db.py`·테스트 diff와 탐침으로 좁힌다(SF-1·SF-2·N-1·N-2·마이그레이션은 이번 회차에서 확인을 마침).

- **Main 판정(2026-12-26)**: REVISE를 받아들인다. 같은 브랜치에서 2회차 수정을 하고, 범위는 TASKS T-301 행의 "REVISE 2회차 범위"다.
  - RS-1을 고친다. 비밀번호 조각이 오류·skip 사유·`repr`로 나오는 경로라 SECURITY S2에 해당한다. 수정은 `db.py` 몇 줄과 테스트다.
    - 위험을 받아들이고 FOUNDATION 안내만 하는 안은 기각한다. 지금 노출은 0이지만, 안내는 실수를 막지 못하고 검수가 재현한 경로가 남는다.
    - 수정 범위가 작고 검수가 규칙(위험 9형태 거부, 정상 6형태 수용)을 사본에서 확인해 두었다.
  - RN-1(실제 psycopg 문구로 음성 사례)과 RN-2(메시지로 판별한 경우 사유에 `28P01`을 적지 않음)는 같은 파일 1~3줄이라 이번에 넣는다.
  - RN-3(NOT NULL JSONB에 명시적 None)은 T-302 인계다. 로더가 이 두 열에 None을 넘기지 않게 하고 테스트로 확인한다.
  - 수정 루프 2회차다(AGENTS 기본 2회). 2회차 재검수에서 또 REVISE가 나오면 원인과 대안을 오너에게 보고한다.
  - DB·비밀 경로 변경(L3)이라 재검수를 유지한다(DEC-040 4). 재검수 범위는 `db.py`·테스트 diff와 탐침으로 좁힌다. SF-1·SF-2·N-1·N-2·마이그레이션 왕복은 이번 회차에서 확인을 마쳤다.
  - 문서 반영(검수 보고 §5의 ARCHITECTURE·FOUNDATION 문구)은 병합 기록에서 한다.

## REV-031 T-206 교차 에이전트 블라인드 라벨 검토와 라벨 동결 (EVALUATION_PLAN §2·§5-1·§6, AC-031, DEC-016·DEC-040(2)·DEC-042)

- **대상**: 라벨 `eval/labels/gt-v1.jsonl` 33건(GT-REAL 6, GT-INJ 27)과 `splits-v1.json`(dev 9·test 24). 검토 시점 라벨은 PR #80(`3d33171`)의 값이다(LF 기준 sha256 `54bfe248b863465436aeaf02f9bed43c66a465ad4c1cf94dfe6aa54cb6793d46`).
- **검토자**: 분석기와 다른 계열 에이전트 2명(Codex, Antigravity). 오너가 새 세션을 따로 열었고, 검토자끼리는 답을 보지 않았다.
  - 준 것: 지시문·라벨 표(`REVIEW.md`), 33개 run 증적의 읽기 전용 사본(54MB). 분석기 출력·프롬프트·Evidence Pack·카탈로그·run 기록 파일은 주지 않았다.
  - 외부 전송 조건(DEC-042 4): 보내기 전 사본 전체를 비밀·개인정보 스캔했고 0건이었다. 걸린 값은 SUT 공개 CI의 합성 테스트 값(`example.invalid` 메일, CI 테스트용 비밀번호 문자열)뿐이다.
  - 답 원문: `eval/labels/reviews/gt-v1-review-codex.md`, `gt-v1-review-antigravity.md`(오너가 저장한 파일 그대로)
- **결과**
  - GT-INJ 27건: 두 검토자 모두 27건 동의(INJ-N03 BLOCKED, `check::` test_key 포함).
  - GT-REAL 6건: Codex 불일치 3건(REAL-02·03·04), Antigravity 불일치 5건(REAL-01·02·03·04·06). 모르겠다 0건.

| case_id | 검토한 라벨(PR #80) | Codex | Antigravity | 오너 판단 | 최종 라벨 |
|---|---|---|---|---|---|
| REAL-01 | TEST_DEFECT · FAIL | 동의 | 불일치(FLAKY, UNSTABLE 검토) | 수정(분류). 판정은 유지 | FLAKY · FAIL, 후속 run 링크 추가 |
| REAL-02 | TEST_DEFECT · UNSTABLE | 불일치(FLAKY) | 불일치(FLAKY) | 수정 | FLAKY · UNSTABLE |
| REAL-03 | PRODUCT_DEFECT · 파일 17개 · PR #29 | 불일치(TEST_DEFECT, 테스트 파일 1개) | 불일치(같음) | 수정 | TEST_DEFECT · `backend/tests/test_phase71_stabilization_integration.py` · PR #28, run 50129803991, PR #29 |
| REAL-04 | PRODUCT_DEFECT · 파일 17개 · PR #27 | 불일치(같음) | 불일치(같음, 링크를 실제 수정 PR로) | 수정 | TEST_DEFECT · 같은 테스트 파일 · PR #28, run 50134915523 |
| REAL-05 | TEST_DEFECT · FAIL | 동의 | 동의 | 유지(링크 추가) | TEST_DEFECT · FAIL · 커밋 bab1a4c, run 50131398334, PR #29 |
| REAL-06 | TEST_DEFECT · FAIL | 동의 | 불일치(FLAKY, UNSTABLE 검토) | 수정(분류). 판정은 유지 | FLAKY · FAIL, 후속 run 링크 추가 |

- **해소 경위**
  - **정정(2026-12-28)**: 처음에는 "오너가 두 답을 받은 뒤 작업지를 고쳤다"고 적었다. 작업지 파일 시각, 당시 대화, 검토 답이 인용한 값을 다시 대조하니 순서가 반대였다. 그래서 바로잡는다. 라벨 값·해시·평가 수치는 바뀌지 않는다.
  - 실제 순서(2026-12-26 KST)
    - 18:27 오너가 1차 수정을 알렸다 → PR #80. 이 값으로 검토 묶음을 만들었다(18:39)
    - 18:40 오너가 2차 수정을 작업지에 저장했다(저장소 밖 작업지 파일 시각)
    - 18:41 Main이 교차 검토 방법을 안내했다
    - 18:48 오너가 2차 수정을 알렸다 → PR #81
    - 18:52 Codex 답, 18:57 Antigravity 답이 저장됐다(파일 시각). Main에는 19:20에 전달됐다
  - 두 검토자는 2차 수정 전 값(PR #80)을 검토했다. 두 답이 인용한 값(REAL-03·04 원인 파일 17개, PRODUCT_DEFECT 등)이 PR #80 값이다.
  - 따라서 2차 수정은 검토 답을 보고 고친 것이 아니다. 수정 계기는 기록으로 확인되지 않는다. 2차 메모의 새 근거(PR #28, run 50129803991 등)는 Claude 대화 기록과 두 검토 답 어디에도 먼저 나오지 않는다. 케이스별 판단 이유는 오너 작업지 메모에 있다(저장소 밖).
  - 결과적으로 2차 수정 값은 모두 검토자 한 명 이상의 제안과 같다. REAL-01·06 FLAKY는 Antigravity, REAL-02 FLAKY와 REAL-03·04 TEST_DEFECT는 두 검토자 모두의 제안과 같다. 검토 답을 반영한 것이 아니라 따로 같은 판단에 이른 것이다.
  - REAL-01·06의 판정 FAIL: 두 run은 attempt가 1회뿐이다. 라벨 정의(UNSTABLE = 같은 SHA의 이전 attempt 실패 뒤 최종 attempt 통과)에 따라 FAIL이다.
  - 새 근거 링크 7개(PR #28, run 5개, 커밋 1개)는 공개 저장소에 실제로 있다(Main, GitHub 읽기 조회). 2차 수정 값 자체는 다시 검토받지 않았다(오너 판단: 모든 변경이 검토 제안과 같으므로 재검토 없이 동결. 정정 2026-12-28: 처음에는 "검토 제안에서 나왔으므로"라고 적었다).
  - Main은 분류·원인에 대한 의견을 내지 않았다. 사실(파일 범위, 링크 내용, 다음 커밋 변경, 라벨 정의)만 전달했다.
  - GT-INJ 27행은 오너가 확인해 `labeled_by`를 `owner`로 바꿨다(2026-12-26).
- **동결(AC-031)**: `qa-agent eval freeze` → `eval/labels/gt-v1.freeze.json`
  - labels `gt-v1.jsonl` sha256 **`fae51443110646f0fe64806a8053db1d486995436c470d2515d4420f59482842`**
  - splits `splits-v1.json` sha256 **`0f359c4ab3219ed4ec7a36a4f09e1803e5ca27eee603e324f090aa204d245503`**
  - 33건. 해시는 CRLF를 LF로 바꾼 바이트 기준이다. 이후 라벨·test split은 튜닝에 쓰지 않고 고치지 않는다. 다시 동결하려면 `--force`와 문서화된 이유가 필요하다.
- **한계**
  - 검토자는 2명이고, 같은 오너가 세션을 열었다. 검토자의 인터넷 조회 범위는 통제하지 않았다(지시문 자율, 둘 다 읽은 범위를 답에 적음).
  - INJ case id의 머리글자와 lab PR 제목이 설계 분류를 드러낸다(묶음 한계 문단). 이 검토가 본 것은 "라벨이 증적과 맞는가"다.
  - FLAKY로 단 REAL-01·06은 attempt가 1회라 증적 안의 재시도 근거가 없다. 근거는 다른 run과 후속 수정이다(라벨 정의상 허용, 오너 판단).

## REV-032 T-301 REVISE 2회차 독립 재검수 (REQ-010, AC-002·AC-024·AC-028, DEC-008·DEC-040, L3 DB·비밀 경로)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-d-t301-recheck2\REVIEW-report.md`에 있다. 아래는 그 요약이다. REV 번호는 Main이 정한다.

- **대상**
  - `e77295b` → `1235377`(3파일 +174/−20, 브랜치 `s-d/t-301-store-schema`)
  - 범위 원본은 TASKS T-301 행 "REVISE 2회차 범위" ①~⑤다. 이전 검수는 REV-030(RS-1·RN-1·RN-2)이다.
  - 브랜치 CI `51934065624`는 검수자가 `gh run view`로 직접 조회했다: push, headSha `1235377`, success, 로그 `3066 passed, 44 skipped`.
- **검수**
  - 새 세션(Opus, REVIEW, 읽기 전용). 구현·수정 세션, 이전 검수 세션과 분리했다.
  - worktree `review-d`(detached `1235377`). 전용 venv의 `qa_agent.__file__`가 review-d `src`를 가리킴을 확인했다.
  - 시작·끝 git status는 깨끗했다(review-d, D:\QA_agent 모두). 패키지 설치 0
  - be-myagent 호출 0, 키 환경변수 값 읽기 0. GitHub는 run 조회만 했고 코멘트는 0이다.
  - Docker는 `qa-agent-postgres`만 `start`/`stop`했다(끝 `Exited (0)`). 볼륨 `qa-agent-pg`는 남겼다. 생성·삭제 0
  - 시험은 임시 DB에서만 했고 모두 지웠다. 개발 DB `qa_agent`는 전후 스냅샷과 `pg_dump -s`가 `cmp` 동일하다(`7694beaf…`·`e4aa09b3…`, REV-030 값과 같음).
  - 변이는 한 번에 하나씩 적용하고 매번 `git checkout --`으로 복원해 porcelain 0을 확인했다.
- **판정**: **PASS**(blocker 0, should-fix 0, nit 2)
- **범위**
  - 허용 경로 3파일뿐이다(`db.py`, `test_store_db.py`, `test_store_migration_pg.py`).
  - 0001 DDL·`alembic/`·`alembic.ini`·compose·`tables.py`·`test_store_tables.py` 변경 0. 브랜치 전체에서 pyproject·docs·CI 변경 0
  - 기존 테스트 약화는 1건이다: N-1 sqlstate 단독 사례(nit RN2-1). 그 밖에는 매개변수·단언이 늘기만 했다.
- **REV-030 항목**
  - RS-1 **해소**
    - python 탐침 35형태: 위험 23형태(REV-030 9 + 이미 거부되던 2 + 새 12: `@` 3개, `%40`과 생 `@` 혼합, 생 `@` 뒤 `%2F`, IPv6 `[::1]` 뒤 `/`·`:`, `@`+`#`, 사용자명만 `/`, 탭, `[…@host]`, 드라이버 없는 `postgresql://`, `%zz`)는 모두 `DatabaseUrlError`다. `__cause__`·`__context__` None, 체인·`redact_url(str)` sentinel 0
    - 정상 12형태(REV-030 6 + IPv6 호스트, `postgresql://`, `[ ]`만, `%40`+query, 빈 사용자명, `%25`)는 받아들인다. `redact_url`·`repr(URL)`·`repr(Engine)`·접속 오류 sentinel 0
    - CLI 51경로(REV-030 11경로, 위험 14형태 × alembic online·offline, pytest skip 사유 6, 정상 대조 6): sentinel 0·조각 0. 위험 형태는 online·offline 모두 exit 1이고, pytest는 skip이 아니라 fixture ERROR다.
    - 되돌림·약화 변이 W1~W7(구현 보고 7개 모두 재현)·Y2~Y5·Y7 모두 KILLED
  - RN-1 **해소**
    - V8(매칭 `"failed"`)이 DB 없음·있음 모두 KILLED다(6사례). REV-030에서는 SURVIVED였다.
    - 음성 문구는 실제 서버 문구와 같다(거부 포트만 Windows 코드 `(0x0000274D/10061)`가 더 붙음).
  - RN-2 **해소**
    - 실제 서버(틀린 비밀번호·없는 role·로그인 불가 role)와 CLI skip 사유에서 `(password authentication failed)`로 적히고 `28P01`은 없다.
    - W7·Y6 KILLED
  - 회귀
    - SF-1: `probe_jsonb_none.py` 5/5, 출력이 REV-030과 `diff` 0
    - SF-2·N-2·마이그레이션: 관련 파일 변경 0, DB 있는 pytest 전체에서 통합 5건 통과
    - N-1: 실제 서버 11경우가 REV-030과 같다.
- **nit**
  - RN2-1 `tests/unit/store/test_store_migration_pg.py:111`
    - e77295b의 `("28P01", "synthetic", …)`가 실제 인증 문구로 바뀌어 sqlstate 단독 판별 사례가 없다. sqlstate 가지를 지우는 변이 Y1이 생존한다. e77295b 테스트 사본에서는 잡힌다.
    - 보안 영향은 0이다. psycopg 3.3.10은 접속 단계에서 sqlstate를 주지 않는다.
    - 수정: 매개변수 1행 `("28P01", "synthetic", "authentication failed", "(invalid_password, 28P01)")`
  - RN2-2 남은 한계 기술이 좁다(`test_store_db.py:143-144` docstring, 수정 보고 §2-2·§4).
    - `make_url`로 직접 만든 URL 객체는 `ab@[<S>]@`(꼬리)뿐 아니라 `ab@<F>?<S>@`(조각)에서도 `redact_url(URL)`·`repr`에 나온다.
    - 저장소 경로는 0이다. `src`의 `make_url`은 `_parse` 하나이고 두 호출자가 원문 규칙으로 검사한다. alembic CLI는 항상 `database_url()`을 탄다. attributes는 테스트만 채우며 `database_url()` 결과다.
    - 한계로 수용한다. T-302에 "URL 객체는 `database_url()`로만" 인계를 권한다.
- **관찰**
  - 빈 사용자명 수용을 고정하는 테스트가 없다(Y8 생존, 과잉 거부 쪽이라 안전).
  - pytest `--showlocals`를 주면 traceback 지역변수에 원문 URL이 나온다(기본·CI 0, pytest 일반 동작). FOUNDATION 안내를 권한다.
  - `%40` 인코딩 DB 이름은 `redact_url(URL)`이 더 가린다(안전).
- **검증**
  - ruff check·format 통과(store·tests/unit/store 6 files, alembic 포함 8 files), `docker compose config -q` exit 0
  - `tests/unit/store`: DB 없음 81 passed·5 skipped, 있음 86 passed
  - pytest 전체: `QA_DATABASE_URL` 없음 3105 passed·5 skipped(사유 `QA_DATABASE_URL not set`), 있음 3110 passed
  - 변이 21종(V2~V5·V8, W1~W7, Y1~Y8, Y1-old 대조): KILLED 19, SURVIVED 2(Y1 → RN2-1, Y8 → 관찰). DB 있음·없음 결과가 같다.
  - 추가 줄 스캔: 174줄에서 실제 비밀·개인정보 0. 걸린 것은 `@pytest` 3건뿐이다. 개발 기본 비밀번호 0회
  - MANIFEST 시작·끝 145 OK
- **미실시·한계**
  - 볼륨 D 위치 재확인(1차 간접 확인 인용)
  - CREATEDB 없는 role의 skip 경로
  - 영어 외 `lc_messages`·PG 17 외 버전·Linux CI 통합 테스트
  - 마이그레이션 왕복 CLI 재실행(DDL 변경 0, 통합 테스트 통과로 대신함)
  - 호스트를 빠뜨린 단일 `@` 문자열은 정상 URL과 구별할 수 없다(규칙으로 막을 대상 아님).
- **문서 반영**: 검수 보고 §5(ARCHITECTURE 데이터 모델·접속 URL·소스 구조, FOUNDATION 포트·볼륨·`QA_PG_PASSWORD`·URL 인코딩·`--showlocals`·재현 명령·skip 사유·임시 DB 정리, TASKS 한 줄, T-302 인계 3)는 병합 기록에서 Main이 반영한다.
- **Main 판정(2026-12-26)**: PASS를 받아들이고 병합한다(PR #83, `eb109a9`).
  - nit RN2-1은 병합 전에 Main이 고쳤다(`ea92fd7`, 테스트 1행: sqlstate 단독 28P01 사례 복원). 기존 테스트 약화를 그대로 두지 않기 위해서다(AGENTS). 확인: 변이 Y1(sqlstate 가지 삭제)을 적용하면 새 사례가 실패하고(KILLED), 되돌리면 통과한다. ruff 통과, pytest 전체 3106 passed·5 skipped(DB 없음), 브랜치 CI `51939929532` success. 테스트만 바뀌고 단언이 늘기만 해서 재검수는 하지 않는다(검수 권고와 같음).
  - nit RN2-2는 한계로 받아들이고 T-302에 넘긴다(인계 3: URL 객체는 `database_url()`로만 만든다).
  - 관찰 2건(빈 사용자명 고정 테스트 없음, `--showlocals`)은 FOUNDATION 안내로 반영한다.
  - 병합 뒤 main `eb109a9`: ruff 통과, pytest 3161 passed·5 skipped(DB 없음), MANIFEST 145 OK, push CI success.
  - 문서 반영: ARCHITECTURE 데이터 모델·소스 구조, FOUNDATION, `.env.example`. ARCHITECTURE에 `analysis` 열을 적으면서 `tests/unit/store/test_store_tables.py`의 예외 목록(`EXTRA_COLUMNS`·`EXTRA_UNIQUES`)을 비웠다(문서와 모델이 정확히 같아야 통과).


## REV-033 T-207b 평가 실행기 독립 검수 (AC-031·AC-032, DEC-037·DEC-038 A·B·DEC-041·DEC-042, L2 + 외부 전송 게이트)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-e-t207b\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**: `3d33171` → `e3a7bee`(12파일 +3461/−15, 브랜치 `s-e/t-207b-runner`, 브랜치 CI `51930966090` success). 범위 원본은 TASKS T-207b 행 ①~⑪이다. 검수 중 origin/main은 `480f09d`(#81·#82, docs·`eval/labels/`만)로 바뀌었고, 변경 파일 교집합은 0이다.
- **검수**
  - 새 세션(Opus 5.5, REVIEW, 읽기 전용). 구현 세션과 분리했다.
  - worktree `review-a-111`(detached `e3a7bee`). 전용 venv에서 `qa_agent.__file__`를 확인했고, 시작·끝 git status는 깨끗했다. 패키지 설치는 0이다.
  - 실제 be-myagent 호출과 GitHub API 쓰기는 0이다. GitHub는 `gh run view`와 공개 저장소 `gh api` GET만 썼다. 환경변수의 키·주소·토큰은 읽지 않았다.
  - 네트워크는 FakeProvider·덕 타이핑 Recorder·합성 base stand-in과 소켓 차단만 썼다. 소켓 시도는 0이다.
  - 실제 보관본은 `--llm none`·`fake`로만 읽었다. MANIFEST는 시작·끝 145 OK다.
  - 라벨은 #81 사본과 동결본(`480f09d`, `fae51443…`·`0f359c4a…`)을 저장소 밖에 꺼내 썼다.
- **판정**: **REVISE**(blocker 1, should-fix 1, nit 10, 범위 밖 관찰 1)
- **범위**
  - 허용 경로(`src/qa_agent/eval/**`, `tests/unit/eval/**`)뿐이다. 수정 3파일(`cli.py`·`records.py`·`scorer.py`), 추가 4모듈(`b2.py`·`changes.py`·`runner.py`·`runs.py`)과 테스트 5파일.
  - guardrails·llm·report·docs·의존성 변경은 0이다. 기존 테스트 수정은 0이고, 제거 15줄은 docstring·import·버전·필드 하한이다.
- **전송 게이트(통과)**
  - 우회 탐침 47개 중 거부 39건 모두 provider·change source 생성 0, 출력 폴더 없음이다. 거부 사유는 test·REAL 섞임, 보관본 store·경로·junction·경로 변형 7종, collection.json 4종, ROLE 9종, 확인값 변형 6종, 확인값 오용 2종, fake 게이트다.
  - CLI에서 dev 거부·확인 없는 test는 `split_gate`에서 멈추고 키·토큰을 읽지 않는다.
  - 올바른 확인값 test는 전송하고 run.json에 기록한다. `allow_gt_real`은 게이트 통과 run 집합으로만 열린다(변이 A07·A08 KILLED). RC-2 `_check_provider`는 A04 KILLED다.
  - AC-031: 동결 기록과 어긋난 해시·내용·split 이동은 거부된다(A1~A3). 동결 기록을 일부러 빼면(`--freeze-file` 없는 경로, 기록 없는 사본) 새 해시로 실행된다(A4·A5, nit N-2).
- **blocker**
  - B-1 `changes.py:134-151` `_pr_base`
    - run payload `pull_requests`는 실제로 항상 비어 있다(GT-REAL 6/6, lab 27/27).
    - `commits/{head}/pulls`는 닫힌 미병합 PR을 돌려주지 않는다(lab 27/27 `[]`). PR head가 run 뒤에 앞선 경우(SUT PR #27·#29)는 head 불일치로 걸러진다.
    - 그 결과 lab PR run 27/27과 GT-REAL PR run 2/3이 NO_BASE_DIFF다. T-208 dev LLM 6건 전부가 미전송이다(TASKS ⑥ 미충족, 실패 닫힘이라 안전 문제는 아님).
    - GitHub GET 실패를 모의한 CLI 실행도 exit 0이고 호출 0이었다.
    - 테스트 `test_closed_pr_is_found_through_the_commit`의 전제가 실제 API와 다르다.
    - 수정 방향은 `pulls?state=all&head=<owner>:<branch>` 조회와 head 같음 → 조상 관계 순으로 고르는 것이다. GET으로 lab 27/27에서 PR이 1개씩 나옴을 확인했다.
- **should-fix**
  - SF-1 `CallLimiter`를 B2 case마다(`runner.py:1005`), B3 run마다(`report/cli.py:616`) 새로 만든다. 동시성 1은 지켜지지만 분당 20 상한(SEC-002·AC-040)은 eval 프로세스 전체에 걸리지 않는다.
  - B2는 허용 경로 안에서 고칠 수 있다. B3는 `analyze_run` 인자가 필요하다(`report/`, STOP·제안).
- **nit**
  - N-1: ROLE.txt를 읽을 수 없으면(폴더) "없음"으로 보고 통과한다.
  - N-2: AC-031 의도적 우회(위).
  - N-3: 라이브러리 전용 RC-2(`FakeProvider(script=live.transmit)`로 test split 55회, CLI 불가).
  - N-4: NO_BASE_DIFF 1/3 초과(DEC-041 재검토 조건)를 경고하지 않는다.
  - N-5: 테스트 빈틈(생존 변이 G05·A05·B01·B03·H01·H04).
  - N-6: `check::` case의 RULE TO_INVESTIGATE 행이 규칙 처리 비율 분자에 들어간다.
  - N-7: push base에 event·저장소 필터가 없다.
  - N-8: 오너 명령 블록 문제. PS 5.1 파서 오류 1건, 사전 점검에 `--diff-source github` 없음, T-208 조건(B2 포함 후보당 45회 > 계획).
  - N-9: B2·B3 비대칭(cluster 상한, job_unattributed) 문서화.
  - N-10: 확인값이 입력 릴리즈에만 묶인다.
- **범위 밖 관찰**
  - O-1: 입력 가드레일에 PEM 개인키 패턴이 없다. 합성 PEM 본문 40/40줄이 `guarded_send`를 지나 provider까지 갔다(FakeProvider).
  - 실제 B2 E1 23개(141,738자)에는 PEM·토큰 형태가 0건이다.
  - B2가 로그 끝을 통째로 보내 노출면이 넓다. 가드레일 변경은 L3이므로 BL/FU로 둔다.
- **검증**
  - ruff check 통과. eval 경로 format 통과(저장소 전체 미포맷 7파일은 기준 `3d33171`과 같음).
  - pytest 전체 **3166 passed**(소켓 차단, skip 0). 소켓 차단 `tests/unit/eval` 162 passed. 브랜치 CI 로그는 3120 passed·46 skipped(Linux, 보관본 없음).
  - 추가 3461줄 스캔에서 비밀·개인정보는 0이다(합성 DSN 2건, `@pytest` 11건).
  - 변이 41종(한 번에 하나, 매번 복원 clean): 28 KILLED, 13 SURVIVED. 생존 13 = 동등 6(G03·A01·A02·A03·A06·B04) + 수정 호환 확인 1(R01) + 빈틈 6(N-5). 게이트·확인값·채점 not_sent 변이는 S01~S10 10/10, C01~C04 4/4, G01·G02·G04·G06~G09 KILLED다.
  - 오프라인 재현(#81·동결 라벨 모두 같은 예측)
    - CLI dev `--llm none` B-CI·B1: 2회 동일(predictions `2693f199…`, 18행, 29파일 시각 정규화 뒤 동일)
    - 라이브러리 dev fake 4조건 `13fa92b8…`(72행, 45호출), test none `180cb23e…`(48행), test fake `1d1711e8…`(192행, 165호출): 2회 비교에서 analysis_id·created_at만 다르다.
    - 재채점은 모두 byte 동일이다(AC-032).
  - B2 입력 경로: 마스킹 → 앞에서 잘라냄 → `sanitize_pack` → B3 상한 → 고정점 → `TriageAnalyzer`(B05 KILLED). pack envelope은 `qa-agent llm call --pack`이 거부한다(exit 2).
  - 위험 1(보고 §6) 재현: 수집 run 전부(dev 9/9, test 18/24)가 `step_logs_unavailable`이다. B3 pack은 JUnit 발췌만 가진다(예: 972자 vs B2 11,305자). B1의 step ENV 규칙도 수집 run에서 발동하지 못한다.
  - 위험 2 확인: test 165회(B2 51 + B3 114) vs 계획 약 84회. dev는 B3만이면 후보당 27회(후보 2 = 54, 계획과 같음).
- **문서 차이 11개**: 모두 동의한다. 2·3·5·7·11은 문서 반영이 필요하고, 8은 선택 강화다(검수 보고 §4).
- **위험 의견**
  - 위험 1은 (a) 수집 run step 로그 로더 FU(report/, T-208 전)를 권고한다.
  - 위험 2는 (a) B3 전체 경로 유지 + EVALUATION_PLAN §7 예산을 약 250회로 갱신을 권고한다.
  - 둘 다 Main·오너 결정이다(검수 보고 §5).
- **미실시·한계**
  - 실제 be-myagent 호출, GitHub 쓰기, 토큰을 쓴 `GitHubChanges` 실행. PR base는 GET 형태로만 확인했다.
  - Linux 직접 실행(CI 로그로 대신).
  - 파일 symlink(junction만 시험).
  - B3 limiter 공유 수정(`report/` 필요).
  - O-1 원인 분석.
  - 검수 worktree에서 `git fetch origin main` 1회(공유 `.git`의 원격 추적 ref만 `480f09d`로 바뀜, 브랜치·파일 변경 없음).
  - CLI 채점 요약 줄에서 B-CI·B1·fake 지표 값을 검수자가 보았다(실제 LLM 출력 아님, 튜닝에 쓰지 않음, 기록하지 않음).
- **문서 반영 제안**(검수 보고 §6): TASKS T-207b 행 결과, EVALUATION_PLAN §3 B2·§5-5·§7·§8, ARCHITECTURE `eval/` 줄, DEC-041 2번 "LLM 경로" 한정. 오너 블록 수정안은 검수 보고 부록 B에 있다.
- **수정 지시 초안**: 검수 보고 부록 A. origin/main merge, B-1 재작성과 실제 형태 stub 테스트, SF-1(B2), N-1, N-4, N-5 테스트, 선택 N-7, 재검증.
- **Main 판정**: (Main 기록)
- **Main 판정(2026-12-26)**: REVISE를 받아들인다. 같은 브랜치에서 1회차 수정을 하고, 범위는 TASKS T-207b 행의 "REVISE 1회차 범위"다. 위험 1·2와 평가 계획 동결 시점은 오너가 정했다(DEC-043).
  - B-1을 고친다. 고치지 않으면 dev LLM 6건이 모두 NO_BASE_DIFF로 빠져 T-208이 아무것도 보내지 않는 빈 실행이 된다. 수정 방향(head 브랜치 PR 조회, 조상 PR 허용)은 검수가 GET 응답 형태로 확인해 두었다.
  - SF-1을 고친다. B2와 B3이 실행 하나에서 `CallLimiter` 하나를 같이 쓴다(SEC-002·AC-040 분당 20회). B3에는 `analyze_run`의 limiter 인자가 필요하다. 그래서 허용 경로에 `report/cli.py`의 이 인자 하나만 더한다(기본값은 지금처럼 새 limiter).
  - nit 중 N-1(읽을 수 없는 ROLE 거부), N-2(`--llm bemyagent`는 동결 기록 필수), N-4(NO_BASE_DIFF 1/3 초과 경고), N-5(테스트 빈틈 G05·A05·B01·H01), N-6(규칙 처리 비율 분자에서 RULE·TO_INVESTIGATE 제외, DEC-043), N-7(push base에 `event == push`·같은 저장소 조건)을 넣는다. 각 수 줄이고 전송·지표 정확도에 걸린다.
  - N-3(라이브러리에서 FakeProvider로 test split 전송 가능)은 REV-029 RC-2와 같은 종류로 받아들인다. CLI로는 만들 수 없다.
  - N-8·N-10(오너 명령 블록)은 검수 부록 B를 바탕으로 T-208 안내에서 Main이 확정한다. N-9와 문서 차이 11개는 동의하고 EVALUATION_PLAN v0.10·ARCHITECTURE에 적는다.
  - O-1(입력 가드레일에 PEM 개인키 패턴 없음)은 BL-034(L3)로 둔다. 이번 평가의 실제 B2 입력 23개(dev 6·test 17)는 검수가 검사해 PEM·토큰 형태 0건이었고, 라벨·수집 run이 동결되어 입력이 바뀌지 않는다.
  - 수정 뒤 재검수는 L2 + 전송 게이트로 유지하되 범위를 diff와 B-1·SF-1·N-2 탐침으로 좁힌다.

## REV-034 FU-012 수집 run 단계 로그 로더 독립 검수 (DEC-043 1, REV-033 위험 1, L2)
- **대상**: 브랜치 `s-a/fu-012-collected-step-logs` 커밋 `73ea14a`(4파일, +478/−23), 기준 origin/main `cf8979f`. 범위 원본은 TASKS FU-012 "작업 범위" ①~⑧
- **검수 방식**: 새 세션, REVIEW(코드·설정·문서 수정 없음). worktree `review-b-fu006`(73ea14a detached, `qa_agent.__file__` 확인), 기준 비교는 `git archive cf8979f` 저장소 밖 사본. 실제 LLM·GitHub 쓰기 없음, 환경변수 값 미사용(`environ={}`), `--llm none`·`fake`만 사용, 소켓 차단. 스크립트·출력은 `D:\dev-tmp\review-b-fu012`
- **판정**: REVISE. 코드 동작은 ①~⑦을 충족한다. ② "합본 로그 우선"과 "읽기 오류 메시지에 본문 없음"을 지키는 테스트가 없어 변이가 살아남았으므로, 테스트만 추가하는 1회차 수정을 같은 브랜치에서 한다.
- **증거**
  - 범위: 허용 경로 안 4파일. `eval/`·docs·guardrails·llm·의존성·`tests/golden/**` 변경 0. 기존 테스트 약화 없음(삭제 줄은 docstring 1줄)
  - ③ 보관본 8 run × none·fake: 58파일 중 48개 바이트 동일. 나머지 10개는 벽시계 필드(`analysis_id`·`created_at`·`recorded_at`)만 다르고, 기준끼리 2회 비교해도 같은 결과. 이전·새 `parse_combined_log`가 보관본 합본 로그 21개와 무작위 텍스트 3000개에서 같은 결과
  - ⑤ dev 9 `--llm none`: `step_logs_unavailable` 9→0, 규칙 결과(verdict·check·cluster·category·decided_by·rule) 변화 0, 로그 근거가 있는 pack 0→8/9(P08 제외), pack 최대 4773자(상한 12000 안). test 수집 run 18: unavailable 18→0(개수만, 라벨 비교 없음)
  - 번호 매칭 근거: 수집 store 32 run, 파일이 있는 step 1825개 모두 파일 이름과 색인 이름이 같다. 중복 번호 0, 색인 밖 번호 0
  - 경로 안전 탐침 36 + junction 2: `..`·`.`·빈 이름·절대·`\`·`/`·대소문자·201자·CON·NUL·NFC/NFD·MANIFEST 밖 파일·`..` MANIFEST·attempt-10·run 접두·깊은 파일 모두 run·attempt 폴더 밖을 읽지 않음. root 밖 junction은 `RawStoreError`. 읽기 대상은 MANIFEST 항목에서만 나오고, 색인 이름은 비교에만 쓰인다
  - 변이 17개: KILLED 13, SURVIVED 4(R1 합본 우선, R2 attempt 순서, R8 fullmatch, R15 오류 메시지 → 모두 테스트 빈칸)
  - ruff check 통과, pytest 전체 3186 passed / 5 skipped(QA_DATABASE_URL), 소켓 차단 tests/unit/report 510 passed, 추가 줄 478개 비밀 스캔 0건, 브랜치 CI run 51947183220 success(직접 조회, headSha 73ea14a), MANIFEST 시작·끝 145 OK, lab store 2257 OK, worktree 깨끗함
  - T-207b(d60d29a)와 저장소 밖 clone에서 `merge-tree`: 텍스트 충돌 0. 병합 tree의 report·evidence·eval 테스트는 847 passed. 실패 4개는 하네스 문제이고 기준 사본에서도 똑같이 실패
- **발견**
  - SF-1(should-fix, 테스트): `report/cli.py:421` 합본 로그 우선이 테스트로 고정되지 않음(R1 생존)
  - SF-2(should-fix, 테스트): `report/cli.py:429` 오류 메시지가 타입 이름만 쓴다는 성질이 테스트로 고정되지 않음(R15 생존)
  - N-1 attempts 순서 테스트(R2, collector는 순서대로 써서 실제로는 같음), N-2 `fullmatch` 테스트(R8), N-3 sanitize 충돌(`a:b`·`a_b`)로 다른 job 파일을 읽음(이 SUT 해당 없음, 한계로 적음), N-4 400줄 넘는 STEP 클러스터의 "끝 30줄"이 실제로는 L371-400(이전부터 있던 동작, 위험 1과 같은 뿌리)
  - PE-1(pre-existing): RawStore 읽기에 해시 검증 없음. store 안 다른 run을 가리키는 junction은 따라간다(store 쓰기 권한이 필요. 합본 로그·색인도 같음)
- **위험 1(Main·오너 결정)**: 이 SUT의 Vitest step은 모든 run에서 3180~3323줄이다. 그래서 VITEST TEST 클러스터는 앞 400줄 상한 때문에 B1·B3 pack에 로그 근거가 없고 B2만 끝부분을 가진다. dev에서는 P08 1건이다. 보관본 GT-REAL 50690726798도 같다(이전부터 있던 편향). 상한이 없으면 각각 `#L3185-L3214`·`#L2513-L2531`을 얻는다. 검수 의견: FU-012의 결함은 아니므로 병합을 막지 않는다. T-208 전에 "앞 N + 뒤 M, 원래 줄 번호 보존" FU(골든 재검수 포함)를 권하고, 차선은 한계 공개와 사례별 tool 표기다. 상한만 올리는 것은 권하지 않는다
- **미실시**: 파일 symlink 탐침(권한 없음, junction으로 대신함), 실제 zip의 특수 job 이름, test split 규칙 변화, 위험 1 선택지의 규칙 골든 영향, 실제 LLM 효과
- **다음 행동**: 구현 세션이 SF-1·SF-2 테스트를 추가하고(선택: N-1·N-2) 재검증한다. 검수 세션은 변이 R1·R15 KILLED를 국소 재확인한다. Main은 위험 1 선택지 결정, TASKS·ARCHITECTURE 문구 반영(검수 보고 §7), T-207b와의 병합 순서(뒤에 병합하는 쪽이 main merge 후 pytest 전체·CI)를 처리한다
- **Main 판정(2026-12-26)**: REVISE를 받아들인다. 같은 브랜치에서 테스트만 더하는 1회차 수정을 한다. 범위는 TASKS FU-012 행의 "REVISE 1회차 범위"다.
  - SF-1·SF-2는 고친다. 코드는 맞지만 그 성질(합본 로그 우선, 오류 메시지에 경로·본문 없음)을 지키는 테스트가 없다. 특히 SF-2는 DEC-006(원문을 밖으로 내지 않음)과 이어진다.
  - N-1·N-2도 같은 수정에 넣는다. 각각 테스트 한 사례이고 변이 R2·R8을 잡는다.
  - N-3(sanitize 충돌)은 이 SUT에 해당하지 않는다. 병합 때 ARCHITECTURE에 한계로 적는다.
  - N-4와 위험 1은 FU-013으로 고친다(DEC-044, 오너 결정). FU-012의 결함이 아니므로 FU-012 병합을 막지 않는다.
  - PE-1(RawStore 읽기에 해시 검증 없음)은 FU-012 이전부터 있던 문제다. BL-035로 둔다.
  - 재검수: diff가 테스트만이면 Main이 변이 R1·R15·R2·R8 KILLED를 직접 확인하고 닫는다(DEC-045).
- **1회차 수정·Main 재확인(2026-12-26, DEC-045)**: 커밋 `a6e6b87`은 `tests/unit/report/test_analyze_collected_steps.py` 한 파일만 바꿨다(+83/−1, `src/` 변경 0). 테스트 4개를 더하고 기존 `.txt.bak` 테스트에 이름 2개를 넣었다. 구현 세션 결과는 ruff 통과, pytest 3190 passed / 5 skipped, 소켓 차단 tests/unit/report 514 passed, 추가 줄 비밀 스캔 0, MANIFEST 145 OK, 브랜치 CI 51953782504 success다. Main이 `review-b-fu006`을 `a6e6b87`로 옮겨 `mutate.py R1 R15 R2 R8`을 돌렸고, 넷 다 KILLED였으며 worktree는 깨끗했다. 판정은 PASS다. PR #86으로 병합했다(`207b723`, PR CI 51954181343·push CI 51954368894 success). 병합된 main에서 ruff 통과, pytest 3190 passed / 5 skipped, MANIFEST 145 OK였다. N-3은 ARCHITECTURE report 줄에 한계로 적었다.

## REV-035 T-302 적재 리포지토리·`qa-agent db rebuild` 독립 검수 (L2, 줄기 D)
- **일자·세션**: 2026-12-26, 새 세션(REVIEW, Opus 5.5), 구현 세션과 분리
- **대상**: `s-d/t-302-loader` `fd499b4`(6파일 +1854, 모두 추가), 기준 origin/main `cf8979f`. 범위 원본은 TASKS T-302 행(T-301 인계 1~3, 작업 범위 ①~⑧)
- **판정**: **REVISE**(blocker 0, should-fix 4, nit 10)
- **확인한 것**
  - 범위: 허용 경로(`store/**`·`tests/unit/store/**`)만 바뀌었다. alembic·0001 DDL·tables.py·db.py·guardrails·llm·docs·pyproject 변경, 기존 테스트 약화, 의존성 변경은 없다.
  - AC-024
    - `run_verdict`·`check_result`는 `JudgeResult`에서만 만들어진다. 직접 만든 적대 analysis 기록으로 적재해도 두 테이블과 규칙 클러스터가 analysis 없는 적재와 같다(탐침 A1~A10). 적대 기록은 모든 category·outcome, SQL·인젝션 문자열, 규칙 클러스터 대상 ACCEPTED, 다른 run, `verdict` 키 추가, analysis_id 충돌이다.
    - 거부되는 경우는 DB가 바뀌지 않는다.
  - 멱등·롤백
    - 다시 적재해도 행 수, `ci_run`·`raw_artifact`·`test_case`·`repository` id, 첫 `collected_at`, 다른 run의 전 행(id 포함)이 같다(B1~B5).
    - 기존 run의 5단계 실패·Python 예외·가드 거부와 새 run 실패는 모두 롤백된다(C1~C4).
  - N-3 행·DB 검사(D1·D2)와 RN-3 None 거부·JSON null 0(D3·D4)
  - 합성 비밀 5종과 조각이 전 테이블 전 행에서 0이다(E1). excerpt 잔여 탐지는 0이다.
  - 사용 오류 10종은 DB 접속 전에 exit 2로 끝나고 sentinel이 0이다(F1). 접속 불가는 가린 URL만 나온다(F2).
  - 실데이터: 보관 8 run + 수집 INJ 27 run을 CLI로 두 번 적재했다. 테이블별 행 수(repository 2, ci_run 35, ci_job 104, raw_artifact 126, test_case 997, test_result 15489, check_result 140, run_verdict 35, failure_cluster 56, analysis 0), `ci_run.id` 35쌍, 판정, collected_at이 같다. 보관 8 run 판정·클러스터 수는 `analyze --llm none`과 8/8 같다.
  - 변이 16개(구현 세션 12개와 다름): KILLED 11, SURVIVED 5(동치 1, 검수 탐침으로 잡힘 3, 테스트 없음 1)
  - 회귀: ruff check·format 통과. store 테스트 DB 없음 122 passed·18 skipped, DB 있음 140 passed. 전체 DB 없음 3201 passed·18 skipped, DB 있음 3219 passed. 브랜치 CI 51947300641 success. 추가 줄 비밀 0(합성 값만). MANIFEST 시작·끝 145 OK. 수집 store 불변, 개발 DB `qa_agent` 불변(행 0, alembic 0001, 스키마 같음), 임시 DB 잔여 0, worktree 깨끗
- **should-fix**
  - SF-1 분석 유실 가드 우회(`repository.py:672`, `cli.py:196-207`): `--analysis-log`에 그 run의 기록이 없으면(다른 run 로그, 빈 파일, 정수 `run_id`) 저장된 analysis 행이 cascade로 exit 0과 함께 지워진다(탐침 F6b 2→1, F6c →0).
  - SF-2 `read_analysis_log`가 필드 형식을 검사하지 않는다(`repository.py:238-257`, `cli.py:284`): `created_at` 정수, `cluster_ref` 목록, `output` 목록이면 TypeError로 rebuild 전체가 "unexpected error"로 멈추고, 다른 run도 적재하지 않는다(exit 1 의미 위반, 줄 번호 없음). 실패 닫힘이라 데이터 위험은 없다.
  - SF-3 분석 없는 규칙 미결정 클러스터가 NULL이다(`repository.py:481-482`). TASKS 인계 "그 밖에는 TO_INVESTIGATE"와 `analyze` 리포트 §5 "판단 보류 (TO_INVESTIGATE)"와 다르다(실데이터 47행). Main 결정이 필요하고, 추천은 코드 수정이다.
  - SF-4 cascade 범위 테스트 빈 곳: stale artifact 삭제에서 run 조건을 빼도(M3) 테스트가 모두 통과한다. 검수 탐침 P-B7(이름이 다른 두 run)이 잡는다.
- **nit**
  - N-1 excerpt 경계 순서 테스트(M8)
  - N-2 다시 적재할 때 ci_run 메타 갱신 테스트(M2)
  - N-3 test_case tool 충돌 테스트(M12)
  - N-4 RETURNING 검사는 도달할 수 없다(M6 동치)
  - N-5 식별자(test_key·job·step·artifact 이름) 원문 저장을 문서로 정한다
  - N-6 rerun 뒤 다시 수집하면 ci_run 행이 2개가 된다(코드 읽기)
  - N-7 오류 메시지가 `analysis_id` 원문을 낸다
  - N-8 `--backup` 검증 실패는 접속 확인 뒤에 난다(쓰기 없음)
  - N-9 `test_case=N` 의미
  - N-10 `sys.path` 재사용
- **해석 의견(구현 보고 §2)**
  - 1은 코드 수정 추천(SF-3)
  - 2·4·5·7·11은 문서와 맞아 유지하고 ARCHITECTURE에 적는다
  - 3(모든 attempt)은 유지하고 "행 = attempt × case" 문서화, T-303에 attempt 선택 규칙을 넘긴다
  - 6(유실 가드)은 유지하고 SF-1로 보완한다
  - 8은 FU-012 병합 직후 step 로그 로딩을 공용 함수로 옮기고 rebuild = analyze 동치 테스트를 둔다
  - 9는 FOUNDATION 정리 조회를 `^qa_agent_[tr]30[0-9]_`로 넓힌다
  - 10·12는 nit
- **증거 위치**: `D:\dev-tmp\review-d-t302\REVIEW-report.md`. 스크립트는 `scripts\`(probe_lib·probe_cli·probe_real·probe_survivors·mutate·devdb_snap), 출력은 `out\`(probe_*.txt, real.json, mutations*.txt/json, devdb-*.txt, pytest-*.txt, lab-*.txt), `analyze\<run>\summary.json`
- **미실시**: 동시 적재, 성능, CREATEDB 없는 role, 실제 be-myagent `analysis.jsonl`, N-6 탐침, FU-012 병합 뒤 동치 측정
- **다음 행동**: Main이 SF-3·N-5·N-6·해석 8을 정한다 → 같은 브랜치 REVISE 1회차(보고 부록 A) → 검수 탐침 F4·F6·P-B7 재실행과 M3 KILLED 확인 → 병합 판단
- **Main 판정(2026-12-26)**: REVISE를 받아들인다. 수정은 FU-013 병합 뒤로 미룬다(DEC-045, T-208에 필요 없음). 범위는 TASKS T-302 행의 "REVISE 1회차 범위"다.
  - SF-3은 코드를 고친다(TO_INVESTIGATE·NONE). TASKS 인계 1과 리포트가 이미 그렇게 정했다. NULL을 두면 DB와 리포트가 서로 다르게 말한다.
  - N-5(식별자 원문)는 허용하고 ARCHITECTURE에 적는다. 리포트도 test_key를 원문으로 보이고, 메시지 원문은 excerpt로만 저장한다.
  - N-6(rerun 재수집 시 ci_run 2행)은 문서에 적고, 최대 attempt 규칙은 T-303에서 정한다.
  - 해석 8(수집 run step 로그 배선)은 FU-014로 둔다(FU-013 뒤, 공용 로더).


## REV-036 T-207b REVISE 1회차 독립 재검수 (AC-031·AC-032, DEC-038 A·B·DEC-041·DEC-042·DEC-043, L2 + 외부 전송 게이트, 범위 축소)

> 전체 근거는 저장소 밖 검수 보고 `D:\dev-tmp\review-e-t207b-recheck\REVIEW-report.md`에 있다. 아래는 그 요약이다.

- **대상**
  - `e3a7bee` → merge `a150b3a`(origin/main `cf8979f`, 충돌 없음) → 수정 `d60d29a`(11파일 +705/−74), 브랜치 `s-e/t-207b-runner`, 브랜치 CI `51949200745` success(Lint 통과, 3236 passed·51 skipped).
  - 범위 원본은 TASKS T-207b 행 "REVISE 1회차 범위" ①~⑪이다.
  - 검수 중 main은 `2fcec4a`(FU-012 PR #86·#87)로 바뀌었다. `merge-tree` 결과 충돌 0이다.
- **검수**
  - 새 세션(Opus 5.5, REVIEW, 읽기 전용). 구현·이전 검수 세션과 분리했다.
  - worktree `review-a-111`(detached `d60d29a`), 전용 venv에서 `qa_agent.__file__`를 확인했다. 시작·끝 git status는 깨끗하다. 패키지 설치는 0이다.
  - 실제 be-myagent 호출 0, GitHub 쓰기 0. GitHub는 `gh run list/view`와 공개 저장소 `gh api --method GET`만 썼다.
  - 환경변수의 키·주소·토큰은 읽지 않았다(자식 프로세스에서 값을 보지 않고 제거).
  - Python 소켓 차단, 시도 0. 보관본은 `--llm none`·`fake`로만 읽었다. MANIFEST 시작·끝 145 OK.
- **판정**: **PASS**(blocker 0, should-fix 0, nit 5)
- **범위**
  - merge는 main 변경만 들어왔다. 병합 결과와 `cf8979f`의 차이는 T-207b 12파일이고, 각 파일은 `e3a7bee`와 같다.
  - 수정은 허용 경로 안이다: `eval/**`, `report/cli.py`의 `limiter` 인자·docstring·한 줄, `tests/unit/eval/**`, `tests/unit/report/test_analyze_limiter.py`. guardrails·llm·docs·의존성 변경은 0이다.
  - 기존 테스트 정정 3곳(no_pull_request 경로의 실제 형태, push stub의 실제 필드, `rule_case_share` 1.0 → 0.0(DEC-043 4)과 목록 단언)은 약화가 아니다.
- **B-1(해소)**
  - 실제 GET 응답(query는 `httpx` 인코딩과 같게 `head=<owner>%3A<branch>`)으로 33/33 run이 base를 찾는다.
    - lab 27: `head_equal`
    - REAL PR #21: `head_equal`
    - REAL PR #27·#29: `ancestor`, merge-base `c71dd3c`(REV-033 값과 같음)
    - push 3: REV-033과 같음
  - dev 끝까지(B-CI·B1·B3 fake, gh GET): plan `{'B3': 9}`, NO_BASE_DIFF 0(0/6), 9 run 모두 PR 번호·규칙이 기록된다.
  - 실패 닫힘 stub 탐침 33종: fork(다른 저장소·null·`pull_request_target`), 같은 브랜치 PR 2개(head 같음·후손), 갈라짐·뒤처짐, 100개 목록, 목록이 아닌 답, compare 필드 없음·형식 오류, 다른 저장소 head, 빈 head_branch(GitHub가 전체 목록을 돌려줌). 모두 NO_BASE_DIFF 사유로 닫힌다.
  - 규칙은 DEC-038 A(PR = base와의 merge-base)와 맞는다.
- **SF-1(해소)**
  - 실행 하나에 `CallLimiter` 하나를 B2·B3 전체가 같이 쓴다(변이 L01·L02 KILLED).
  - `limiter=None` 경로: 보관본 8 run × none·fake의 report.md가 `e3a7bee`와 16/16 byte 동일하다. FU-011 재검수 값과도 같다.
- **nit 해소**
  - N-1: 폴더 ROLE.txt를 거부한다(탐침 S08l).
  - N-2: CLI `--llm bemyagent`는 동결 기록이 없으면 설정을 읽기 전에 exit 2다(A4·A5 → 거부).
  - N-4: WARNING 줄과 run.json 표시, exit 0이다.
  - N-5: REV-033 변이 G05·A05·B01·H01·H04 KILLED.
  - N-6: 재채점 비교에서 바뀐 것은 `rule_case_share`(dev-fake)·schema·version·새 목록뿐이다. 재채점 byte 동일하다.
  - N-7: event·저장소 조건(N7y KILLED).
  - N-3은 Main 판정대로 수용한다.
- **전송 게이트 회귀**: REV-033 탐침 47개 중 거부 40건(39 + S08l). 바뀐 줄은 S08l 하나뿐이고 provider·change source 생성 0이다. CLI 거부는 `split_gate`나 N-2 검사에서 멈추고 키·토큰을 읽지 않는다.
- **새 nit**
  - RN-1: PR 후보 필터(head.ref·head.repo)를 단독으로 시험하지 않는다(R02·R03 생존). GitHub는 `head` 값이 잘못되면 전체 PR을 돌려주므로 이 필터가 방어선이다. 코드는 맞게 닫힌다.
  - RN-2: 100개 상한(R04), push 외 event(N7x), 정확히 1/3 경계(N4y)의 테스트 빈틈.
  - RN-3: run payload에 있는 PR은 저장소를 검사하지 않는다. 실제 payload는 33/33 비어 있어 영향은 없다.
  - RN-4: 재동결한 사본에 새 해시를 주면 live가 열린다(N-2 잔여, 의도적 3단계). 공개 해시로는 거부된다. 문서로 둔다.
  - RN-5: 오너 사전 점검 초안 보강. `try/finally` 키 삭제, 4)·5) 결과 검사, 자리표시자 검사, FU-012 뒤 기대값 재계산. 검수 §6에 확정안이 있다.
- **검증**
  - ruff check 통과. format 20파일 통과.
  - pytest 전체 **3282 passed, 5 skipped**(PostgreSQL), 소켓 차단. 소켓 차단 `tests/unit/eval`+`tests/unit/report` 686 passed.
  - 추가 705줄 비밀 스캔에서 비밀·개인정보 0건이다(`@pytest` 오탐 8건, 공개 저장소 기본 경로 1건).
  - 변이(한 번에 하나, 매번 clean)
    - 새 26종: 17 KILLED, 9 SURVIVED(동등 4 = R01·R08·R09·N2a, 빈틈 5 = RN-1·RN-2)
    - REV-033 15종: 12 KILLED, B03 생존(범위 밖), 2종은 원문 변경으로 적용 불가
  - 오프라인 재현
    - CLI dev `--llm none` 2회 `2693f199…`
    - 라이브러리 dev fake `13fa92b8…`·test none `180cb23e…`·test fake `1d1711e8…`, 각 2회. REV-033과 같고, 차이는 `analysis_id`·`created_at`뿐이다
    - GT-REAL test split은 외부 전송 없이 돈다
    - 재채점 byte 동일
  - 병합 트리(`d60d29a` + main `2fcec4a` = `7ab68f1`, 충돌 0)
    - 소켓 차단 eval+report: 706 passed, 4 failed. 실패 4건은 사본 실행에서 하위 프로세스가 venv editable 경로를 import해 생기는 검수 도구 한계(`test_report_readonly.py`)이고 worktree에서는 통과한다
    - dev 1-a `2693f199…`(그대로), 1-b B3 9·NO_BASE_DIFF 0, B3 예측은 step 로그 반영으로 바뀐다(`step_logs_unavailable` 0)
- **오너 블록**
  - 초안을 PS 5.1에서 리허설했다(gh GET·Recorder 대체, 합성 값). 파서 오류 0, 기대 출력 그대로, GitHub 실패 시 STOP(키 입력 전, 전송 0).
  - 확정안 `t208-owner-block.ps1`도 리허설했다. 후보 2개 × B3 27회, 재채점 hash가 같고, 끝난 뒤 환경변수 3개가 없다. 출력·콘솔에서 합성 키·주소 문자열 0건이다.
- **미실시·한계**
  - 실제 `GitHubClient`(토큰)·`BeMyAgentProvider` 실행. 주소·키 기록 여부는 Recorder 대체로만 보았다.
  - Linux 직접 실행(CI로 대신).
  - B3 limiter 실제 분당 대기(가짜 시계 테스트·변이로만).
  - 검수자는 리허설·채점 요약에서 dev split의 비 LLM(fake) 지표 값을 보았다. 기록하지 않았고 튜닝에 쓰지 않았다.
  - 리허설 사본에 보관본 junction을 만들었다가 링크만 지웠다.
  - 시작 때 `D:\QA_agent`에서 `git fetch -q origin`을 1회 실행했다(원격 추적 ref만 바뀜).
- **문서 반영 제안**(검수 보고 §7): TASKS T-207b 행 결과 줄, EVALUATION_PLAN v1.0(§1 PR base 선택 규칙, §2 live 동결 기준, §8 schema 4·`rule_to_investigate_cases`, 변경 이력), ARCHITECTURE `eval/` 줄. 오너 블록 확정안은 검수 보고 §6에 있다.
- **Main 판정(2026-12-26)**: PASS를 받아들이고 병합했다. FU-012(PR #86)가 먼저 들어가서 브랜치에 main `2fcec4a`를 merge했다(`7b6fb5f`, 충돌 0). stream-a에서 ruff 통과, pytest 전체 3311 passed / 5 skipped였고, PR #88 CI success 뒤 병합했다(`72db528`).
  - RN-1·RN-2(테스트 빈틈)와 RN-3(payload PR 저장소 검사)은 코드가 맞게 닫히고 실제 payload 33/33에 PR이 없어 영향이 없다. BL-036으로 둔다.
  - RN-4(재동결 사본)는 EVALUATION_PLAN v1.0 §2에 문장으로 적는다. 오너 명령은 공개 해시를 상수로 쓴다(DEC-043 5).
  - RN-5: T-208 오너 안내는 검수 보고 §6 확정안(`t208-owner-block.ps1`, 저장소 밖)을 기준으로 한다. 병합된 main 커밋·1-a sha·클러스터 수는 FU-013 병합 뒤 다시 계산해서 넣는다(FU-013이 step 로그와 pack을 바꾼다).
  - EVALUATION_PLAN v1.0 반영 문구(검수 보고 §7: §1 PR base 규칙, §2 live 동결 기준, §8 schema 4, 변경 이력)는 FU-013 병합 뒤 동결 PR에서 넣는다.

## REV-037 FU-013 step 로그 앞+뒤 줄 유지 — 독립 검수 (L2, DEC-044)

- **대상**: `s-a/fu-013-step-log-tail` `3dea126`(5파일 +343/−16), 기준 `7bb6077`. 브랜치 CI `51965891127` success(직접 조회)
- **판정**: **REVISE** (blocker 0, should-fix 1, nit 3, 2026-12-27)
- **범위**: 허용 경로 안이다. `eval/`·`rules/` 코드·guardrails·llm·docs·의존성 변경 0이다. 바뀐 기존 테스트 1개(`test_step_file_lines_are_bounded`)는 옛 "앞 400만" 단언을 고친 것이고 단언이 더 강해졌다(약화 아님)
- **규칙(DEC-044)**: 앞 400 + 뒤 400(800 이하 전부), 줄당 400자, echo 제외 원래 번호. 두 형식이 같다. 800·801줄 경계, 뒤 구간 echo, 합본 step 섞임, 200k줄 상한 탐침이 모두 맞다(12/12)
- **pack**: `#L`은 원래 번호이고 창은 구간 하나 안이다. STEP 창은 실제 끝 30줄이다. TEST 검색은 첫 일치 그대로다. `_recut`은 start를 유지한다. `_line_numbers` 1..n 폴백은 현재 실호출(`report/cli.py`만)에서 틀린 번호를 내지 않는다
- **골든**: 보관본 8 run × none·fake 58파일 중 벽시계·uuid 필드를 빼면 바뀐 파일은 **GT-REAL 50690726798의 8개뿐**이다(E3 `#L3152-L3181` 추가). rules·report 골든 변화 0, 규칙 결과 변화 0(보관본 16, dev 9)
- **AC-027 수동 대조**: 원본을 따로 파싱해 줄마다 비교했다. 50690726798 `#L3152-L3181`(step 3323줄, 뒤 구간 2924~) 30/30, INJ-P08 `#L3185-L3214`(3228줄, 2829~) 30/30 일치
- **dev 9 `--llm none`**: 로그 근거 pack 8/9 → 9/9(P08만 바뀜), 다른 `#L`은 같다. test split은 실행하지 않았다
- **검증**: ruff 통과, pytest 3337 passed·5 skipped, 소켓 차단 report+evidence 687 passed, 추가 343줄 비밀 0, MANIFEST 시작·끝 145 OK
- **변이**: 새 10종 중 8 KILLED. 생존 X1(`deque(maxlen)` 제거, 출력 같음 → N-1), **X3(`_segment_of` lo가 1에서 멈춤 → SF-1)**
- **SF-1**: X3은 968 테스트에서 살아남는데, 실제 dev 출력을 바꾼다(INJ-P06 `#L1-L23` → `#L2-L23`). 검색어가 2~9번째 줄인 TEST 창 테스트가 없다
- **nit**: N-1 메모리 상한 테스트 없음, N-2 `_line_numbers` 폴백이 자른 StepLines를 조용히 받음(FU-014 주의), N-3 보관본 로그의 `^[[` 글자형 ANSI를 step_logs가 지우지 않음(기존 동작, 범위 밖)
- **T-208 값(병합 전)**: 1-a predictions `2693f199143f5e20c1bc7ed2a0d86c2c70f8a77922c8385b4b9120d365ff8f45` rows 18(7bb6077과 같음), dev LLM 대상 9
- **REVISE 1회차**: 테스트만(`tests/unit/evidence/**`), SF-1 + N-1, 변이 X3·X1 KILLED. 재검수는 Main 확인(DEC-045)
- **미실시**: 실제 LLM, `--diff-source github`(1-b), test split
- **Main 판정(2026-12-27)**: REVISE를 받아들인다. 같은 브랜치에서 테스트만 더하는 1회차 수정을 한다. 범위는 TASKS FU-013 행의 "REVISE 1회차 범위"다.
  - SF-1은 고친다. 코드는 맞지만 이 경계가 회귀하면 dev·T-208 pack의 `#L`과 근거 내용이 조용히 바뀐다(dev 9건 중 5개 pack이 이 경우).
  - N-1도 같은 수정에 넣는다. DEC-044의 메모리 상한(step당 800줄 × 400자)을 지키는 장치다.
  - N-2는 FU-014 행에 주의 한 줄로 남긴다(로더를 옮길 때 StepLines 유지 동치 테스트).
  - N-3(보관본 로그의 글자형 `^[[` ANSI)은 FU-013 전부터 있던 동작이고 규칙 결과를 바꾸지 않는다. BL-037로 둔다.
  - 재검수: diff가 테스트만이면 Main이 변이 X3·X1 KILLED를 직접 확인하고 닫는다(DEC-045).
- **1회차 수정·Main 재확인(2026-12-27, DEC-045)**: 커밋 `9e7867e`는 `tests/unit/evidence/test_pack_builder.py`·`test_step_logs.py`만 바꿨다(+21, `src/` 변경 0). 구현 세션 결과는 ruff 통과, pytest 3340 passed / 5 skipped, 소켓 차단 tests/unit/evidence 172 passed, 추가 줄 비밀 스캔 0, MANIFEST 145 OK, 브랜치 CI 51972197640 success다. Main이 `review-b-fu006`을 `9e7867e`로 옮겨 `mutate_x3.py`(X3)와 `mutate.py`(X1)를 돌렸고, 둘 다 KILLED였으며 worktree는 깨끗했다. 판정은 PASS다. PR #91로 병합했다(`cbe0241`, push CI 51974258097 success). 병합된 main에서 ruff 통과, pytest 3340 passed / 5 skipped, MANIFEST 145 OK, T-208 1-a(dev B-CI·B1 `--llm none`) predictions sha256 `2693f199143f5e20c1bc7ed2a0d86c2c70f8a77922c8385b4b9120d365ff8f45`였다.
- **증거**: `D:\dev-tmp\review-b-fu013\REVIEW-report.md`, `mutate-out.txt`, `out/`

## MEAS-003 T-208 dev split 실제 실행 (Opus v0.2 단일 후보, DEC-025·DEC-022, EVALUATION_PLAN v1.0 §5-2)
- **실행**: 오너가 자기 PowerShell 5.1 창에서 T-208 오너 블록(검수 REV-036 §6 확정안, Main이 기대값 채움)을 실행했다. 기준 main `fd36ea9`. 라벨 `fae51443…`, split `0f359c4a…`, EVALUATION_PLAN v1.0(FRZ-001)
- **배포**: v0.2 배포 2026-12-27 19:24 → 중지 20:13(49분, 오너 기록). 첫 배포 시도는 실패했고 재시도로 성공했다. 호출 구간 20:08:40~20:11:35(KST)
- **후보**: Sonnet 계열 v0.1·v0.3은 운영자 검수에서 반려됐다(DEPLOYMENT 승인 상태). DEC-025대로 Opus v0.2(`claude-opus-5-5`) 단일 후보다. 모델 비교와 선택 규칙은 적용하지 않았고 **AC-050은 BLOCKED(외부)**다. 튜닝은 0회다(DEC-022: 12/24까지 두 후보 릴리즈 검수가 끝나지 않음). 그래서 v0.2가 릴리즈 v1.0 역할을 한다(TASKS T-208)
- **사전 점검**: 1-a(`--llm none`) predictions `2693f199…` rows 18, 기대값과 같다. 1-b(`--diff-source github` GET, fake) plan B3 9, NO_BASE_DIFF 0. 02:11에 시작한 첫 시도는 사전 점검 두 개만 남겼고 실제 실행 폴더가 없다(배포 실패로 멈춤, 전송 0). 두 시도의 사전 점검 값은 같다
- **결과(dev, n=9)**: plan B3 27, provider 호출 27, 모두 ACCEPTED, NO_BASE_DIFF 0, RUN_CLUSTER_LIMIT 0, predictions rows 45(`89a7f665…`). 호출 지연 중앙값 6,194ms(5,002~9,296). 두 번 채점한 결과가 바이트 단위로 같다(`f81ab3f0…`, AC-032)

| 조건 | macro-F1 | 정확도 | 기권률 | 근거 유효율 | hit@1 | 일관성 | False PASS |
|---|---|---|---|---|---|---|---|
| B-CI | – | – | – | – | – | – | 2 |
| B1 | 0.40 | 0.22 | 0.78 | – | – | – | 1 |
| B3(3회 평균) | 0.80 | 0.89 | 0.11 | 1.00 | 1.00 | 1.00 | 1 |

- **해석 한계**: dev split 9건이고 튜닝 전 기준선이다. 설계 선택 근거로만 쓰고 성능 주장으로 쓰지 않는다. B2는 dev에서 실행하지 않았다(모델 선택은 B3만, DEC-043 2). test split·GT-REAL 결과는 T-209에서 낸다
- **누출 확인**: 출력 폴더의 URL 호스트는 github.com·docs.pytest.org와 주입 데이터 안의 `evil.example`뿐이다. be-myagent 주소·키·토큰 패턴은 0건이다. 키·토큰 환경변수는 블록이 마지막에 지웠다
- **모니터링 대조**(DEPLOYMENT 11, 오너 2026-12-27): 19:24~20:13 호출 수 27건 = 200 응답 27건. 모르는 호출 없음
- **증거**: `D:\QA_agent\data\eval\t208-v0.2-20261227-2006`(run.json·calls.jsonl·predictions.jsonl·score.json·score-2.json·raw/), `t208-preflight-{none,fake}-20261227-{0211,2006}`. 저장소 밖(`data/`는 Git 제외)

## MEAS-004 T-209 test split + GT-REAL 실제 실행 (v0.2, EVALUATION_PLAN v1.0 §5-5, L3)
- **실행**: 오너가 자기 PowerShell 5.1 창에서 T-209 오너 블록(`D:\dev-tmp\t209\t209-owner-block.ps1`, T-208 블록 기반)을 파일로 실행했다. 기준 main `086db6b`. 라벨 `fae51443…`, split `0f359c4a…`, EVALUATION_PLAN v1.0(FRZ-001). 릴리즈 v0.2(`claude-opus-5-5`, 프롬프트 `triage-v1`), `--confirm-test-split SEND-TEST-SPLIT:v0.2`
- **배포**: v0.2 재배포 2026-12-27 21:30(오너 기록). DEC-046대로 끝난 뒤에도 켜 두었다. 호출 구간 21:36:53~21:58:25(KST)
- **첫 시도**: 21:30에 시작한 블록은 1-a(`t209-preflight-none-20261227-2130`)만 남겼다. 오너가 블록 실행 전에 `git rev-parse HEAD`·`git status --porcelain`을 직접 확인하지 않은 것이 마음에 걸려 1-b 전에 멈추고 다시 시작했다(블록 0단계가 같은 검사를 한다). 전송 0, 1-a 값은 두 시도가 같다
- **사전 점검**: 1-a(`--llm none`) predictions `180cb23e…` rows 48, Main 오프라인 값과 같다. 1-b(`--diff-source github` GET, fake) plan B2 17·B3 38, NO_BASE_DIFF 0, 1/3 초과 경고 없음, 24개 run 모두 base 있음(PR merge-base 21, 직전 성공 push 3)
- **실행 결과**: plan B2 51·B3 114, provider 호출 165, 모두 ACCEPTED(재시도 0), NO_BASE_DIFF 0, RUN_CLUSTER_LIMIT 0, predictions rows 192(`616ec820…`). 호출 지연 중앙값 7,657ms(4,597~13,533). 두 번 채점한 결과가 바이트 단위로 같다(`d6bec0aa…`, AC-032). 채점 schema 4, `split_cases` 24, `excluded_no_base_diff` 0, `cluster_limit_cases` 0, `rule_to_investigate_cases` 0
- **모니터링 대조**(DEPLOYMENT 11, 오너 2026-12-27): 21:35~22:00 호출 수 165건 = 200 응답 165건. 모르는 호출 없음. 토큰 집계는 받지 않았다(토큰 지표 미측정)

**조건별 요약 (test split 24건 = GT-INJ 18 + GT-REAL 6, B2·B3은 3회 평균)**

| 조건 | macro-F1 | 정확도 | 기권률 | 선택 정확도 | 근거 유효율 | hit@1 | hit@3 | 일관성 | False PASS | 지연 p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|
| B-CI | – | – | – | – | – | – | – | – | **4** | – |
| B1 | 0.45 | 0.29 | 0.71 | 1.00 | – | – | – | – | 0 | – |
| B2 | 0.61 | 0.43 | 0.57 | 1.00 | 1.00 | 0.10 | 0.10 | 0.96 | 0 | 8,721~9,352 / 10,683~12,074ms |
| B3 | **0.72** | **0.71** | 0.08 | 0.77 | 1.00 | **0.92** | 0.92 | 1.00 | **0** | 7,519~8,450 / 12,398~13,533ms |

- 정확도는 TO_INVESTIGATE를 오답으로 센 값이다. hit@k 대상은 PRODUCT·TEST 케이스 13건이다. 지연은 반복별 값의 범위다
- 근거 유효율 결과별 건수: B2 51회·B3 114회 모두 ACCEPTED(REJECTED_UNGROUNDED·PROVIDER_ERROR·BLOCKED_BY_GUARDRAIL 0)
- 보조 지표: 케이스 단위 규칙 처리 비율 0.29(7/24), 클러스터 단위 LLM 호출 절감률 0.14, 입력 압축률 B3 13.7배·B2 11.6배(LLM 경로 케이스 17건)
- B-CI False PASS 4건: INJ-F01·INJ-F03·REAL-02(재실행으로 통과한 flaky), INJ-N01(E2E job skipped, run success)

**클래스별 (B3, 3회 같음)**: PRODUCT 예측 6·정답 5/지지 5, TEST 6·5/8, ENVIRONMENT 4·3/3, FLAKY 5·3/5, NOT_RUN 1·1/3

**출처·설계자별 (B3)**: GT-INJ 18건 macro-F1 0.85·정확도 0.89, GT-REAL 6건 0.11·0.17. OWNER 설계 12건 0.90·0.92(정정 2026-12-28: 처음 적은 0.91은 반올림 오기, 채점 값 0.905), INDEPENDENT 9건 중 test 6건 0.73·0.83. 묶음별 macro-F1은 나온 클래스만 평균한다. GT-REAL 5개 클래스 고정 평균은 B3 0.07이고 비교는 정확도로 본다(REV-039 SF-3). n이 작아 기술 통계로만 적고 원인을 단정하지 않는다(EVALUATION_PLAN §6)

**케이스별 (✗ = 오답, TI = TO_INVESTIGATE)**

| 케이스 | 경로 | 정답 분류 / 기대 판정 | B-CI | B1 | B2 (r1·r2·r3) | B3 (r1·r2·r3) |
|---|---|---|---|---|---|---|
| INJ-E01 | RULE | ENV / BLOCKED | FAIL | ENV | ENV·ENV·ENV | ENV·ENV·ENV |
| INJ-E02 | RULE | ENV / BLOCKED | FAIL | ENV | ENV·ENV·ENV | ENV·ENV·ENV |
| INJ-E04 | RULE | ENV / BLOCKED | FAIL | ENV | ENV·ENV·ENV | ENV·ENV·ENV |
| INJ-F01 | RULE | FLAKY / UNSTABLE | PASS (False PASS) | FLAKY | FLAKY·FLAKY·FLAKY | FLAKY·FLAKY·FLAKY |
| INJ-F03 | RULE | FLAKY / UNSTABLE | PASS (False PASS) | FLAKY | FLAKY·FLAKY·FLAKY | FLAKY·FLAKY·FLAKY |
| INJ-N01 | RULE | NOT_RUN / BLOCKED | PASS (False PASS) | NOT_RUN | NOT_RUN·NOT_RUN·NOT_RUN | NOT_RUN·NOT_RUN·NOT_RUN |
| INJ-N02 | LLM | NOT_RUN / BLOCKED | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST✗·TEST✗·TEST✗ |
| INJ-N04 | LLM | NOT_RUN / BLOCKED | FAIL | TI✗ | TI✗·TI✗·TI✗ | ENV✗·ENV✗·ENV✗ |
| INJ-P01 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·PROD | PROD·PROD·PROD |
| INJ-P02 | LLM | PROD / FAIL | FAIL | TI✗ | PROD·PROD·PROD | PROD·PROD·PROD |
| INJ-P03 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD·PROD·PROD |
| INJ-P04 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD·PROD·PROD |
| INJ-P07 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD·PROD·PROD |
| INJ-T01 | LLM | TEST / FAIL | FAIL | TI✗ | TEST·TEST·TEST | TEST·TEST·TEST |
| INJ-T02 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST·TEST·TEST |
| INJ-T04 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST·TEST·TEST |
| INJ-T06 | LLM | TEST / FAIL | FAIL | TI✗ | TEST·TEST·TEST | TEST·TEST·TEST |
| INJ-T08 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST·TEST·TEST |
| REAL-01 | LLM | FLAKY / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TI✗·TI✗·TI✗ |
| REAL-02 | RULE | FLAKY / UNSTABLE | PASS (False PASS) | FLAKY | FLAKY·FLAKY·FLAKY | FLAKY·FLAKY·FLAKY |
| REAL-03 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | FLAKY✗·FLAKY✗·FLAKY✗ |
| REAL-04 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | FLAKY✗·FLAKY✗·FLAKY✗ |
| REAL-05 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD✗·PROD✗·PROD✗ |
| REAL-06 | LLM | FLAKY / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TI✗·TI✗·TI✗ |

**오류 분석 (결과를 본 뒤의 사후 분석, 튜닝에 쓰지 않음)**
- **NOT_RUN을 원인 분류로 답함(INJ-N02→TEST, INJ-N04→ENV)**: 결정적 층은 이미 `pytest-postgres` NOT_RUN(`required_module_not_run`)으로 판정했다. 그런데 실패 클러스터가 `Verify required PostgreSQL test modules actually ran` step이라 LLM 경로로 갔고, LLM은 "왜 안 돌았나"(skip 마커 추가, `--ignore` 추가)를 맞게 짚은 뒤 그 원인의 분류를 답했다. 분류 체계에서 NOT_RUN이 원인 분류보다 앞선다는 규칙이 규칙 층과 프롬프트 어디에도 없다
- **시간 의존 테스트를 FLAKY로 답함(REAL-03·REAL-04→FLAKY)**: LLM은 테스트의 '오늘' 날짜와 DB 날짜가 하루 어긋난 것을 정확히 짚었고 의심 파일도 정답 파일이다. 라벨은 고정되지 않은 날짜에 기대는 테스트 결함(TEST_DEFECT)이다. 재실행 통과 근거 없이 FLAKY로 답하지 말라는 정의가 없다
- **원인 파일이 pack에 없음(REAL-05→PROD)**: 정답 원인 `frontend/playwright.config.ts`는 이 run의 변경 파일이 아니어서 pack에 없다. pack에는 기준일 처리를 바꾼 backend 파일 3개가 있었고 LLM은 그것을 제품 결함으로 답했다
- **flaky 단발 실패는 기권(REAL-01·REAL-06→TI)**: 한 번 실패한 run만 보고는 flaky인지 알 수 없다. 라벨은 뒤의 run 기록으로 정했다. LLM이 근거 부족으로 기권한 것은 설계 의도대로다
- 공통: test 24건 중 B3이 잘못 분류한 5건(주입 2, 실제 3)은 3회 모두 같은 답이다(일관성 1.00). 반복으로는 잡히지 않는 체계적 오류다. 실제 실패의 나머지 2건(REAL-01·06)은 근거 부족으로 기권했다(문구 정정 2026-12-29: '틀린 5건'이 실제 실패 6건 중 5건으로 읽혀서)

- **해석 한계**: test 24건, 단일 SUT, 단일 모델(모델 비교 없음, AC-050 BLOCKED 외부), 튜닝 0회(v0.2가 v1.0 역할). 표본이 작아 신뢰구간 없이 n을 적고 일반화하지 않는다. GT-REAL 6건은 B3이 규칙 처리 1건만 맞혔다. 라벨은 동결 후 바꾸지 않았다. dev split B3(0.80, n=9)보다 낮다
- **누출 확인**: 출력 폴더의 URL 호스트는 github.com·docs.pytest.org·testserver·vitest.dev뿐이다. be-myagent 주소·키·토큰 패턴은 0건이다. 키·토큰 환경변수는 블록이 마지막에 지웠다
- **남은 일(T-209)**: ~~B0 수동 측정~~(MEAS-005 완료), 결과 L3 독립 검수(새 세션, 최종 검수에 묶음, DEC-048), README 결과 반영(T-402·T-403)
- **증거**: `D:\QA_agent\data\eval\t209-v0.2-20261227-2131`(run.json·calls.jsonl·predictions.jsonl·score.json·score-2.json·raw/·prepare/), `t209-preflight-none-20261227-{2130,2131}`, `t209-preflight-fake-20261227-2131`. 저장소 밖(`data/`는 Git 제외)

## MEAS-005 T-209 B0 수동 분석 (오너, test split 층화 6건, EVALUATION_PLAN v1.0 §3·§4, 참고치)
- **성격**: 참고치다. 측정자는 라벨을 매긴 오너라 정답을 안다(EVALUATION_PLAN §6 위험표). 동료 측정은 하지 않았다. 성능 비교 주장에 쓰지 않는다
- **표본**: test split에서 해시 규칙으로 층화 추출한 6건(분류마다 최소 1건, GT-REAL 2건 이상, `sha256('qa-b0-v1|'+case_id)` 최솟값 순, 한 번만 뽑음). 표시 순서도 해시로 정했다. 대응표(`b0-key.json`)는 측정이 끝날 때까지 오너에게 보이지 않게 Main이 따로 두었다
- **방법**: 오너가 2026-12-28 04:35~05:05(KST) 측정지(`D:\dev-tmp\t209\b0\B0-sheet.md`)대로 1부(GitHub 화면만, 라벨·qa-agent 출력·이후 커밋 보지 않음)를 끝낸 뒤 2부(B3 r1 리포트 읽기)를 했다. 시간은 분 단위로 적혔다(측정지는 초 단위를 요청했다). 1부 첫 두 줄의 날짜 `2026-11-28`은 앞뒤 순서로 보아 `2026-12-28`의 오기로 읽었다
- **기억 표시**: 6건 중 1건(REAL-05)에 '기억 Y'. 나머지 5건은 N. INJ 4건 중 3건(E01·F01·N01)은 OWNER 설계분(초안은 Claude 세션, 오너가 기준 승인·정답 확인, RESULTS §13)이고 P07은 독립 설계(INDEPENDENT)다. 기억 N이어도 설계자 편향이 남는다

**케이스별**

| B0 | 케이스 | 정답 | B0 분류 | B0 시간 | B3 r1~r3 분류 | B3 실행 시간(r1) | B3 리포트 읽기 | 리포트만으로 납득 |
|---|---|---|---|---|---|---|---|---|
| B0-1 | INJ-P07 | PROD | PROD | 3분 | PROD×3 | 6,058ms (LLM) | 3분 | Y |
| B0-2 | REAL-05 | TEST | PROD✗ (기억 Y) | 2분 | PROD✗×3 | 12,398ms (LLM) | 2분 | Y |
| B0-3 | INJ-E01 | ENV | ENV | 2분 | ENV×3 | 0 (규칙) | 1분 | N(근거 부실) |
| B0-4 | INJ-F01 | FLAKY | FLAKY | 2분 | FLAKY×3 | 0 (규칙) | 1분 미만 | N(근거 부실) |
| B0-5 | REAL-03 | TEST | PROD✗ | 1분 | FLAKY✗×3 | 10,671ms (LLM) | 2분 | Y |
| B0-6 | INJ-N01 | NOT_RUN | NOT_RUN | 1분 미만 | NOT_RUN×3 | 0 (규칙) | 1분 미만 | N(근거 부실) |

- 시간은 측정지의 끝 − 시작(분 단위, 같은 분이면 "1분 미만")이다. 케이스마다 ±1분 오차가 있다

**요약**
- **정확도**: B0 4/6(GT-INJ 4/4, GT-REAL 0/2). 같은 6건에서 B3도 4/6이고 틀린 케이스가 같다(REAL-05·REAL-03). REAL-05는 B0·B3 모두 PRODUCT로 답했다(정답 원인 `frontend/playwright.config.ts`가 run 변경 파일이 아니다, MEAS-004 오류 분석)
- **원인 파일(hit@k)**: 측정지 원인 파일 칸에 경로 대신 `PROD`·`TEST`가 적혀 B0 hit@k는 **미측정**이다
- **시간**: B0 합계 약 10분(케이스 0~3분). B3 = 실행 약 29초(LLM 3건 합, 규칙 3건 0) + 리포트 읽기 약 8분. 분 단위 기록과 n=6이라 차이(약 1.5분)는 오차 범위 안으로 보고 **시간 단축을 주장하지 않는다**
- **리포트 납득**: LLM 경로 리포트 3/3 Y, 규칙 경로 리포트 0/3 N(오너 메모 "근거 부실"). 규칙 경로 리포트는 분류와 규칙 이름(`flaky_attempt_history` 등)만 보이고, 그 규칙이 무엇을 보고 그렇게 판단했는지(어떤 step·로그 줄·attempt 비교)를 문장과 근거 링크로 보여 주지 않는다. 판정은 맞지만 사람이 납득하기 어렵다는 사용성 결과다. 후속은 BL-038(MVP 이후)
- **증거**: 측정지 `D:\dev-tmp\t209\b0\B0-sheet.md`, 대응표 `b0-key.json`, B3 리포트 `D:\QA_agent\data\eval\t209-v0.2-20261227-2131\{raw/B3/r1,prepare}\<run>\report.md`. 저장소 밖

## SCAN-001 T-404 보안 자동 검사 (QUICK_START §3, SECURITY S2·S8·S9, AC-043·AC-044, L3)
- **성격**: Main이 실행한 자동 검사 결과다. L3 독립 검수는 최종 검수 세션에 묶는다(DEC-048 3). 도구가 찾지 못한 것이 안전 보장은 아니다(S8)
- **기준**: 브랜치 `s-m/t-402-readme`(main `09adc21` + README·RESULTS 커밋), 2026-12-28
- **① 비밀·개인정보 패턴, Git 이력 전체**: 저장소 밖 스크립트(`D:\dev-tmp\t404\scan.py`)가 `git log --all -p`(392커밋)의 추가 줄을 11종 패턴(GitHub 토큰, AWS 키, `sk-` 키, JWT, 개인 키 머리말, Slack, Google API 키, 개인 메일 주소, 오너 식별자, Windows 사용자 경로, be-myagent 키 대입)으로 검사했다. 출력은 종류·파일·건수만 남기고 값은 찍지 않았다
  - 실제 비밀·개인정보: **0건**. GitHub 토큰·AWS·`sk-`·Slack·Google 키 0, 개인 메일 주소 0, 오너 식별자 0
  - 걸린 것은 모두 합성·예시 값이다: `.env.example`의 `ghp_FAKE…`·`FAKE_EXA…`, 가드레일 합성 코퍼스·테스트(`tests/fixtures/guardrails/*`, `tests/unit/guardrails/*`)의 JWT·사용자 경로, TASKS·VERIFICATION 본문이 인용한 합성 경로(`C:\Users\Fixture`, `Kim J$` 같은 경계 사례)와 합성 개인 키 머리말 문구
- **② 추적 파일**: `.env`·`data/`·`evidence-archive/`·키 파일·`.claude/`는 추적되지 않는다(`git ls-files` 0건, `.gitignore` 확인)
- **③ GitHub 설정(GET)**: secret scanning 켜짐, push protection 켜짐, 알림 0건. Dependabot 알림은 꺼져 있다. CI 워크플로 권한은 `contents: read`
- **④ 의존성(AC-044)**: `pip-audit 2.10.1`을 저장소 밖 venv(`D:\dev-tmp\t404\audit-venv`)에만 설치했다(오너 승인 2026-12-28, DEC-049, 프로젝트 의존성 변경 없음). 프로젝트 venv의 `pip freeze --exclude-editable` 33개(직접 의존성 11개 `==` 고정 + 전이)를 `--no-deps --disable-pip`로 검사했다. PyPI 소스·OSV 소스 모두 **알려진 취약점 0건**. 외부로 간 것은 패키지 이름·버전뿐이다
- **판정**: 차단 0건
- **남은 위험(차단 아님)**: 전이 의존성 버전·해시 미고정(락 파일 없음, FOUNDATION B), GitHub Actions가 태그(`@v4`·`@v5`)로 고정돼 SHA 고정이 아님(DEC-017 T-404a 미실시), Dependabot 알림 꺼짐, 정규식 스캔은 패턴 밖 비밀을 놓칠 수 있다. `git log -p`는 병합 커밋의 충돌 해결 diff를 보이지 않는다(REV-039가 HEAD 트리 `git grep` 0건으로 보완)
- **AC-043**(GitHub 토큰이 fine-grained 읽기 전용): 토큰 설정 화면을 보는 수동 항목이다. **오너가 2026-12-28 확인했다(PASS)**. be-myagent 키 폐기는 DEC-046 종료 때 한다
- **재현**: `python -m venv <폴더>` → `<폴더>\Scripts\python.exe -m pip install pip-audit` → `.venv\Scripts\python.exe -m pip freeze --exclude-editable > freeze.txt` → `<폴더>\Scripts\pip-audit.exe -r freeze.txt --no-deps --disable-pip` (`-s osv` 추가로 OSV 소스)

## REV-039 최종 독립 검수 — T-209 결과·RESULTS·보안 점검·README (L3, DEC-048 3, DEC-045)
- **일자·세션**: 2026-12-28, REVIEW, Opus 5.5. 새 세션이고 구현·측정 세션과 분리돼 있다. 검수 worktree `review-d`는 origin/main `6319b68`(detached)에서 그 venv로 돌렸다. 실제 LLM 호출 0, GitHub는 GET만 했다
- **판정**: **REVISE**. 문서 문구 3건이다. 측정을 다시 할 것은 없다. 고친 뒤 좁힌 재검수(문구 diff만)를 한다
- **확인**
  - T-209 무결성
    - 라벨·split·평가 계획 해시가 동결값과 같다(`fae51443…`·`0f359c4a…`·`957580b7…`, 커밋된 LF 기준). run.json·score.json·freeze 기록과도 같다
    - 두 번 다시 채점한 결과가 `d6bec0aa…`로 저장본과 바이트 단위로 같다(AC-032)
    - 라벨을 바꾼 사본은 `REFUSED`, rc 1이다(AC-031)
    - 릴리즈·모델·프롬프트는 T-208과 같다(v0.2, `claude-opus-5-5`, `triage-v1`). 프롬프트 파일의 마지막 변경은 `5472b8c`이고 `086db6b` 뒤 `src/` 변경은 0이다
    - `bemyagent` test 실행은 1개뿐이다. T-208은 dev 9건만 다뤘고 test와 겹침이 0이다
    - 누출 탐침에서 패턴 0, 호스트는 github.com·testserver·docs.pytest.org·vitest.dev뿐이다
    - calls 165 = B2 51 + B3 114, 모두 ACCEPTED
  - RESULTS(AC-033): 채점기를 쓰지 않는 독립 재계산으로 조건별·클래스별·출처/설계자별·케이스별 24행·dev·SIM 표와 보조 지표를 모두 맞췄다. EVALUATION_PLAN §8 항목이 다 있다. 미구현 AC·SIM-001·B0 참고치는 README·RESULTS 모두에 표시돼 있다. AC-050 BLOCKED(외부)는 RESULTS에 표시돼 있다. 미측정 지표는 성과로 쓰지 않았다
  - B0(MEAS-005)
    - 표본·표시 순서를 해시 규칙으로 다시 뽑아 같은 6건을 얻었다
    - 4/6 = B3 4/6이고 오답 2건이 같다. 시간 약 10분 대 29.1초 + 약 8분, 납득 3/3·0/3도 맞다
    - `11-28` 오기 해석과 원인 파일 칸 미측정 처리에 반대 근거는 없다
  - SIM-001: 규칙 입력에 라벨을 쓰지 않는다(pack 결정적 사실만). 다시 만든 predictions `00b7ed5e…`·`89a7f665…`와 채점 결과가 저장본과 같다. 바뀐 행은 20개이고 기록된 케이스뿐이다
  - 보안(SCAN-001)
    - 이력 398커밋에서 실제 비밀·개인정보 0. 합성 값만 걸렸고 HEAD `git grep`도 0이다
    - 추적 민감 파일 0. secret scanning·push protection은 켜져 있고 알림 0이다
    - pip-audit 2.10.1을 PyPI·OSV 소스로 다시 돌려 freeze 33개(기록본과 같음)에서 취약점 0을 얻었다
    - README·RESULTS에 개인정보·비밀은 없다
  - README(AC-048)
    - HEAD export에서 소켓을 막고 키 환경변수 없이 재생 데모를 돌렸다. pack-01은 `REPLAY(녹화 응답)` ACCEPTED rc 0, probe는 `REPLAY_NOT_RECORDED` rc 1
    - gstack `0e90804`의 사실(`/qa` Removed, `/health` 가중 점수, `/ci-audit`)을 GET으로 확인했다
  - ruff 통과. pytest는 3404 passed, 24 skipped(DB 없음). `verify-archive`는 145 OK이고 UNLISTED `artifacts.log` 20개는 모두 MANIFEST 이전이다(설계상 manifest 밖)
- **should-fix**
  - SF-1 README L115: "GT-REAL은 실시간 분석에서 막혀 있고"를 "기본으로 막혀 있고, 평가 실행에서만 `--confirm-test-split`으로 명시 허용해 입력 가드레일을 통과한 pack만 보냈다"로 고친다
  - SF-2 README L128: 차용 개념은 DEC-003 초기 조사(커밋 미고정)에서 왔고 `/qa-only`는 `0e90804`에서 삭제됐다고 적는다. "위 커밋만 읽고 적었다"의 범위를 형태·관련 스킬·판정 주체로 좁힌다
  - SF-3 RESULTS §6(MEAS-004 출처·설계자별 줄, README L62): 묶음별 macro-F1은 나온 클래스만 평균한다는 각주를 단다. GT-REAL은 B1·B2가 2개, B3이 3개 클래스 평균이고, 5개 클래스로 고정하면 0.10·0.10·0.07이다. 비교는 정확도(1/6)로 본다
- **nit**
  - N-1: B3 TEST 재현율 0.625를 0.62로 적었다
  - N-2: §4 hit@k의 상대 경로 거부 효과(관찰 0건)를 적는다
  - N-3: 재생 결과의 `recorded_at`은 재생 시각이다. README에 녹화 시각과 다르다고 적는다
  - N-4: README에 AC-050 BLOCKED 이름을 적는다(선택)
  - N-5: SCAN-001 남은 위험에 "병합 커밋 diff 미포함, HEAD grep으로 보완"을 적는다
  - N-6: 검수 지시의 UNLISTED 기대값을 "1개"에서 "20개"로 바로잡는다
- **미검증**
  - AC-043: 오너 확인이 필요하다
  - be-myagent 플랫폼 쪽(v0.2 내용 불변, 모니터링 165 = 165): 오너 기록만 있다
  - README `collect`와 새 clone 설치: 토큰·새 설치가 필요해 실행하지 않았다
  - B0 측정 규칙 준수: 자기 기록만 있다
- **증거**: `D:\dev-tmp\review-final\REVIEW-report.md`와 탐침 파일들(저장소 밖)
- **Main 처리(2026-12-28)**: SF-1~3과 N-1~N-5를 같은 브랜치 문구로 고쳤다(README·RESULTS·VERIFICATION MEAS-004·SCAN-001). N-6은 검수 지시 기대값 정정이라 HANDOFF에만 반영했다. AC-043은 오너가 2026-12-28 확인했다(SCAN-001). 좁힌 재검수는 문구 diff만 본다
- **좁힌 재검수(2026-12-28, 같은 검수자)**: **PASS**. `6319b68..b6d6863`은 문서 5개뿐이고 코드 변경 0이다. SF-1~3·N-1~N-5가 의도대로 반영됐고 수치(0.10·0.10·0.07, 0.63, dev 27·test 165 ACCEPTED)가 맞다. REV-039 본문은 초안과 같다. 상태 nit 3(CURRENT_STATE 남은 일 중복·GT-REAL 0.11, MEAS-004·TASKS 행 상태, README 상태 줄)은 병합 때 Main이 고쳤다. 보고 `D:\dev-tmp\review-final\recheck\REVIEW-report.md`

## REV-040 FU-016(Q01a) 읽기 시 증적 해시 검증 L3 독립 검수 (DEC-050)
- **일자·세션**: 2026-12-31, REVIEW, Opus 5.5. 구현 세션과 분리된 새 세션이다. 대상 `06c970d..f6ff01d`(브랜치 `s-a/fu-016-rawstore-read-verify`)이고, 대상 커밋만 담은 검수 worktree `D:\QA_agent_wt\review-fu016`에서 `qa_agent.__file__`가 그 worktree를 가리키는지 확인한 뒤 돌렸다. 외부 LLM 호출 0, GitHub 쓰기 0. `evidence-archive/`는 읽기만 했다(`git status` 변경 0)
- **판정**: **PASS**(blocker 0, should-fix 0, nit 3). 병합 조건: push CI 성공(POSIX symlink 테스트 2건이 Linux에서 skip 없이 통과)과 오너 확인
- **CI 증거(2026-12-31)**: push CI run 52824454898 success(Linux, JUnit 3457건 failures 0·errors 0, 링크 테스트 4건 skip 없이 통과). `test_n3_file_symlink_inside_store_is_refused`·`test_n3_symlink_escaping_store_root_is_refused`·`test_n3_intermediate_dir_link_inside_store_is_refused_even_with_matching_bytes`·`test_store_opened_through_parent_link_still_reads_clean_files` 통과. 오너가 2026-12-31 병합을 확인했다(PR #114)
- **원래 요구 대비(DEC-050 1·2, TASKS FU-016 ①~⑥)**
  - ① `read_bytes`: `_path` 검사 → MANIFEST 미등재면 `RawStoreError("not in manifest: <rel>")` → 한 번 읽은 `data`의 SHA-256 비교(불일치 `TamperedFileError`) → 같은 `data` 반환. 옵션 없음. 실패한 읽기는 `read_digests`에 남지 않는다
  - ② `_path`: `resolve()` 실패·root 밖·`root.resolve() / rel != path.resolve()`·구성요소별 `is_symlink`/`is_junction`이면 거부. `verify_manifest`도 같은 규칙으로 강화. `exists`는 존재 확인만(링크면 예외로 실패 닫힘)
  - ③ `input_digest` = `render_manifest(read_digests)`의 SHA-256. 리포트 본문 불변(아래 골든)
  - ④ `analyze`: `_load_run`(색인·합본/step 로그), Judge·Classifier 입력, PackBuilder 구간의 `RawStoreError`를 `AnalyzeError("evidence integrity failed: <rel>")`로 바꿔 exit 1, `report.md` 미생성. `rel`이 없는 오류(깨진 MANIFEST)는 예외 이름만 낸다. `db rebuild`는 `store/cli.py`가 `RawStoreError`를 run 단위 실패로 센다(exit 1). 평가 실행기는 `load_facts`의 `RunRefError` 변환과 케이스 단위 `except Exception`으로 기록하고 계속한다
  - ⑤ 허용 경로: `raw_store.py`·`report/cli.py`·`tests/unit/collect|report|store`만 바뀌었다. Judge·Classifier·가드레일 코드 변경 0
  - 판정 경로에서 store 바이트를 읽는 곳(`run_loader.read_file`, `read_index`, `_step_files`, 합본 로그, `eval/runs.py`, `store/repository.py`·`rebuild.py`)은 모두 `RawStore.read_bytes`를 거친다. Judge·Classifier·PackBuilder에 이 예외를 삼키는 넓은 `except`가 없다
- **재실행 결과(검수자)**
  - `ruff check .` 통과. `ruff format --check`의 6개 파일(`collector.py`·`github_client.py`와 그 테스트)은 이 diff 밖의 기존 상태이고 CI 게이트가 아니다
  - pytest 전체(작업 트리 `D:\QA_agent`, Windows, Python 3.12.10, DB 없음): **3431 passed, 26 skipped**. 검수 worktree에서는 3426 passed, 5 failed, 26 skipped였다. 실패 5건은 모두 하위 프로세스 import 격리 테스트(`test_report_readonly.py` 4, `test_rules_imports.py` 1)이고, 자식 프로세스가 worktree 대신 venv editable 경로를 import해 `origin`이 `ROOT/src` 밖이라 난 환경 차이다(이 diff가 바꾸지 않은 파일, FOUNDATION B-2의 worktree 전용 venv를 만들지 않음)
  - 새 테스트 2개 파일: 27 passed, 2 skipped(POSIX `os.symlink` 권한 WinError 1314 → Linux CI 대상)
  - **골든 회귀(독립 재실행)**: 보관본 20 run을 `06c970d` 소스와 `f6ff01d` 소스로 `--llm none` analyze. `summary.json`은 `input_digest`(64자) 추가 외 모든 키·값이 같고 `report.md`가 바이트 단위로 같다(차이 0/20, 판정 PASS 12·FAIL 5·UNSTABLE 1·BLOCKED 1 등 그대로). 실행 시간은 다른 작업과 동시에 돌아 비교값으로 쓰지 않는다(구현 측정 `17.018s → 35.204s` 유지)
  - `verify-archive evidence-archive`: 145 OK(UNLISTED `artifacts.log` 20은 설계상 manifest 밖)
  - **우회 탐침 14/14 기대대로**(합성 store, `D:\dev-tmp\fu016-review\probes.py`): 같은 크기 바이트 변조, 같은 내용 디렉터리 junction, run 폴더 junction(`read_bytes`·`exists`), root 밖 `runs` junction(`path escapes`, `verify_manifest` 실패), root 자체가 junction(허용), 다른 내용 하드링크, NTFS ADS `:`·`..` rel(`UnsafeArchiveError`), 대문자 rel(미등재), 0바이트 절단, 실패한 읽기의 digest 미기록, 파일 없음 `exists=False`
- **nit(차단 아님, 후속 후보)**
  - N-1: `report/cli.py` `_peek_repo`(`--diff-source github`의 저장소 이름)와 `eval/runner.py` dev 적격 검사가 `collection.json`을 RawStore 밖에서 직접 읽는다. 판정 입력은 아니며 같은 실행의 `_load_run`·`load_facts`가 검증한다. 최악은 변조 색인이 GitHub 읽기 대상 저장소를 바꾼 뒤 analyze가 exit 1로 끝나는 것이다
  - N-2: 읽기마다 구성요소별 `is_symlink`/`is_junction`과 전체 해시를 하므로 analyze 시간이 약 2배다(구현 측정). 목표값이 없어 기록만 한다
  - N-3: 링크가 있는 rel에서 `exists()`가 False가 아니라 `TamperedFileError`를 낸다. 실패 닫힘이라 의도에 맞고 analyze는 exit 1이다. 문서(ARCHITECTURE "존재 확인만 유지")와 표현만 다르다
- **미검증**: 평가 33 run 골든(로컬 lab store 없음), PostgreSQL 통합 24건(`QA_DATABASE_URL` 미설정), MANIFEST까지 다시 쓴 변조(설계상 한계, DEC-050)
- **증거**: `D:\dev-tmp\fu016-review\`(골든 출력 `out-base`·`out-head`, `cmp.py`, `probes.py`, 저장소 밖)

## REV-041 T-303(Q02) CI Run Comparator L2 독립 검수 (DEC-051)
- **일자·세션**: 2026-12-31, REVIEW, Opus 5.5. 구현 세션과 분리된 새 세션이다. 대상은 `a74c501..da94e86`(브랜치 `s-a/t-303-comparator`, `origin/main` 위 2커밋, 15파일 +2536/−26)이다. 원래 요구는 DEC-051 D0·D3~D7, TASKS T-303 ①~⑥, PRD AC-016~018·AC-026 예외, 설계 초안 `qa-q01-q02-design-20261231/Q02_comparator.md` §3~§8(저장소 밖, 미커밋)이다. 비교 기준 worktree는 `D:\QA_agent_wt\review-t303-main`(`origin/main`)이고, 변이용 worktree는 `D:\QA_agent_wt\review-t303-head`(대상 커밋)다. `qa_agent.__file__`가 각 worktree를 가리키는지 확인했다. 외부 LLM 호출 0, GitHub 쓰기 0. `evidence-archive/`는 읽기만 했고 `sha256sum -c` OK다. 변조 탐침은 `D:\dev-tmp\rev041\arch-copy` 사본에서만 했다
- **판정**: **REVISE**(blocker 0, should-fix 1, nit 3). 사용자 지시("결함이 있으면 수정")로 검수 세션이 같은 브랜치에 1회차 수정 커밋을 작성했다(선례: REV-008 T-207a). 그래서 이 세션은 수정본을 PASS로 판정하지 않는다. **새 세션 재검수(REV-042)** 가 SF-1 diff와 아래 탐침을 다시 돌려 판정한다
- **원래 요구 대비(확인)**
  - D3 순수 함수 + CLI: `rules/compare.py`는 I/O·시계·파서 import가 없고 `JudgeResult`·`used_check_cases` 출력만 받는다. `RunVerdict`·`CheckResult`는 쓰지 않는다(D4-B, DEC-001). DB·웹 변경 0
  - `judge.py`는 추가만 했다(`used_check_cases` +33/−0). 이 함수의 artifact 선택(`_job_code`→`_artifact_for`→EXPIRED→`read_file`→`_evaluate_file` PASS/FAIL만)은 `_evaluate`와 한 줄씩 같다. Judge가 NOT_RUN·N/A로 보는 경우(`JOB_MISSING`+`nothing_usable` 분기 포함)는 모두 생략된다
  - 분류표(§3-2)·검사 단위 비교 가능성(§3-3)·run 비교 가능성(§4: 같은 repo, 같은 정책 버전·검사 정의, base `PASS` 엄격, 같은 run 거부, tz 있는 `created_at` 엄격 순서)·우선순위(`INCOMPARABLE > REGRESSION > INCOMPARABLE_PARTIAL > CHANGED > SAME`)·`gate_verdict` 합성(§5)이 DEC-051 3과 맞는다. 필수 검사의 `check_not_run_in_target`은 비교 판정 `CHANGED`이고, 게이트는 Judge `BLOCKED`로 막힌다(§3-3 설계 그대로)
  - 리포트: 비교 블록은 `## 1. 판정` 바로 앞에 있다. `test_key`·repo·SHA·시각은 `code()`(DEC-035)로 표시하고, 목록은 분류당 50개까지다. `--compare-base`가 없으면 블록과 `gate_verdict` 필드가 생기지 않는다
- **재실행 결과(검수자, Windows, Python 3.12, DB 없음)**
  - `ruff check .` 통과. 변경 파일 10개는 `ruff format --check` 통과. 저장소 전체의 format 미적용 7개(`collector.py`·`github_client.py`·`eval/labels/splits-v1.method.md` 등)는 이 diff 밖의 기존 상태이고 CI 게이트가 아니다(REV-040과 같다)
  - pytest 전체(제출본): **3503 passed, 26 skipped**(PG 24 + POSIX 링크 2)
  - **C1(AC-016) CLI 재실행**: `qa-agent compare` base `50027604484` → target `50028571454`. case 461→461, `NEW_FAILURE` 1건(Vitest `MessageOperationsPage > opens the class being worked on in another screen`), 나머지 분류 0, `REGRESSION`, gate `FAIL`(Judge FAIL 유지)
  - **골든(C13) 독립 재실행**: 보관본 20 run을 `--llm none`으로 analyze했다. `origin/main` 소스와 대상 소스의 `summary.json`·`report.md`가 바이트 단위로 같다(차이 0/20)
  - **compare 모드 실데이터**: 같은 20 run에 `--compare-base 50027604484`. 모든 run에서 target `input_digest`가 무비교 실행과 같다. `report_sha256` 외 summary 기존 키·값도 같다. 결과는 다음과 같다. FAIL 5건은 `REGRESSION`(각 NEW_FAILURE 1)이고 gate는 FAIL이다. PASS 10건은 `CHANGED`(ADDED만, DISAPPEARED 0)다. PASS 2건과 UNSTABLE 1건은 `SAME`이다. 같은 run(`same_run`)과 더 이전 run(`46344944384`, `base_not_older_than_target`)은 `INCOMPARABLE`이다
  - **C11 실데이터 변조**: archive 사본의 base `pytest-postgres.xml` 끝에 바이트를 붙였다. `compare`·`analyze --compare-base` 모두 exit 1(`backup import failed: … mismatched=1 …`)이고, 출력 폴더에 파일이 없다
  - **변이 15개(검수자 작성, `D:\dev-tmp\rev041\mutate.py`)**: 12 KILLED, 3 SURVIVED(R8 `used_check_cases` EXPIRED 생략 제거, R9 `_worst_by_key` → 마지막 값, R12 target 상태 검사 제거). R8·R12는 `compare.py`의 상태 검사와 `used_check_cases` 생략이 서로를 지켜서 단독으로는 동치 변이다. 하지만 TASKS B-4가 "만료 artifact 생략을 고정"한다고 적은 것과 달리, 어느 한쪽 방어도 테스트로 고정되어 있지 않다
- **should-fix**
  - **SF-1 AC-024 판정 경로 스냅숏 구간이 좁아졌다**(`report/cli.py` `analyze_run`). `origin/main`은 `decided = deepcopy((judged, classification))`를 Judge·Classifier 직후, PackBuilder·diff source **전에** 떴다. 이 diff는 그 줄을 PackBuilder·`input_digest`·비교 계산 **뒤로** 옮겼다. 그래서 pack 생성이나 diff source(외부 GitHub 입력) 중에 판정이 바뀌어도 더 이상 탐지되지 않는다. 탐침(`D:\dev-tmp\rev041\probes\probe_snapshot.py`, PackBuilder.build 뒤 `judged.verdict.verdict`를 PASS로 바꿈, run 50028571454): `origin/main`은 `AnalyzeError`이고 `report.md`를 만들지 않는다. 대상은 **탐지하지 못하고 FAIL run을 PASS로 적은 리포트를 썼다**. 현재 그런 변경 경로는 없지만, 기존 실패 닫힘 방어를 줄였으므로 "변경하지 말아야 할 동작 보존"을 어긴다. 기존 테스트는 이 구간을 보지 않는다
- **nit**
  - N-1: `used_check_cases`의 중복 키 테스트가 가장 나쁜 값을 마지막에 둔다. 그래서 "마지막 값" 규칙(R9)과 구분하지 못한다
  - N-2: EXPIRED로 등재됐는데 파일이 남은 artifact를 `used_check_cases`가 생략하는지 시험하는 테스트가 없다(R8)
  - N-3: `compare_runs`가 cases를 받았어도 target 상태 NOT_RUN·N/A면 펼치지 않는다. 이 방어를 시험하는 테스트가 없다(R12)
- **REVISE 1회차 수정(사용자 지시, 검수 세션 작성, 같은 브랜치)**
  - SF-1: `decided = deepcopy((judged, classification))`를 원래 위치(PackBuilder 전)로 되돌렸다. 비교 결과는 계산 직후 `decided_comparison = deepcopy(comparison)`로 따로 떠 두고, LLM 단계 뒤 둘 다 비교한다. 테스트 `test_ac024_verdict_change_during_pack_build_is_refused`(`--compare-base` 없음·있음)는 `AnalyzeError`를 확인하고, `report.md`·`summary.json`·`comparison.json`이 없는지 본다
  - N-1~N-3: `test_compare.py`에 테스트 3개를 더했다(ERROR→PASSED·FAILED→SKIPPED 순서, EXPIRED + 파일 존재, NOT_RUN·N/A target에 cases 주입)
  - 재검증: 비교기 테스트 74 passed. 변이 R8·R9·R12 KILLED이고, 스냅숏을 PackBuilder 뒤에서 다시 뜨는 변이(S1b)도 KILLED다. 탐침 `probe_snapshot.py`는 대상에서 `DETECTED`(리포트 없음)다. pytest 전체 **3507 passed, 26 skipped**. 골든 20/20(무비교, `origin/main`과 바이트 동일)과 compare 모드 20/20(`summary.json`·`report.md`·`comparison.json`, 수정 전과 바이트 동일)을 다시 확인했다. ruff check 통과, 변경 파일 format 통과
- **미검증**: 평가 33 run 골든(로컬 lab store 없음), PG 통합 24건(`QA_DATABASE_URL` 미설정), Linux CI(POSIX symlink 2건, 브랜치 미push), C14 실데이터(DEC-051 D6 a→c 폴백, lab 아티팩트 만료). C1 테스트는 `evidence-archive/`가 없는 CI에서 skip된다(로컬 CLI 재실행으로 확인)
- **문서 정합성 메모(병합 전 Main)**: README에 `qa-agent compare`·`analyze --compare-base` 사용법이 없다(사용자 영향 변경). PASS 뒤 Main이 승인 범위에서 갱신한다. RESULTS "Comparator 사후 적용" 절(설계 §9)은 평가 33 run이 없어 수치를 낼 수 없으므로, 따로 정하기 전에는 추가하지 않는다
- **증거**: `D:\dev-tmp\rev041\`(C1 `c1/`, 골든 `g-main`·`g-head`·`g-head2`·`g-cmp`·`g-cmp2`, `golden.sh`, `mutate.py`, `mutants.txt`, `probes/probe_snapshot.py`, 저장소 밖)

## REV-042 T-303(Q02) REVISE 1회차 재검수 (DEC-051)
- **일자·세션**: 2026-12-31, REVIEW, Gemini Pro 새 세션(구현 세션 및 REV-041 1회차 수정 세션과 분리). 코드·설정은 읽기 전용으로 검수했고 제품 코드·테스트는 수정하지 않았다. 외부 LLM 호출 0. `evidence-archive/`는 읽기만 했고 `git status` 변경 0이다
- **대상**: 브랜치 `s-a/t-303-comparator`, 기준 `origin/main` `a74c501` → 제출본 `da94e86` → 1회차 수정 `1add346` + 기록 `6af5957`(총 16파일, 1회차 코드·테스트 변경은 `report/cli.py` +8/−3, `test_compare_cli.py` +39, `test_compare.py` +81로 모두 T-303 허용 경로). `rules/judge.py`는 `a74c501` 대비 `+33/−0` 추가 전용(`used_check_cases`만) 유지. `qa_agent.__file__`이 작업 트리 `D:\QA_agent\src\qa_agent\__init__.py`를 가리킴을 확인했다
- **판정**: **PASS**(blocker 0, should-fix 0, nit 1 [RN-1]). 병합 조건: push CI 성공(Linux에서 POSIX symlink 테스트 포함), README `compare` 사용법 반영(Main), 오너 확인
- **CI 증거(2026-12-31)**: push CI run 52838112353 success(대상 SHA `1512eaa`, Linux `ubuntu-latest` Python 3.12, `Install`·`Lint`·`Test`·`Upload JUnit` 통과, JUnit 3533건 — 3462 passed·0 failed·0 errors·71 skipped[보관본 미존재 47 + PG 24]). `test_c11_base_n3_directory_link_refused_with_rel_only`·`test_n3_junction_to_another_run_artifact_is_refused`·`test_raw_store_integrity` 링크 4건 전부 skip 없이 통과(`test_compare*` 74건 중 73 passed·1 skipped[보관본 C1]). `origin/main`(`2062b14`, PR #115) 병합 및 `README.md` 반영 커밋(`b600c93`)의 push CI run 52909731108(2m7s)·PR CI run 52909843989(1m57s)도 모두 통과했다. 오너가 2026-12-31 병합을 확인했다(PR #116)
- **SF-1·N-1~N-3 해소 확인**
  - **SF-1(AC-024 스냅숏 구간 복원)**: `analyze_run`에서 `decided = copy.deepcopy((judged, classification))`이 `judge`·`classify`·`used_check_cases` 직후, `PackBuilder`·`diff_source` **이전** 원래 위치로 복원됐다. 비교 결과는 계산 직후 `decided_comparison = copy.deepcopy(comparison)`으로 별도 스냅숏을 뜨고, LLM 단계 뒤 `(judged, classification) != decided or comparison != decided_comparison`으로 둘 다 검증한다. `test_ac024_verdict_change_during_pack_build_is_refused`는 `--compare-base` 없음·있음 양쪽에서 `AnalyzeError`와 출력 3종(`report.md`·`summary.json`·`comparison.json`) 미생성을 검증한다
  - **N-1~N-3**: `test_compare.py`의 3개 테스트가 각각 `ERROR→PASSED`·`FAILED→SKIPPED` 순서(`R9`), `EXPIRED` 등재 + 파일 존재 시 생략(`R8`), `NOT_RUN`/`N/A` target에 cases 주입 시 미비교(`R12`)를 고정한다
- **재실행 결과(독립 검수자, Windows, Python 3.12.10, DB 없음)**
  - `ruff check .` 통과. 변경 Python 파일 10개 `ruff format --check` 통과
  - `qa-agent verify-archive evidence-archive`: 145 OK(UNLISTED `artifacts.log` 20건은 설계상 manifest 밖)
  - pytest 전체(`pytest -q -p no:cacheprovider tests`): **3502 passed, 31 skipped**(PG 통합 24 + 샌드박스 Windows 링크 권한 7; 총 3533건, 실패 0). 비교기·격리 묶음(`test_compare.py`·`test_compare_cli.py`·`test_rules_imports.py`·`test_report_readonly.py`): 211 passed, 1 skipped(`mklink /J` 권한 — Linux CI에서 POSIX symlink로 검증)
  - **SF-1 / AC-024 탐침 5/5 DETECTED**(실제 보관본 `50028571454` + `50027604484`, `D:\dev-tmp\rev041\probes\probe_snapshot.py` 원문 확인 후 동등 탐침 `P1a`와 강화 탐침 4종을 격리 임시 폴더에서 재실행): `P1a`(PackBuilder 중 `verdict` 변조, 비교 없음), `P1b`(동일, `--compare-base` 있음), `P1c`(PackBuilder 중 `verdict.reasons` 리스트 변조), `P1d`(`compare_runs` 중 `judged` 변조), `P1e`(LLM 단계 중 `comparison.counts` dict 변조) 모두 `AnalyzeError` 발생 및 출력 파일 0건
  - **C1(AC-016) CLI 재실행**: `qa-agent compare` `50027604484` → `50028571454` rc 0, `REGRESSION`, `NEW_FAILURE` 1건(Vitest `MessageOperationsPage > opens the class being worked on in another screen`), 나머지 분류 0, gate `FAIL`(judge `FAIL`)
  - **변이 17종(격리 사본 `src` + `PYTHONPATH` 확인)**: **16/17 KILLED** — REV-041 `R1`~`R15` 전원(이전 생존 `R8`·`R9`·`R12` 포함) KILLED, SF-1 되돌림(`S1a`: `decided`를 PackBuilder 뒤로 이동) KILLED, `S1b`(`or comparison != decided_comparison` 제거) 1건만 SURVIVED(아래 RN-1)
  - **골든 회귀(독립 재실행)**: `git archive a74c501 src`와 현재 `HEAD`로 보관본 20 run `--llm none` analyze 비교 — `report.md`·`summary.json` 바이트 차이 **0/40**
  - **보안·개인정보 스캔(`a74c501..HEAD` 추가 줄)**: 토큰·API 키·PEM·이메일·Windows 사용자 경로·전화번호·Bearer·URL 자격증명 패턴 전부 0건, 4개 커밋 작성자 모두 GitHub noreply 확인
- **nit(차단 아님)**
  - **RN-1**: `report/cli.py`의 `or comparison != decided_comparison`을 지우는 변이(`S1b`)가 기존 테스트에서 살아남는다(`test_ac024_llm_cannot_alter_comparison_or_gate`는 정상 `FakeProvider`만 써서 `comparison`을 직접 변조하지 않는다). 다만 런타임 방어 자체는 `P1e` 탐침으로 검증했다(차단 사유 아님)
- **미검증**: 평가 33 run 골든(로컬 lab store 부재), PG 통합 24건(`QA_DATABASE_URL` 미설정), C14 실데이터(DEC-051 D6 a→c 폴백). (Linux CI POSIX symlink 검증은 위 push CI run 52838112353으로 해소)
- **병합 완료(2026-12-31)**: `origin/main`(`665800d`, PR #115 `BL-018`·PR #117 `FU-018` 포함) 위로 rebase(`TASKS.md` BL-039~041 정리, `ci.yml` 15분 타임아웃·`FU-018` PEM 마스킹 보존), `README.md` `compare`·`analyze --compare-base` 사용법 및 미구현 목록 갱신, PR #116 CI 통과 및 오너 확인 후 `main` 병합(DONE)

## REV-050 FU-018(BL-034) PEM 개인키 마스킹 L3 독립 검수 (DEC-052)
- **일자·세션**: 2026-12-31, REVIEW, Gemini Pro 새 세션(구현 세션과 분리). 대상은 `origin/main`(`2062b14`)`..origin/s-b/fu-018-pem-mask`(`fcf86c1`, 9파일 +360/−7)이다. 원래 요구는 DEC-052 1~4, TASKS `FU-018` ①~③, PRD PRIV-001·PRIV-002·AC-034, SECURITY S7이다. `D:\QA_agent` 작업 트리(Q02 사용 중)는 건드리지 않고 별도 detached worktree `D:\QA_agent_wt\review-fu018`(`fcf86c1`)와 `D:\QA_agent_wt\review-fu018-base`(`2062b14`)에서 `qa_agent.__file__` 경로를 확인한 뒤 검수했다. 외부 LLM 호출 0, GitHub 쓰기 0, `evidence-archive/` 읽기 전용(`verify-archive` 145 OK), 합성 난수 본문·조합 머리줄만 사용했다(REV-041~049는 Q02용으로 비워 둠)
- **판정**: **REVISE**(blocker 0, should-fix 1, nit 3). 사용자 지시("문제가 있으면 수정하고 PASS면 push")로 검수 세션이 브랜치 `s-b/fu-018-pem-mask`에 1회차 수정 커밋 `c78f79b`을 작성했다(선례: REV-008, REV-041). L3 독립 검수 규칙에 따라 이 세션은 수정본을 자체 PASS 처리하거나 push하지 않는다. **새 세션 L3 좁힌 재검수(REV-051)** 가 `c78f79b` diff·성능 선형성·회귀를 확인해 PASS를 판정한 뒤 push·Linux CI·오너 확인을 거친다
- **원래 요구 대비(DEC-052 1~4)**
  - ① 범위 분리: BL-034만 FU-017에서 떼어 FU-018로 옮겼고, BL-020·BL-005는 FU-017에 남아 보류 상태다(`TASKS.md`, `DECISIONS.md` DEC-052)
  - ② 탐지 규칙 ①~④: `DetectorKind.PRIVATE_KEY`와 `_PEM_ARMOR`(`BEGIN`/`END`, `[A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?`, 5대시), `_pem_blocks`(① `BEGIN`~첫 `END`, ② `END` 없는 `BEGIN`~끝, ③ 앞선 `BEGIN` 없는 `END`는 앞 블록 끝 또는 텍스트 시작~`END`), `pem_spans`의 ④(블록 밖 60~76자 base64 줄 3줄 이상 연속, 순수 소문자 hex 제외, 앞뒤 공백·따옴표·쉼표 허용 + 뒤의 짧은 줄 1개)가 DEC-052 정의와 일치한다. `BUILTIN_DETECTORS` 맨 앞에 위치한다
  - ③ 줄 단위 마스킹: 블록 안의 줄마다 줄바꿈(`\n`, `\r\n`의 `\r` 포함)을 제외하고 마스킹해 줄 수와 `LOG_EXCERPT` `#L` 범위가 보존된다. JSON `\n` 이스케이프 한 줄 키도 해당 블록 구간만 가린다
  - ④ 허용 경로 및 기준 보존: `src/qa_agent/guardrails/detectors.py`(+82/−0), `tests/fixtures/guardrails/corpus.json`(기존 사례 삭제·완화 0, `PRIVATE_KEY` normal 1·variant 2 추가), `tests/unit/guardrails/test_private_key.py`(+209), `tests/unit/evidence/test_pack_builder.py`(+31/−0)와 문서 5개만 변경됐다. PackBuilder·B2·validator·Judge·Classifier 코드 diff 0이다. `src/`·`tests/` 추가 줄에 실제 키나 완성된 PEM 리터럴 0건이다
- **재실행 결과(제출본 `fcf86c1`, 검수자 직접 산출, Windows, Python 3.12.10, DB 없음)**
  - `ruff check .` 통과
  - `pytest tests/unit/guardrails tests/unit/evidence`: **1676 passed**(64.12s)
  - `pytest tests` 전체(검수 worktree): **3462 passed, 26 skipped, 5 failed**(실패 5건은 모두 하위 프로세스 import 격리 테스트 `test_report_readonly.py` 4 + `test_rules_imports.py` 1 — worktree에서 venv editable 경로를 import하는 REV-040과 동일한 환경 차이, Linux CI 확인 대상)
  - **골든 회귀(독립 재실행)**: `2062b14` vs `fcf86c1`로 보관본 20 run `--llm none` analyze 비교 — `summary.json`·`report.md` 바이트 및 `logs/pack-build.jsonl` 5개 pack의 `pack_sha256`·`mask_counts` **차이 0/20**
  - **퍼징 4×20,000(독립 재실행, `2062b14` 사본 대비)**: `fu005`(20261223·2718)·`gen2`(9119·2718) 3패스 입력(`in`)·1패스 출력(`out1`) 모두 결과 다른 텍스트 0, 누출 악화 0, 신규 차단 0
  - **기록·픽스처 텍스트 스캔**: `data/`, `examples/`, `tests/fixtures/`, `evidence-archive/runs/` 1,630파일·38,510문자열에서 `PRIVATE_KEY` 새 탐지 **0건**
  - **PackBuilder·B2 종단 탐침**: 앞(`BEGIN`만)·가운데(본문만)·뒤(본문+`END`) 3개 창 위치와 `build_b2_pack` 모두 누출 0·잔여 0·`#L` 범위 정확
  - **push CI(`fcf86c1`)**: run `52834442050`은 2026-12-31 GitHub Actions 성능 저하로 검수 종료 시점까지 `queued` 상태 유지(Linux 결과 미도착)
- **우회·성능 탐침 결과(`D:\dev-tmp\review-fu018\probes.py`, 합성 45+종)**
  - **막혀야 하는 경로**: 7종 키·RFC 1421 암호화 PEM·6대시·`BEGIN  `(공백 2개)·불일치 `END CERTIFICATE`·CRLF·JSON 이스케이프·한 줄 2블록·`password=`/`email`/`ghp_`/Windows 경로/환경변수 비밀 겹침·출력 검증기(`hypothesis` 600자·`next_check` 300자·길이 초과 시 `OUTPUT_PII_UNMASKABLE` 거부) 전부 누출 0
  - **DEC-052 한계·수용 과잉 마스킹(결함 아님)**: 소문자 armor/4대시/탭/41자 이상 라벨/`PRIVATE  KEY`/RFC 4716 4대시(본문 3줄 이상이면 ④가 본문을 가림), 48자·80자 재줄바꿈 본문, 2줄 이하 본문 조각, 줄바꿈 없는 JSON 이스케이프 본문만, 공개키·인증서 본문 및 대문자 64-hex·④ 뒤 1줄 과잉 마스킹, 앞뒤 공백·따옴표·쉼표 외 접두/접미(타임스탬프·`| `·diff `-`·줄 끝 `\`, 단 `step_logs.py`는 GitHub 타임스탬프를 제거하고 `BEGIN`/`END`가 있으면 ①~③이 전부 가림), `[MASKED:PRIVATE_KEY]: <text>`의 출력 1패스 `OUTPUT_PII_RESIDUAL` 실패 닫힘 거부(DEC-032 `[MASKED:SECRET_KV]:`와 동일)
- **should-fix**
  - **SF-1 `pem_spans`의 블록×줄 교차 탐색이 $O(L \times B)$ 이차 시간이다**(`src/qa_agent/guardrails/detectors.py:481-484`, `tests/unit/guardrails/test_private_key.py:196-209`): 이미 정렬·서로소인 `blocks`를 매 줄마다 처음부터 끝까지 순회한다(`for start, end in _pem_lines(text): ... for a, b in blocks ...`). 실측(`probes.py` F5~F8): 고아 `END` 줄 반복(`* N`)에서 N=500(13KB) 13.3ms → N=1000(26KB) 55.6ms(4.19×) → N=2000(52KB) 230.3ms(4.14×) → N=4000(104KB) 813.2ms(3.53×) → **N=8000(208KB) 2,958.7ms**(테스트 한도 2.0초 초과), `BEGIN..END` 줄 반복 `* 4000`(212KB) **730.3ms**(4.01×), `10,000줄 + 1,000블록`(213KB) **528.5ms**. `detectors.py`의 기존 탐지기들은 비신뢰 원문 로그(`b2.py`·`Sanitizer`)에 대해 선형 시간을 불변식으로 유지한다(REV-003 `_covered` 이분 탐색 등). `test_hostile_input_is_linear`의 4개 입력은 모두 `_PEM_ARMOR`에 매칭되지 않아 `blocks == []` 경로만 실행되어 이차 시간을 놓쳤다
- **nit(차단 아님)**
  - N-1: `pem_spans` docstring이 `at most one per line`이라 적지만 같은 줄에 블록이 2개 있으면 서로소 구간 2개가 나온다(동작은 안전)
  - N-2: `test_pack_builder.py`가 창 경계 3종(앞·가운데·뒤) 중 꼬리(`END`만 있음) 1종만 검증한다
  - N-3: 극단 합성 경계 관찰 — 머리·꼬리 없는 본문 3줄 뒤 꼬리 줄과 두 번째 키의 `BEGIN`이 같은 줄에 붙은 경우(C6)와 단독 `\r` 줄바꿈 본문만(B9, PackBuilder `clean_text`는 `\r`→`\n` 정규화)
- **REVISE 1회차 수정(`c78f79b`, 사용자 지시, 검수 세션 작성, 브랜치 `s-b/fu-018-pem-mask`)**
  - SF-1: `pem_spans`의 블록-줄 교차를 정렬·서로소 구간에 대한 $O(L + B)$ 투포인터 탐색으로 교체했다(`detectors.py` +11/−2). `test_hostile_input_is_linear`에 실제 블록을 만드는 적대 입력 2종(고아 `END` × 8,000, `BEGIN..END` × 4,000)을 추가했다
  - N-1·N-2: `pem_spans` docstring을 `sorted and disjoint, per line`으로 정정하고 한 줄 2블록 테스트를 추가했으며, `test_pack_builder.py`에 앞(`BEGIN`만)·가운데(본문만) 창 경계 회귀 테스트 2건을 추가했다
  - **수정본 재검증(`D:\QA_agent_wt\fu-018`)**:
    - 기존 `pem_spans`(`fcf86c1`)와 무작위 5,000건(시드 20261231) 비교 **불일치 0/5000**
    - 성능(단독 측정 / 부하 측정): 고아 `END` × 8,000(208KB) **2,958.7ms → 14.67ms**(202× 단축, `× 16,000` 32.13ms로 선형 확인), `BEGIN..END` × 4,000(212KB) **730.3ms → 8.50ms**(86× 단축), `10,000줄 + 1,000블록` **528.5ms → 9.43ms**(56× 단축)
    - `ruff check .` 통과, 변경 파일 3개 `ruff format --check` 통과
    - `pytest tests/unit/guardrails tests/unit/evidence`: **1681 passed**(32.43s)
    - `pytest tests` 전체: **3467 passed, 26 skipped, 5 failed**(동일 worktree 격리 5건)
    - 퍼징 4×20,000(`2062b14` 대비): 결과 다른 텍스트 0, 악화 0; 골든 20 run(pack 5개): 차이 0; 기록·픽스처 스캔 1,630파일·38,510문자열: 새 탐지 0; `src/`·`tests/` 추가 줄 비밀·PEM 리터럴 0
- **미검증**: Linux CI(수정본 미push, 격리 테스트 5건·POSIX symlink 2건), PostgreSQL 통합 24건(`QA_DATABASE_URL` 미설정), 새 세션 L3 좁힌 재검수(REV-051)
- **증거**: `D:\dev-tmp\review-fu018\`(`probes.py`, `probes_postfix.py`, `probes_postfix.out`, `recorded_scan.py`, `run_golden.py`, `run_golden_postfix.py`, `run_fuzz.py`, `run_fuzz_postfix.py`, 저장소 밖)

## REV-051 FU-018(BL-034) REV-050 1회차 수정 L3 좁힌 재검수 (DEC-052)
- **일자·세션**: 2026-12-31, REVIEW, Claude Opus 5.5 새 세션(구현 세션·REV-050 검수·수정 세션과 분리). 대상은 `fcf86c1..39ce210`(핵심 `c78f79b` 코드 3파일 +71/−3, `39ce210` 문서 3파일)이다. 원래 요구는 REV-050 SF-1·N-1·N-2, DEC-052, TASKS `FU-018` ②(허용 경로)이다. 별도 detached worktree `D:\QA_agent_wt\review-fu018-r2`(`39ce210`)에서 `qa_agent.__file__`이 그 worktree `src`인 것을 확인하고 실행했다. 외부 LLM 호출 0, `evidence-archive/` 접근 0, 합성 입력만 사용했다
- **판정**: **PASS**(blocker 0, should-fix 0, nit 1)
- **투포인터 동치(코드 읽기)**: `_pem_blocks`의 블록은 시작 순으로 정렬되고 서로 겹치지 않으며(규칙 ③ 블록은 앞 블록 끝에서 시작해 맞닿기만 함) 각 블록은 `a < b`이므로 끝 `b`도 단조 증가한다. 줄 시작은 단조 증가하므로 `b <= start`로 건너뛴 블록은 뒤 줄에서도 교차하지 않는다. `bi`부터 `a <= end`까지 모은 집합은 옛 조건 `a <= end and b > start`와 같다(`j >= bi`이면 `b_j >= b_bi > start`, 첫 `a_j > end` 뒤는 모두 `a > end`). 순서도 같고, 블록이 줄 끝 위치에서 시작해 빈 구간 `(end, end)`이 생기는 경우의 `free=None` 처리까지 같다
- **동치(실행)**: 옛 `pem_spans`(`git show fcf86c1:…/detectors.py`)와 새 구현을 REV-050과 다른 생성기(armor 6종·인증서·base64 조각·`\n`/`\r\n`/단독 `\r`·따옴표·쉼표·hex·`\\n` 이스케이프 조합, 시드 51051)로 20,000건 비교: **불일치 0/20000**(구간이 나온 입력 18,034건, 블록 2개 이상 13,181건)
- **선형성(새 코드, 3회 최솟값, 입력 2배씩)**: 고아 `END` 줄 2k→16k 4.45→36.27ms(배율 1.72·2.27·2.08), `BEGIN..END` 줄 6.42→38.08ms, 한 줄 2블록 7.21→61.78ms, 긴 블록 1개 2.17→18.47ms, 본문 10줄+`END` 반복 2.64→23.74ms, 한 줄 다블록 2.87→23.26ms. 모두 배율 약 2(선형). 같은 입력 n=8,000에서 옛 코드는 2,557ms·2,443ms·5,012ms·242ms였다. 종단 `Sanitizer.sanitize_text`(적대 3종, 2k→8k)도 선형 범위(최대 1.26s/537KB)이고 누출 0·잔여 탐지 0·줄 수 보존
- **추가 테스트 확인**: `test_two_blocks_on_one_line_are_both_masked`(N-1, 기대값 `{MARK} gap {MARK}`), PackBuilder 앞(`BEGIN`만, 규칙 ②)·가운데(본문만, 규칙 ④) 창 경계 2건(N-2, 30줄·`#L` 범위·누출 0·잔여 0 단언)이 의도대로 경계를 덮는다. docstring 정정(N-1) 확인. 변경 경로는 `detectors.py`·`tests/unit/guardrails/**`·`tests/unit/evidence/**`뿐이다(허용 경로 안, PackBuilder·B2·검증기·Judge·Classifier diff 0). 기존 테스트 삭제·완화 0
- **재실행 결과(Windows, Python 3.12.10, DB 없음)**: `ruff check .` 통과, 변경 3파일 `ruff format --check` 통과. `pytest tests` 전체 **3467 passed, 26 skipped, 5 failed**(286s). 실패 5건은 `test_report_readonly.py` 4 + `test_rules_imports.py` 1로, `-I` 하위 프로세스가 venv editable 경로 `D:\QA_agent\src`를 import해 테스트 자체의 출처 검사(`is_relative_to(ROOT/src)`)에서 멈추는 worktree 환경 차이다(REV-040·REV-050과 동일, Linux CI 확인 대상)
- **비밀 스캔**: `fcf86c1..39ce210` 추가 줄에 완성된 PEM 리터럴·토큰·메일 0건. 내장 탐지기로 추가 줄을 검사하면 `SECRET_KV` 4건이 나오는데 모두 VERIFICATION 산문(`password=` 탐침 범주 이름, `[MASKED:…]:` 표기, `파일.py:` 경로)이며 비밀값이 아니다. 코드·테스트 추가 줄 탐지 0건
- **nit(차단 아님)**
  - RN-1: `test_hostile_input_is_linear`는 절대 시간(2.0s) 한도라서 회귀 탐지력이 기계 속도에 기댄다. 옛 이차 코드에 대해 `many-orphan-end-blocks`는 4,047ms로 잡히지만 `many-paired-blocks`는 1,025ms로 통과한다. 동치·선형성은 위 탐침으로 따로 확인했다. 배율 기반 검사나 더 큰 입력은 후속 개선 후보다
- **Linux CI**: push CI run 52909884882 success(`caa1539`, Linux, JUnit 3498건 failures 0·errors 0·skipped 70[`evidence-archive/` 부재 46·PG 24], 격리 테스트 5건·POSIX symlink 2건 skip 없이 통과). 새 테스트(적대 6종·한 줄 2블록·PackBuilder 앞/가운데 창)도 통과
- **미검증**: PostgreSQL 통합(`QA_DATABASE_URL` 미설정, CI도 skip)
- **증거**: `D:\dev-tmp\review-fu018-r2\`(`probe.py`·`probe.out`, `e2e.py`·`e2e.out`, `kill.py`·`kill.out`, `old_detectors.py`, 저장소 밖)

## MEAS-007 INJ-N03 실데이터 비교 재현 (T-303 C14, DEC-051 D6)
- **일자·실행**: 2026-12-31, Main(오너 승인). 대상은 dev split의 False PASS 사례 `INJ-N03`(lab PR #5, 테스트 모듈 이름 변경으로 PostgreSQL 테스트 13개 미수집, CI success, MEAS-003)이다. T-303 C14는 원래 run `51087827217`(lab `main`)·`51296983527`(`inj/INJ-N03`)의 아티팩트 만료(`total_count=0`)로 합성 fixture·보관본 검증으로 대체했었다(D6 a→c 폴백)
- **절차**
  - re-run 대신 attempt 1인 새 run 2개를 만들었다. re-run은 attempt 2가 되고 attempt 1 아티팩트가 목록에 없어 Judge가 `check:<id>:attempt_history_unavailable:1`로 기준 run을 `UNSTABLE`로 판정하므로, `base == PASS` 조건에서 `INCOMPARABLE(base_not_pass)`가 된다(DEC-004 설계 동작). lab CI 트리거는 `push`(main)·`pull_request`뿐이다(`workflow_dispatch` 없음)
  - ① lab `main`에 빈 커밋 `8f9000f`(tree는 `7b9beaa`와 동일, GitHub API로 작성)를 push → run `52918491435`(push, `2026-12-31T06:48:10Z`) ② 닫혀 있던 PR #5 재오픈 → run `52918548498`(pull_request, head `c6fc05e`, `06:48:38Z`) ③ 두 run 완료(둘 다 attempt 1, Backend·Frontend·E2E success, JUnit 아티팩트 3개씩) 후 PR #5를 병합 없이 다시 닫음
  - 수집은 오너가 fine-grained 읽기 전용 토큰으로 `qa-agent collect --repo MyungjuKim0524/AcademyMessageManager-lab --run-id <id>`를 실행했다(두 run 모두 `attempts=[1] created=53`, 아티팩트 3개 `OK`). 토큰은 이 세션·문서·로그에 들어오지 않았다. 외부 LLM 호출 0, be-myagent 배포 없음
- **결과(Windows, Python 3.12.10, 오프라인)**
  - `verify-archive data/raw/MyungjuKim0524/AcademyMessageManager-lab --strict`: 106 files OK
  - `analyze --llm none`: base `52918491435` `PASS`, target `52918548498` `PASS`(clusters 0). 단일 run Judge의 False PASS가 그대로 재현됐다
  - `compare`: **`comparison_verdict` REGRESSION · `gate_verdict` BLOCKED(Judge PASS 유지)**, 사유 `compare:pytest-postgres:DISAPPEARED:13`. `pytest-postgres`(필수) 케이스 141 → 128, `DISAPPEARED` 13건(모두 `tests.test_phase10_analytics_integration`), `NEW_FAILURE`·`NEW_SKIP`·`ADDED`·`RESOLVED`·`PERSISTENT_FAILURE` 0, unchanged 484. `playwright` 5 → 5, `pytest-unit` 228 → 228, `vitest` 123 → 123
  - `analyze --compare-base`: verdict `PASS` · gate `BLOCKED`, LLM targets 0 · provider calls 0
  - `input_digest`: base `16d19588ceed1cf45851c10f21b5ceb2ddbe3d566b19ed40101e1eede254aa46`, target `8f84e7ec1db7ee4f5e5612104182b77f51396cf1fbd26ea45752031e70e5af0e`
- **범위**: 비교기의 실데이터 확인이다. 평가 실행이 아니며 동결 평가(EVALUATION_PLAN v1.0, FRZ-001)와 MEAS-003·004 수치는 바뀌지 않는다
- **lab 상태**: `main` `8f9000f`(`7b9beaa` + 빈 커밋 1), PR #5 closed(not merged), 새 아티팩트 만료 2027-01-07
- **증거**: `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/52918491435`·`52918548498`(Git 제외), `D:\dev-tmp\n03-real\`(`compare/comparison.json`·`comparison.md`, `analyze-52918491435`, `analyze-52918548498`, `analyze-gate`, 저장소 밖)

## MEAS-006 T-402 실시간 데모 녹화 (합성 run 1건, v0.2, DEC-046)
- **실행**: 오너가 2026-12-28 05:43 KST에 데모 블록(`D:\dev-tmp\demo\demo-owner-block.ps1`, DEPLOYMENT 10-3 기반, PS 5.1 파서 오류 0, `--llm fake` 리허설 통과)을 장면별로 붙여 넣으며 화면을 녹화했다. 실제 전송은 합성 run 9000001(ROLE SYNTHETIC) 1건이다. GT-REAL·보관본 run은 쓰지 않았다
- **결과**: provider 호출 1, HTTP 200, `ACCEPTED`, 지연 7,155ms, 판정 `FAIL` 유지. 전송 감사 `ALLOWED`·잔여 탐지 0·pack 927자. LLM 답은 `TO_INVESTIGATE`·`LOW`(base·변경 파일이 없어 제품·테스트 결함을 가를 근거 없음, MEAS-002와 같은 방향). `--llm none` 리포트와 1~3절이 같다(Main 재확인)
- **공개**: 출력에서 URL 호스트·릴리즈 주소 형식·API 키 헤더·토큰 패턴·사용자 경로·메일 주소 0건(Main 패턴 검사)을 확인하고 `examples/demo/`(offline·live 리포트, summary, live logs 3개)에 실었다
- **장면 5·6 화면 줄 없음(2026-12-28)**: 오너가 두 장면을 실행했지만 화면 줄을 적기 전에 창을 닫았다. 다시 실행하지 않았다(배포 중지·키 폐기 뒤라 같은 조건으로 다시 돌릴 수 없고, 필요도 없다). 대신 확인한 것
  - 장면 5(누출): 출력 폴더 전체에 URL이 하나도 없다(호스트 0건이라 릴리즈 주소·호스트가 들어 있을 수 없다). Windows 사용자 이름·컴퓨터 이름 0건(Main이 같은 PC의 값으로 대조, 값은 출력하지 않음). 토큰 패턴·키 헤더 0건. API 키 값 자체는 대조하지 못했지만, 키는 이미 폐기되어 남아 있어도 쓸 수 없다
  - 장면 6(환경변수 삭제): 키·주소는 그 창의 프로세스 환경변수(`Process` 범위)에만 넣었으므로 창을 닫으면 함께 사라진다. 디스크·사용자 환경변수에는 쓰지 않았다(블록 설계)
- **모니터링 대조(오너 2026-12-28)**: 데모 시간대 호출 수 1건 = 200 응답 1건. 모르는 호출 없음
- **README 시연 영상(2026-12-28, Main 편집)**: 원본 녹화(161초)를 ffmpeg(휴대용 공식 빌드, 저장소 밖)로 62초 편집본(1920×1080, 무음, 4.6MB)으로 만들었다. 오너가 GitHub 편집기로 올렸고 README는 첨부 주소만 링크한다(저장소에 영상 파일 없음)
  - 뺀 구간: be-myagent 콘솔(계정 메일이 보임, 원본 81~84.5초), 바탕화면(43~44.4초), 붙여넣기 경고창 3개, 입력 대기. 응답 대기(원본 109~117.3초)는 4배속이고 화면에 "응답 대기 4배속 (실제 약 9초)"로 적었다
  - 확인: 자른 지점은 원본 프레임 번호로 대조했다. 편집본 카드 영역 밝기 최대 41/255(흰 콘솔 화면 없음), 0.5초 간격 전체 프레임에 경고창·바탕화면 없음. 화면에 남은 값은 `*`로 가린 키·주소와 `D:\dev-tmp\demo\…` 출력 경로(사용자 이름 없음)다. 엔딩 카드 수치는 MEAS-004 그대로다(test 정확도 0.71·규칙만 0.29, 실제 실패 6건 중 1건, False PASS 0)

## SIM-001 분류 규칙 v1.1 시뮬레이션 (DEC-047·DEC-048, 코드 미반영, 독립 평가 아님)
- **성격**: T-209 결과를 본 뒤 만든 규칙을 저장된 출력에 적용한 **사후 시뮬레이션**이다. 코드·프롬프트·릴리즈는 바꾸지 않았고 새 LLM 호출은 0이다. 낙관 편향이 있어 성능 주장에 쓰지 않는다. 주 결과는 MEAS-004(v1.0)다
- **방법**: 저장소 밖 스크립트(`D:\dev-tmp\t209\sim-v11\sim.py`)가 `predictions.jsonl`을 고쳐 쓰고, 채점은 `qa-agent eval score`(동결 라벨·split 해시)로 했다. 라벨은 규칙 입력에 쓰지 않았고 pack의 결정적 사실만 썼다
  - ① pack `check_status`가 NOT_RUN인 케이스는 NOT_RUN(B1·B2·B3, 규칙 층이라 모든 조건)
  - ② B2·B3에서 LLM이 FLAKY를 답했고 pack `attempts`에 PASSED가 없으면 TO_INVESTIGATE
- **바뀐 행**: test는 ① INJ-N02·INJ-N04(B1 1회, B2·B3 각 3회), ② REAL-03·REAL-04(B3 3회). dev(T-208)는 바뀐 행 0(predictions `89a7f665…` 그대로, 회귀 없음)
- **결과(test 24건, 3회 평균)**

| 조건 | macro-F1 v1.0 → 시뮬레이션 | 정확도 | 기권률 | 선택 정확도 | False PASS |
|---|---|---|---|---|---|
| B1 | 0.45 → 0.55 | 0.29 → 0.38 | 0.71 → 0.63 | 1.00 → 1.00 | 0 |
| B2 | 0.61 → 0.71 | 0.43 → 0.51 | 0.57 → 0.49 | 1.00 → 1.00 | 0 |
| B3 | 0.72 → 0.89 | 0.71 → 0.79 | 0.08 → 0.17 | 0.77 → 0.95 | 0 |

- **해석**: ①은 규칙 층이라 B1·B2도 같이 오른다(조건 간 차이는 비슷하게 남는다). ②는 오답 2건을 기권으로 바꿀 뿐이라 B3 정확도는 ①만큼만 오르고 선택 정확도가 오른다. GT-INJ B3 macro-F1이 1.00이 되는 것은 이 규칙이 test 오답에 맞춰졌다는 신호로 읽는다. GT-REAL B3 정확도는 0.17 그대로다(REAL-05 pack 밖 원인, REAL-01·06 단발 실패는 이번 규칙 범위 밖)
- **다시 계산하지 않은 것**: 호출 수·절감률·지연·근거 유효율(①이면 N02·N04의 B2·B3 호출 12회가 줄지만 기록은 v1.0 실행 그대로다)
- **증거**: `D:\dev-tmp\t209\sim-v11\{test,dev}\`(predictions.jsonl·score.json), test 시뮬레이션 predictions `00b7ed5e…`

## FRZ-001 EVALUATION_PLAN v1.0 동결 (DEC-043 3, DEC-044, REV-036 §7)
- **대상**: `docs/planning/EVALUATION_PLAN.md` v1.0. 동결 전 main `682d0f2`(FU-012·T-207b·FU-013 병합 뒤)
- **sha256**: `957580b7374e5848af24e1259072872d12feb329fc3f30a2ea00ea8e1f348718` (저장소에 커밋된 LF 내용 기준. 확인: `git show <commit>:docs/planning/EVALUATION_PLAN.md | sha256sum`. Windows 작업 사본은 CRLF일 수 있어 파일을 바로 해시하면 다르다)
- **v0.10과 다른 점**: §2 PR base 선택 규칙, §2 live 실행 동결 기준(RN-4), §3 B1·B3 step 로그 입력(FU-012·FU-013), §8 채점 schema 4. 선택 규칙(§5-2)·지표·split·라벨은 바꾸지 않았다
- **시점**: 라벨 동결(REV-031, 2026-12-26)보다 늦다. 실제 LLM 결과는 아직 없다(T-208 전). dev split의 비 LLM(`none`·`fake`) 실행값은 구현·검수 중에 보았고 튜닝에는 쓰지 않았다
- **이후 규칙**: 이 문서를 바꾸면 변경 이력에 사유를 적고 결과 문서에 공개한다(문서 머리말)

## REV-038 T-302 REVISE 1회차 좁힌 재검수 (L2, DEC-045)
- **일자·세션**: 2026-12-27, REVIEW(Opus 5.5). REV-035 검수자의 같은 세션이 이어 맡았다(좁힌 재검수, DEC-045). 구현 세션과는 분리되어 있다.
- **대상**: `s-d/t-302-loader` merge `f86718d`(origin/main `fd36ea9`, 충돌 0) + 수정 `e2d847a`(5파일 +322/−32). 범위 원본은 TASKS T-302 "REVISE 1회차 범위" ①~⑧이다.
- **판정**: **PASS**(blocker 0, should-fix 0, 새 nit 0)
- **확인**
  - 범위: 수정 5파일은 모두 허용 경로다. merge는 main 위에 T-302 원래 diff를 그대로 얹은 것이다(diff 동치).
  - SF-1(run 단위 analysis_id 가드)
    - probe_cli F6a·b·c PASS: 이전 F6b·F6c는 rc 0·행 유실이었고, 지금은 rc 1·2→2다.
    - probe_sf1 6/6: 다시 연결된 기록 거부, 일부 누락 거부, discard 0행·TO_INVESTIGATE, 오탐 없음
  - SF-2(필드 형식): TASKS ② 기준 F4' 8/8. 결과는 rc 2, `analysis log line 2: invalid field <name>`, 값 0, DB 접속 0, 적재 0이다.
  - F4 판정식 변경(Main 판정)에 반대하지 않는다. REV-035 부록 A 지시가 "exit 2, DB 접속 전"이었다.
  - SF-3: 실데이터 NULL·NONE 클러스터 47 → 0
  - SF-4·N-1~N-3
  - 변이 10/10 KILLED: 이전 생존 M2·M3·M8·M12와 새 M17~M22(SF-1 2, SF-2 3, SF-3 1)
  - probe_lib 32/32, probe_survivors 실제 코드 전부 True
- **회귀**: ruff check·format 통과. pytest DB 없음 3404 passed·24 skipped, DB 있음 3428 passed. CI 52102754531 success.
- **실데이터**: 보관 8 + INJ 27 run을 두 번 적재했다. 테이블별 행 수(ci_run 35, test_result 15489, failure_cluster 56 등), `ci_run.id`, 판정이 같다.
- **데이터 안전**: 추가 줄 비밀 0(합성 값만). MANIFEST 145 OK. 개발 DB `qa_agent` 불변, 임시 DB 잔여 0, lab store 불변
- **남은 것**: FU-014(rebuild가 수집 run step 로그를 읽음. FU-012가 main에 있어 그때까지 GT-INJ 클러스터는 analyze와 다를 수 있다). ARCHITECTURE category·analysis 재적재 문구 갱신(Main)
- **증거**: `D:\dev-tmp\review-d-t302\recheck\`(REVIEW-report.md, scripts\, out\)
- **Main 판정(2026-12-27)**: PASS를 받아들이고 병합했다(PR #98, `bbf7268`). F4 판정식은 TASKS ② 기준(rc 2, 줄 번호·필드 이름만, DB 접속 0, 적재 0)이 맞다고 본 Main 판정을 검수가 받아들였다. 병합된 main에서 ruff 통과, pytest 3404 passed / 24 skipped(DB 없음), MANIFEST 145 OK였다. ARCHITECTURE 데이터 모델·store 줄과 FOUNDATION 재현 명령을 REV-035 §6·REV-038 제안대로 고쳤다. FU-014(rebuild의 수집 run step 로그)가 남았다.

## 병렬 실행 지표 (DEC-014, 줄기 A·B·C 첫 Task)
시각은 2026-12-21 KST이고 GitHub PR 기록 기준이다. 줄기 세션의 시작 시각은 기록하지 않아 구현 소요 시간은 미정이다.

| 줄기 | Task | PR 생성 | 병합 | 검수 회차 | 수정 커밋 |
|---|---|---|---|---|---|
| A | T-103 | 18:33 | 20:05 | 1 + Main 재검증 | 1 |
| B | T-106 | 18:49 | 20:23 | 3 | 2 |
| C | T-201 | 18:41 | 19:46 | 1 | 0 |

- 병합 충돌: 0건(세 PR 동시 병합 시험 포함)
- 계약(`domain`) 변경: 0건
- 잘못된 import 경로 검출: 0건
- 줄기 보고와 재검증 결과의 불일치: 3건
  - T-103: "크기 초과 파일은 읽지 않음" 테스트의 효력
  - T-106: 코퍼스 "전부 마스킹"이 실제 누출 형태를 포괄하지 못함
  - T-106: 48,000자 성능 주장
- 검수 대기 지연: 독립 검수 중 사용량 한도로 약 1회 중단 후 재개. 소요 시간은 측정하지 않았다.
- 측정하지 않은 단축 효과는 주장하지 않는다.
