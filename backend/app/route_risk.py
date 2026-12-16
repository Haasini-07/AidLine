"""
AidLine Route-Risk Engine
--------------------------
Turns a responder's origin -> incident destination into a route, then checks
whether that route passes near any recorded hazard / access-constraint
report (flooded road, blockage, etc). This is deliberately NOT just "render
a route" — see PRINCIPLE below.

PRINCIPLE (mirrors the truth-engine rules elsewhere in this app):
A route is never labeled definitively "safe". Absence of a nearby hazard
report means "no hazard currently on record for this path", not "clear".
Presence of an UNVERIFIED field report means "a warning worth showing",
not "road is blocked". Only RESPONDER_VERIFIED reports are surfaced as
higher-confidence warnings; everything else stays labeled UNVERIFIED.

TWO MODES, always labeled in the response so the frontend/operator can see
which one produced the route:

  MAPBOX_LIVE          -- a real route came back from the Mapbox Directions
                           API (server-side call using MAPBOX_TOKEN).
  STRAIGHT_LINE_FALLBACK -- no token configured, the Mapbox call failed, or
                           chaos['map_offline'] is set. We fall back to a
                           straight geodesic line between origin and
                           destination purely so the UI has *something* to
                           draw and the hazard-intersection check still runs
                           on a best-effort basis. This is never presented
                           as a real driving route.

Mapbox's Directions API is only reachable with a real MAPBOX_TOKEN; this
module degrades safely without one so the rest of AidLine keeps working per
the "MAP FAILURE" resilience requirement.
"""
from __future__ import annotations
import os, math
from typing import Optional

MAPBOX_DIRECTIONS_URL = 'https://api.mapbox.com/directions/v5/mapbox/driving/{coords}'
HAZARD_PROXIMITY_KM = 0.35  # how close a hazard report must be to the route to count as "on route"


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dlambda/2)**2
    return 2*R*math.asin(math.sqrt(a))


def _point_to_segment_km(px, py, ax, ay, bx, by) -> float:
    """Approx min distance from point P to segment AB, in km, using an
    equirectangular projection (fine at city scale, not for polar routes)."""
    def proj(lat, lon):
        return (lon * math.cos(math.radians(ax)), lat)
    Px, Py = proj(px, py)
    Ax, Ay = proj(ax, ay)
    Bx, By = proj(bx, by)
    dx, dy = Bx - Ax, By - Ay
    if dx == 0 and dy == 0:
        nearest = (Ax, Ay)
    else:
        t = max(0, min(1, ((Px-Ax)*dx + (Py-Ay)*dy) / (dx*dx + dy*dy)))
        nearest = (Ax + t*dx, Ay + t*dy)
    # convert back to km via haversine on the original lat/lon of nearest approx
    nlat = nearest[1]
    nlon = nearest[0] / math.cos(math.radians(ax)) if math.cos(math.radians(ax)) != 0 else nearest[0]
    return _haversine_km(px, py, nlat, nlon)


async def fetch_mapbox_route(origin: tuple[float, float], dest: tuple[float, float], token: str) -> Optional[dict]:
    """Returns {'geometry': [[lat,lon],...], 'distance_km':.., 'duration_min':..} or None on any failure."""
    import httpx
    olat, olon = origin
    dlat, dlon = dest
    coords = f'{olon},{olat};{dlon},{dlat}'
    url = MAPBOX_DIRECTIONS_URL.format(coords=coords)
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(url, params={'geometries': 'geojson', 'overview': 'full', 'access_token': token})
        if resp.status_code != 200:
            return None
        data = resp.json()
        routes = data.get('routes') or []
        if not routes:
            return None
        route = routes[0]
        coords_lonlat = route['geometry']['coordinates']
        geometry = [[c[1], c[0]] for c in coords_lonlat]  # -> [lat, lon]
        return {
            'geometry': geometry,
            'distance_km': round(route.get('distance', 0) / 1000, 2),
            'duration_min': round(route.get('duration', 0) / 60, 1),
        }
    except Exception:
        return None


def straight_line_route(origin: tuple[float, float], dest: tuple[float, float]) -> dict:
    olat, olon = origin
    dlat, dlon = dest
    dist = _haversine_km(olat, olon, dlat, dlon)
    return {
        'geometry': [[olat, olon], [dlat, dlon]],
        'distance_km': round(dist, 2),
        'duration_min': round(dist / 30 * 60, 1),  # assume 30km/h as a rough planning-only estimate
    }


def hazards_on_route(route_geometry: list[list[float]], hazards: list[dict]) -> list[dict]:
    """hazards: access_constraints list, each with optional latitude/longitude.
    Returns the subset within HAZARD_PROXIMITY_KM of any route segment,
    each annotated with its distance and unchanged verification state."""
    hits = []
    segs = list(zip(route_geometry, route_geometry[1:])) or [(route_geometry[0], route_geometry[0])]
    for h in hazards:
        hlat, hlon = h.get('latitude'), h.get('longitude')
        if hlat is None or hlon is None:
            continue
        best = min(_point_to_segment_km(hlat, hlon, a[0], a[1], b[0], b[1]) for a, b in segs)
        if best <= HAZARD_PROXIMITY_KM:
            hits.append({**h, 'distance_from_route_km': round(best, 2)})
    hits.sort(key=lambda h: h['distance_from_route_km'])
    return hits


async def compute_route_risk(origin: tuple[float, float], dest: tuple[float, float],
                              hazards: list[dict], token: Optional[str], map_offline: bool) -> dict:
    mode = 'STRAIGHT_LINE_FALLBACK'
    route = None
    if token and not map_offline:
        route = await fetch_mapbox_route(origin, dest, token)
        if route:
            mode = 'MAPBOX_LIVE'
    if route is None:
        route = straight_line_route(origin, dest)
    hits = hazards_on_route(route['geometry'], hazards)
    warnings = []
    for h in hits:
        confidence = 'RESPONDER_VERIFIED' if h.get('evidence_state') == 'RESPONDER_VERIFIED' else 'UNVERIFIED_FIELD_REPORT'
        warnings.append({
            'road': h.get('road'), 'area': h.get('area'), 'status': h.get('status'),
            'confidence': confidence, 'distance_from_route_km': h['distance_from_route_km'],
            'reported_by': h.get('reported_by'),
        })
    return {
        'mode': mode,
        'route': route,
        'warnings': warnings,
        'hazard_count': len(warnings),
        'safety_note': (
            'This route is not certified safe or unsafe. Warnings reflect recorded field reports; '
            'absence of a warning means no report is on file, not a confirmation of a clear road.'
        ),
    }
