"""Standalone nightly scheduler for the separate ML scoring service.

Run via:
  python -m ml_service.scheduler --once    # Run scoring immediately and exit
  python -m ml_service.scheduler           # Keep running, scoring nightly at 02:00 IST
"""

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import SessionLocal
from ml_service.run_scoring import run_scoring_pipeline


def execute_nightly_job():
    with SessionLocal() as db:
        res = run_scoring_pipeline(db, mode="hybrid", retrain=True, triggered_by="nightly_scheduler")
        print(
            f"[CivicPredict Scheduler] run={res['run_id']} assets={res['assets_scored']} "
            f"critical={res['critical_count']} high={res['high_count']} hotspots={res['hotspots_detected']} "
            f"duration={res['duration_ms']}ms"
        )


def main():
    parser = argparse.ArgumentParser(description="CivicPredict ML scoring scheduler")
    parser.add_argument("--once", action="store_true", help="Run scoring once and exit")
    parser.add_argument("--hour", type=int, default=2, help="Hour (24h) for nightly scoring")
    parser.add_argument("--minute", type=int, default=0, help="Minute for nightly scoring")
    args = parser.parse_args()

    if args.once:
        execute_nightly_job()
        return

    from apscheduler.schedulers.blocking import BlockingScheduler

    scheduler = BlockingScheduler(timezone="Asia/Kolkata")
    scheduler.add_job(execute_nightly_job, "cron", hour=args.hour, minute=args.minute, id="nightly_risk_score")
    print(f"[CivicPredict Scheduler] Running nightly scoring at {args.hour:02d}:{args.minute:02d} IST. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("[CivicPredict Scheduler] Stopped.")


if __name__ == "__main__":
    main()
