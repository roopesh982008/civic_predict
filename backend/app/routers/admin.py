import csv
from datetime import date, datetime, timezone
import io
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload

from ..auth import mask_phone, require_roles
from ..config import DUPLICATE_RADIUS_METERS
from ..database import get_db
from ..geo import find_nearest_asset, haversine_meters
from ..models import Asset, Complaint, Department, ImportLog, RiskScore, User, Ward
from ..notifications import create_notification
from ..schemas import DepartmentCreate, UserCreateAdmin, WardCreate

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/wards")
def list_wards(db: Session = Depends(get_db)):
    wards = db.query(Ward).order_by(Ward.code.asc()).all()
    latest = {}
    for rs in db.query(RiskScore).order_by(RiskScore.computed_at.desc()).all():
        if rs.asset_id not in latest:
            latest[rs.asset_id] = rs

    assets = db.query(Asset).all()
    complaints = db.query(Complaint).all()
    items = []
    for w in wards:
        wa = [a for a in assets if a.ward_id == w.id]
        wc = [c for c in complaints if c.ward_id == w.id]
        scores = [latest[a.id].score for a in wa if a.id in latest]
        items.append(
            {
                "id": w.id,
                "code": w.code,
                "name": w.name,
                "zone": w.zone,
                "center_lat": w.center_lat,
                "center_lng": w.center_lng,
                "area_sq_km": w.area_sq_km,
                "population": w.population,
                "asset_count": len(wa),
                "open_complaints": sum(1 for c in wc if c.status != "resolved"),
                "avg_risk_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            }
        )
    return {"items": items}


@router.post("/wards", status_code=201)
def create_ward(
    payload: WardCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
):
    if db.query(Ward).filter(Ward.code == payload.code.strip().upper()).first():
        raise HTTPException(status_code=400, detail="Ward code already exists")
    w = Ward(**payload.model_dump())
    w.code = w.code.strip().upper()
    db.add(w)
    db.commit()
    db.refresh(w)
    return {"id": w.id, "code": w.code, "name": w.name}


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    return {"items": db.query(Department).order_by(Department.code.asc()).all()}


@router.post("/departments", status_code=201)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
):
    if db.query(Department).filter(Department.code == payload.code.strip().upper()).first():
        raise HTTPException(status_code=400, detail="Department code already exists")
    d = Department(**payload.model_dump())
    d.code = d.code.strip().upper()
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


@router.get("/staff")
def list_staff(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("officer", "super_admin", "staff")),
):
    users = (
        db.query(User)
        .options(joinedload(User.ward), joinedload(User.department))
        .filter(User.role == "staff", User.is_active == True)
        .all()
    )
    return {
        "items": [
            {
                "id": u.id,
                "name": u.name,
                "department_name": u.department.name if u.department else None,
                "ward_name": u.ward.name if u.ward else None,
            }
            for u in users
        ]
    }


@router.get("/users")
def list_users(
    role: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin", "officer")),
):
    q = db.query(User).options(joinedload(User.ward), joinedload(User.department))
    if role:
        q = q.filter(User.role == role)
    return {
        "items": [
            {
                "id": u.id,
                "role": u.role,
                "name": u.name,
                "phone_masked": mask_phone(u.phone),
                "email": u.email,
                "ward_name": u.ward.name if u.ward else None,
                "department_name": u.department.name if u.department else None,
                "is_active": u.is_active,
            }
            for u in q.order_by(User.id.asc()).all()
        ]
    }


@router.post("/users", status_code=201)
def create_user(
    payload: UserCreateAdmin,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
):
    phone = payload.phone.strip().replace(" ", "")
    if db.query(User).filter(User.phone == phone).first():
        raise HTTPException(status_code=400, detail="Phone number already exists")
    u = User(
        role=payload.role,
        name=payload.name.strip(),
        phone=phone,
        email=payload.email,
        ward_id=payload.ward_id,
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return {"id": u.id, "role": u.role, "name": u.name, "phone_masked": mask_phone(u.phone)}


@router.post("/import-complaints")
async def import_complaints_csv_or_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("officer", "super_admin")),
):
    """Bulk CSV/Excel onboarding tool for municipal legacy complaint records."""
    fname = (file.filename or "").lower()
    raw = await file.read()
    rows = []

    if fname.endswith(".csv"):
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
    elif fname.endswith(".xlsx") or fname.endswith(".xls"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
            ws = wb.active
            headers = [str(cell.value or "").strip() for cell in ws[1]]
            for r in ws.iter_rows(min_row=2, values_only=True):
                if any(v is not None for v in r):
                    rows.append({headers[i]: ("" if v is None else str(v)) for i, v in enumerate(headers) if i < len(r)})
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to read Excel file: {exc}")
    else:
        raise HTTPException(status_code=400, detail="Please upload a .csv or .xlsx file")

    if not rows:
        raise HTTPException(status_code=400, detail="File has no data rows")

    wards = db.query(Ward).all()
    assets = db.query(Asset).all()
    depts = {d.asset_type: d for d in db.query(Department).all()}
    fallback_user = db.query(User).filter(User.role == "citizen").first() or admin

    imported = 0
    skipped = 0
    errors = []

    for idx, row in enumerate(rows, start=2):
        try:
            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            category = norm.get("category", "pothole").lower()
            if category not in ("streetlight", "pothole", "drain"):
                if "light" in category or "lamp" in category:
                    category = "streetlight"
                elif "drain" in category or "water" in category:
                    category = "drain"
                else:
                    category = "pothole"

            lat = float(norm.get("lat") or norm.get("latitude") or 0)
            lng = float(norm.get("lng") or norm.get("longitude") or norm.get("lon") or 0)
            if not (lat and lng):
                raise ValueError("Missing valid lat/lng coordinates")

            title = norm.get("title") or f"Imported {category} issue"
            description = norm.get("description") or title
            severity = float(norm.get("severity") or 3.0)
            status = (norm.get("status") or "submitted").lower()
            if status not in ("submitted", "assigned", "in_progress", "resolved"):
                status = "submitted"

            created_str = norm.get("created_at") or norm.get("date")
            try:
                created_at = datetime.fromisoformat(created_str.replace("Z", "+00:00")) if created_str else datetime.now(timezone.utc)
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
            except Exception:
                created_at = datetime.now(timezone.utc)

            # Match nearest asset or create one
            asset, _ = find_nearest_asset(assets, lat, lng, DUPLICATE_RADIUS_METERS * 2, asset_type=category)
            ward = min(wards, key=lambda w: haversine_meters(lat, lng, w.center_lat, w.center_lng))
            if not asset:
                prefix = {"streetlight": "SL", "pothole": "RD", "drain": "DR"}[category]
                code = f"{prefix}-{int(uuid.uuid4().int % 8999) + 1000}"
                asset = Asset(
                    asset_code=code,
                    name=f"{ward.code} Imported {category.title()} #{code.split('-')[1]}",
                    asset_type=category,
                    lat=lat,
                    lng=lng,
                    ward_id=ward.id,
                    department_id=depts[category].id if category in depts else None,
                    install_date=date.today(),
                    status="active",
                )
                db.add(asset)
                db.flush()
                assets.append(asset)

            comp = Complaint(
                complaint_code=f"IMP-{uuid.uuid4().hex[:6].upper()}",
                user_id=fallback_user.id,
                asset_id=asset.id,
                ward_id=asset.ward_id,
                category=category,
                title=title[:160],
                description=description,
                lat=lat,
                lng=lng,
                severity=max(1.0, min(5.0, severity)),
                status=status,
                source="csv_import",
                is_repeat_failure=True,
                created_at=created_at,
                resolved_at=created_at if status == "resolved" else None,
            )
            db.add(comp)
            imported += 1
        except Exception as exc:
            skipped += 1
            if len(errors) < 20:
                errors.append(f"Row {idx}: {exc}")

    log = ImportLog(
        filename=file.filename or "upload.csv",
        imported_by_id=admin.id,
        rows_total=len(rows),
        rows_imported=imported,
        rows_skipped=skipped,
        errors=errors,
    )
    db.add(log)
    create_notification(
        db=db,
        target_role="officer",
        channel="in_app",
        event_type="import",
        title=f"Bulk Import Complete: {imported} rows",
        message=f"Imported {imported}/{len(rows)} complaints from {log.filename}. Run the Prediction Engine to update risk scores.",
    )
    db.commit()
    return {
        "import_id": log.id,
        "filename": log.filename,
        "rows_total": log.rows_total,
        "rows_imported": log.rows_imported,
        "rows_skipped": log.rows_skipped,
        "errors": errors,
    }


@router.get("/imports")
def list_imports(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("officer", "super_admin")),
):
    logs = db.query(ImportLog).order_by(ImportLog.created_at.desc()).limit(20).all()
    return {
        "items": [
            {
                "id": l.id,
                "filename": l.filename,
                "rows_total": l.rows_total,
                "rows_imported": l.rows_imported,
                "rows_skipped": l.rows_skipped,
                "errors": l.errors,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ]
    }
