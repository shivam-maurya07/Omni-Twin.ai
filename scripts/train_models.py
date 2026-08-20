#!/usr/bin/env python3
"""
Standalone model training, per the hackathon brief:

    python scripts/generate_dataset.py
    python scripts/train_models.py

Reads data/generated/training_dataset.csv (generating it first if
missing) and writes backend/models_store/{bottleneck,defect}_model.pkl.

Note: the backend also does this automatically on first startup
(see app/ml/predict.ensure_models) so this script is only needed if you
want to retrain explicitly / offline.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import pandas as pd  # noqa: E402

from app.config import GENERATED_DATA_DIR, RANDOM_SEED  # noqa: E402
from app.ml.synthetic_world import SyntheticWorldGenerator  # noqa: E402
from app.ml.train import train_and_save  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Train the OmniTwin.ai bottleneck/defect models")
    parser.add_argument("--dataset", default=os.path.join(GENERATED_DATA_DIR, "training_dataset.csv"))
    parser.add_argument("--trajectories", type=int, default=40)
    parser.add_argument("--ticks", type=int, default=130)
    args = parser.parse_args()

    if os.path.exists(args.dataset):
        print(f"Loading existing dataset: {args.dataset}")
        df = pd.read_csv(args.dataset)
    else:
        print("No dataset found -- generating one now...")
        gen = SyntheticWorldGenerator(seed=RANDOM_SEED)
        df = gen.generate_dataset(args.trajectories, args.ticks)
        os.makedirs(os.path.dirname(args.dataset), exist_ok=True)
        df.to_csv(args.dataset, index=False)

    print(f"Training on {len(df):,} rows...")
    metrics = train_and_save(df)
    print("Done. Metrics:")
    for model_name, m in metrics.items():
        print(f"  {model_name}: {m}")


if __name__ == "__main__":
    main()
