from pathlib import Path

import numpy as np
import pytest

from wsnsim.hesitation import (
    hesitation,
    intuitionistic_values,
    update_noise_variance,
    window_length,
)
from wsnsim.sending import (
    SendRule,
    decide_sends,
    hesitant_rule,
    new_send_memory,
    plain_rule,
)
from wsnsim.settings import load_settings

SETTINGS = load_settings(Path(__file__).parents[1] / "config.yaml")
PAPER = SETTINGS.paper
SENDING = SETTINGS.sending
QUIET = (25.0, 50.0, 60.0)


def hesitant_with(
    timer_rounds: int = 1000,
    max_window: int = 10,
    noise_factor: float = 1.0,
    **sending_changes: float,
) -> SendRule:
    hesitant = SENDING.hesitant.model_copy(
        update={
            "timer_rounds": timer_rounds,
            "max_window": max_window,
            "noise_factor": noise_factor,
        }
    )
    changes = {"hesitant": hesitant, **sending_changes}
    return hesitant_rule(PAPER, SENDING.model_copy(update=changes))


def noisy_walk(rounds: int, nodes: int) -> np.ndarray:
    rng = np.random.default_rng(3)
    steps = rng.normal(0.0, (0.3, 0.8, 0.8), (rounds, nodes, 3))
    walk = (30.0, 40.0, 40.0) + np.cumsum(steps, axis=0)
    jitter = rng.normal(0.0, (1.0, 2.5, 2.5), (rounds, nodes, 3))
    return np.clip(walk, (20, 15, 15), (42, 70, 80)) + jitter


def test_zero_noise_estimate_decides_like_the_plain_rule_with_window_one() -> None:
    nodes, rounds = 30, 600
    walk = noisy_walk(rounds, nodes)
    hesitant = hesitant_with(timer_rounds=20, noise_warmup_rounds=0, noise_weight=0.0)
    values = SENDING.hesitant
    plain_values = SENDING.plain.model_copy(
        update={"mild_limits": values.mild_limits, "timer_rounds": 20, "window": 1}
    )
    plain = plain_rule(PAPER, SENDING.model_copy(update={"plain": plain_values}))
    alive = np.ones(nodes, dtype=np.bool_)
    memories = [
        new_send_memory(nodes, rule, np.random.default_rng(1)) for rule in (hesitant, plain)
    ]
    last_sent = [walk[0].copy(), walk[0].copy()]
    sends = [np.zeros(nodes, dtype=np.bool_), np.zeros(nodes, dtype=np.bool_)]
    total = 0
    for t in range(rounds):
        for i, rule in enumerate((hesitant, plain)):
            decide_sends(t + 1, walk[t], alive, rule, last_sent[i], memories[i], sends[i])
        np.testing.assert_array_equal(sends[0], sends[1])
        np.testing.assert_array_equal(last_sent[0], last_sent[1])
        total += sends[0].sum()
    assert not memories[0][3].any()
    assert 0 < total < nodes * rounds


def test_sensor_with_six_times_the_noise_gets_a_longer_window() -> None:
    rounds = 600
    spread = np.array((0.4, 1.0, 1.0))
    draws = np.random.default_rng(5).standard_normal((rounds, 2, 3))
    readings = QUIET + draws * np.stack((spread, 6 * spread))
    rule = hesitant_with()
    memory = new_send_memory(2, rule, np.random.default_rng(1))
    last_sent, sends = readings[0].copy(), np.zeros(2, dtype=np.bool_)
    for t in range(rounds):
        decide_sends(t + 1, readings[t], np.ones(2, dtype=np.bool_), rule, last_sent, memory, sends)
    mild_limits, noise_factor, max_window = rule[1], rule[6], rule[7]
    for q in range(3):
        good, bad = (
            window_length(
                hesitation(np.sqrt(memory[3][node, q]), noise_factor, mild_limits[q]), max_window
            )
            for node in range(2)
        )
        assert good < bad


@pytest.mark.parametrize("max_window", [1, 10])
def test_noise_estimate_matches_a_reference_across_the_warmup(max_window: int) -> None:
    warmup, weight = 8, 0.1
    readings = noisy_walk(30, 1)
    rule = hesitant_with(
        max_window=max_window,
        reading_memory=max_window,
        noise_warmup_rounds=warmup,
        noise_weight=weight,
    )
    memory = new_send_memory(1, rule, np.random.default_rng(1))
    last_sent, sends = readings[0].copy(), np.zeros(1, dtype=np.bool_)
    z = readings[:, 0]
    samples, expected = [], np.zeros(3)
    for number in range(1, len(readings) + 1):
        t = number - 1
        decide_sends(number, readings[t], np.array([True]), rule, last_sent, memory, sends)
        if number >= 3:
            samples.append((z[t] - 2 * z[t - 1] + z[t - 2]) ** 2 / 6)
            if number <= warmup:
                expected = np.mean(samples, axis=0)
            else:
                expected = expected + weight * (samples[-1] - expected)
        np.testing.assert_allclose(memory[3][0], expected, rtol=1e-12)


def test_noise_estimate_starts_with_the_third_reading() -> None:
    history = np.array([(1.0, 2.0, 3.0), (4.0, 4.0, 4.0), (0.0, 0.0, 0.0)])
    variance = np.zeros(3)
    update_noise_variance(2, history, variance, 200, 0.005)
    assert not variance.any()
    history[2] = (13.0, 6.0, 5.0)
    update_noise_variance(3, history, variance, 200, 0.005)
    np.testing.assert_allclose(variance, (6.0**2 / 6, 0.0, 0.0))


@pytest.mark.parametrize(
    ("hesitancy", "max_window", "expected"),
    [(0.0, 10, 1), (0.04, 10, 1), (0.05, 10, 2), (0.5, 10, 6), (0.5, 5, 4), (1.0, 10, 11)],
)
def test_window_length(hesitancy: float, max_window: int, expected: int) -> None:
    assert window_length(hesitancy, max_window) == expected


def test_hesitation_formula() -> None:
    assert hesitation(2.0, 0.5, 4.0) == pytest.approx(np.sqrt(2) / (np.sqrt(2) + 4.0))
    assert hesitation(0.0, 0.67, 4.0) == 0.0
    assert hesitation(0.0, 0.67, 0.0) == 0.0


def test_hesitant_window_never_exceeds_the_reading_memory() -> None:
    assert hesitant_with(max_window=100)[3] == SENDING.reading_memory
    assert hesitant_with(max_window=10)[3] == 11


def test_each_quantity_is_averaged_over_its_own_window() -> None:
    rule = hesitant_with(timer_rounds=1, noise_warmup_rounds=0, noise_weight=0.0)
    memory = new_send_memory(1, rule, np.random.default_rng(1))
    memory[3][0] = (0.0, 25.0, 10000.0)
    noise = np.sqrt(memory[3][0])
    windows = [window_length(hesitation(noise[q], rule[6], rule[1][q]), rule[7]) for q in range(3)]
    assert windows[0] == 1 < windows[1] < windows[2]
    readings = np.random.default_rng(2).normal(QUIET, 1.0, (20, 3))
    last_sent, sends = readings[:1].copy(), np.zeros(1, dtype=np.bool_)
    for number in range(1, len(readings) + 1):
        current = readings[number - 1 : number]
        decide_sends(number, current, np.array([True]), rule, last_sent, memory, sends)
    expected = [readings[-windows[q] :, q].mean() for q in range(3)]
    np.testing.assert_allclose(last_sent[0], expected)


@pytest.mark.parametrize(
    ("value", "crossed_changed", "expected"),
    [
        (25.0, False, (0.0, 0.75, 0.25)),
        (26.0, False, (0.1875, 0.5625, 0.25)),
        (33.0, False, (0.75, 0.0, 0.25)),
        (25.0, True, (0.75, 0.0, 0.25)),
    ],
)
def test_intuitionistic_values_add_up_to_one(
    value: float, crossed_changed: bool, expected: tuple[float, float, float]
) -> None:
    values = intuitionistic_values(0.25, value, 25.0, 4.0, crossed_changed)
    assert values == pytest.approx(expected)
    assert sum(values) == pytest.approx(1.0)
