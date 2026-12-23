# JUnit fixtures (T-102)

Byte-identical copies of archived GitHub Actions artifacts from the read-only SUT
(`MyungjuKim0524/AcademyMessageManager`), taken from `evidence-archive/`. Nothing was edited,
so the aggregates in AC-005 hold on the full files. To verify a copy, compare its sha256 with the
entry for the same path in `evidence-archive/MANIFEST.sha256`
(`runs/<run>/artifacts/<artifact>/<file>`) and with the table below.

| fixture | source run | used by | bytes | sha256 |
|---|---|---|---|---|
| `run-50702947696/pytest-unit.xml` | 50702947696 | AC-005 aggregates | 31381 | `f9584560bc4c638c785d6265315248df472998e9ad4d1518cdb85140d8c76aaa` |
| `run-50702947696/pytest-postgres.xml` | 50702947696 | AC-005 aggregates | 20162 | `9dd11a72bc9df8a270228d567d1709d1955b65f763e222d910d32e9f6a7617d2` |
| `run-50702947696/vitest.xml` | 50702947696 | AC-005 aggregates | 230610 | `9032d0ef6732c14efc165d4a052f371bb8e3fa16934e23bca924d762434c4011` |
| `run-50702947696/playwright.xml` | 50702947696 | AC-005 aggregates | 1474 | `b7963c237c57455b8c17f673f2f42e5dbcf83e98c7af3e590cb5f98d40138da3` |
| `run-50130672035/playwright.xml` | 50130672035 | AC-006 Korean case names, 1 failure | 4938 | `204ceb0761a243b6bd17ce5afacae78540b5f44c5f38f3629e8156bc7fead24d` |
| `run-50083115790/pytest-postgres.xml` | 50083115790 | real pytest failure | 21983 | `5ee01c103db019b3e58440072bc24859967fa739ed2cdd98fa3f89b722bc1623` |
| `run-50027729111/vitest-attempt1.xml` | 50027729111 (`junit-frontend-1`) | AC-013 attempt 1, 1 real failure | 229058 | `74b43b8935e0ab9544551a2cbb7049babc702365051f47fa27382e0c4cc0c2da` |
| `run-50027729111/vitest-attempt2.xml` | 50027729111 (`junit-frontend-2`) | AC-013 attempt 2, all passed | 228276 | `0baa612ce48be03bde7dde18f9f6a93bfe6410e376afca8c7405affb761141eb` |

## Privacy scan (before commit)

Scanned for e-mail, Korean phone and resident-number shapes, GitHub/OpenAI/AWS tokens, bearer
values, `password=`-style assignments, local user paths and personal identifiers. No real personal
data or secrets were found. The remaining matches are synthetic parameters that live in the SUT's
public test names and are kept as-is:

- `*.example.invalid` addresses (reserved TLD) and `203.0.113.x` / `198.51.100.x` (documentation ranges)
- loopback `127.0.0.1` database URLs with placeholder credentials such as `secret`, `x`, `***`
- `/home/runner/...` CI paths

## Not here

Shapes the archive does not contain (`<error>`, nested suites, missing attributes, hostile XML)
are built inline in `tests/unit/parsers/test_junit_adapters.py` from synthetic strings.
