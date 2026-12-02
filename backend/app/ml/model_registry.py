from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import sklearn

from app.config import settings

MODEL_FILES = {
    "regression": "regression.joblib",
    "cancellation": "cancellation.joblib",
    "guest_segmentation": "guest_segmentation.joblib",
}


@lru_cache(maxsize=12)
def _load_cached(path: str, modified_ns: int) -> dict[str, Any]:
    artifact = joblib.load(path)
    if not isinstance(artifact, dict) or "estimator" not in artifact:
        raise ValueError(f"Invalid model artifact at {path}")
    model_version = artifact.get("scikit_learn_version")
    if model_version != sklearn.__version__:
        raise RuntimeError(
            f"Model at {path} was trained with scikit-learn {model_version}; "
            f"installed version is {sklearn.__version__}. Retrain the model."
        )
    return artifact


def load_artifact(name: str) -> dict[str, Any] | None:
    if name not in MODEL_FILES:
        raise ValueError(f"Unknown model: {name}")
    path = Path(settings.ml_model_dir) / MODEL_FILES[name]
    if not path.is_file():
        return None
    return _load_cached(str(path.resolve()), path.stat().st_mtime_ns)
