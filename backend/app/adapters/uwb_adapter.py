"""
PLACEHOLDER -- not implemented, not required to run the prototype.

Future integration point for real-time vehicle/AGV positioning via UWB
(ultra-wideband) location beacons, which would replace the simulated
`agv_delay` / vehicle-position fields with measured values.
"""


class UWBAdapter:
    def __init__(self, gateway_host: str):
        raise NotImplementedError(
            "UWB positioning integration is out of scope for this hackathon prototype."
        )
