#!/usr/bin/env bash
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

# Train models if not already trained
python train_models.py

# Apply database migrations when DATABASE_URL is configured
if [ -n "${DATABASE_URL:-}" ]; then
  FLASK_APP=run:app python -m flask db upgrade
fi
