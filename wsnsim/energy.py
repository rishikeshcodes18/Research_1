import math

from numba import njit


@njit(cache=True)
def amplifier_energy(distance: float, packet_bits: int, e_fs: float, e_amp: float) -> float:
    if distance <= math.sqrt(e_fs / e_amp):
        return e_fs * packet_bits * distance**2
    return e_amp * packet_bits * distance**4


@njit(cache=True)
def own_packet_energy(
    distance: float, packet_bits: int, e_elec: float, e_fs: float, e_amp: float
) -> float:
    return packet_bits * e_elec + amplifier_energy(distance, packet_bits, e_fs, e_amp)


@njit(cache=True)
def head_send_energy(
    distance: float, packet_bits: int, e_elec: float, e_da: float, e_fs: float, e_amp: float
) -> float:
    return packet_bits * (e_elec + e_da) + amplifier_energy(distance, packet_bits, e_fs, e_amp)


@njit(cache=True)
def head_receive_energy(packet_bits: int, e_elec: float, e_da: float) -> float:
    return packet_bits * (e_elec + e_da)
