"""The DEPLOYMENT.md schema table (typed into the be-myagent card) must match TriageOutput."""

import re
from pathlib import Path

from qa_agent.domain.models import TriageOutput

DOC = Path(__file__).resolve().parents[3] / "docs" / "engineering" / "DEPLOYMENT.md"


def _schema_rows() -> dict[str, tuple[str, str]]:
    text = DOC.read_text(encoding="utf-8")
    section = text.split("### 5.")[1].split("### 6.")[0]
    rows = {}
    for line in section.splitlines():
        cells = [c.strip().strip("*") for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and re.fullmatch(r"[a-z_]+", cells[0]):
            rows[cells[0]] = (cells[2], cells[3])
    return rows


def test_table_fields_match_triage_output():
    assert set(_schema_rows()) == set(TriageOutput.model_fields)


def test_as_list_and_type_match_model_annotations():
    for name, (type_, as_list) in _schema_rows().items():
        annotation = str(TriageOutput.model_fields[name].annotation)
        assert as_list in {"True", "False"}, (name, as_list)
        assert (as_list == "True") == annotation.startswith("list["), name
        assert type_ == ("bool" if annotation == "<class 'bool'>" else "str"), name
