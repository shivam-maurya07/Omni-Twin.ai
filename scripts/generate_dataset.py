#!/usr/bin/env python3
"""
Standalone dataset generation, per the hackathon brief:

    python scripts/generate_dataset.py

Writes data/generated/training_dataset.csv. Uses a deterministic seed
(app.config.RANDOM_SEED) so re-running this script always produces the
same dataset.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.config import GENERATED_DATA_DIR, RANDOM_SEED  # noqa: E402
from app.ml.synthetic_world import SyntheticWorldGenerator  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Generate the OmniTwin.ai synthetic telemetry dataset")
    parser.add_argument("--trajectories", type=int, default=40)
    parser.add_argument("--ticks", type=int, default=130)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--out", default=os.path.join(GENERATED_DATA_DIR, "training_dataset.csv"))
    args = parser.parse_args()

    gen = SyntheticWorldGenerator(seed=args.seed)
    print(f"Generating {args.trajectories} trajectories x {args.ticks} ticks x 30 stations ...")
    df = gen.generate_dataset(args.trajectories, args.ticks)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df):,} rows to {args.out}")
    print(df[["bottleneck_label", "defect_label"]].mean())


if __name__ == "__main__":
    main()
