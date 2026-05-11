#!/bin/bash
set -e
cd ~/Escritorio/TFM_Valencia
source .venv/bin/activate

echo "=== 1/3 CLEANER ==="
python3 -c "from etl.cleaner import run_cleaner; run_cleaner()"

echo "=== 2/3 FEATURE ENGINEERING ==="
python3 -c "from etl.feature_engineering import run_feature_engineering; run_feature_engineering()"

echo "=== 3/3 TRAINING ==="
python3 -c "from models.train_xgboost import run_training; run_training()"

echo "=== DONE ==="
