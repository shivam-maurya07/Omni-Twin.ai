"""
PLACEHOLDER -- not implemented, not required to run the prototype.

Future integration point for NVIDIA Cosmos / Omniverse-generated
synthetic training data, which would replace or augment
`app.ml.synthetic_world.SyntheticWorldGenerator` with photoreal,
physics-simulated video/sensor data for training more advanced
(e.g. vision-based) models. The interface intentionally mirrors
SyntheticWorldGenerator.generate_dataset() so app/ml/train.py would not
need to change.
"""


class CosmosSyntheticWorldAdapter:
    def generate_dataset(self, num_trajectories: int, ticks_per_trajectory: int):
        raise NotImplementedError(
            "NVIDIA Cosmos/Omniverse integration is out of scope for this hackathon "
            "prototype, which uses SyntheticWorldGenerator instead. This class only "
            "documents the intended future interface."
        )
