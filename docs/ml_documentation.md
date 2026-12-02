# Phase 4: Machine-learning models

## Purpose and data

The models demonstrate three hotel-operations use cases:

1. Estimate average daily rate (ADR) to suggest a nightly price to staff.
2. Estimate a confirmed booking's cancellation probability.
3. Group guests by historical booking behaviour for staff insights.

The reported experiment uses the project's deterministic **synthetic** data:
5,000 bookings and 1,181 guests with at least one booking. It does not use real
guest data or the optional Kaggle dataset. Run the synthetic generator and
training script from the repository root:

```bash
python3 data/generate_synthetic.py
(cd backend && python -m app.ml.training)
```

The script writes four EDA charts under `data/ml_outputs/eda/`, a clustering
elbow/silhouette chart and guest profile CSV under `data/ml_outputs/`, metrics
to `data/ml_outputs/model_metrics.json`, and the three best model pipelines as
joblib files under `backend/app/ml/models/`. Generated files are ignored by
Git. Train models using the same pinned scikit-learn version as the API before
building a deployment image. Only load model files produced by a trusted
training run.

### EDA outputs

| Chart | Purpose |
|---|---|
| `booking_status_bar.png` | Bar chart of confirmed, completed, and cancelled rows |
| `adr_histogram.png` | Histogram of the ADR target distribution |
| `monthly_adr_line.png` | Line chart of average ADR by stay month |
| `feature_correlation.png` | Correlation heatmap for numeric booking features and target/label |
| `guest_cluster_selection.png` | K-Means inertia elbow and silhouette scores for candidate k |

## Supervised model setup

The regression target is booking ADR. Its inputs are base room price, room
capacity/type, hotel star rating/city, lead time, nights, adults/children,
weekend nights, arrival weekday, holiday indicator, month, and season.
`status`, cancellation timestamps, total stay price, guest IDs, names, email
addresses, and other personal attributes are not regression inputs.

The cancellation target is `status == cancelled`. It uses the same booking-time
features, but **does not** use status, cancellation timestamps, customer name,
email, or other personal attributes as inputs. Booking IDs are used only to
identify rows; guest IDs are used only to group observations for segmentation.
Categorical data is one-hot encoded with unknown categories ignored, and
numeric data is median-imputed and standardized inside each model pipeline.

Both supervised workflows use a fixed `test_size=0.2` and `random_state=42`.
The cancellation split is stratified. Algorithm selection and cancellation
threshold selection use a further validation split within the training data;
the held-out test data is not used to select the winning algorithm. Cancellation
models use class weights and sigmoid probability calibration. The classification
threshold is selected for validation F1, while the API returns the calibrated
probability itself.

Clustering is unsupervised and has no target label for a meaningful
train/test split. K-Means is fit on guest aggregates and assessed with inertia
and silhouette scores over the candidate cluster counts.

## Results

The results below are from the default 5,000-row synthetic dataset, with
1,000 held-out rows. Values are test-set metrics; classification confusion
matrices use `[[true negative, false positive], [false negative, true positive]]`.

### ADR regression

Best model: **Random Forest Regressor**, selected by validation RMSE.

| Algorithm | MAE (INR) | MSE | RMSE (INR) | R² |
|---|---:|---:|---:|---:|
| Linear Regression | 323.53 | 159,929.69 | 399.91 | 0.9914 |
| Decision Tree Regressor | 138.93 | 52,495.03 | 229.12 | 0.9972 |
| Random Forest Regressor | **87.55** | **26,841.55** | **163.83** | **0.9986** |

The endpoint returns the model suggestion for the selected room and arrival
date. Its current request assumes 2 adults, 0 children, and a one-night stay;
the requested lead time is included in the response assumptions. If the
regression artifact is absent, it falls back to the existing occupancy-based
dynamic pricing tiers.

### Booking cancellation classification

The generated data contains 1,012 cancelled and 3,988 non-cancelled bookings.
Best model: **Logistic Regression**, selected by validation F1. The selected
decision threshold was 0.18.

| Algorithm | Accuracy | Precision | Recall | F1 | Brier score | Test threshold |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.526 | 0.239 | 0.619 | **0.345** | **0.1592** | 0.18 |
| Decision Tree Classifier | 0.202 | 0.202 | 1.000 | 0.336 | 0.1608 | 0.18 |
| Random Forest Classifier | **0.569** | **0.248** | 0.559 | 0.344 | 0.1597 | 0.20 |

Confusion matrices:

| Algorithm | TN | FP | FN | TP |
|---|---:|---:|---:|---:|
| Logistic Regression | 401 | 397 | 77 | 125 |
| Decision Tree Classifier | 0 | 798 | 0 | 202 |
| Random Forest Classifier | 456 | 342 | 89 | 113 |

The selected model's F1 is modest and the precision is low: this model is a
staff-facing risk signal, not a basis for automatically rejecting or changing
bookings. The class-weighted model's validation threshold favours recall; use
the probability as a ranking aid and review thresholds against representative
operational data before production use.

### Guest segmentation

Guest profiles use only aggregated booking behaviour: booking count, average
ADR, average lead time, average stay length, and historical cancellation rate.
The K-Means inputs are standardized. Candidate `k` values from 2 through 8 were
compared using inertia and silhouette score. The elbow suggested `k=4`; the
highest silhouette was `0.1723` at `k=6`. Since the `k=4` score (`0.1632`) is
within 0.03 of that best score, the elbow-guided choice is **k=4**. Scores are
low overall, so these groups should be treated as exploratory.

Cluster labels were inspected and manually named from the generated profiles:

| Cluster | Manual name | Guests | Avg. bookings | Avg. ADR (INR) | Avg. lead time (days) | Avg. nights | Cancellation rate |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | Long-lead, cancellation-prone | 236 | 3.15 | 9,141.81 | 111.7 | 4.54 | 46.2% |
| 1 | Frequent repeat guests | 346 | 6.58 | 9,021.00 | 86.3 | 3.95 | 20.5% |
| 2 | Low-cancellation guests | 310 | 3.38 | 9,048.57 | 64.3 | 4.75 | 6.6% |
| 3 | Short-stay guests | 289 | 3.22 | 8,997.56 | 80.2 | 2.75 | 14.4% |

The manual name mapping is tied to these deterministic synthetic profiles.
Inspect `guest_cluster_profiles.csv` and revise the mapping in
`backend/app/ml/training.py` whenever the training data or cluster solution
changes; K-Means cluster IDs do not have a stable semantic meaning.

## API and staff integration

All endpoints require an authenticated staff/admin user. Hotel endpoints also
check property ownership.

| Method and path | Purpose |
|---|---|
| `GET /api/ml/models` | Report which model artifacts are loadable |
| `POST /api/ml/hotels/{hotel_id}/price-suggestion` | Body: `roomId`, `checkIn`, optional `leadTimeDays`; returns the suggested nightly price, its source, and occupancy |
| `POST /api/ml/hotels/{hotel_id}/cancellation-risk` | Body: `bookingIds`; returns a cancellation probability for each active booking |
| `GET /api/ml/hotels/{hotel_id}/guest-segments` | Return aggregate, manually named guest segment profiles |

Staff see the price suggestion and guest segment summaries on the staff
dashboard. The Manage Bookings view shows cancellation probability only for
confirmed bookings. A missing regression model uses rule-based pricing; missing
cancellation or segmentation models return an explicit unavailable state rather
than failing the page or inventing probabilities.

## Limitations

- The experiment uses artificial distributions and generated outcomes, not
  real booking demand. The high regression R² reflects the generator's simple,
  known pricing formula and should not be read as expected production accuracy.
- The cancellation model has limited precision and its scores are not suitable
  for automated decisions. Monitor calibration and retrain on appropriately
  governed operational data.
- Guest segment silhouettes are weak; the labels are descriptive summaries,
  not validated customer personas.
- This version trains on project synthetic CSVs. The optional Kaggle CSV is
  not implicitly loaded or mixed with synthetic data; any future adapter must
  document its field mapping, source provenance, and leakage safeguards.
- Retrain and validate models after data/schema changes. Keep the saved model
  and scikit-learn runtime versions aligned.
