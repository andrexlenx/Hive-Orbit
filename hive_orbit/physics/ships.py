"""State of all ships, in parallel numpy arrays (one row per ship)."""

from __future__ import annotations

from enum import IntEnum

import numpy as np


class ShipStatus(IntEnum):
    IN_FLIGHT = 0
    LOST = 1  # left the world or fell onto a body
    PARKED = 2  # beside a body or another ship, moving with it
    DOCKED = 3  # in a terminal of a station
    BRAKING = 4  # giving up the trip to stop in a circular orbit
    DERELICT = 5  # drifting without enough energy to go anywhere
    INSTALLED = 6  # a collector in its slot of the Dyson ring, for good
    FOUNDED = 7  # it has become a station


class Ships:
    def __init__(self) -> None:
        self.hull: list[str] = []
        self.pos = np.zeros((0, 2))
        self.vel = np.zeros((0, 2))
        self.heading = np.zeros(0)
        self.mass = np.zeros(0)
        self.radius = np.zeros(0)
        self.thrust = np.zeros((0, 2))  # acceleration requested for the next tick
        self.status = np.zeros(0, dtype=np.int64)
        self.energy = np.zeros(0)
        self.energy_capacity = np.zeros(0)
        self.body = np.zeros(0, dtype=np.int64)  # where the ship is parked or docked, else -1
        self.partner = np.zeros(0, dtype=np.int64)  # ship beside which it is, or is going, else -1
        self.offset = np.zeros((0, 2))  # from the centre of that ship, or in the frame of that body
        self.nose = np.zeros(0)  # where it points beside an asteroid, in the frame of the asteroid
        # how far out are the panels of a collector, or the legs and then the drill of a miner: 0 to 1
        self.opening = np.zeros(0)

    def __len__(self) -> int:
        return len(self.hull)

    def add(
        self, hull: str, pos: np.ndarray, vel: np.ndarray, mass: float, radius: float, energy: float
    ) -> int:
        """Add a ship in flight with a full battery."""
        self.hull.append(hull)
        self.pos = np.vstack([self.pos, pos])
        self.vel = np.vstack([self.vel, vel])
        self.heading = np.append(self.heading, np.arctan2(vel[1], vel[0]))
        self.mass = np.append(self.mass, mass)
        self.radius = np.append(self.radius, radius)
        self.thrust = np.vstack([self.thrust, np.zeros(2)])
        self.status = np.append(self.status, ShipStatus.IN_FLIGHT)
        self.energy = np.append(self.energy, energy)
        self.energy_capacity = np.append(self.energy_capacity, energy)
        self.body = np.append(self.body, -1)
        self.partner = np.append(self.partner, -1)
        self.offset = np.vstack([self.offset, np.zeros(2)])
        self.nose = np.append(self.nose, 0.0)
        self.opening = np.append(self.opening, 0.0)
        return len(self) - 1
