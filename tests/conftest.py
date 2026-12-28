import pytest

from tests.handoff_support import EXPERIMENT, Clock
from tiny_capacity_lab.handoff import Ledger


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def ledger(tmp_path, clock):
    with Ledger(tmp_path / "ledger.sqlite", EXPERIMENT, clock=clock) as opened:
        yield opened
