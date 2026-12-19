"""Orchestrates the CivicPredict scoring job (Flow 3: Prediction).

Reads complaints & maintenance history per asset, runs Stage 1 rule scorer +
Stage 2 RandomForest ML failure predictor + DBSCAN hotspot clustering,
persists RiskScore & ScoringRun records, updates flagged assets, and
triggers officer notifications when assets cross the risk threshold.
"""

from datetime import datetime, timezone
import sys
import time
import uuid
from pathlib import Path
from typing import Dict, Optional

# Allow running both from backend API and standalone CLI
ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy.orm import Session

from ml_service.features import build_asset_features
from ml_service.ml_model import detect_spatial_hotspots, train_and_predict_failure_prob
from ml_service.rule_scorer import build_recommendation, classify_risk_level, score_asset_rule_based


def run_scoring_pipeline(
    db: Session,
    mode: str = "hybrid",
    retrain: bool = True,
    monsoon_override: Optional[bool] = None,
    triggered_by: str = "scheduler",
    emit_notifications: bool = True,
) -> Dict:
    from app.config import RISK_ALERT_THRESHOLD
    from app.models import Asset, RiskScore, ScoringRun
    from app.notifications import create_notification

    t0 = time.perf_counter()
    now = datetime.now(timezone.utc)
    run_id = f"run-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

    features = build_asset_features(db, ref_time=now, monsoon_override=monsoon_override)
    if not features:
        return {"run_id": run_id, "assets_scored": 0, "critical_count": 0, "high_count": 0}

    # Stage 2 ML probability + DBSCAN spatial hotspots
    ml_probs, model_metrics = train_and_predict_failure_prob(features, retrain=retrain)
    cluster_map, hotspot_clusters = detect_spatial_hotspots(features)

    # Fetch previous latest scores to only alert on newly crossed thresholds (or criticals)
    assets_by_id = {a.id: a for a in db.query(Asset).all()}
    prev_scores: Dict[int, float] = {}
    for rs in (
        db.query(RiskScore)
        .order_by(RiskScore.computed_at.desc())
        .all()
    ):
        if rs.asset_id not in prev_scores:
            prev_scores[rs.asset_id] = float(rs.score)

    critical_count = 0
    high_count = 0
    new_alerts = 0

    for feat, ml_prob in zip(features, ml_probs):
        rule_res = score_asset_rule_based(feat)
        rule_score = rule_res["rule_score"]
        ml_score = round(ml_prob * 100.0, 1)

        if mode == "rule_only":
            final_score = rule_score
            model_ver = "rule-v1.0"
        elif mode == "ml_only":
            final_score = ml_score
            model_ver = "rf-30d-v1.0"
        else:
            # Hybrid blend: transparent rule score (60%) + ML 30d failure prob (40%)
            final_score = round(0.60 * rule_score + 0.40 * ml_score, 1)
            model_ver = "hybrid-v1.0"

        final_score = min(100.0, max(0.0, final_score))
        risk_level = classify_risk_level(final_score)
        rec, reason = build_recommendation(feat, final_score)
        cluster_id = cluster_map.get(feat["asset_id"])

        factors_payload = dict(rule_res["factors"])
        factors_payload["ml_probability_30d"] = round(ml_prob, 4)
        factors_payload["ml_score"] = ml_score
        factors_payload["rule_score"] = rule_score
        factors_payload["blend_mode"] = mode

        if risk_level == "critical":
            critical_count += 1
        elif risk_level == "high":
            high_count += 1

        rs = RiskScore(
            asset_id=feat["asset_id"],
            run_id=run_id,
            score=final_score,
            rule_score=rule_score,
            ml_probability_30d=round(ml_prob, 4),
            ml_score=ml_score,
            risk_level=risk_level,
            recommendation=rec,
            recommendation_reason=reason,
            factors=factors_payload,
            cluster_id=cluster_id,
            model_version=model_ver,
            computed_at=now,
        )
        db.add(rs)

        asset = assets_by_id.get(feat["asset_id"])
        if asset:
            if final_score >= RISK_ALERT_THRESHOLD and asset.status == "active":
                asset.status = "flagged"
            elif final_score < 50.0 and asset.status == "flagged":
                asset.status = "active"

            prev = prev_scores.get(asset.id, 0.0)
            if emit_notifications and final_score >= RISK_ALERT_THRESHOLD and (prev < RISK_ALERT_THRESHOLD or new_alerts < 3 and prev == 0.0):
                create_notification(
                    db=db,
                    target_role="officer",
                    channel="in_app",
                    event_type="risk_alert",
                    title=f"High Risk Alert: #{asset.asset_code} ({final_score:.0f}/100)",
                    message=reason,
                    related_asset_id=asset.id,
                )
                new_alerts += 1

    duration_ms = int((time.perf_counter() - t0) * 1000)
    scoring_run = ScoringRun(
        run_id=run_id,
        mode=mode,
        assets_scored=len(features),
        critical_count=critical_count,
        high_count=high_count,
        hotspot_clusters=hotspot_clusters,
        model_metrics=model_metrics,
        triggered_by=triggered_by,
        duration_ms=duration_ms,
        created_at=now,
    )
    db.add(scoring_run)
    db.commit()

    return {
        "run_id": run_id,
        "mode": mode,
        "assets_scored": len(features),
        "critical_count": critical_count,
        "high_count": high_count,
        "hotspots_detected": len(hotspot_clusters),
        "hotspot_clusters": hotspot_clusters,
        "model_metrics": model_metrics,
        "alerts_emitted": new_alerts,
        "duration_ms": duration_ms,
        "computed_at": now.isoformat(),
    }


if __name__ == "__main__":
    from app.database import SessionLocal

    with SessionLocal() as session:
        result = run_scoring_pipeline(session, mode="hybrid", triggered_by="cli")
        print(f"Scoring complete: {result['run_id']} | scored={result['assets_scored']} critical={result['critical_count']} high={result['high_count']} hotspots={result['hotspots_detected']} ({result['duration_ms']}ms)")
