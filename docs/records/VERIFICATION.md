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
| MEAS-001 | T-108 스파이크 측정(v0.2) | U + 분석 세션 | L2 | 측정 완료, 미측정 항목 있음 | N/A(문서 기록) |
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
