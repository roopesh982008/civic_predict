"""Stage 2: Machine Learning Failure Predictor & Spatial Hotspot Clustering.

Uses scikit-learn:
- GradientBoostingClassifier / RandomForestClassifier predicting
  "probability of failure in the next 30 days"
- DBSCAN on (lat, lng) coordinates (Haversine metric) to identify spatial complaint hotspots
"""

from pathlib import Path
from typing import Dict, List, Tuple
import math
import numpy as np

FEATURE_COLS = [
    "complaints_last_90d",
    "complaints_last_180d",
    "repeat_failure_count",
    "repair_count_180d",
    "inv_days_since_repair",
    "age_ratio",
    "avg_severity",
    "nearby_complaint_density",
    "seasonal_factor",
    "open_complaints",
]

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def _to_matrix(features: List[Dict]) -> np.ndarray:
    return np.array(
        [[float(f.get(col, 0.0) or 0.0) for col in FEATURE_COLS] for f in features],
        dtype=np.float64,
    )


def _build_training_labels(features: List[Dict]) -> np.ndarray:
    """Derive realistic 30-day failure target from historical complaint trajectory.

    In production with multi-year snapshots, y=1 means the asset experienced a
    verified failure within (t, t+30d] strictly after the feature snapshot date t.
    """
    y = []
    for f in features:
        prob_signal = (
            1.0 if f["complaints_last_30d"] >= 1 else 0.0
        )
        # Also include chronic high-repeat assets as positive examples
        if f["repeat_failure_count"] >= 3 and f["avg_severity"] >= 3.2:
            prob_signal = 1.0
        y.append(int(prob_signal))
    return np.array(y, dtype=np.int32)


def train_and_predict_failure_prob(
    features: List[Dict],
    retrain: bool = True,
) -> Tuple[List[float], Dict]:
    """Train RandomForest on asset features and return 30-day failure probabilities."""
    if not features:
        return [], {"status": "empty"}

    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import accuracy_score, roc_auc_score
        from sklearn.model_selection import cross_val_predict, StratifiedKFold
    except ImportError:
        # Graceful fallback if scikit-learn is unavailable
        probs = [min(0.95, f["repeat_failure_count"] * 0.16 + f["complaints_last_90d"] * 0.11) for f in features]
        return probs, {"model": "fallback_linear", "note": "scikit-learn not installed"}

    X = _to_matrix(features)
    y = _build_training_labels(features)

    # Guard against single-class datasets
    unique_classes = np.unique(y)
    if len(unique_classes) < 2:
        default_p = float(unique_classes[0]) * 0.7 + 0.1
        return [default_p] * len(features), {
            "model": "RandomForestClassifier",
            "status": "single_class_fallback",
            "samples": int(len(features)),
        }

    clf = RandomForestClassifier(
        n_estimators=140,
        max_depth=6,
        min_samples_leaf=2,
        random_state=42,
        class_weight="balanced",
    )

    n_splits = min(5, int(min(np.sum(y == 0), np.sum(y == 1))))
    metrics: Dict = {
        "model": "RandomForestClassifier",
        "samples": int(len(features)),
        "positive_rate": round(float(np.mean(y)), 3),
        "n_estimators": 140,
    }

    if n_splits >= 2:
        skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        oof_probs = cross_val_predict(clf, X, y, cv=skf, method="predict_proba")[:, 1]
        oof_preds = (oof_probs >= 0.5).astype(int)
        metrics["cv_folds"] = n_splits
        metrics["cv_accuracy"] = round(float(accuracy_score(y, oof_preds)), 3)
        try:
            metrics["cv_roc_auc"] = round(float(roc_auc_score(y, oof_probs)), 3)
        except ValueError:
            pass
    else:
        oof_probs = None

    clf.fit(X, y)

    # Use blended OOF + fitted probabilities to avoid overly confident 0/1 overfitting on small demo datasets
    fit_probs = clf.predict_proba(X)[:, 1]
    if oof_probs is not None:
        final_probs = [round(float(0.65 * o + 0.35 * fp), 4) for o, fp in zip(oof_probs, fit_probs)]
    else:
        final_probs = [round(float(fp), 4) for fp in fit_probs]

    # Top feature importances for explainability
    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(FEATURE_COLS, clf.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )
    metrics["feature_importances"] = importances

    return final_probs, metrics


def detect_spatial_hotspots(
    features: List[Dict],
    eps_meters: float = 220.0,
    min_samples: int = 3,
) -> Tuple[Dict[int, int], List[Dict]]:
    """Run DBSCAN clustering (Haversine distance) on elevated-risk assets."""
    candidates = [f for f in features if f["complaints_last_180d"] >= 2 or f["repeat_failure_count"] >= 1]
    if len(candidates) < min_samples:
        return {}, []

    try:
        from sklearn.cluster import DBSCAN
    except ImportError:
        return {}, []

    coords_rad = np.radians(np.array([[c["lat"], c["lng"]] for c in candidates]))
    eps_rad = eps_meters / 6371000.0
    dbscan = DBSCAN(eps=eps_rad, min_samples=min_samples, metric="haversine").fit(coords_rad)

    asset_cluster_map: Dict[int, int] = {}
    clusters_raw: Dict[int, List[Dict]] = {}
    for feat, label in zip(candidates, dbscan.labels_):
        cid = int(label)
        if cid >= 0:
            asset_cluster_map[feat["asset_id"]] = cid
            clusters_raw.setdefault(cid, []).append(feat)

    cluster_summaries: List[Dict] = []
    for cid, items in sorted(clusters_raw.items()):
        avg_lat = sum(i["lat"] for i in items) / len(items)
        avg_lng = sum(i["lng"] for i in items) / len(items)
        total_c180 = sum(i["complaints_last_180d"] for i in items)
        max_dist = 80.0
        for i in items:
            dlat = math.radians(i["lat"] - avg_lat)
            dlng = math.radians(i["lng"] - avg_lng)
            a = (
                math.sin(dlat / 2) ** 2
                + math.cos(math.radians(avg_lat)) * math.cos(math.radians(i["lat"])) * math.sin(dlng / 2) ** 2
            )
            dist = 2 * 6371000.0 * math.asin(min(1.0, math.sqrt(a)))
            max_dist = max(max_dist, dist + 55.0)

        dominant_type = max(
            set(i["asset_type"] for i in items),
            key=lambda t: sum(1 for i in items if i["asset_type"] == t),
        )
        cluster_summaries.append(
            {
                "cluster_id": cid,
                "label": f"Hotspot #{cid + 1}",
                "center_lat": round(avg_lat, 6),
                "center_lng": round(avg_lng, 6),
                "radius_m": round(min(420.0, max_dist), 1),
                "asset_count": len(items),
                "complaints_180d": total_c180,
                "dominant_type": dominant_type,
                "asset_codes": [i["asset_code"] for i in items[:8]],
            }
        )

    cluster_summaries.sort(key=lambda c: c["complaints_180d"], reverse=True)
    return asset_cluster_map, cluster_summaries
