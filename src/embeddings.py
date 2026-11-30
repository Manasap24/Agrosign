from functools import lru_cache
from pathlib import Path

import pandas as pd
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=1)
def load_model():
    # Keep inference offline-capable after the first model download. If weights
    # are absent, fail early with the normal model-loading error rather than
    # making an unexpected network request on every application start.
    return SentenceTransformer(
        "sentence-transformers/all-MiniLM-L6-v2",
        local_files_only=True,
    )


def load_processes():
    processes_path = BASE_DIR / "dataset" / "agro_processes.csv"
    df = pd.read_csv(processes_path)

    required_columns = {
        "process_name", "description", "context_examples", "category", "sign_sequence"
    }
    missing_columns = required_columns.difference(df.columns)
    if missing_columns:
        raise ValueError(f"Process CSV is missing required columns: {', '.join(sorted(missing_columns))}")
    if df.empty:
        raise ValueError("No agricultural processes found in CSV.")
    return df
