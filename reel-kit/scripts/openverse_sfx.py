#!/usr/bin/env python3
"""Cherche des SFX / sons sous licence ouverte via l'API Openverse (gratuite, sans clé).

Usage :
  python3 openverse_sfx.py "whoosh" --n 5
  python3 openverse_sfx.py "whoosh" --n 3 --download projects/mon-reel/sfx

Règle : on ne garde que CC0, domaine public et CC BY (pas NC, ND, SA).
Chaque résultat sort avec sa licence et son crédit, pour le fichier credits.
"""
import argparse
import json
import pathlib
import urllib.parse
import urllib.request

API = "https://api.openverse.org/v1/audio/"
OK = "cc0,pdm,by"  # licences autorisées (pas de NC / ND / SA)
UA = {"User-Agent": "reel-kit-openverse/1.0"}


def search(q, n):
    params = urllib.parse.urlencode(
        {"q": q, "license": OK, "page_size": n, "category": "sound_effect"}
    )
    req = urllib.request.Request(f"{API}?{params}", headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["results"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--download", metavar="DIR")
    a = ap.parse_args()

    out = []
    for r in search(a.query, a.n):
        item = {
            "id": r["id"],
            "title": r.get("title"),
            "creator": r.get("creator"),
            "license": f'{r["license"]} {r.get("license_version", "")}'.strip(),
            "license_url": r.get("license_url"),
            "source": r.get("source"),
            "page": r.get("foreign_landing_url"),
            "duration_ms": r.get("duration"),
            "url": r.get("url"),
        }
        if a.download and item["url"]:
            d = pathlib.Path(a.download)
            d.mkdir(parents=True, exist_ok=True)
            ext = pathlib.Path(urllib.parse.urlparse(item["url"]).path).suffix or ".mp3"
            dest = d / f'{item["id"]}{ext}'
            req = urllib.request.Request(item["url"], headers=UA)
            with urllib.request.urlopen(req, timeout=60) as resp:
                dest.write_bytes(resp.read())
            item["file"] = str(dest)
        out.append(item)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
