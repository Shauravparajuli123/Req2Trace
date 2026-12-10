"""The example objects of guide D.10-D.16 (saved in data/contract_examples/) are valid under shared/schemas."""
from pathlib import Path

import pytest

from shared.io import read_items

EX = Path(__file__).resolve().parents[2] / "data" / "contract_examples"


@pytest.mark.parametrize("name", sorted(p.name for p in EX.glob("*.json")))
def test_guide_example_is_valid(name):
    assert read_items(EX / name)
