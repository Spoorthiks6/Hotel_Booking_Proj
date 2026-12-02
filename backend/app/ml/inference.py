import math
from typing import Any

import pandas as pd

from app.ml.features import GUEST_CLUSTER_FEATURES


def predict_price(features: dict[str, Any], artifact: dict[str, Any]) -> float:
    estimator = artifact["estimator"]
    prediction = estimator.predict(pd.DataFrame([features]))[0]
    return float(prediction)


def predict_cancellation_probability(
    features: dict[str, Any],
    artifact: dict[str, Any],
) -> float:
    estimator = artifact["estimator"]
    probabilities = estimator.predict_proba(pd.DataFrame([features]))[0]
    classes = list(estimator.classes_)
    try:
        cancelled_index = classes.index(1)
    except ValueError as exc:
        raise ValueError("Cancellation model does not contain the positive class") from exc
    probability = float(probabilities[cancelled_index])
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("Cancellation model returned an invalid probability")
    return probability


def predict_guest_clusters(
    profiles: list[dict[str, Any]],
    artifact: dict[str, Any],
) -> list[int]:
    if not profiles:
        return []
    features = pd.DataFrame(profiles, columns=GUEST_CLUSTER_FEATURES)
    return [int(label) for label in artifact["estimator"].predict(features)]
