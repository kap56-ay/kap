import json
import os
import subprocess
import sys
import time

DEFAULT_ENTRIES = [
    ("home", "https://bandeltv.xyz/2026/m3u/agenplaylist/index.php?key=KPUZBV"),
    ("evong-visionz", "https://bandeltv.xyz/sc1980/2025/Kvision/agenplaylist/index.php?key=7HV8K6"),
    ("evong-coila", "https://bandeltv.xyz/sc1980/2025/xoilacz/fromstb/agenplaylist/index.php?key=XHF9UL"),
    ("evong-jala", "https://bandeltv.xyz/sc1980/2025/jalalive/agenplaylist/index.php?key=X3N2LJ"),
    ("evong-erbtvi", "https://bandeltv.xyz/2026/rbtvBandel2026/agenplaylist/index.php?key=7YLX67"),
    ("evong-couu", "https://bandeltv.xyz/2026/coutv/index.php?key=7GUFDM"),
    ("evong-fawax", "https://bandeltv.xyz/2026/fawa/newfawa/agenplaylist/index.php?key=VRSGAB"),
    ("evong-bewwf", "https://bandeltv.xyz/2026/polytron/Plive.php"),
    ("evong-gacor-sekali", "https://bandeltv.xyz/2026/Gacor/agenplaylist/index.php?key=X79FNG"),
    ("evong-kilat-walikat", "https://bandeltv.xyz/sc1980/2025/Kilat/agenplaylist/index.php?key=PRAJVV"),
    ("evong-90-sports", "https://bandeltv.xyz/sc1980/2025/live90/agenplaylist/index.php?key=GA5WCS"),
    ("transvision-channel", "https://bandeltv.xyz/2026/m3u/cubmu/agenplaylist/index.php?key=UJBAR5"),
    ("dens-tv", "https://bandeltv.xyz/2026/denstv/agenplaylist/index.php?key=YSLT45"),
    ("antik-web-tv", "https://bandeltv.xyz/2026/antiktv/agenplaylist/index.php?key=M3LME8"),
    ("english-tv", "https://bandeltv.xyz/ply12K/ENG/agenplaylist/index.php?key=AXJVNU"),
    ("pluto-tv", "https://bandeltv.xyz/ply14/agenplaylist/index.php?key=HJDPDR"),
    ("negara-tv", "https://bandeltv.xyz/ply12K/NEG/agenplaylist/index.php?key=XVRLS7"),
    ("religi-channel", "https://bandeltv.xyz/ply10J/agenplaylist/index.php?key=75GC78"),
    ("vod-terbaru", "https://bandeltv.xyz/2026/movie/movieterbaru/agenplaylist/index.php?key=R7LJ9Y"),
    ("vod-indonesia", "https://bandeltv.xyz/2026/movie/indo/agenplaylist/index.php?key=CYUYWT"),
    ("vod-series", "https://bandeltv.xyz/2026/movie/seris/agenplaylist/index.php?key=SH9C5R"),
    ("vod-viu", "https://bandeltv.xyz/2026/movie/viu/agenplaylist/index.php?key=MSBFVQ"),
    ("vod-vid-vis", "https://bandeltv.xyz/stream/VISOR/agenplaylist/index.php?key=8DF847"),
    ("sports", "https://bandeltv.xyz/ply4D/agenplaylist/index.php?key=63VDVP"),
    ("kids-new", "https://bandeltv.xyz/ply8H/agenplaylist/index.php?key=LCAWPQ"),
    ("cctv-id", "https://bandeltv.xyz/ply7G/agenplaylist/index.php?key=MEJUQ9"),
    ("music-vidio", "https://bandeltv.xyz/ply14/mus/agenplaylist/index.php?key=C34ZWN"),
    ("radiox", "https://bandeltv.xyz/ply6F/agenplaylist/index.php?key=5PPRZE"),
]


def load_entries():
    raw = os.environ.get("PLAYLISTS_JSON", "").strip()
    if not raw:
        return DEFAULT_ENTRIES
    try:
        data = json.loads(raw)
        return [(item["name"], item["url"]) for item in data if item.get("name") and item.get("url")]
    except Exception as e:
        print(f"WARN: PLAYLISTS_JSON tidak valid ({e}), fallback ke DEFAULT_ENTRIES.")
        return DEFAULT_ENTRIES


def fetch_one(name, url, out_path):
    tmp_path = f"{out_path}.tmp"
    last_err = ""

    for attempt in range(1, 4):
        cmd = [
            "curl", "-fsSL",
            "--max-time", "30",
            "-A", "okhttp/4.11.0",
            "-H", "Accept: */*",
            "-H", "Connection: keep-alive",
            url, "-o", tmp_path,
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True)
        except OSError as e:
            last_err = str(e)
            res = None

        if res is not None and res.returncode == 0:
            break

        if res is not None:
            err_lines = [line.strip() for line in (res.stderr or "").splitlines() if line.strip()]
            last_err = err_lines[-1] if err_lines else f"exit code {res.returncode}"

        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        if attempt < 3:
            time.sleep(5)
    else:
        print(f"GAGAL fetch: {name} | {url} | {last_err}")
        return False

    try:
        with open(tmp_path, "r", encoding="utf-8", errors="replace") as f:
            head = f.read(4096)
    except OSError as e:
        print(f"GAGAL baca tmp: {name} | {e}")
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        return False

    if "#EXTM3U" not in head:
        print(f"INVALID M3U: {name} | {url}")
        print(head[:300])
        os.remove(tmp_path)
        return False

    os.replace(tmp_path, out_path)
    print(f"OK: {out_path}")
    return True


def should_fail_on_partial():
    strict = os.environ.get("STRICT_FAIL", "").strip().lower()
    if strict in ("1", "true", "yes"):
        return True
    allow_raw = os.environ.get("ALLOW_PARTIAL_FAIL", "").strip().lower()
    if allow_raw in ("0", "false", "no"):
        return True
    return False


def main():
    os.makedirs("plx2", exist_ok=True)
    entries = load_entries()
    ok_items = []
    failed_items = []

    for name, url in entries:
        out_path = os.path.join("plx2", f"{name}")
        print(f"Fetching {name}...")
        try:
            ok = fetch_one(name, url, out_path)
        except Exception as e:
            print(f"ERROR tak terduga pada {name}: {e}")
            ok = False

        if ok:
            ok_items.append(name)
        else:
            failed_items.append((name, url))

    print(f"\nRingkasan: {len(ok_items)} OK, {len(failed_items)} GAGAL.")
    if failed_items:
        print("Daftar gagal (file lama dipertahankan):")
        for name, url in failed_items:
            print(f"  - {name}: {url}")

        if should_fail_on_partial():
            sys.exit(1)

    sys.exit(0)


if __name__ == "__main__":
    main()
