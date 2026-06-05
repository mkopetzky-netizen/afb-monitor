#!/usr/bin/env python3
"""
AFB-Monitor: Prüft AGES-Zonenkarte auf neue/aufgehobene AFB-Sperrzonen.
Gibt Meldungstext aus wenn Änderungen, sonst leer (→ Agent sendet nichts).
"""
import json, math, sys, time, urllib.request, urllib.error, urllib.parse
from datetime import date
from pathlib import Path

ZONES_URL  = "https://geogis.ages.at/TKH_Zonenkarte/zonen.json"
STATE_FILE = Path(__file__).parent / "state.json"
KARTE_URL  = "https://ahds.ages.at/tkh_zonenkarte"

ART_LABELS = {
    "V": "Sperrzone", "K": "Kernzone", "S": "Schutzzone",
    "U": "Überwachungszone", "I": "Impfzone", "O": "Kontrollzone",
    "B": "Beobachtungszone", "R": "Risikogebiet", "F": "Infizierte Zone",
}

BUNDESLAND_SHORT = {
    "Burgenland": "Bgld", "Kärnten": "Ktn", "Niederösterreich": "NÖ",
    "Oberösterreich": "OÖ", "Salzburg": "Sbg", "Steiermark": "Stmk",
    "Tirol": "Tirol", "Vorarlberg": "Vbg", "Wien": "Wien",
}


def fetch_zones(etag=None):
    """Gibt (features, new_etag) oder (None, None) bei HTTP 304."""
    req = urllib.request.Request(ZONES_URL, headers={"User-Agent": "AFB-Monitor/1.0"})
    if etag:
        req.add_header("If-None-Match", etag)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            new_etag = resp.headers.get("ETag", "")
            data = json.loads(resp.read())
            return data.get("features", []), new_etag
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return None, None
        raise


def is_active(props):
    today = date.today().isoformat()
    return (
        props.get("tkh") == "AFB"
        and props.get("typ") == "R"
        and (props.get("beginn") or "9999-99-99") <= today
    )


def bbox_center(geometry):
    """Bounding-Box-Mittelpunkt des ersten Polygon-Rings in EPSG:3857."""
    coords = geometry.get("coordinates", [])
    if geometry["type"] == "MultiPolygon" and coords:
        ring = coords[0][0]
    elif geometry["type"] == "Polygon" and coords:
        ring = coords[0]
    else:
        return None, None
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def merc_to_wgs84(x, y):
    """EPSG:3857 → WGS84 (lat, lon)."""
    lon = x / 20037508.342789244 * 180
    lat = math.degrees(2 * math.atan(math.exp(y * math.pi / 20037508.342789244)) - math.pi / 2)
    return lat, lon


def reverse_geocode(lat, lon):
    """Nominatim Reverse-Geocoding → (gemeinde, bezirk, bundesland) oder ('', '', '')."""
    params = urllib.parse.urlencode({"lat": lat, "lon": lon, "format": "json", "zoom": 10})
    url = f"https://nominatim.openstreetmap.org/reverse?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "AFB-Monitor/1.0 (bwfg-tools)"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            addr = data.get("address", {})
            gemeinde = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("municipality") or ""
            bezirk   = addr.get("county") or ""
            bundesland = addr.get("state") or ""
            return gemeinde, bezirk, bundesland
    except Exception:
        return "", "", ""


def location_str(feature):
    """Örtlichkeit als lesbaren String, z.B. 'Grieskirchen, OÖ'."""
    cx, cy = bbox_center(feature["geometry"])
    if cx is None:
        return ""
    lat, lon = merc_to_wgs84(cx, cy)
    gemeinde, bezirk, bundesland = reverse_geocode(lat, lon)
    bl_short = BUNDESLAND_SHORT.get(bundesland, bundesland)
    parts = [p for p in [gemeinde, bl_short] if p]
    return ", ".join(parts)


def zone_line(props, loc=""):
    art = ART_LABELS.get(props.get("art", ""), props.get("art", ""))
    area_km2 = props.get("area", 0) / 1_000_000
    line = f"  • {props['id']} – {art} – seit {props.get('beginn', '?')} – {area_km2:.2f} km²"
    if loc:
        line += f" – 📍 {loc}"
    return line


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"ids": [], "etag": None}


def save_state(ids, etag):
    STATE_FILE.write_text(json.dumps({"ids": sorted(ids), "etag": etag or ""}))


def main():
    state = load_state()
    features, new_etag = fetch_zones(state.get("etag"))

    if features is None:
        sys.exit(0)  # HTTP 304 – keine Änderung

    active = [f for f in features if is_active(f.get("properties", {}))]
    current_ids = {f["properties"]["id"] for f in active}
    known_ids   = set(state.get("ids", []))

    new_ids     = current_ids - known_ids
    removed_ids = known_ids   - current_ids

    # Beim allerersten Lauf: Baseline speichern, keine Meldung
    if not known_ids:
        save_state(current_ids, new_etag)
        sys.exit(0)

    if new_ids or removed_ids:
        lines = ["🐝 AFB-Sperrkreis – Änderung in Österreich\n"]
        if new_ids:
            neu = sorted(
                [f for f in active if f["properties"]["id"] in new_ids],
                key=lambda f: f["properties"]["id"]
            )
            lines.append(f"➕ Neu ({len(new_ids)}):")
            for i, f in enumerate(neu):
                if i > 0:
                    time.sleep(1)  # Nominatim rate limit
                loc = location_str(f)
                lines.append(zone_line(f["properties"], loc))
        if removed_ids:
            lines.append(f"\n➖ Aufgehoben ({len(removed_ids)}):")
            lines.extend(f"  • {zid}" for zid in sorted(removed_ids))
        lines.append(f"\n🔗 {KARTE_URL}")
        print("\n".join(lines))

    save_state(current_ids, new_etag)


if __name__ == "__main__":
    main()
