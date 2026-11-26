#!/usr/bin/env python3
"""
Zero-API-Key Poly Haven Asset Fetcher (CC0 PBR Textures, HDRIs & 3D Models).
Directly queries https://api.polyhaven.com so AI agents never fall back to
plastic procedural noise when real 2K/4K scanned PBR assets are available.

Usage:
  python scripts/polyhaven_fetch.py search --type textures --query "granite"
  python scripts/polyhaven_fetch.py search --type hdris --query "sunset"
  python scripts/polyhaven_fetch.py search --type models --query "tree"
  python scripts/polyhaven_fetch.py download --id rock_wall_04 --type textures --res 2k
  python scripts/polyhaven_fetch.py download --id kloofendal_48d_partly_cloudy_puresky --type hdris --res 2k
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

API_BASE = "https://api.polyhaven.com"
HEADERS = {"User-Agent": "ai-blender-studio/1.0 (https://github.com/Qsir222/ai-blender-studio)"}


def api_get_json(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_file(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        print(f"[SKIP] Exists: {dest}")
        return
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            f.write(chunk)
    print(f"[OK] Downloaded: {dest} ({dest.stat().st_size / 1024:.1f} KB)")


def cmd_search(asset_type: str, query: str, limit: int):
    data = api_get_json(f"{API_BASE}/assets?t={asset_type}")
    q_terms = [t.strip().lower() for t in query.split() if t.strip()]
    matches = []
    for asset_id, meta in data.items():
        haystack = " ".join([
            asset_id,
            meta.get("name", ""),
            " ".join(meta.get("tags", [])),
            " ".join(meta.get("categories", [])),
        ]).lower()
        if all(t in haystack for t in q_terms):
            matches.append((meta.get("download_count", 0), asset_id, meta.get("name", ""), meta.get("tags", [])[:6]))
    matches.sort(reverse=True)
    print(f"Found {len(matches)} matches for type='{asset_type}', query='{query}':")
    for dl, aid, name, tags in matches[:limit]:
        print(f"  - {aid:40s} | {name} | tags={tags} | downloads={dl}")


def pick_best_format(res_node: dict, preferred=("png", "jpg", "exr", "hdr", "gltf", "blend")):
    for fmt in preferred:
        if fmt in res_node and isinstance(res_node[fmt], dict) and "url" in res_node[fmt]:
            return fmt, res_node[fmt]
    for fmt, val in res_node.items():
        if isinstance(val, dict) and "url" in val:
            return fmt, val
    return None, None


def cmd_download(asset_id: str, asset_type: str, res: str, out_root: Path):
    files_data = api_get_json(f"{API_BASE}/files/{asset_id}")
    asset_dir = out_root / asset_type / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"id": asset_id, "type": asset_type, "res": res, "files": {}}

    if asset_type == "hdris":
        hdri_node = files_data.get("hdri", {})
        res_node = hdri_node.get(res) or next(iter(hdri_node.values()), {})
        fmt, info = pick_best_format(res_node, ("exr", "hdr"))
        if not info:
            raise RuntimeError(f"No HDRI file found for {asset_id} at res={res}")
        dest = asset_dir / f"{asset_id}_{res}.{fmt}"
        download_file(info["url"], dest)
        manifest["files"]["hdri"] = str(dest)

    elif asset_type == "textures":
        channels = ["Diffuse", "nor_gl", "Rough", "Displacement", "AO", "Metal"]
        for ch in channels:
            if ch not in files_data:
                continue
            ch_node = files_data[ch]
            res_node = ch_node.get(res) or next(iter(ch_node.values()), {})
            fmt, info = pick_best_format(res_node, ("jpg", "png", "exr"))
            if info:
                dest = asset_dir / f"{asset_id}_{ch}_{res}.{fmt}"
                download_file(info["url"], dest)
                manifest["files"][ch] = str(dest)

    elif asset_type == "models":
        gltf_node = files_data.get("gltf", {})
        res_node = gltf_node.get(res) or next(iter(gltf_node.values()), {})
        fmt, info = pick_best_format(res_node, ("gltf",))
        if not info:
            raise RuntimeError(f"No glTF model found for {asset_id} at res={res}")
        main_dest = asset_dir / f"{asset_id}_{res}.gltf"
        download_file(info["url"], main_dest)
        manifest["files"]["gltf"] = str(main_dest)
        for rel_path, inc_info in info.get("include", {}).items():
            download_file(inc_info["url"], asset_dir / rel_path)

    manifest_path = asset_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] Saved manifest -> {manifest_path}")


def main():
    p = argparse.ArgumentParser(description="Poly Haven CC0 Asset Fetcher (No API Key Required)")
    sub = p.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("search", help="Search Poly Haven assets")
    ps.add_argument("--type", choices=["textures", "hdris", "models"], required=True)
    ps.add_argument("--query", default="", help="Space-separated keywords")
    ps.add_argument("--limit", type=int, default=15)

    pd = sub.add_parser("download", help="Download a Poly Haven asset")
    pd.add_argument("--id", required=True, help="Asset ID from search")
    pd.add_argument("--type", choices=["textures", "hdris", "models"], required=True)
    pd.add_argument("--res", default="2k", choices=["1k", "2k", "4k"])
    pd.add_argument("--out", default="assets/polyhaven", help="Output directory")

    args = p.parse_args()
    if args.cmd == "search":
        cmd_search(args.type, args.query, args.limit)
    elif args.cmd == "download":
        cmd_download(args.id, args.type, args.res, Path(args.out))


if __name__ == "__main__":
    main()
