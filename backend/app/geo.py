"""Spatial helpers mirroring PostGIS ST_DWithin / ST_Distance queries.

When deployed with PostgreSQL + PostGIS, swap these queries with:
  ST_DWithin(geom::geography, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :radius_m)
See db/postgres_postgis_schema.sql for the production PostGIS schema and GIST indexes.
"""

import math
from typing import Iterable, Optional, Tuple

EARTH_RADIUS_M = 6371000.0


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def bbox_degrees(lat: float, lng: float, radius_m: float) -> Tuple[float, float, float, float]:
    """Fast bounding box pre-filter before exact Haversine distance."""
    d_lat = radius_m / 111320.0
    cos_lat = max(0.01, math.cos(math.radians(lat)))
    d_lng = radius_m / (111320.0 * cos_lat)
    return lat - d_lat, lat + d_lat, lng - d_lng, lng + d_lng


def find_nearest_asset(
    assets: Iterable,
    lat: float,
    lng: float,
    radius_m: float,
    asset_type: Optional[str] = None,
):
    best = None
    best_dist = float("inf")
    for asset in assets:
        if asset_type and asset.asset_type != asset_type:
            continue
        dist = haversine_meters(lat, lng, asset.lat, asset.lng)
        if dist <= radius_m and dist < best_dist:
            best = asset
            best_dist = dist
    return best, (round(best_dist, 1) if best is not None else None)
