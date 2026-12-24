import math
from pathlib import Path

import pytest

from wsnsim.energy import (
    amplifier_energy,
    head_receive_energy,
    head_send_energy,
    own_packet_energy,
)
from wsnsim.settings import load_settings

PAPER = load_settings(Path(__file__).parents[1] / "config.yaml").paper
BITS, E_ELEC, E_DA = PAPER.packet_bits, PAPER.e_elec, PAPER.e_da
E_FS, E_AMP = PAPER.e_fs, PAPER.e_amp


@pytest.mark.parametrize(("distance", "joules"), [(30.0, 2.36e-4), (100.0, 7.20e-4)])
def test_own_packet(distance: float, joules: float) -> None:
    assert own_packet_energy(distance, BITS, E_ELEC, E_FS, E_AMP) == pytest.approx(joules)


def test_head_receives_one_packet() -> None:
    assert head_receive_energy(BITS, E_ELEC, E_DA) == pytest.approx(2.20e-4)


def test_head_sends_over_30_m() -> None:
    joules = head_send_energy(30.0, BITS, E_ELEC, E_DA, E_FS, E_AMP)
    assert joules == pytest.approx(2.56e-4)


def test_amplifier_switches_from_square_to_fourth_power_at_d0() -> None:
    d0 = math.sqrt(E_FS / E_AMP)
    assert d0 == pytest.approx(87.7, abs=0.05)
    assert amplifier_energy(d0 - 1, BITS, E_FS, E_AMP) == pytest.approx(E_FS * BITS * (d0 - 1) ** 2)
    assert amplifier_energy(d0 + 1, BITS, E_FS, E_AMP) == pytest.approx(
        E_AMP * BITS * (d0 + 1) ** 4
    )
