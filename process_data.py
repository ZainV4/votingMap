#!/usr/bin/env python3
"""
Process Elections Canada 44th General Election (2021) data for:
  - Kingston and the Islands (35044)
  - Leeds-Grenville-Thousand Islands and Rideau Lakes (35050)
Outputs a single JSON file embedding GeoJSON boundaries + election stats.
"""

import csv
import json
import zipfile
import io
import struct
import sys

RIDING_IDS = {35044}
RIDING_NAMES = {
    35044: "Kingston and the Islands",
}

PARTY_COLORS = {
    "Liberal": "#D71920",
    "Conservative": "#1A4782",
    "NDP-New Democratic Party": "#F37021",
    "Green Party": "#3D9B35",
    "People's Party - PPC": "#4B0082",
    "Bloc Québécois": "#33B2CC",
    "Independent": "#888888",
}

PARTY_SHORT = {
    "Liberal": "LIB",
    "Conservative": "CON",
    "NDP-New Democratic Party": "NDP",
    "Green Party": "GRN",
    "People's Party - PPC": "PPC",
    "Bloc Québécois": "BQ",
    "Independent": "IND",
}

# ──────────────────────────────────────────────
# Minimal shapefile reader (no external deps beyond pyshp)
# ──────────────────────────────────────────────

def reproject_geometry(geom, transformer):
    """Recursively reproject all coordinate pairs in a GeoJSON geometry."""
    def transform_coord(xy):
        lon, lat = transformer.transform(xy[0], xy[1])
        return [round(lon, 6), round(lat, 6)]

    def transform_ring(ring):
        return [transform_coord(pt) for pt in ring]

    def transform_polygon(coords):
        return [transform_ring(ring) for ring in coords]

    gtype = geom["type"]
    if gtype == "Polygon":
        return {"type": "Polygon", "coordinates": transform_polygon(geom["coordinates"])}
    elif gtype == "MultiPolygon":
        return {
            "type": "MultiPolygon",
            "coordinates": [transform_polygon(poly) for poly in geom["coordinates"]],
        }
    return geom


def read_shapefile_zip(zip_path, shp_name):
    """Return list of (record_dict, geojson_geometry_wgs84) tuples."""
    import shapefile
    from pyproj import Transformer

    # Lambert Conformal Conic (EPSG:3347 is Statistics Canada Lambert, close enough;
    # the .prj defines a custom LCC — we'll use the WKT from the .prj directly)
    with zipfile.ZipFile(zip_path) as z:
        prj_wkt = z.read(shp_name + ".prj").decode()
        shp_bytes = io.BytesIO(z.read(shp_name + ".shp"))
        dbf_bytes = io.BytesIO(z.read(shp_name + ".dbf"))
        shx_bytes = io.BytesIO(z.read(shp_name + ".shx"))

    transformer = Transformer.from_crs(prj_wkt, "EPSG:4326", always_xy=True)

    sf = shapefile.Reader(shp=shp_bytes, dbf=dbf_bytes, shx=shx_bytes)
    fields = [f[0] for f in sf.fields[1:]]
    results = []
    for sr in sf.shapeRecords():
        record = dict(zip(fields, sr.record))
        geom = reproject_geometry(sr.shape.__geo_interface__, transformer)
        results.append((record, geom))
    return results


def filter_ridings(records_geoms, riding_ids):
    """Keep only records matching our riding UIDs (integer FED_NUM field)."""
    out = []
    for rec, geom in records_geoms:
        uid = rec.get("FED_NUM") or rec.get("FEDNUM")
        try:
            uid = int(uid)
        except (TypeError, ValueError):
            continue
        if uid in riding_ids:
            out.append((rec, geom))
    return out


def build_geojson(records_geoms):
    features = []
    for rec, geom in records_geoms:
        features.append({
            "type": "Feature",
            "properties": {k: v for k, v in rec.items()},
            "geometry": geom,
        })
    return {"type": "FeatureCollection", "features": features}


# ──────────────────────────────────────────────
# CSV parsing
# ──────────────────────────────────────────────

def parse_poll_results(csv_path):
    """
    Returns aggregated stats for the riding from the pollresults CSV.
    """
    rows = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    if not rows:
        return {}

    # Normalize column names (bilingual headers)
    def get_col(row, *candidates):
        for k in row:
            for c in candidates:
                if c.lower() in k.lower():
                    return k
        return None

    # Find key columns from first row
    sample = rows[0]
    col_ed_num = get_col(sample, "Electoral District Number")
    col_ed_name_en = get_col(sample, "Electoral District Name_English", "Electoral District Name_E")
    col_station_num = get_col(sample, "Polling Station Number")
    col_station_name = get_col(sample, "Polling Station Name")
    col_rejected = get_col(sample, "Rejected Ballots for Polling Station", "Rejected Ballots")
    col_electors = get_col(sample, "Electors for Polling Station", "Electors")
    col_family = get_col(sample, "Candidate's Family Name", "Family Name")
    col_middle = get_col(sample, "Candidate's Middle Name", "Middle Name")
    col_first = get_col(sample, "Candidate's First Name", "First Name")
    col_party_en = get_col(sample, "Political Affiliation Name_English", "Political Affiliation")
    col_incumbent = get_col(sample, "Incumbent Indicator")
    col_elected = get_col(sample, "Elected Candidate Indicator")
    col_votes = get_col(sample, "Candidate Poll Votes Count", "Votes Count")

    # Group by station
    stations = {}
    candidates_map = {}  # party -> {name, incumbent, elected}

    for row in rows:
        sn = str(row.get(col_station_num, "")).strip()
        if sn not in stations:
            void = str(row.get("Void Poll Indicator", "")).strip().upper()
            no_poll = str(row.get("No Poll Held Indicator", "")).strip().upper()
            rejected_str = str(row.get(col_rejected, "0")).strip().replace(",", "")
            electors_str = str(row.get(col_electors, "0")).strip().replace(",", "")
            stations[sn] = {
                "name": str(row.get(col_station_name, "")).strip(),
                "void": void in ("Y", "YES", "1"),
                "no_poll": no_poll in ("Y", "YES", "1"),
                "rejected": int(rejected_str) if rejected_str.isdigit() else 0,
                "electors": int(electors_str) if electors_str.isdigit() else 0,
                "votes_by_party": {},
            }

        party = str(row.get(col_party_en, "")).strip()
        votes_str = str(row.get(col_votes, "0")).strip().replace(",", "")
        votes = int(votes_str) if votes_str.isdigit() else 0

        if party:
            stations[sn]["votes_by_party"][party] = (
                stations[sn]["votes_by_party"].get(party, 0) + votes
            )

            # Build candidate info
            family = str(row.get(col_family, "")).strip()
            first = str(row.get(col_first, "")).strip()
            middle = str(row.get(col_middle, "")).strip()
            full_name = " ".join(filter(None, [first, middle, family]))
            incumbent = str(row.get(col_incumbent, "")).strip().upper() in ("Y", "YES", "1")
            elected = str(row.get(col_elected, "")).strip().upper() in ("Y", "YES", "1")

            if party not in candidates_map:
                candidates_map[party] = {
                    "name": full_name,
                    "party": party,
                    "incumbent": incumbent,
                    "elected": elected,
                    "total_votes": 0,
                }
            candidates_map[party]["total_votes"] += votes
            if incumbent:
                candidates_map[party]["incumbent"] = True
            if elected:
                candidates_map[party]["elected"] = True

    # Aggregate totals
    total_electors = 0
    total_votes = 0
    total_rejected = 0
    party_totals = {}

    valid_stations = []
    for sn, st in stations.items():
        if st["void"] or st["no_poll"]:
            continue
        valid_stations.append(st)
        total_electors += st["electors"]
        total_rejected += st["rejected"]
        for party, v in st["votes_by_party"].items():
            party_totals[party] = party_totals.get(party, 0) + v
            total_votes += v

    total_votes_with_rejected = total_votes + total_rejected
    turnout_pct = round(total_votes_with_rejected / total_electors * 100, 2) if total_electors else 0

    # Sort candidates by votes
    candidates_sorted = sorted(
        candidates_map.values(), key=lambda c: c["total_votes"], reverse=True
    )
    winner = candidates_sorted[0] if candidates_sorted else None

    # Build per-station list for chart data
    station_list = []
    for sn, st in sorted(stations.items()):
        if st["void"] or st["no_poll"]:
            continue
        total_st = sum(st["votes_by_party"].values()) + st["rejected"]
        to = round(total_st / st["electors"] * 100, 1) if st["electors"] else 0
        station_list.append({
            "station": sn,
            "name": st["name"],
            "electors": st["electors"],
            "total_votes": total_st,
            "turnout_pct": to,
            "votes_by_party": st["votes_by_party"],
        })

    return {
        "total_electors": total_electors,
        "total_votes": total_votes_with_rejected,
        "total_valid_votes": total_votes,
        "total_rejected": total_rejected,
        "turnout_pct": turnout_pct,
        "party_totals": party_totals,
        "candidates": candidates_sorted,
        "winner_party": winner["party"] if winner else None,
        "stations": station_list,
    }


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def polygon_centroid(ring):
    """Compute centroid of a coordinate ring using the shoelace formula."""
    n = len(ring)
    if n < 3:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return sum(xs) / len(xs), sum(ys) / len(ys)
    area = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(n):
        x0, y0 = ring[i]
        x1, y1 = ring[(i + 1) % n]
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    area /= 2.0
    if abs(area) < 1e-10:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return sum(xs) / len(xs), sum(ys) / len(ys)
    cx /= 6.0 * area
    cy /= 6.0 * area
    return cx, cy


def geom_centroid(geom):
    """Return (lon, lat) centroid of a GeoJSON geometry."""
    if geom["type"] == "Polygon":
        return polygon_centroid(geom["coordinates"][0])
    elif geom["type"] == "MultiPolygon":
        # Use the largest ring
        best = max(geom["coordinates"], key=lambda poly: len(poly[0]))
        return polygon_centroid(best[0])
    return None, None


def extract_poll_centroids(pd_zip_path, shp_name, fed_num, poll_stats):
    """
    Returns a GeoJSON FeatureCollection of polling-station centroids
    with turnout data attached, for the given riding.
    """
    import shapefile
    from pyproj import Transformer

    with zipfile.ZipFile(pd_zip_path) as z:
        prj_wkt = z.read(shp_name + ".prj").decode()
        sf = shapefile.Reader(
            shp=io.BytesIO(z.read(shp_name + ".shp")),
            dbf=io.BytesIO(z.read(shp_name + ".dbf")),
            shx=io.BytesIO(z.read(shp_name + ".shx")),
        )
        fields = [f[0] for f in sf.fields[1:]]
        # Collect all records for this riding
        records = []
        for sr in sf.shapeRecords():
            rec = dict(zip(fields, sr.record))
            if rec.get("FED_NUM") == fed_num:
                records.append((rec, sr.shape.__geo_interface__))

    transformer = Transformer.from_crs(prj_wkt, "EPSG:4326", always_xy=True)

    # Build lookup: pd_num -> aggregated turnout from CSV
    # Group CSV stations by stripping A/B/C suffix
    pd_stats = {}  # pd_num_str -> {electors, total_votes, turnout_pct, votes_by_party}
    for st in poll_stats.get("stations", []):
        raw = str(st["station"]).strip()
        # strip alpha suffix
        base = raw.rstrip("ABCDEFGabcdefg")
        if not base.isdigit():
            continue  # skip advance polls (S/R, etc.)
        if base not in pd_stats:
            pd_stats[base] = {
                "electors": 0,
                "total_votes": 0,
                "votes_by_party": {},
                "name": st["name"],
                "sub_stations": [],
            }
        pd_stats[base]["electors"] += st["electors"]
        pd_stats[base]["total_votes"] += st["total_votes"]
        pd_stats[base]["sub_stations"].append(raw)
        for party, v in st["votes_by_party"].items():
            pd_stats[base]["votes_by_party"][party] = (
                pd_stats[base]["votes_by_party"].get(party, 0) + v
            )

    # Compute turnout
    for base, agg in pd_stats.items():
        e = agg["electors"]
        agg["turnout_pct"] = round(agg["total_votes"] / e * 100, 1) if e else 0.0

    # Build features
    point_features = []
    poly_features = []
    for rec, geom in records:
        pd_num = str(rec.get("PD_NUM", ""))
        if pd_num not in pd_stats:
            continue
        # Reproject geometry
        reprojected = reproject_geometry(geom, transformer)
        cx, cy = geom_centroid(reprojected)
        if cx is None:
            continue
        agg = pd_stats[pd_num]
        to = agg["turnout_pct"]
        # Skip stations with impossible turnout (special/merged ballots) or zero
        if to <= 0 or to > 100:
            continue
        props = {
            "pd_num": pd_num,
            "name": agg["name"],
            "sub_stations": agg["sub_stations"],
            "electors": agg["electors"],
            "total_votes": agg["total_votes"],
            "turnout_pct": to,
            "votes_by_party": agg["votes_by_party"],
        }
        point_features.append({
            "type": "Feature",
            "properties": props,
            "geometry": {"type": "Point", "coordinates": [round(cx, 6), round(cy, 6)]},
        })
        poly_features.append({
            "type": "Feature",
            "properties": props,
            "geometry": reprojected,
        })

    centroids_fc = {"type": "FeatureCollection", "features": point_features}
    polygons_fc = {"type": "FeatureCollection", "features": poly_features}
    return centroids_fc, polygons_fc


def main():
    print("Reading riding boundary shapefile...")
    all_records = read_shapefile_zip(
        "data/fed_boundaries_2015_shp_en.zip",
        "FED_CA_2_2_ENG",
    )
    print(f"  Total records: {len(all_records)}")

    filtered = filter_ridings(all_records, RIDING_IDS)
    print(f"  Filtered to {len(filtered)} ridings")

    geojson = build_geojson(filtered)

    print("Parsing election CSVs...")
    stats = {}
    for rid, csv_file in [("35044", "data/pollresults_35044.csv")]:
        s = parse_poll_results(csv_file)
        stats[rid] = s
        print(f"  {rid}: {s['total_electors']} electors, "
              f"{s['total_votes']} votes, {s['turnout_pct']}% turnout, "
              f"winner: {s.get('winner_party', 'unknown')}")

    # Attach stats to GeoJSON features
    for feature in geojson["features"]:
        uid = feature["properties"].get("FED_NUM") or feature["properties"].get("FEDNUM")
        try:
            uid = int(uid)
        except (TypeError, ValueError):
            uid = None
        uid_str = str(uid) if uid else ""
        if uid_str in stats:
            feature["properties"]["election_stats"] = stats[uid_str]
            feature["properties"]["riding_name_en"] = RIDING_NAMES.get(uid, "")

    print("Extracting polling division boundaries + centroids for Kingston (35044)...")
    pd_centroids, pd_polygons = extract_poll_centroids(
        "data/PD_CA_2021_EN.zip",
        "PD_CA_2021_EN",
        35044,
        stats["35044"],
    )
    print(f"  Got {len(pd_centroids['features'])} polling station centroids")
    print(f"  Got {len(pd_polygons['features'])} polling station polygons")

    # Build output bundle
    bundle = {
        "election": "44th Canadian General Election (2021)",
        "ridings": sorted(RIDING_IDS),
        "party_colors": PARTY_COLORS,
        "party_short": PARTY_SHORT,
        "geojson": geojson,
        "stats": stats,
        "poll_centroids_35044": pd_centroids,
        "poll_polygons_35044": pd_polygons,
    }

    out_path = "data/election_data.json"
    with open(out_path, "w") as f:
        json.dump(bundle, f, separators=(",", ":"))

    size_kb = len(json.dumps(bundle)) / 1024
    print(f"\nWrote {out_path} ({size_kb:.1f} KB)")
    print("Done.")


if __name__ == "__main__":
    main()
