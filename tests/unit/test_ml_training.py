from datetime import date
from pathlib import Path

from data.generate_synthetic import generate_synthetic_data

from app.ml.training import train_models


def test_training_generates_models_metrics_and_required_eda_charts(tmp_path: Path) -> None:
    data_dir = tmp_path / "csv"
    output_dir = tmp_path / "outputs"
    model_dir = tmp_path / "models"
    generate_synthetic_data(
        data_dir,
        booking_count=500,
        seed=42,
        as_of=date(2026, 12, 1),
    )

    results = train_models(data_dir, output_dir, model_dir)

    assert results["regression"]["test_rows"] == 100
    assert results["cancellation_classification"]["test_rows"] == 100
    assert results["guest_segmentation"]["selected_k"] >= 2
    assert (model_dir / "regression.joblib").is_file()
    assert (model_dir / "cancellation.joblib").is_file()
    assert (model_dir / "guest_segmentation.joblib").is_file()
    assert (output_dir / "model_metrics.json").is_file()
    assert set(results["eda_charts"]) == {
        "booking_status_bar.png",
        "adr_histogram.png",
        "monthly_adr_line.png",
        "feature_correlation.png",
    }
    assert all((output_dir / "eda" / chart).is_file() for chart in results["eda_charts"])
