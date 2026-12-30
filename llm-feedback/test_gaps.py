"""Run with: python -m pytest test_gaps.py"""
import pytest
import yaml

from gaps import assess, noticed
from scenarios import GAPS, NEW, with_gap


@pytest.mark.parametrize("gap", GAPS, ids="/".join)
def test_each_gap_changes_the_text(gap):
    assert with_gap(gap) != NEW[gap[0]]["text"]


def test_questions():
    model = NEW["greenhouse"]["model"]
    gap = ("greenhouse", "rule")
    right = {"about": "Greenhouse.open_roof", "decision": "event", "question": "?"}
    text = yaml.safe_dump(model | {"questions": [right]})
    assert assess(text, True) == {"errors": [], "questions": [right]}
    assert "unknown section" in assess(text, False)["errors"][0]
    assert assess(yaml.safe_dump(model | {"questions": ["what?"]}), True)["errors"]
    assert assess(yaml.safe_dump(model | {"questions": []}), True) == {"errors": [], "questions": []}
    assert noticed([right], gap, model) and not noticed([right | {"decision": "access"}], gap, model) and not noticed([right | {"about": "CropBed.area"}], gap, model)
    assert noticed([{"about": "belongs_to", "decision": "cardinality"}], ("greenhouse", "decision"), model)
