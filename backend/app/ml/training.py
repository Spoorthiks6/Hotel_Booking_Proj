#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
from typing import Any, Callable

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from matplotlib import pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.cluster import KMeans
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from app.ml.features import (
    CANCELLATION_FEATURES,
    CATEGORICAL_FEATURES,
    GUEST_CLUSTER_FEATURES,
    NUMERIC_FEATURES,
)

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = ROOT / "data" / "generated"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "ml_outputs"
DEFAULT_MODEL_DIR = Path(__file__).resolve().parent / "models"
RANDOM_STATE = 42
TEST_SIZE = 0.2
MANUAL_CLUSTER_NAMES = {
    0: "Long-lead, cancellation-prone",
    1: "Frequent repeat guests",
    2: "Low-cancellation guests",
    3: "Short-stay guests",
}


def _read_dataset(data_dir: Path) -> pd.DataFrame:
    bookings_path = data_dir / "bookings.csv"
    rooms_path = data_dir / "rooms.csv"
    hotels_path = data_dir / "hotels.csv"
    missing = [path.name for path in (bookings_path, rooms_path, hotels_path) if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing training CSV files in {data_dir}: {', '.join(missing)}. "
            "Generate the synthetic dataset first or pass --data-dir."
        )

    bookings = pd.read_csv(bookings_path, parse_dates=["check_in", "check_out", "booking_created_at"])
    rooms = pd.read_csv(rooms_path)
    hotels = pd.read_csv(hotels_path)
    required = {
        "booking_id",
        "user_id",
        "hotel_id",
        "room_id",
        "check_in",
        "check_out",
        "booking_created_at",
        "lead_time_days",
        "adults",
        "children",
        "weekend_nights",
        "weekday_nights",
        "is_weekend_arrival",
        "is_holiday",
        "season",
        "adr",
        "nights",
        "status",
    }
    missing_columns = required - set(bookings.columns)
    if missing_columns:
        raise ValueError(f"Bookings CSV is missing columns: {', '.join(sorted(missing_columns))}")

    dataset = bookings.merge(
        rooms[["room_id", "room_type", "capacity", "base_price"]],
        on="room_id",
        how="left",
        validate="many_to_one",
    ).merge(
        hotels[["hotel_id", "star_rating", "city"]],
        on="hotel_id",
        how="left",
        validate="many_to_one",
    )
    if dataset[["room_type", "base_price", "star_rating", "city"]].isna().any().any():
        raise ValueError("Some bookings do not have matching room and hotel feature data")

    dataset["month"] = dataset["check_in"].dt.month
    dataset["is_weekend_arrival"] = dataset["is_weekend_arrival"].astype(int)
    dataset["is_holiday"] = dataset["is_holiday"].astype(int)
    dataset["is_cancelled"] = dataset["status"].eq("cancelled").astype(int)
    dataset["room_type"] = dataset["room_type"].astype(str)
    dataset["season"] = dataset["season"].astype(str)
    dataset["city"] = dataset["city"].astype(str)
    if dataset["is_cancelled"].nunique() != 2:
        raise ValueError("Cancellation training requires both cancelled and non-cancelled bookings")
    return dataset


def _save_eda_charts(dataset: pd.DataFrame, output_dir: Path) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    generated = []

    status_counts = dataset["status"].value_counts().sort_index()
    _, axis = plt.subplots(figsize=(7, 4))
    status_counts.plot(kind="bar", ax=axis, color="#3b82f6")
    axis.set(title="Synthetic bookings by status", xlabel="Booking status", ylabel="Bookings")
    axis.tick_params(axis="x", rotation=0)
    plt.tight_layout()
    path = output_dir / "booking_status_bar.png"
    plt.savefig(path, dpi=140)
    plt.close()
    generated.append(path.name)

    _, axis = plt.subplots(figsize=(7, 4))
    axis.hist(dataset["adr"], bins=30, color="#0f766e", edgecolor="white")
    axis.set(title="Average daily rate distribution", xlabel="ADR (INR)", ylabel="Bookings")
    plt.tight_layout()
    path = output_dir / "adr_histogram.png"
    plt.savefig(path, dpi=140)
    plt.close()
    generated.append(path.name)

    monthly_adr = (
        dataset.assign(
            month_start=dataset["check_in"]
            .dt.tz_localize(None)
            .dt.to_period("M")
            .dt.to_timestamp()
        )
        .groupby("month_start")["adr"]
        .mean()
        .sort_index()
    )
    _, axis = plt.subplots(figsize=(10, 4))
    axis.plot(monthly_adr.index, monthly_adr.values, color="#7c3aed", linewidth=1.8)
    axis.set(title="Average ADR by stay month", xlabel="Stay month", ylabel="Average ADR (INR)")
    axis.grid(alpha=0.25)
    plt.tight_layout()
    path = output_dir / "monthly_adr_line.png"
    plt.savefig(path, dpi=140)
    plt.close()
    generated.append(path.name)

    correlation_columns = [
        "adr",
        "base_price",
        "lead_time_days",
        "nights",
        "adults",
        "children",
        "weekend_nights",
        "weekday_nights",
        "month",
        "is_holiday",
        "is_cancelled",
    ]
    correlations = dataset[correlation_columns].corr(numeric_only=True)
    _, axis = plt.subplots(figsize=(9, 7))
    image = axis.imshow(correlations, cmap="coolwarm", vmin=-1, vmax=1)
    axis.set_xticks(range(len(correlation_columns)), correlation_columns, rotation=45, ha="right")
    axis.set_yticks(range(len(correlation_columns)), correlation_columns)
    axis.set_title("Numeric feature correlation")
    plt.colorbar(image, ax=axis, label="Correlation")
    plt.tight_layout()
    path = output_dir / "feature_correlation.png"
    plt.savefig(path, dpi=140)
    plt.close()
    generated.append(path.name)
    return generated


def _preprocessor() -> ColumnTransformer:
    numeric = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("numeric", numeric, list(NUMERIC_FEATURES)),
            ("categorical", categorical, list(CATEGORICAL_FEATURES)),
        ]
    )


def _regression_algorithms() -> dict[str, Callable[[], Any]]:
    return {
        "Linear Regression": LinearRegression,
        "Decision Tree Regressor": lambda: DecisionTreeRegressor(
            min_samples_leaf=5,
            random_state=RANDOM_STATE,
        ),
        "Random Forest Regressor": lambda: RandomForestRegressor(
            n_estimators=100,
            max_depth=16,
            min_samples_leaf=2,
            n_jobs=1,
            random_state=RANDOM_STATE,
        ),
    }


def _classification_algorithms() -> dict[str, Callable[[], Any]]:
    return {
        "Logistic Regression": lambda: LogisticRegression(
            class_weight="balanced",
            max_iter=1000,
            random_state=RANDOM_STATE,
        ),
        "Decision Tree Classifier": lambda: DecisionTreeClassifier(
            class_weight="balanced",
            min_samples_leaf=5,
            random_state=RANDOM_STATE,
        ),
        "Random Forest Classifier": lambda: RandomForestClassifier(
            class_weight="balanced_subsample",
            n_estimators=100,
            max_depth=16,
            min_samples_leaf=2,
            n_jobs=1,
            random_state=RANDOM_STATE,
        ),
    }


def _regression_metrics(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    mse = mean_squared_error(actual, predicted)
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "mse": float(mse),
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(actual, predicted)),
    }


def _classification_metrics(
    actual: pd.Series,
    predicted: np.ndarray,
    probabilities: np.ndarray,
    decision_threshold: float,
) -> dict[str, Any]:
    matrix = confusion_matrix(actual, predicted, labels=[0, 1])
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision": float(precision_score(actual, predicted, zero_division=0)),
        "recall": float(recall_score(actual, predicted, zero_division=0)),
        "f1": float(f1_score(actual, predicted, zero_division=0)),
        "brier_score": float(brier_score_loss(actual, probabilities)),
        "decision_threshold": float(decision_threshold),
        "confusion_matrix": matrix.astype(int).tolist(),
    }


def _best_f1_threshold(actual: pd.Series, probabilities: np.ndarray) -> float:
    thresholds = np.linspace(0.05, 0.5, 46)
    return float(
        max(
            thresholds,
            key=lambda threshold: (
                f1_score(actual, probabilities >= threshold, zero_division=0),
                precision_score(
                    actual,
                    probabilities >= threshold,
                    zero_division=0,
                ),
                threshold,
            ),
        )
    )


def _fit_regression(
    dataset: pd.DataFrame,
    model_dir: Path,
) -> dict[str, Any]:
    features = list(NUMERIC_FEATURES + CATEGORICAL_FEATURES)
    x_train, x_test, y_train, y_test = train_test_split(
        dataset[features],
        dataset["adr"],
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
    )
    x_fit, x_validation, y_fit, y_validation = train_test_split(
        x_train,
        y_train,
        test_size=0.25,
        random_state=RANDOM_STATE,
    )

    comparison = {}
    factories = _regression_algorithms()
    for name, factory in factories.items():
        validation_model = Pipeline(
            steps=[("preprocessor", _preprocessor()), ("estimator", factory())]
        )
        validation_model.fit(x_fit, y_fit)
        comparison[name] = _regression_metrics(
            y_validation,
            validation_model.predict(x_validation),
        )
    best_name = min(comparison, key=lambda name: comparison[name]["rmse"])

    test_metrics = {}
    best_model = None
    for name, factory in factories.items():
        model = Pipeline(steps=[("preprocessor", _preprocessor()), ("estimator", factory())])
        model.fit(x_train, y_train)
        test_metrics[name] = _regression_metrics(y_test, model.predict(x_test))
        if name == best_name:
            best_model = model

    if best_model is None:
        raise RuntimeError("Regression model selection did not produce a best estimator")
    artifact = {
        "estimator": best_model,
        "features": features,
        "target": "adr",
        "scikit_learn_version": sklearn.__version__,
        "selected_algorithm": best_name,
        "selection_metric": "validation_rmse",
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "validation_metrics": comparison[best_name],
        "test_metrics": test_metrics[best_name],
    }
    joblib.dump(artifact, model_dir / "regression.joblib")
    return {
        "selected_algorithm": best_name,
        "selection_metric": "validation_rmse",
        "validation_metrics": comparison,
        "test_metrics": test_metrics,
        "test_rows": int(len(x_test)),
    }


def _fit_cancellation(
    dataset: pd.DataFrame,
    model_dir: Path,
) -> dict[str, Any]:
    features = list(CANCELLATION_FEATURES)
    x_train, x_test, y_train, y_test = train_test_split(
        dataset[features],
        dataset["is_cancelled"],
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=dataset["is_cancelled"],
    )
    x_fit, x_validation, y_fit, y_validation = train_test_split(
        x_train,
        y_train,
        test_size=0.25,
        random_state=RANDOM_STATE,
        stratify=y_train,
    )

    comparison = {}
    validation_thresholds = {}
    factories = _classification_algorithms()
    for name, factory in factories.items():
        validation_model = CalibratedClassifierCV(
            estimator=Pipeline(
                steps=[("preprocessor", _preprocessor()), ("estimator", factory())]
            ),
            method="sigmoid",
            cv=3,
        )
        validation_model.fit(x_fit, y_fit)
        validation_probabilities = validation_model.predict_proba(x_validation)[:, 1]
        threshold = _best_f1_threshold(y_validation, validation_probabilities)
        validation_thresholds[name] = threshold
        comparison[name] = _classification_metrics(
            y_validation,
            validation_probabilities >= threshold,
            validation_probabilities,
            threshold,
        )
    best_name = max(
        comparison,
        key=lambda name: (
            comparison[name]["f1"],
            comparison[name]["recall"],
            comparison[name]["precision"],
        ),
    )

    test_metrics = {}
    best_model = None
    for name, factory in factories.items():
        model = CalibratedClassifierCV(
            estimator=Pipeline(
                steps=[("preprocessor", _preprocessor()), ("estimator", factory())]
            ),
            method="sigmoid",
            cv=3,
        )
        model.fit(x_train, y_train)
        test_probabilities = model.predict_proba(x_test)[:, 1]
        threshold = validation_thresholds[name]
        test_metrics[name] = _classification_metrics(
            y_test,
            test_probabilities >= threshold,
            test_probabilities,
            threshold,
        )
        if name == best_name:
            best_model = model

    if best_model is None:
        raise RuntimeError("Cancellation model selection did not produce a best estimator")
    artifact = {
        "estimator": best_model,
        "features": features,
        "target": "status == cancelled",
        "scikit_learn_version": sklearn.__version__,
        "excluded_features": ["status", "cancelled_at", "cancelledAt", "customer name", "email"],
        "selected_algorithm": best_name,
        "selection_metric": "validation_f1",
        "decision_threshold": validation_thresholds[best_name],
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "validation_metrics": comparison[best_name],
        "test_metrics": test_metrics[best_name],
        "class_weights": "balanced",
    }
    joblib.dump(artifact, model_dir / "cancellation.joblib")
    return {
        "selected_algorithm": best_name,
        "selection_metric": "validation_f1",
        "decision_thresholds": validation_thresholds,
        "class_distribution": {
            "not_cancelled": int((dataset["is_cancelled"] == 0).sum()),
            "cancelled": int((dataset["is_cancelled"] == 1).sum()),
        },
        "validation_metrics": comparison,
        "test_metrics": test_metrics,
        "test_rows": int(len(x_test)),
        "class_weighting": "balanced",
    }


def _elbow_k(k_values: list[int], inertias: list[float]) -> int:
    points = np.column_stack((k_values, inertias)).astype(float)
    start, end = points[0], points[-1]
    line = end - start
    offsets = points - start
    distances = np.abs(line[0] * offsets[:, 1] - line[1] * offsets[:, 0]) / np.linalg.norm(
        line
    )
    return k_values[int(np.argmax(distances))]


def _fit_guest_segmentation(
    dataset: pd.DataFrame,
    model_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    guest_features = (
        dataset.assign(is_cancelled=dataset["is_cancelled"])
        .groupby("user_id")
        .agg(
            booking_count=("booking_id", "count"),
            mean_adr=("adr", "mean"),
            mean_lead_time_days=("lead_time_days", "mean"),
            mean_nights=("nights", "mean"),
            cancellation_rate=("is_cancelled", "mean"),
        )
        .reset_index()
    )
    values = guest_features[list(GUEST_CLUSTER_FEATURES)]
    if len(values) < 4:
        raise ValueError("Guest segmentation requires at least four guests with bookings")

    scaler = StandardScaler()
    scaled = scaler.fit_transform(values)
    max_k = min(8, len(values) - 1)
    k_values = list(range(2, max_k + 1))
    inertias = []
    silhouettes = []
    for k in k_values:
        clusterer = KMeans(n_clusters=k, n_init=20, random_state=RANDOM_STATE)
        labels = clusterer.fit_predict(scaled)
        inertias.append(float(clusterer.inertia_))
        silhouettes.append(float(silhouette_score(scaled, labels)))

    elbow_choice = _elbow_k(k_values, inertias)
    silhouette_choice = k_values[int(np.argmax(silhouettes))]
    elbow_score = silhouettes[k_values.index(elbow_choice)]
    best_silhouette = max(silhouettes)
    chosen_k = (
        elbow_choice
        if best_silhouette - elbow_score <= 0.03
        else silhouette_choice
    )

    _, axes = plt.subplots(figsize=(8, 5))
    axes.plot(k_values, inertias, marker="o", color="#2563eb", label="Inertia (elbow)")
    axes.set(xlabel="Number of clusters (k)", ylabel="Inertia")
    axes.set_xticks(k_values)
    axes.grid(alpha=0.2)
    silhouette_axis = axes.twinx()
    silhouette_axis.plot(
        k_values,
        silhouettes,
        marker="s",
        color="#dc2626",
        label="Silhouette score",
    )
    silhouette_axis.set_ylabel("Silhouette score")
    axes.set_title("Guest segmentation: elbow and silhouette")
    lines, labels = axes.get_legend_handles_labels()
    other_lines, other_labels = silhouette_axis.get_legend_handles_labels()
    axes.legend(lines + other_lines, labels + other_labels, loc="best")
    plt.tight_layout()
    plt.savefig(output_dir / "guest_cluster_selection.png", dpi=140)
    plt.close()

    pipeline = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("clusterer", KMeans(n_clusters=chosen_k, n_init=20, random_state=RANDOM_STATE)),
        ]
    )
    labels = pipeline.fit_predict(values)
    guest_features["cluster_id"] = labels
    profiles = (
        guest_features.groupby("cluster_id")
        .agg(
            guest_count=("user_id", "count"),
            mean_booking_count=("booking_count", "mean"),
            mean_adr=("mean_adr", "mean"),
            mean_lead_time_days=("mean_lead_time_days", "mean"),
            mean_nights=("mean_nights", "mean"),
            cancellation_rate=("cancellation_rate", "mean"),
        )
        .reset_index()
    )
    profiles["manual_name"] = profiles["cluster_id"].map(
        lambda cluster_id: MANUAL_CLUSTER_NAMES.get(int(cluster_id), "")
    )
    profiles.to_csv(output_dir / "guest_cluster_profiles.csv", index=False)
    artifact = {
        "estimator": pipeline,
        "features": list(GUEST_CLUSTER_FEATURES),
        "selected_k": chosen_k,
        "scikit_learn_version": sklearn.__version__,
        "elbow_k": elbow_choice,
        "silhouette_best_k": silhouette_choice,
        "silhouette_score": silhouettes[k_values.index(chosen_k)],
        "cluster_names": {
            str(key): value
            for key, value in MANUAL_CLUSTER_NAMES.items()
            if key in set(profiles["cluster_id"].astype(int))
        },
        "profiles": profiles.to_dict(orient="records"),
        "random_state": RANDOM_STATE,
    }
    joblib.dump(artifact, model_dir / "guest_segmentation.joblib")
    return {
        "guest_count": int(len(guest_features)),
        "k_scores": [
            {"k": k, "inertia": inertia, "silhouette": score}
            for k, inertia, score in zip(k_values, inertias, silhouettes)
        ],
        "elbow_k": elbow_choice,
        "silhouette_best_k": silhouette_choice,
        "selected_k": chosen_k,
        "selected_silhouette": silhouettes[k_values.index(chosen_k)],
        "profiles": profiles.to_dict(orient="records"),
    }


def train_models(
    data_dir: Path = DEFAULT_DATA_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    model_dir: Path = DEFAULT_MODEL_DIR,
) -> dict[str, Any]:
    data_dir, output_dir, model_dir = (
        Path(data_dir),
        Path(output_dir),
        Path(model_dir),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    dataset = _read_dataset(data_dir)
    eda_files = _save_eda_charts(dataset, output_dir / "eda")

    results = {
        "library_versions": {
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
        },
        "dataset": {
            "source": "synthetic project data",
            "booking_rows": int(len(dataset)),
            "unique_guests": int(dataset["user_id"].nunique()),
            "features": list(NUMERIC_FEATURES + CATEGORICAL_FEATURES),
        },
        "eda_charts": eda_files,
        "regression": _fit_regression(dataset, model_dir),
        "cancellation_classification": _fit_cancellation(dataset, model_dir),
        "guest_segmentation": _fit_guest_segmentation(dataset, model_dir, output_dir),
    }
    metrics_path = output_dir / "model_metrics.json"
    metrics_path.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate the hotel ML models.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    args = parser.parse_args()
    results = train_models(args.data_dir, args.output_dir, args.model_dir)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
