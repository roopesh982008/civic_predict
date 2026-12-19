"""CivicPredict Analytics & ML Service.

Kept deliberately separate from the main FastAPI CRUD layer, per architecture spec:
- Stage 1: Transparent rule-based weighted risk scorer (0-100) + repair/replace rules
- Stage 2: Random Forest / Gradient Boosting 30-day failure probability + DBSCAN hotspot clustering
- Photo analyzer: Pluggable damage severity & category check (ready for MobileNet/YOLO)
- Scheduler: Nightly APScheduler / CLI job writing scores back to DB
"""
