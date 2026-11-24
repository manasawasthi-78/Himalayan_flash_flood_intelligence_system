"""Record size and MD5 of every Sentinel-1 asset used in Phase 4.6.

Scenes are streamed through signed range requests, so there is no local copy to
hash. What can be verified is the provider's own integrity metadata for the exact
assets read: STAC publishes `file:size` and `file:checksum` (MD5) for each asset.
This script fetches that record for every granule named in
data/processed/third_event_meta.json and writes data/processed/third_event_sources.json.

Run: python scripts/verify_sar_sources.py
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed"
META = OUT / "third_event_meta.json"
ITEM = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc/items/{}"


def main() -> int:
    meta = json.loads(META.read_text(encoding="utf-8"))
    seen: dict[str, dict] = {}
    for ev in meta["events"]:
        for role, key in (("event", "event_granules"), ("reference", "reference_granules")):
            for g in ev[key]:
                gid = g["id"]
                if gid in seen:
                    seen[gid]["roles"].add(role)
                    seen[gid]["events"].add(ev["event_id"])
                    continue
                url = ITEM.format(urllib.parse.quote(gid, safe=""))
                try:
                    item = json.load(urllib.request.urlopen(
                        urllib.request.Request(url, headers={"User-Agent": "floodrisk-phase46/1.0"}),
                        timeout=60))
                except Exception as exc:
                    seen[gid] = {"id": gid, "error": str(exc), "roles": {role}, "events": {ev["event_id"]}}
                    continue
                vv = item["assets"]["vv"]
                seen[gid] = {
                    "id": gid,
                    "datetime": item["properties"].get("datetime"),
                    "relative_orbit": item["properties"].get("sat:relative_orbit"),
                    "orbit_state": item["properties"].get("sat:orbit_state"),
                    "epsg": item["properties"].get("proj:epsg"),
                    "polarisation": "VV",
                    "asset_bytes": vv.get("file:size"),
                    "asset_md5": vv.get("file:checksum"),
                    "native_pixel_spacing_m": vv.get("raster:bands", [{}])[0].get("spatial_resolution"),
                    "nodata": vv.get("raster:bands", [{}])[0].get("nodata"),
                    "roles": {role},
                    "events": {ev["event_id"]},
                }

    out = []
    for g in seen.values():
        g = dict(g)
        g["roles"] = sorted(g["roles"])
        g["events"] = sorted(g["events"])
        out.append(g)
    out.sort(key=lambda g: (g.get("datetime") or "", g["id"]))
    total = sum(g.get("asset_bytes") or 0 for g in out)
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": ("Scenes were read via signed HTTP range requests, not downloaded in full. "
                 "These are the provider's size and MD5 for the exact assets used."),
        "granules": out,
        "granule_count": len(out),
        "total_asset_bytes": total,
    }
    p = OUT / "third_event_sources.json"
    p.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(f"wrote {p.relative_to(ROOT)}: {len(out)} granules, "
          f"{total/1e9:.2f} GB of source assets, {sum(1 for g in out if g.get('asset_md5'))} with MD5")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
