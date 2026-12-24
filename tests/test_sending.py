from pathlib import Path

import numpy as np
import pytest

from wsnsim.sending import decide_sends, first_packet_rounds, paper_rule
from wsnsim.settings import load_settings

PAPER = load_settings(Path(__file__).parents[1] / "config.yaml").paper
RULE = paper_rule(PAPER)
QUIET = (25.0, 50.0, 60.0)


def decide(
    reading: tuple[float, float, float],
    round_number: int = 2,
    last: tuple[float, float, float] | None = None,
    last_round: int = 1,
    alive: bool = True,
) -> tuple[bool, list[float], int]:
    last_sent = np.array([last or reading])
    rounds = np.array([last_round])
    sends = np.array([True])
    decide_sends(
        round_number, np.array([reading]), np.array([alive]), RULE, last_sent, rounds, sends
    )
    return bool(sends[0]), last_sent[0].tolist(), int(rounds[0])


def test_quiet_reading_is_not_sent() -> None:
    assert decide((26.0, 50.0, 60.0), last=QUIET) == (False, list(QUIET), 1)


@pytest.mark.parametrize("reading", [(35.0, 50.0, 60.0), (25.0, 30.0, 60.0), (25.0, 50.0, 30.0)])
def test_rigid_limit_sends_every_round_it_stays_crossed(
    reading: tuple[float, float, float],
) -> None:
    assert decide(reading) == (True, list(reading), 2)
    assert decide(reading, round_number=3, last_round=2)[0]


@pytest.mark.parametrize(
    "reading",
    [(29.0, 50.0, 60.0), (21.0, 50.0, 60.0), (25.0, 60.0, 60.0), (25.0, 50.0, 50.0)],
)
def test_change_of_a_mild_limit_sends(reading: tuple[float, float, float]) -> None:
    assert decide(reading, last=QUIET) == (True, list(reading), 2)


def test_timer_sends_after_timer_rounds() -> None:
    assert not decide(QUIET, round_number=5, last_round=1)[0]
    assert decide(QUIET, round_number=6, last_round=1) == (True, list(QUIET), 6)


def test_dead_node_sends_nothing_and_keeps_its_memory() -> None:
    assert decide((40.0, 10.0, 10.0), last=QUIET, alive=False) == (False, list(QUIET), 1)


def test_timers_start_staggered() -> None:
    starts = first_packet_rounds(1000, 5, np.random.default_rng(1))
    assert sorted(set(starts.tolist())) == [-4, -3, -2, -1, 0]
