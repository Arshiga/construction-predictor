"""
Train production ML models for construction cost and delay prediction.

Usage:
    python train_models.py
    python train_models.py --data path/to/projects.csv --model-dir trained_models
"""

import argparse
import logging
import os
import sys

import pandas as pd

from app.ml.predictor import CostDelayPredictor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Train CostDelayPredictor models and save artifacts."
    )
    parser.add_argument(
        "--data",
        default=os.path.join("data", "sample_data.csv"),
        help="Path to historical project training CSV.",
    )
    parser.add_argument(
        "--model-dir",
        default="trained_models",
        help="Output directory for trained model artifacts.",
    )
    args = parser.parse_args()

    if not os.path.exists(args.data):
        logger.error("Training dataset not found: %s", args.data)
        sys.exit(1)

    logger.info("Loading training data from %s", args.data)
    df = pd.read_csv(args.data)
    if df.empty:
        logger.error("Training dataset is empty: %s", args.data)
        sys.exit(1)

    predictor = CostDelayPredictor(model_dir=args.model_dir)
    predictor.train(df)
    logger.info("Model artifacts written to %s", args.model_dir)


if __name__ == "__main__":
    main()
