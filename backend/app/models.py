from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Ward(Base):
    __tablename__ = "wards"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    zone = Column(String(80), nullable=False, default="Central Zone")
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    area_sq_km = Column(Float, default=2.4)
    population = Column(Integer, default=42000)
    boundary_geojson = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    assets = relationship("Asset", back_populates="ward")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    asset_type = Column(String(40), nullable=False)  # streetlight | pothole | drain
    head_name = Column(String(120), nullable=True)
    sla_hours = Column(Integer, default=48)
    contact_email = Column(String(120), nullable=True)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    role = Column(String(32), nullable=False, index=True)  # citizen | staff | officer | super_admin
    name = Column(String(120), nullable=False)
    phone = Column(String(20), unique=True, nullable=False, index=True)
    email = Column(String(120), nullable=True)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    ward = relationship("Ward")
    department = relationship("Department")


class OtpChallenge(Base):
    __tablename__ = "otp_challenges"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(20), index=True, nullable=False)
    code_hash = Column(String(128), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, index=True)
    asset_code = Column(String(32), unique=True, nullable=False, index=True)  # e.g. SL-2231
    name = Column(String(160), nullable=False)
    asset_type = Column(String(32), nullable=False, index=True)  # streetlight | pothole | drain
    geometry_type = Column(String(16), default="point")  # point | line
    lat = Column(Float, nullable=False, index=True)
    lng = Column(Float, nullable=False, index=True)
    line_coords = Column(JSON, nullable=True)  # optional polyline for road/drain segments
    address = Column(String(220), nullable=True)
    install_date = Column(Date, nullable=False)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    status = Column(String(32), default="active", index=True)  # active | under_repair | flagged | decommissioned
    expected_lifespan_years = Column(Float, default=10.0)
    replacement_cost_inr = Column(Float, default=18000.0)
    avg_repair_cost_inr = Column(Float, default=2400.0)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    ward = relationship("Ward", back_populates="assets")
    department = relationship("Department")
    complaints = relationship("Complaint", back_populates="asset")
    maintenance_records = relationship("MaintenanceRecord", back_populates="asset")
    risk_scores = relationship("RiskScore", back_populates="asset", order_by="desc(RiskScore.computed_at)")


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    complaint_code = Column(String(32), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=False, index=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    contractor_name = Column(String(120), nullable=True)

    category = Column(String(32), nullable=False, index=True)  # streetlight | pothole | drain
    title = Column(String(160), nullable=False)
    description = Column(Text, nullable=False)
    photo_url = Column(String(300), nullable=True)
    ai_verified_category = Column(String(32), nullable=True)
    ai_confidence = Column(Float, nullable=True)

    lat = Column(Float, nullable=False, index=True)
    lng = Column(Float, nullable=False, index=True)
    severity = Column(Float, default=3.0)  # 1 (minor) to 5 (critical)
    status = Column(String(32), default="submitted", index=True)  # submitted | assigned | in_progress | resolved
    upvotes = Column(Integer, default=1)
    is_repeat_failure = Column(Boolean, default=False)
    source = Column(String(32), default="citizen_portal")  # citizen_portal | csv_import | synthetic

    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    assigned_at = Column(DateTime(timezone=True), nullable=True)
    in_progress_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    reporter = relationship("User", foreign_keys=[user_id])
    assignee = relationship("User", foreign_keys=[assigned_to_id])
    asset = relationship("Asset", back_populates="complaints")
    ward = relationship("Ward")


class ComplaintUpvote(Base):
    __tablename__ = "complaint_upvotes"
    __table_args__ = (UniqueConstraint("complaint_id", "user_id", name="uq_complaint_user_upvote"),)

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=True, index=True)
    performed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    maintenance_date = Column(DateTime(timezone=True), default=utcnow, index=True)
    action = Column(String(160), nullable=False)
    root_cause = Column(String(200), nullable=False)
    cost_inr = Column(Float, default=0.0)
    contractor = Column(String(120), nullable=True)
    is_replacement = Column(Boolean, default=False)
    before_photo_url = Column(String(300), nullable=True)
    after_photo_url = Column(String(300), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    asset = relationship("Asset", back_populates="maintenance_records")
    complaint = relationship("Complaint")
    performed_by = relationship("User")


class RiskScore(Base):
    __tablename__ = "risk_scores"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    run_id = Column(String(64), nullable=False, index=True)

    score = Column(Float, nullable=False, index=True)  # 0-100 combined/active score
    rule_score = Column(Float, nullable=False)         # Stage 1 rule-based weighted score (0-100)
    ml_probability_30d = Column(Float, nullable=True)  # Stage 2 probability of failure next 30d (0-1)
    ml_score = Column(Float, nullable=True)            # Stage 2 scaled score (0-100)
    risk_level = Column(String(16), nullable=False, index=True)  # low | moderate | high | critical
    recommendation = Column(String(32), nullable=False)  # monitor | inspect | repair | replace
    recommendation_reason = Column(Text, nullable=False)
    factors = Column(JSON, nullable=False)  # Explainable feature values & weighted contributions
    cluster_id = Column(Integer, nullable=True)  # DBSCAN/K-means hotspot cluster ID
    model_version = Column(String(40), default="hybrid-v1.0")
    computed_at = Column(DateTime(timezone=True), default=utcnow, index=True)

    asset = relationship("Asset", back_populates="risk_scores")


class ScoringRun(Base):
    __tablename__ = "scoring_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), unique=True, nullable=False, index=True)
    mode = Column(String(32), default="hybrid")  # rule_only | ml_only | hybrid
    assets_scored = Column(Integer, default=0)
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    hotspot_clusters = Column(JSON, nullable=True)
    model_metrics = Column(JSON, nullable=True)
    triggered_by = Column(String(80), default="scheduler")
    duration_ms = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    target_role = Column(String(32), nullable=True, index=True)  # optional broadcast role
    channel = Column(String(24), default="in_app")  # in_app | sms | whatsapp | email
    event_type = Column(String(40), nullable=False)  # complaint_status | risk_alert | assignment | import
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    related_asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    related_complaint_id = Column(Integer, ForeignKey("complaints.id"), nullable=True)
    is_read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


class ImportLog(Base):
    __tablename__ = "import_logs"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(200), nullable=False)
    imported_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    rows_total = Column(Integer, default=0)
    rows_imported = Column(Integer, default=0)
    rows_skipped = Column(Integer, default=0)
    errors = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
