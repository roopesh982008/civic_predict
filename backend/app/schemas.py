from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---------- Auth ----------
class OtpRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    name: Optional[str] = None


class OtpVerify(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    code: str = Field(..., min_length=4, max_length=8)
    name: Optional[str] = None


class DemoLoginRequest(BaseModel):
    role: str = Field(..., pattern="^(citizen|staff|officer|super_admin)$")


class UserOut(BaseModel):
    id: int
    role: str
    name: str
    phone_masked: str
    email: Optional[str] = None
    ward_id: Optional[int] = None
    ward_name: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    is_active: bool = True

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Wards & Departments ----------
class WardCreate(BaseModel):
    code: str
    name: str
    zone: str = "Central Zone"
    center_lat: float
    center_lng: float
    area_sq_km: float = 2.4
    population: int = 42000


class WardOut(BaseModel):
    id: int
    code: str
    name: str
    zone: str
    center_lat: float
    center_lng: float
    area_sq_km: float
    population: int
    asset_count: int = 0
    open_complaints: int = 0
    avg_risk_score: float = 0.0


class DepartmentCreate(BaseModel):
    code: str
    name: str
    asset_type: str
    head_name: Optional[str] = None
    sla_hours: int = 48
    contact_email: Optional[str] = None


class DepartmentOut(BaseModel):
    id: int
    code: str
    name: str
    asset_type: str
    head_name: Optional[str] = None
    sla_hours: int
    contact_email: Optional[str] = None

    model_config = {"from_attributes": True}


class UserCreateAdmin(BaseModel):
    role: str = Field(..., pattern="^(citizen|staff|officer|super_admin)$")
    name: str
    phone: str
    email: Optional[str] = None
    ward_id: Optional[int] = None
    department_id: Optional[int] = None


# ---------- Assets ----------
class AssetCreate(BaseModel):
    asset_code: Optional[str] = None
    name: str
    asset_type: str = Field(..., pattern="^(streetlight|pothole|drain)$")
    geometry_type: str = "point"
    lat: float
    lng: float
    address: Optional[str] = None
    install_date: date
    ward_id: int
    expected_lifespan_years: Optional[float] = None
    replacement_cost_inr: Optional[float] = None
    avg_repair_cost_inr: Optional[float] = None


class AssetUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    status: Optional[str] = None
    expected_lifespan_years: Optional[float] = None
    replacement_cost_inr: Optional[float] = None


# ---------- Complaints ----------
class ComplaintAssign(BaseModel):
    assigned_to_id: Optional[int] = None
    contractor_name: Optional[str] = None


class ComplaintStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(submitted|assigned|in_progress|resolved)$")
    note: Optional[str] = None


# ---------- Maintenance ----------
class MaintenanceCreate(BaseModel):
    asset_id: int
    complaint_id: Optional[int] = None
    action: str
    root_cause: str
    cost_inr: float = 0.0
    contractor: Optional[str] = None
    is_replacement: bool = False
    notes: Optional[str] = None
    resolve_complaint: bool = True


# ---------- Scoring ----------
class TriggerScoringRequest(BaseModel):
    mode: str = Field("hybrid", pattern="^(rule_only|ml_only|hybrid)$")
    retrain: bool = True
    monsoon_override: Optional[bool] = None
