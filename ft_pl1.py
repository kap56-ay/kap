import json
import os
import subprocess
import sys
import time

DEFAULT_ENTRIES = [
    ("home", "https://bandeltv.xyz/2026/m3u/agenplaylist/index.php?key=KPUZBV"),
    ("event-vision-plus", "https://bandeltv.xyz/sc1980/2025/Kvision/agenplaylist/index.php?key=7HV8K6"),
    ("event-coilacz", "https://bandeltv.xyz/sc1980/2025/xoilacz/fromstb/agenplaylist/index.php?key=XHF9UL"),
    ("event-jalalive", "https://bandeltv.xyz/sc1980/2025/jalalive/agenplaylist/index.php?key=X3N2LJ"),
    ("event-rbtv", "https://bandeltv.xyz/2026/rbtvBandel2026/agenplaylist/index.php?key=7YLX67"),
    ("event-cou-sports", "https://bandeltv.xyz/2026/coutv/index.php?key=7GUFDM"),
    ("event-fawa-sports", "https://bandeltv.xyz/2026/fawa/newfawa/agenplaylist/index.php?key=VRSGAB"),
    ("event-bwf", "https://bandeltv.xyz/2026/polytron/Plive.php"),
    ("event-gacor-sports", "https://bandeltv.xyz/2026/Gacor/agenplaylist/index.php?key=X79FNG"),
    ("event-kilat", "https://bandeltv.xyz/sc1980/2025/Kilat/agenplaylist/index.php?key=PRAJVV"),
    ("event-90-sports", "https://bandeltv.xyz/sc1980/2025/live90/agenplaylist/index.php?key=GA5WCS"),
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
    ("vod-hbo-max", "https://bandeltv.xyz/stream/HBOMAX/agenplaylist/index.php?key=V8CBLQ"),
    ("vod-vid-vis", "https://bandeltv.xyz/stream/VISOR/agenplaylist/index.php?key=8DF847"),
    ("vision-tv", "https://bandeltv.xyz/sc1980/2025/Kvision/v2/livetv1980.php"),
    ("sports", "https://bandeltv.xyz/ply4D/agenplaylist/index.php?key=63VDVP"),
    ("kids-new", "https://bandeltv.xyz/ply8H/agenplaylist/index.php?key=LCAWPQ"),
    ("campuran", "https://bandeltv.xyz/2026/m3u/agenplaylist2/index.php?key=X5HHF9"),
    ("cctv-id", "https://bandeltv.xyz/ply7G/agenplaylist/index.php?key=MEJUQ9"),
    ("music-vidio", "https://bandeltv.xyz/ply14/mus/agenplaylist/index.php?key=C34ZWN"),
    ("radio", "https://bandeltv.xyz/ply6F/agenplaylist/index.php?key=5PPRZE"),
]


def load_entries():
    raw = os.environ.get("PLAYLISTS_JSON", "").strip()
    if not raw:
        return DEFAULT_ENTRIES
    data = json.loads(raw)
    return [(item["name"], item["url"]) for item in data]


def fetch_one(name, url, out_path):
    tmp_path = f"{out_path}.tmp"
    for attempt in range(1, 4):
        cmd = [
            "curl", "-fsSL",
            "--max-time", "30",
            "-A", "okhttp/4.11.0",
            "-H", "Accept: */*",
            "-H", "Connection: keep-alive",
            url, "-o", tmp_path,
        ]
        if subprocess.run(cmd).returncode == 0:
            break
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        if attempt < 3:
            time.sleep(5)
    else:
        print(f"GAGAL fetch: {name}")
        return False

    with open(tmp_path, "r", encoding="utf-8", errors="replace") as f:
        head = f.read(4096)

    if "#EXTM3U" not in head:
        print(f"INVALID M3U: {name}")
        print(head[:300])
        os.remove(tmp_path)
        return False

    os.replace(tmp_path, out_path)
    print(f"OK: {out_path}")
    return True


def main():
    os.makedirs("plx2", exist_ok=True)
    entries = load_entries()
    failed = 0

    for name, url in entries:
        out_path = os.path.join("plx2", f"{name}.txt")
        print(f"Fetching {name}...")
        if not fetch_one(name, url, out_path):
            failed = 1

    if failed:
        print("Sebagian playlist gagal diperbarui; file lama dipertahankan.")
        sys.exit(1)


if __name__ == "__main__":
    main()
