import logging
import os

import joblib
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

logger = logging.getLogger(__name__)

_AFRICA_COUNTRIES = {
    "Zimbabwe", "South Africa", "Nigeria", "Kenya", "Ethiopia", "Egypt",
    "Ghana", "Tanzania", "Uganda", "Rwanda", "Mozambique", "Zambia",
    "Botswana", "Malawi", "Angola", "Senegal", "Morocco", "Tunisia",
    "Cameroon", "Ivory Coast", "Algeria", "Sudan", "Libya", "Madagascar",
    "Namibia", "Eswatini", "Lesotho", "Djibouti", "Eritrea", "Gabon",
    "Congo", "Democratic Republic of Congo", "Central African Republic",
    "Chad", "Niger", "Mali", "Burkina Faso", "Guinea", "Sierra Leone",
    "Liberia", "Togo", "Benin", "Mauritania", "Gambia", "Guinea-Bissau",
    "Cape Verde", "Comoros", "Mauritius", "Seychelles", "South Sudan",
    "Burundi", "Sao Tome and Principe",
}

_COLOR_OTHER = "#4878CF"
_COLOR_AFRICA = "#E07B39"
_COLOR_ZIMBABWE = "#D62728"


def _build_pipeline(estimator) -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("model", estimator),
    ])


def train_models(X_train: pd.DataFrame, y_train: pd.Series) -> dict:
    """Train LinearRegression, RandomForest, and GradientBoosting on the training set.

    Returns a dict mapping model name → fitted Pipeline.
    """
    definitions = {
        "LinearRegression": LinearRegression(),
        "RandomForest": RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),
        "GradientBoosting": GradientBoostingRegressor(n_estimators=100, random_state=42),
    }
    fitted = {}
    for name, estimator in definitions.items():
        pipeline = _build_pipeline(estimator)
        logger.info("Training %s ...", name)
        pipeline.fit(X_train, y_train)
        fitted[name] = pipeline
        logger.info("  %s — training complete", name)
    return fitted


def evaluate_models(
    models: dict, X_test: pd.DataFrame, y_test: pd.Series
) -> pd.DataFrame:
    """Evaluate all models on the test set. Returns sorted DataFrame of metrics."""
    records = []
    for name, pipeline in models.items():
        y_pred = pipeline.predict(X_test)
        r2 = r2_score(y_test, y_pred)
        rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
        mae = float(mean_absolute_error(y_test, y_pred))
        logger.info("  %s — R²: %.4f  RMSE: %.4f  MAE: %.4f", name, r2, rmse, mae)
        records.append({"model": name, "R2": round(r2, 4), "RMSE": round(rmse, 4), "MAE": round(mae, 4)})
    metrics_df = (
        pd.DataFrame(records)
        .sort_values("R2", ascending=False)
        .reset_index(drop=True)
    )
    return metrics_df


def plot_feature_importance(
    model_pipeline: Pipeline,
    feature_names: list,
    output_path: str,
) -> None:
    """Plot and save a horizontal bar chart of feature importances (or |coef|)."""
    estimator = model_pipeline.named_steps["model"]

    if hasattr(estimator, "feature_importances_"):
        importances = estimator.feature_importances_
        imp_type = "Importance"
    elif hasattr(estimator, "coef_"):
        importances = np.abs(estimator.coef_)
        imp_type = "|Coefficient|"
    else:
        logger.warning(
            "Model '%s' has no feature_importances_ or coef_; skipping feature importance plot.",
            type(estimator).__name__,
        )
        return

    indices = np.argsort(importances)
    sorted_features = [feature_names[i] for i in indices]
    sorted_importances = importances[indices]

    fig, ax = plt.subplots(figsize=(10, max(5, len(feature_names) * 0.7)))
    colors = [
        "#D62728" if "vax" in f else "#4878CF"
        for f in sorted_features
    ]
    ax.barh(sorted_features, sorted_importances, color=colors, edgecolor="white", height=0.65)
    ax.set_xlabel(imp_type, fontsize=12)
    ax.set_title(
        f"Feature {imp_type} — COVID-19 Mortality Prediction\n({type(estimator).__name__})",
        fontsize=13,
        fontweight="bold",
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    _ensure_dir(output_path)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Feature importance plot saved → %s", output_path)


def plot_predictions_vs_actual(
    y_pred: np.ndarray,
    y_test: pd.Series,
    model_name: str,
    output_path: str,
    locations: pd.Series = None,
) -> None:
    """Scatter plot of predicted vs actual death_rate.

    Africa countries are highlighted in orange, Zimbabwe in red with an annotation.
    """
    y_actual = np.asarray(y_test)
    y_pred = np.asarray(y_pred)

    zim_mask = np.zeros(len(y_actual), dtype=bool)
    africa_mask = np.zeros(len(y_actual), dtype=bool)

    if locations is not None:
        locs = np.asarray(locations)
        zim_mask = locs == "Zimbabwe"
        africa_mask = np.array([loc in _AFRICA_COUNTRIES for loc in locs]) & ~zim_mask

    other_mask = ~africa_mask & ~zim_mask

    fig, ax = plt.subplots(figsize=(10, 8))

    if other_mask.any():
        ax.scatter(
            y_actual[other_mask], y_pred[other_mask],
            color=_COLOR_OTHER, alpha=0.55, s=55, label="Other countries",
        )

    if africa_mask.any():
        ax.scatter(
            y_actual[africa_mask], y_pred[africa_mask],
            color=_COLOR_AFRICA, alpha=0.80, s=75, marker="^", label="Africa",
        )

    if zim_mask.any():
        ax.scatter(
            y_actual[zim_mask], y_pred[zim_mask],
            color=_COLOR_ZIMBABWE, s=130, marker="*", zorder=6, label="Zimbabwe",
        )
        for act, pred in zip(y_actual[zim_mask], y_pred[zim_mask]):
            ax.annotate(
                "Zimbabwe",
                xy=(act, pred),
                xytext=(8, 6),
                textcoords="offset points",
                fontsize=9,
                color=_COLOR_ZIMBABWE,
                fontweight="bold",
            )

    lim_min = min(y_actual.min(), y_pred.min()) - 0.2
    lim_max = max(y_actual.max(), y_pred.max()) + 0.2
    ax.plot([lim_min, lim_max], [lim_min, lim_max], "k--", linewidth=1.4, alpha=0.45, label="Perfect fit")

    r2 = r2_score(y_actual, y_pred)
    ax.set_xlabel("Actual Death Rate (%)", fontsize=12)
    ax.set_ylabel("Predicted Death Rate (%)", fontsize=12)
    ax.set_title(
        f"Predictions vs Actual — {model_name}  (R² = {r2:.3f})",
        fontsize=13,
        fontweight="bold",
    )
    ax.legend(framealpha=0.85, fontsize=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    _ensure_dir(output_path)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Predictions vs actual plot saved → %s", output_path)


def save_model(model, path: str) -> None:
    _ensure_dir(path)
    joblib.dump(model, path)
    logger.info("Model saved → %s", path)


def load_model(path: str):
    model = joblib.load(path)
    logger.info("Model loaded ← %s", path)
    return model


def _ensure_dir(file_path: str) -> None:
    directory = os.path.dirname(os.path.abspath(file_path))
    os.makedirs(directory, exist_ok=True)
