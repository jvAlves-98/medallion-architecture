import os
import sys
from pathlib import Path

DAGS_DIR = Path(__file__).resolve().parents[1] / "dags"

# Airflow puts the dags folder on sys.path; do the same for unit tests.
sys.path.insert(0, str(DAGS_DIR))
os.environ.setdefault("AIRFLOW__CORE__LOAD_EXAMPLES", "false")
