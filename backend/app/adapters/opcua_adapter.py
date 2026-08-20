"""
PLACEHOLDER -- not implemented, not required to run the prototype.

Future integration point for real PLC/machine data via OPC-UA
(e.g. using the `asyncua` library). Would implement the same
`SensorAdapter` protocol as simulated_sensor.py so it can be swapped in
via a config flag without touching the simulation/prediction code.
"""


class OPCUAAdapter:
    def __init__(self, endpoint_url: str):
        raise NotImplementedError(
            "OPC-UA integration is out of scope for this hackathon prototype. "
            "Implement `read_station()` against an asyncua Client to enable it."
        )
