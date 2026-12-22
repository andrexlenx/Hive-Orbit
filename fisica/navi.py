"""Stato di tutte le navi, in array numpy affiancati (una riga per nave)."""

from __future__ import annotations

from enum import IntEnum

import numpy as np


class StatoNave(IntEnum):
    IN_VOLO = 0
    PERSA = 1  # uscita dal mondo o caduta su un corpo


class Navi:
    def __init__(self) -> None:
        self.scafo: list[str] = []
        self.pos = np.zeros((0, 2))
        self.vel = np.zeros((0, 2))
        self.angolo = np.zeros(0)
        self.massa = np.zeros(0)
        self.raggio = np.zeros(0)
        self.spinta = np.zeros((0, 2))  # accelerazione richiesta per il prossimo tick
        self.stato = np.zeros(0, dtype=np.int64)

    def __len__(self) -> int:
        return len(self.scafo)

    def aggiungi(self, scafo: str, pos: np.ndarray, vel: np.ndarray, massa: float, raggio: float) -> int:
        self.scafo.append(scafo)
        self.pos = np.vstack([self.pos, pos])
        self.vel = np.vstack([self.vel, vel])
        self.angolo = np.append(self.angolo, np.arctan2(vel[1], vel[0]))
        self.massa = np.append(self.massa, massa)
        self.raggio = np.append(self.raggio, raggio)
        self.spinta = np.vstack([self.spinta, np.zeros(2)])
        self.stato = np.append(self.stato, StatoNave.IN_VOLO)
        return len(self) - 1
