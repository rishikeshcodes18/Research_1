from pathlib import Path

import numpy as np
import pytest

from wsnsim.sending import (
    SendRule,
    decide_sends,
    first_packet_rounds,
    hesitant_rule,
    new_send_memory,
    paper_rule,
    plain_rule,
)
from wsnsim.settings import load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")
PAPER = SETTINGS.paper
RULE = paper_rule(PAPER)
QUIET = (25.0, 50.0, 60.0)
HOT = (36.0, 50.0, 60.0)


def decide(
    reading: tuple[float, float, float],
    round_number: int = 2,
    last: tuple[float, float, float] | None = None,
    last_round: int = 1,
    alive: bool = True,
) -> tuple[bool, list[float], int]:
    last_sent = np.array([last or reading])
    memory = new_send_memory(1, RULE, np.random.default_rng(1))
    memory[0][0] = last_round
    sends = np.array([True])
    decide_sends(
        round_number, np.array([reading]), np.array([alive]), RULE, last_sent, memory, sends
    )
    return bool(sends[0]), last_sent[0].tolist(), int(memory[0][0])


def run_node(
    rule: SendRule, readings: list[tuple[float, float, float]]
) -> list[tuple[bool, list[float]]]:
    last_sent = np.array([readings[0]])
    memory = new_send_memory(1, rule, np.random.default_rng(1))
    sends = np.zeros(1, dtype=np.bool_)
    result = []
    for number, reading in enumerate(readings, start=1):
        decide_sends(number, np.array([reading]), np.array([True]), rule, last_sent, memory, sends)
        result.append((bool(sends[0]), last_sent[0].tolist()))
    return result


def send_rounds(rule: SendRule, readings: list[tuple[float, float, float]]) -> list[int]:
    return [number for number, (sent, _) in enumerate(run_node(rule, readings), 1) if sent]


def with_timer(timer_rounds: int, window: int = 1) -> SendRule:
    plain = SETTINGS.sending.plain.model_copy(
        update={"timer_rounds": timer_rounds, "window": window}
    )
    return plain_rule(PAPER, SETTINGS.sending.model_copy(update={"plain": plain}))


def reference_paper_rule(
    round_number: int, reading: np.ndarray, last_sent: np.ndarray, last_round: int
) -> bool:
    temperature, moisture, humidity = reading
    crossed = (
        temperature >= PAPER.rigid_temperature
        or moisture <= PAPER.rigid_moisture
        or humidity <= PAPER.rigid_humidity
    )
    changed = any(abs(reading[q] - last_sent[q]) >= PAPER.mild_limits[q] for q in range(3))
    return bool(crossed or changed or round_number - last_round >= PAPER.timer_rounds)


def test_paper_settings_decide_like_the_paper_rule_for_every_node_and_round() -> None:
    nodes, rounds = 40, 600
    rng = np.random.default_rng(3)
    steps = rng.normal(0.0, (1.0, 2.5, 2.5), (rounds, nodes, 3))
    walk = np.clip((30.0, 40.0, 40.0) + np.cumsum(steps, axis=0), (20, 15, 15), (42, 70, 80))
    death = rng.integers(rounds // 2, rounds * 2, nodes)
    memory = new_send_memory(nodes, RULE, np.random.default_rng(1))
    expected_rounds = memory[0].copy()
    last_sent, expected_sent = walk[0].copy(), walk[0].copy()
    sends = np.zeros(nodes, dtype=np.bool_)
    total = 0
    for t in range(rounds):
        alive = t < death
        decide_sends(t + 1, walk[t], alive, RULE, last_sent, memory, sends)
        for node in range(nodes):
            expected = bool(alive[node]) and reference_paper_rule(
                t + 1, walk[t, node], expected_sent[node], expected_rounds[node]
            )
            if expected:
                expected_sent[node] = walk[t, node]
                expected_rounds[node] = t + 1
            assert sends[node] == expected, (t + 1, node)
        np.testing.assert_array_equal(last_sent, expected_sent)
        np.testing.assert_array_equal(memory[0], expected_rounds)
        total += sends.sum()
    assert 0 < total < nodes * rounds


@pytest.mark.parametrize("crossed", [HOT, (25.0, 30.0, 60.0), (25.0, 50.0, 30.0)])
def test_limit_that_stays_crossed_is_sent_once(crossed: tuple[float, float, float]) -> None:
    readings = [(34.0, 31.0, 31.0)] * 3 + [crossed] * 200
    assert send_rounds(with_timer(1000), readings) == [4]


def test_limit_is_sent_again_when_the_flag_changes() -> None:
    cool = (34.0, 50.0, 60.0)
    readings = [cool] * 3 + [HOT] * 5 + [cool] * 5 + [HOT] * 5
    assert send_rounds(with_timer(1000), readings) == [4, 9, 14]


def test_timer_still_repeats_a_crossed_limit_in_the_plain_rule() -> None:
    sent = send_rounds(with_timer(20), [HOT] * 100)
    assert sent[0] == 1
    assert set(np.diff(sent[1:]).tolist()) == {20}


def test_plain_rule_averages_the_last_window_readings() -> None:
    readings = [(20.0, 50.0, 60.0)] * 4 + [(36.0, 50.0, 60.0)] * 4
    result = run_node(with_timer(1000, window=4), readings)
    assert [sent for sent, _ in result] == [False] * 4 + [True, True, True, True]
    assert [values[0] for _, values in result[4:]] == [24.0, 28.0, 32.0, 36.0]


def test_window_uses_only_the_readings_taken_so_far() -> None:
    result = run_node(with_timer(1000, window=4), [QUIET, (33.0, 50.0, 60.0)])
    assert result[1] == (True, [29.0, 50.0, 60.0])


def test_window_never_exceeds_the_reading_memory() -> None:
    assert with_timer(1000, window=100)[3] == SETTINGS.sending.reading_memory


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


def with_wide_rule(hesitant: bool = False) -> SendRule:
    wide = (100.0, 100.0, 100.0)
    if hesitant:
        rule = SETTINGS.sending.hesitant.model_copy(
            update={"mild_limits": wide, "timer_rounds": 1000, "noise_factor": 0.0, "max_window": 1}
        )
        return hesitant_rule(PAPER, SETTINGS.sending.model_copy(update={"hesitant": rule}))
    rule = SETTINGS.sending.plain.model_copy(
        update={"mild_limits": wide, "timer_rounds": 1000, "window": 1}
    )
    return plain_rule(PAPER, SETTINGS.sending.model_copy(update={"plain": rule}))


@pytest.mark.parametrize("hesitant", [False, True])
def test_overlapping_crossings_are_not_masked(hesitant: bool) -> None:
    readings = [
        (30.0, 40.0, 50.0),
        (30.0, 25.0, 50.0),
        (30.0, 24.0, 50.0),
        (36.0, 24.0, 50.0),
        (36.0, 24.0, 50.0),
        (36.0, 24.0, 25.0),
        (36.0, 24.0, 25.0),
    ]
    assert send_rounds(with_wide_rule(hesitant), readings) == [2, 4, 6]


@pytest.mark.parametrize("hesitant", [False, True])
def test_resetting_one_flag_does_not_reset_others(hesitant: bool) -> None:
    readings = [
        (30.0, 40.0, 50.0),
        (30.0, 25.0, 50.0),
        (36.0, 25.0, 50.0),
        (30.0, 25.0, 50.0),
        (30.0, 25.0, 50.0),
        (36.0, 25.0, 50.0),
    ]
    memory = new_send_memory(1, with_wide_rule(hesitant), np.random.default_rng(1))
    last_sent = np.array([readings[0]])
    sends = np.zeros(1, dtype=np.bool_)
    fired = []
    for number, reading in enumerate(readings, start=1):
        decide_sends(
            number,
            np.array([reading]),
            np.array([True]),
            with_wide_rule(hesitant),
            last_sent,
            memory,
            sends,
        )
        if sends[0]:
            fired.append(number)
        if number == 4:
            assert memory[1][0].tolist() == [False, True, False]
    assert fired == [2, 3, 4, 6]


def test_independent_crossings_and_clean_repeatable_memory() -> None:
    rule = with_wide_rule(False)
    first = new_send_memory(3, rule, np.random.default_rng(7))
    second = new_send_memory(3, rule, np.random.default_rng(7))
    assert first[1].shape == (3, 3)
    assert not first[1].any()
    np.testing.assert_array_equal(first[1], second[1])
    for reading in ((36.0, 40.0, 50.0), (30.0, 25.0, 50.0), (30.0, 40.0, 25.0)):
        readings = [(30.0, 40.0, 50.0), reading, reading]
        assert send_rounds(rule, readings) == [2]
