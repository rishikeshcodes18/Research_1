import numpy as np
from numba import njit


@njit(cache=True)
def update_noise_variance(
    round_number: int,
    history: np.ndarray,
    variance: np.ndarray,
    warmup_rounds: int,
    weight: float,
) -> None:
    if round_number < 3:
        return
    capacity = len(history)
    rate = 1.0 / (round_number - 2) if round_number <= warmup_rounds else weight
    for q in range(len(variance)):
        newest = history[(round_number - 1) % capacity, q]
        previous = history[(round_number - 2) % capacity, q]
        oldest = history[(round_number - 3) % capacity, q]
        sample = (newest - 2.0 * previous + oldest) ** 2 / 6.0
        variance[q] += rate * (sample - variance[q])


@njit(cache=True)
def hesitation(noise: float, noise_factor: float, mild_limit: float) -> float:
    spread = noise_factor * noise * np.sqrt(2.0)
    if spread == 0.0:
        return 0.0
    return spread / (spread + mild_limit)


@njit(cache=True)
def window_length(hesitancy: float, max_window: int) -> int:
    return 1 + int(np.floor(hesitancy * max_window + 0.5))


def intuitionistic_values(
    hesitancy: float,
    value: float,
    last_sent: float,
    mild_limit: float,
    crossed_changed: bool,
) -> tuple[float, float, float]:
    difference = abs(value - last_sent)
    full = crossed_changed or difference >= mild_limit
    grade = 1.0 if full else difference / mild_limit
    return (1.0 - hesitancy) * grade, (1.0 - hesitancy) * (1.0 - grade), hesitancy
