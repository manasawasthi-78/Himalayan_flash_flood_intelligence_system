"""Screen Global Flood Database archives without downloading the GeoTIFFs.

The GFD bucket stores one zip per event; each zip holds a ~26 MB GeoTIFF plus a
~750 byte ``DFO_<id>_properties.json``. Downloading 913 archives to find the two
or three that touch Himachal Pradesh is wasteful, so this script reads the zip
central directory with HTTP range requests and decompresses only the properties
member.

Output: data/raw/real/gfd_screening.json
"""
from __future__ import annotations

import io
import json
import struct
import sys
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "real" / "gfd_screening.json"
BUCKET = "https://storage.googleapis.com/storage/v1/b/gfd_v1_4/o"
MEDIA = "https://storage.googleapis.com/gfd_v1_4/"

HIMALAYA = (28.3, 33.6, 74.8, 81.5)   # lat0, lat1, lon0, lon1


def list_archives() -> list[str]:
    names, token = [], None
    while True:
        q = {"fields": "items(name)", "maxResults": "1000"}
        if token:
            q["pageToken"] = token
        with urllib.request.urlopen(f"{BUCKET}?{urllib.parse.urlencode(q)}", timeout=60) as r:
            d = json.load(r)
        names += [i["name"] for i in d.get("items", [])]
        token = d.get("nextPageToken")
        if not token:
            return names


def range_get(url: str, start: int, end: int) -> bytes:
    req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def content_length(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def read_properties(name: str) -> dict | None:
    """Return the parsed properties JSON from inside ``name`` (a zip in the bucket)."""
    url = MEDIA + urllib.parse.quote(name)
    size = content_length(url)
    tail = range_get(url, max(0, size - 66000), size - 1)

    # locate the end-of-central-directory record
    i = tail.rfind(b"PK\x05\x06")
    if i < 0:
        return None
    cd_size, cd_offset = struct.unpack("<II", tail[i + 12:i + 20])
    cd = range_get(url, cd_offset, cd_offset + cd_size - 1)

    # walk central directory entries
    pos = 0
    while pos + 46 <= len(cd):
        if cd[pos:pos + 4] != b"PK\x01\x02":
            break
        method, = struct.unpack("<H", cd[pos + 10:pos + 12])
        csize, usize = struct.unpack("<II", cd[pos + 20:pos + 28])
        nlen, elen, clen = struct.unpack("<HHH", cd[pos + 28:pos + 34])
        lho, = struct.unpack("<I", cd[pos + 42:pos + 46])
        fname = cd[pos + 46:pos + 46 + nlen].decode("utf-8", "replace")
        pos += 46 + nlen + elen + clen
        if not fname.endswith(".json"):
            continue
        # local header tells us where the data really starts
        lh = range_get(url, lho, lho + 29)
        lnlen, lelen = struct.unpack("<HH", lh[26:30])
        data_start = lho + 30 + lnlen + lelen
        blob = range_get(url, data_start, data_start + csize - 1)
        raw = zlib.decompress(blob, -15) if method == 8 else blob
        return json.loads(raw)
    return None


def main() -> int:
    archives = list_archives()
    print(f"GFD archives: {len(archives)}")

    tags = sys.argv[1:] or ["2005", "2013"]
    cands = [a for a in archives if any(t in a for t in tags)]
    print(f"candidates for {tags}: {len(cands)}")

    lat0, lat1, lon0, lon1 = HIMALAYA
    results = []
    for k, name in enumerate(sorted(cands), 1):
        try:
            props = read_properties(name)
        except Exception as exc:
            print(f"  [{k}/{len(cands)}] {name}: FAILED {exc}")
            results.append({"archive": name, "error": str(exc)})
            continue
        if not props:
            print(f"  [{k}/{len(cands)}] {name}: no properties member")
            continue
        cc = str(props.get("cc", ""))
        cy = props.get("dfo_centroid_y")
        cx = props.get("dfo_centroid_x")
        hit = "IND" in cc
        geo = isinstance(cy, (int, float)) and lat0 <= cy <= lat1 and lon0 <= cx <= lon1
        results.append({
            "archive": name,
            "gfd_id": props.get("id"),
            "cc": cc,
            "centroid": [cx, cy],
            "began": props.get("began"),
            "ended": props.get("ended"),
            "india": hit,
            "centroid_in_himalaya": bool(geo),
            "main_cause": props.get("dfo_main_cause"),
            "dead": props.get("dfo_dead"),
            "displaced": props.get("dfo_displaced"),
        })
        mark = "**" if (hit and geo) else ("* " if hit else "  ")
        print(f"  {mark}[{k}/{len(cands)}] {name:<46} cc={cc:<26} "
              f"centroid=({cx},{cy}) {props.get('began')}")
    OUT.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"\nwrote {OUT.relative_to(ROOT)} ({len(results)} screened)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
