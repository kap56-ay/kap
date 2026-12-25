import json
import os
import subprocess
import sys
import time

DEFAULT_ENTRIES = [
    ("event-1", "https://tvplay.my.id/tvku/event1/index.php?key=PZ7SJB"),
    ("event-2-obiram", "https://tvplay.my.id/tvku/event2-tes/index.php?key=D4UNEC"),
    ("event-3-kicko", "https://tvplay.my.id/tvku/event3/index.php?key=2GQHN9"),
    ("event-4-madplay", "https://tvplay.my.id/tvku/event4/index.php?key=VBWECS"),
    ("event-5-superabit", "https://tvplay.my.id/tvku/event6/index.php?key=C9C36Y"),
    ("event-6-camel-kilat-beesport", "https://tvplay.my.id/tvku/event7/index.php?key=YJP3TZ"),
    ("event-7-rkda", "https://tvplay.my.id/tvku/event8/index.php?key=C7CERE"),
    ("event-8-fctv", "https://tvplay.my.id/tvku/event9/index.php?key=9RJQB2"),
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
    os.makedirs("playlists", exist_ok=True)
    entries = load_entries()
    failed = 0

    for name, url in entries:
        out_path = os.path.join("playlists", f"{name}.m3u")
        print(f"Fetching {name}...")
        if not fetch_one(name, url, out_path):
            failed = 1

    if failed:
        print("Sebagian playlist gagal diperbarui; file lama dipertahankan.")
        sys.exit(1)


if __name__ == "__main__":
    main()
