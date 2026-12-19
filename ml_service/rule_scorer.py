"""Stage 1: Transparent Rule-Based Weighted Risk Scorer (0-100).

Implements the exact formula described in CivicPredict_Project_Explained.pdf:
  Risk = w1 * complaints_last_90d
       + w2 * repeat_failure_count
       + w3 * (1 / days_since_last_repair)
       + w4 * asset_age
       + w5 * average_severity
       + w6 * complaint_density_nearby
       + w7 * seasonal_factor
"""

from typing import Dict, Tuple

# Weights sum to 100 points across normalized [0, 1] feature components
WEIGHTS = {
    "complaints_90d": 24.0,
    "repeat_failures": 22.0,
    "repair_recency": 14.0,
    "asset_age": 12.0,
    "avg_severity": 12.0,
    "nearby_density": 9.0,
    "seasonal_factor": 7.0,
}


def classify_risk_level(score: float) -> str:
    if score >= 80.0:
        return "critical"
    if score >= 60.0:
        return "high"
    if score >= 35.0:
        return "moderate"
    return "low"


def build_recommendation(feat: Dict, score: float) -> Tuple[str, str]:
    c180 = feat["complaints_last_180d"]
    repairs180 = feat["repair_count_180d"]
    age_ratio = feat["age_ratio"]
    cost_ratio = feat["cost_to_replace_ratio"]
    asset_code = feat["asset_code"]
    asset_label = feat["asset_type"].replace("_", " ").title()

    failures_6m = max(c180, repairs180)
    if (failures_6m >= 4 and score >= 75.0) or (cost_ratio >= 0.45 and score >= 68.0) or (score >= 86.0 and age_ratio >= 0.7):
        return (
            "replace",
            (
                f"{asset_label} #{asset_code} recorded {failures_6m} failures in 6 months "
                f"(6m repair spend = ₹{int(feat['repair_cost_180d_inr']):,}, "
                f"{int(cost_ratio * 100)}% of replacement cost ₹{int(feat['replacement_cost_inr']):,}). "
                f"Recommend full replacement instead of repeated patching."
            ),
        )
    if score >= 60.0 or feat["open_complaints"] >= 2:
        return (
            "repair",
            (
                f"Elevated risk ({score:.0f}/100) with {feat['complaints_last_90d']} complaints in 90 days "
                f"and avg severity {feat['avg_severity']:.1f}/5. Schedule preventive repair & root-cause audit."
            ),
        )
    if score >= 35.0:
        return (
            "inspect",
            (
                f"Moderate wear detected (age {feat['asset_age_years']:.1f} yrs, "
                f"{feat['nearby_complaint_density']} nearby complaints). Include in next routine ward inspection."
            ),
        )
    return (
        "monitor",
        f"Asset operating within healthy baseline (score {score:.0f}/100). Continue standard monitoring.",
    )


def score_asset_rule_based(feat: Dict) -> Dict:
    # Normalize each feature smoothly into [0, 1]
    n_c90 = min(1.0, feat["complaints_last_90d"] / 5.0)
    n_repeat = min(1.0, feat["repeat_failure_count"] / 4.0)

    # Recency stress: recent repair indicates active chronic fault
    days = feat["days_since_last_repair"]
    if days is None or feat["complaints_last_180d"] == 0:
        n_recency = 0.0
    elif days <= 7:
        n_recency = 1.0
    elif days <= 30:
        n_recency = 0.85
    else:
        n_recency = min(1.0, 22.0 / days)

    n_age = min(1.0, feat["age_ratio"])
    n_sev = min(1.0, max(0.0, (feat["avg_severity"] - 1.0) / 4.0)) if feat["total_complaints"] > 0 else 0.0
    n_nearby = min(1.0, feat["nearby_complaint_density"] / 18.0)
    n_season = min(1.0, feat["seasonal_factor"])

    contributions = [
        {
            "key": "complaints_90d",
            "label": "Complaints (last 90d)",
            "raw_value": f"{feat['complaints_last_90d']} reports",
            "normalized": round(n_c90, 3),
            "weight": WEIGHTS["complaints_90d"],
            "points": round(n_c90 * WEIGHTS["complaints_90d"], 1),
        },
        {
            "key": "repeat_failures",
            "label": "Repeat failures (180d)",
            "raw_value": f"{feat['repeat_failure_count']} repeats",
            "normalized": round(n_repeat, 3),
            "weight": WEIGHTS["repeat_failures"],
            "points": round(n_repeat * WEIGHTS["repeat_failures"], 1),
        },
        {
            "key": "repair_recency",
            "label": "Recency since last repair",
            "raw_value": f"{days}d ago" if days is not None else "No repair logged",
            "normalized": round(n_recency, 3),
            "weight": WEIGHTS["repair_recency"],
            "points": round(n_recency * WEIGHTS["repair_recency"], 1),
        },
        {
            "key": "asset_age",
            "label": "Asset age vs lifespan",
            "raw_value": f"{feat['asset_age_years']:.1f} / {feat['expected_lifespan_years']:.0f} yrs",
            "normalized": round(n_age, 3),
            "weight": WEIGHTS["asset_age"],
            "points": round(n_age * WEIGHTS["asset_age"], 1),
        },
        {
            "key": "avg_severity",
            "label": "Average report severity",
            "raw_value": f"{feat['avg_severity']:.1f} / 5.0" if feat["total_complaints"] > 0 else "N/A",
            "normalized": round(n_sev, 3),
            "weight": WEIGHTS["avg_severity"],
            "points": round(n_sev * WEIGHTS["avg_severity"], 1),
        },
        {
            "key": "nearby_density",
            "label": "Nearby complaint density",
            "raw_value": f"{feat['nearby_complaint_density']} within 150m",
            "normalized": round(n_nearby, 3),
            "weight": WEIGHTS["nearby_density"],
            "points": round(n_nearby * WEIGHTS["nearby_density"], 1),
        },
        {
            "key": "seasonal_factor",
            "label": "Seasonal factor",
            "raw_value": "Monsoon risk" if feat["monsoon_active"] else "Dry-season baseline",
            "normalized": round(n_season, 3),
            "weight": WEIGHTS["seasonal_factor"],
            "points": round(n_season * WEIGHTS["seasonal_factor"], 1),
        },
    ]

    total = round(min(100.0, max(0.0, sum(c["points"] for c in contributions))), 1)
    level = classify_risk_level(total)
    rec, reason = build_recommendation(feat, total)

    return {
        "rule_score": total,
        "risk_level": level,
        "recommendation": rec,
        "recommendation_reason": reason,
        "factors": {
            "contributions": contributions,
            "raw_metrics": {
                "complaints_last_90d": feat["complaints_last_90d"],
                "complaints_last_180d": feat["complaints_last_180d"],
                "repeat_failure_count": feat["repeat_failure_count"],
                "repair_count_180d": feat["repair_count_180d"],
                "days_since_last_repair": feat["days_since_last_repair"],
                "asset_age_years": feat["asset_age_years"],
                "avg_severity": feat["avg_severity"],
                "nearby_complaint_density": feat["nearby_complaint_density"],
                "seasonal_factor": feat["seasonal_factor"],
                "repair_cost_180d_inr": feat["repair_cost_180d_inr"],
                "replacement_cost_inr": feat["replacement_cost_inr"],
            },
        },
    }
