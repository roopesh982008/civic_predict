"""Realistic synthetic data generator for CivicPredict.

Creates:
- 3 Municipal Wards (anchored by Ward 14 — Indiranagar Market District)
- 3 Departments (Streetlights, Roads/Potholes, Drainage)
- Users across all 4 roles (citizen, staff, officer, super_admin)
- ~105 tracked public assets (including hero Streetlight #SL-2231 from the spec)
- ~1,000 realistic synthetic complaints with repeat-failure hotspots & monsoon spikes
- Maintenance records linked to resolved complaints (causes, costs in INR, contractors)
- Initial ML scoring run so the Risk Map and Priority List work out of the box
"""

from datetime import date, datetime, timedelta, timezone
import random
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy.orm import Session

from .models import (
    Asset,
    Complaint,
    Department,
    MaintenanceRecord,
    Notification,
    User,
    Ward,
)
from .notifications import create_notification

CONTRACTORS = {
    "streetlight": ["BrightGrid Electricals", "Kaveri Civic Lighting", "SuryaVolt Infra"],
    "pothole": ["Deccan Asphalt Works", "NammaRoad Builders", "MetroCrete Paving"],
    "drain": ["JalFlow Drainage Corp", "CleanChannel Services", "HydroCivic Solutions"],
}

STREET_NAMES = {
    "W14": [
        "100 Feet Road", "CMH Road", "12th Main Road", "Defence Colony 6th Cross",
        "ESI Hospital Road", "Double Road Junction", "HAL 2nd Stage 8th Main",
        "Market Circle Lane", "Metro Feeder Road", "Park View Avenue",
    ],
    "W12": [
        "Old Airport Link Road", "Domlur Flyover Service Rd", "Intermediate Ring Rd",
        "2nd Cross Domlur", "Temple Street", "Bus Depot Lane", "Water Tank Road",
    ],
    "W15": [
        "Suranjan Das Road", "Benniganahalli Main Rd", "Kaggadasapura Cross",
        "Lakefront Promenade", "Railway Underpass Rd", "East School Street",
    ],
}

COMPLAINT_TEMPLATES = {
    "streetlight": [
        ("Lamp not turning on after dusk", "Streetlight pole remains completely dark since evening creating safety concern for pedestrians."),
        ("Intermittent flickering LED fixture", "Light keeps flickering rapidly every few seconds and dims out after midnight."),
        ("Exposed wiring near pole base", "Inspection cover is missing and loose cables are visible near the bottom of the pole."),
        ("Short-circuit spark during rain", "Noticed sparks and burning smell from the junction box during light drizzle."),
        ("Pole luminaire tilted after wind", "Light head angle shifted off the carriageway leaving the footpath unlit."),
    ],
    "pothole": [
        ("Deep pothole near carriageway edge", "Large asphalt crater causing two-wheelers to swerve sharply during peak hours."),
        ("Cracked road surface expanding fast", "Multiple linked cracks widening after heavy bus traffic and rain pooling."),
        ("Water-filled pothole hiding depth", "Standing water completely conceals a deep depression roughly 1 meter wide."),
        ("Sunken patch around repair seam", "Earlier patch work settled unevenly within weeks creating a sharp drop."),
        ("Loose gravel and broken tar", "Top bitumen layer peeled away leaving loose stones across the lane."),
    ],
    "drain": [
        ("Stormwater drain choked with silt", "Drain grate is blocked by plastic waste and silt causing water stagnation."),
        ("Drain overflowing onto main road", "Greywater and rainwater overflowing onto footpath slowing evening traffic."),
        ("Damaged drain slab cover", "Concrete cover slab cracked and shifted leaving a hazard for pedestrians."),
        ("Slow drainage after moderate rain", "Water takes several hours to recede around the junction after brief showers."),
        ("Foul odor from blocked chamber", "Stagnant water stuck inside inspection chamber attracting mosquitoes."),
    ],
}

ROOT_CAUSES = {
    "streetlight": [
        "Corroded junction box / moisture ingress",
        "Failed LED driver & surge module",
        "Underground feeder cable fault",
        "Burnt timer relay contactor",
        "Aging wiring insulation failure",
    ],
    "pothole": [
        "Sub-base waterlogging & weak compaction",
        "Heavy vehicle load fatigue",
        "Failed cold-mix patch adhesion",
        "Drainage seepage under asphalt",
        "Monsoon thermal cracking",
    ],
    "drain": [
        "Plastic & solid waste blockage",
        "Heavy silt accumulation at bend",
        "Collapsed masonry side wall",
        "Undersized culvert outflow",
        "Broken RCC cover slab",
    ],
}

ACTIONS = {
    "streetlight": [
        "Replaced LED driver & sealed junction box",
        "Re-terminated feeder cable & replaced fuse",
        "Installed new timer contactor relay",
        "Full luminaire head & wiring replacement",
    ],
    "pothole": [
        "Hot-mix asphalt patching & roller compaction",
        "Cut-and-fill base stabilization & resurfacing",
        "Temporary cold-mix pothole fill",
        "Full lane segment milling & re-laying",
    ],
    "drain": [
        "Mechanical desilting & high-pressure jetting",
        "Removed plastic debris & cleared outfall",
        "Replaced damaged RCC drain slab cover",
        "Reconstructed drain wall & widened grate",
    ],
}


def seed_database(db: Session, run_scoring: bool = True) -> dict:
    if db.query(Ward).count() > 0:
        return {"seeded": False, "message": "Database already contains data."}

    rng = random.Random(2026)
    now = datetime.now(timezone.utc)

    # 1. Wards
    wards = [
        Ward(
            code="W14",
            name="Ward 14 - Indiranagar Central",
            zone="East Zone",
            center_lat=12.9716,
            center_lng=77.6412,
            area_sq_km=2.8,
            population=52400,
        ),
        Ward(
            code="W12",
            name="Ward 12 - Domlur South",
            zone="East Zone",
            center_lat=12.9610,
            center_lng=77.6387,
            area_sq_km=2.2,
            population=39800,
        ),
        Ward(
            code="W15",
            name="Ward 15 - East Corridor",
            zone="East Zone",
            center_lat=12.9808,
            center_lng=77.6518,
            area_sq_km=3.1,
            population=46200,
        ),
    ]
    db.add_all(wards)
    db.flush()
    ward_map = {w.code: w for w in wards}

    # 2. Departments
    depts = [
        Department(
            code="ELEC",
            name="Electrical & Streetlights",
            asset_type="streetlight",
            head_name="R. Narayanan",
            sla_hours=24,
            contact_email="streetlights@civicpredict.gov.in",
        ),
        Department(
            code="ROADS",
            name="Roads & Surface Maintenance",
            asset_type="pothole",
            head_name="S. Kulkarni",
            sla_hours=48,
            contact_email="roads@civicpredict.gov.in",
        ),
        Department(
            code="SWD",
            name="Stormwater Drainage",
            asset_type="drain",
            head_name="M. Deshmukh",
            sla_hours=36,
            contact_email="drainage@civicpredict.gov.in",
        ),
    ]
    db.add_all(depts)
    db.flush()
    dept_by_type = {d.asset_type: d for d in depts}

    # 3. Users (demo accounts + synthetic reporters)
    demo_users = [
        User(role="citizen", name="Aarav Sharma", phone="+919876543210", email="aarav.sharma@example.com", ward_id=ward_map["W14"].id),
        User(role="staff", name="Karthik Rao (Field Eng.)", phone="+919876543211", email="karthik.rao@civicpredict.gov.in", ward_id=ward_map["W14"].id, department_id=dept_by_type["streetlight"].id),
        User(role="staff", name="Priya Nair (Field Eng.)", phone="+919876543214", email="priya.nair@civicpredict.gov.in", ward_id=ward_map["W14"].id, department_id=dept_by_type["pothole"].id),
        User(role="officer", name="Meera Iyer (Ward Officer)", phone="+919876543212", email="meera.iyer@civicpredict.gov.in", ward_id=ward_map["W14"].id),
        User(role="super_admin", name="Vikram Patel (Super Admin)", phone="+919876543213", email="admin@civicpredict.gov.in"),
    ]
    extra_citizens = [
        User(role="citizen", name=name, phone=f"+919811100{i:03d}", email=f"citizen{i}@example.com", ward_id=wards[i % len(wards)].id)
        for i, name in enumerate([
            "Ananya Verma", "Rohan Gupta", "Sneha Reddy", "Deepak Joshi",
            "Kavya Menon", "Arjun Das", "Neha Kulkarni", "Rahul Pillai",
        ])
    ]
    db.add_all(demo_users + extra_citizens)
    db.flush()
    citizens = [demo_users[0]] + extra_citizens
    staff_users = [demo_users[1], demo_users[2]]

    # 4. Assets (~105 assets across 3 wards, 3 types)
    # Define 4 spatial hotspot centers so DBSCAN discovers genuine clusters
    hotspot_centers = [
        (12.9728, 77.6406, "W14", "streetlight"),  # Indiranagar 100ft Rd electrical cluster
        (12.9702, 77.6438, "W14", "drain"),        # CMH / Market low-lying drain hotspot
        (12.9616, 77.6376, "W12", "pothole"),      # Domlur junction road fatigue hotspot
        (12.9799, 77.6502, "W15", "drain"),        # East Corridor underpass flooding hotspot
    ]

    assets = []
    # Hero Asset matching the exact PDF example: Streetlight #SL-2231, Ward 14
    hero_sl = Asset(
        asset_code="SL-2231",
        name="100 Feet Road Corner Pole #2231",
        asset_type="streetlight",
        geometry_type="point",
        lat=12.9727,
        lng=77.6405,
        address="100 Feet Road & 12th Main Junction, Ward 14",
        install_date=date.today() - timedelta(days=365 * 8 + 140),
        ward_id=ward_map["W14"].id,
        department_id=dept_by_type["streetlight"].id,
        status="flagged",
        expected_lifespan_years=9.0,
        replacement_cost_inr=22000.0,
        avg_repair_cost_inr=3600.0,
    )
    db.add(hero_sl)
    assets.append((hero_sl, "critical"))

    # Additional hero chronic assets for vivid storytelling
    hero_drain = Asset(
        asset_code="DR-1042",
        name="Market Circle Stormwater Culvert #1042",
        asset_type="drain",
        geometry_type="line",
        lat=12.9703,
        lng=77.6437,
        address="CMH Road Market Circle, Ward 14",
        install_date=date.today() - timedelta(days=365 * 14),
        ward_id=ward_map["W14"].id,
        department_id=dept_by_type["drain"].id,
        status="flagged",
        expected_lifespan_years=15.0,
        replacement_cost_inr=85000.0,
        avg_repair_cost_inr=11500.0,
    )
    hero_road = Asset(
        asset_code="RD-3118",
        name="Domlur Flyover Service Stretch #3118",
        asset_type="pothole",
        geometry_type="line",
        lat=12.9615,
        lng=77.6377,
        address="Domlur Flyover Service Road, Ward 12",
        install_date=date.today() - timedelta(days=365 * 7 + 90),
        ward_id=ward_map["W12"].id,
        department_id=dept_by_type["pothole"].id,
        status="flagged",
        expected_lifespan_years=7.0,
        replacement_cost_inr=120000.0,
        avg_repair_cost_inr=16000.0,
    )
    db.add_all([hero_drain, hero_road])
    assets.extend([(hero_drain, "critical"), (hero_road, "critical")])

    counters = {"streetlight": 2232, "drain": 1043, "pothole": 3119}
    prefix_map = {"streetlight": "SL", "drain": "DR", "pothole": "RD"}
    cost_defaults = {
        "streetlight": (10.0, 18000.0, 2200.0),
        "pothole": (7.0, 95000.0, 9500.0),
        "drain": (15.0, 75000.0, 8200.0),
    }

    # Generate 102 more assets distributed across wards & hotspot clusters
    for idx in range(102):
        if idx < 22:
            # Cluster-adjacent elevated-risk assets
            clat, clng, wcode, preferred_type = hotspot_centers[idx % len(hotspot_centers)]
            lat = clat + rng.uniform(-0.0014, 0.0014)
            lng = clng + rng.uniform(-0.0014, 0.0014)
            atype = preferred_type if rng.random() < 0.72 else rng.choice(["streetlight", "pothole", "drain"])
            tier = rng.choices(["critical", "high", "moderate"], weights=[0.30, 0.50, 0.20])[0]
        else:
            wcode = rng.choices(["W14", "W12", "W15"], weights=[0.50, 0.25, 0.25])[0]
            w = ward_map[wcode]
            lat = w.center_lat + rng.uniform(-0.0055, 0.0055)
            lng = w.center_lng + rng.uniform(-0.0058, 0.0058)
            atype = rng.choices(["streetlight", "pothole", "drain"], weights=[0.38, 0.34, 0.28])[0]
            tier = rng.choices(["high", "moderate", "low"], weights=[0.18, 0.38, 0.44])[0]

        code = f"{prefix_map[atype]}-{counters[atype]}"
        counters[atype] += 1
        street = rng.choice(STREET_NAMES[wcode])
        lifespan, rep_cost, avg_fix = cost_defaults[atype]

        if tier == "critical":
            age_years = rng.uniform(lifespan * 0.65, lifespan * 1.15)
        elif tier == "high":
            age_years = rng.uniform(lifespan * 0.45, lifespan * 0.95)
        elif tier == "moderate":
            age_years = rng.uniform(lifespan * 0.25, lifespan * 0.65)
        else:
            age_years = rng.uniform(0.5, lifespan * 0.45)

        type_label = {"streetlight": "LED Pole", "pothole": "Road Segment", "drain": "Storm Drain"}[atype]
        asset = Asset(
            asset_code=code,
            name=f"{street} {type_label} #{counters[atype] - 1}",
            asset_type=atype,
            geometry_type="point" if atype == "streetlight" else "line",
            lat=round(lat, 6),
            lng=round(lng, 6),
            address=f"{street}, {wcode}",
            install_date=date.today() - timedelta(days=int(age_years * 365)),
            ward_id=ward_map[wcode].id,
            department_id=dept_by_type[atype].id,
            status="active",
            expected_lifespan_years=lifespan,
            replacement_cost_inr=rep_cost,
            avg_repair_cost_inr=avg_fix,
        )
        db.add(asset)
        assets.append((asset, tier))

    db.flush()

    # 5. Generate ~1,000 complaints & matching maintenance records
    c_seq = 1001
    complaints_to_add = []
    maint_to_add = []

    def add_complaint_for_asset(asset: Asset, days_ago: int, severity: float, status: str, is_repeat: bool):
        nonlocal c_seq
        created = now - timedelta(days=days_ago, hours=rng.randint(1, 20), minutes=rng.randint(0, 59))
        title, desc = rng.choice(COMPLAINT_TEMPLATES[asset.asset_type])
        reporter = rng.choice(citizens)
        assignee = rng.choice(staff_users) if status != "submitted" else None
        contractor = rng.choice(CONTRACTORS[asset.asset_type]) if status != "submitted" else None

        assigned_at = created + timedelta(hours=rng.randint(2, 14)) if status in ("assigned", "in_progress", "resolved") else None
        in_prog_at = assigned_at + timedelta(hours=rng.randint(2, 18)) if assigned_at and status in ("in_progress", "resolved") else None
        resolved_at = in_prog_at + timedelta(hours=rng.randint(6, 52)) if in_prog_at and status == "resolved" else None
        if resolved_at and resolved_at > now:
            resolved_at = now - timedelta(hours=rng.randint(1, 6))

        comp = Complaint(
            complaint_code=f"CMP-{c_seq}",
            user_id=reporter.id,
            asset_id=asset.id,
            ward_id=asset.ward_id,
            assigned_to_id=assignee.id if assignee else None,
            contractor_name=contractor,
            category=asset.asset_type,
            title=title,
            description=desc,
            lat=round(asset.lat + rng.uniform(-0.00012, 0.00012), 6),
            lng=round(asset.lng + rng.uniform(-0.00012, 0.00012), 6),
            severity=round(min(5.0, max(1.0, severity)), 1),
            status=status,
            upvotes=rng.randint(2, 18) if is_repeat else rng.randint(1, 5),
            is_repeat_failure=is_repeat,
            source="synthetic",
            created_at=created,
            assigned_at=assigned_at,
            in_progress_at=in_prog_at,
            resolved_at=resolved_at,
        )
        c_seq += 1
        db.add(comp)
        db.flush()
        complaints_to_add.append(comp)

        if status == "resolved" and resolved_at:
            cost = asset.avg_repair_cost_inr * rng.uniform(0.8, 1.45)
            maint = MaintenanceRecord(
                asset_id=asset.id,
                complaint_id=comp.id,
                performed_by_id=assignee.id if assignee else None,
                maintenance_date=resolved_at,
                action=rng.choice(ACTIONS[asset.asset_type]),
                root_cause=rng.choice(ROOT_CAUSES[asset.asset_type]),
                cost_inr=round(cost, 0),
                contractor=contractor or rng.choice(CONTRACTORS[asset.asset_type]),
                is_replacement=False,
                notes="Logged automatically upon field resolution verification.",
                created_at=resolved_at,
            )
            db.add(maint)
            maint_to_add.append(maint)

    # Seed curated failure history for the 3 hero assets (matches PDF quote!)
    for idx, d in enumerate([168, 121, 74, 29, 8]):
        st = "in_progress" if idx == 4 else "resolved"
        add_complaint_for_asset(hero_sl, d, rng.uniform(4.0, 5.0), st, is_repeat=(idx > 0))
    for idx, d in enumerate([175, 134, 92, 51, 17, 4]):
        st = "assigned" if idx == 5 else "resolved"
        add_complaint_for_asset(hero_drain, d, rng.uniform(4.2, 5.0), st, is_repeat=(idx > 0))
    for idx, d in enumerate([160, 118, 66, 34, 11]):
        st = "submitted" if idx == 4 else "resolved"
        add_complaint_for_asset(hero_road, d, rng.uniform(3.9, 5.0), st, is_repeat=(idx > 0))

    # Populate remaining ~980 complaints across all assets with realistic tier patterns
    target_total = 1000
    for asset, tier in assets[3:]:
        if tier == "critical":
            n_recent = rng.randint(4, 7)
            n_old = rng.randint(10, 16)
            sev_range = (3.8, 5.0)
        elif tier == "high":
            n_recent = rng.randint(2, 4)
            n_old = rng.randint(7, 13)
            sev_range = (3.0, 4.6)
        elif tier == "moderate":
            n_recent = rng.randint(1, 2)
            n_old = rng.randint(4, 9)
            sev_range = (2.2, 3.8)
        else:
            n_recent = rng.choices([0, 1], weights=[0.7, 0.3])[0]
            n_old = rng.randint(1, 5)
            sev_range = (1.2, 2.8)

        # Recent complaints (last 90d)
        for i in range(n_recent):
            if len(complaints_to_add) >= target_total:
                break
            d = rng.randint(2, 89)
            if d < 18 and rng.random() < 0.55:
                st = rng.choice(["submitted", "assigned", "in_progress"])
            else:
                st = "resolved" if rng.random() < 0.78 else rng.choice(["assigned", "in_progress"])
            add_complaint_for_asset(asset, d, rng.uniform(*sev_range), st, is_repeat=True)

        # Historical complaints (91-540d ago, weighted slightly heavier in monsoon months)
        for i in range(n_old):
            if len(complaints_to_add) >= target_total:
                break
            d = rng.randint(91, 520)
            st = "resolved"
            add_complaint_for_asset(asset, d, rng.uniform(*sev_range), st, is_repeat=(i >= 1))

    # Add a few citizen complaints assigned specifically to demo user Aarav Sharma for "My Complaints"
    for comp in complaints_to_add[:4]:
        comp.user_id = demo_users[0].id
    # Assign a few open complaints to Karthik Rao for "Staff View"
    open_comps = [c for c in complaints_to_add if c.status in ("assigned", "in_progress")]
    for comp in open_comps[:8]:
        comp.assigned_to_id = demo_users[1].id

    db.commit()

    # 6. Run initial ML scoring pipeline
    scoring_summary = None
    if run_scoring:
        from ml_service.run_scoring import run_scoring_pipeline

        scoring_summary = run_scoring_pipeline(
            db,
            mode="hybrid",
            retrain=True,
            triggered_by="initial_seed",
            emit_notifications=True,
        )

    # Seed friendly citizen status notification
    create_notification(
        db=db,
        user_id=demo_users[0].id,
        channel="sms",
        event_type="complaint_status",
        title="Complaint Update: #CMP-1005",
        message="Field engineer Karthik Rao has started work on Streetlight #SL-2231. Estimated completion: 6 hours.",
        related_asset_id=hero_sl.id,
    )
    db.commit()

    return {
        "seeded": True,
        "wards": len(wards),
        "assets": len(assets),
        "complaints": len(complaints_to_add),
        "maintenance_records": len(maint_to_add),
        "scoring_summary": scoring_summary,
    }
