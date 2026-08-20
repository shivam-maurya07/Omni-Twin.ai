"""
Default sensor adapter: the local physics simulator (app.simulation.telemetry).

This is the adapter actually wired in for the hackathon prototype. It
exists mainly to document the interface that a real adapter (below) must
satisfy so swapping to real hardware later is a matter of implementing
this same shape, not rearchitecting the twin.
"""
from typing import Protocol


class SensorAdapter(Protocol):
    def read_station(self, station_index: int) -> dict:
        """Return a dict with at least: temperature, torque, vibration,
        cycle_time, agv_delay, operator_dwell for the given station."""
        ...
