import json
import os
import subprocess
import sys
import time
from urllib.parse import urlparse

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

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "okhttp/4.11.0",
]


def load_entries():
    raw = os.environ.get("PLAYLISTS_JSON", "").strip()
    if not raw:
        return DEFAULT_ENTRIES
    try:
        data = json.loads(raw)
        entries = [(item["name"], item["url"]) for item in data if item.get("name") and item.get("url")]
        return entries or DEFAULT_ENTRIES
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        print(f"WARNING: PLAYLISTS_JSON tidak valid ({exc}), pakai DEFAULT_ENTRIES.")
        return DEFAULT_ENTRIES


def build_curl_cmd(url, tmp_path, user_agent, referer):
    return [
        "curl", "-sSL",
        "--fail-with-body",
        "--max-time", "30",
        "--connect-timeout", "10",
        "-A", user_agent,
        "-e", referer,
        "-H", "Accept: */*",
        "-H", "Accept-Language: id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
        "-H", "Connection: keep-alive",
        url, "-o", tmp_path,
    ]


def is_valid_m3u(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return False
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        head = f.read(4096)
    return "#EXTM3U" in head


def fetch_one(name, url, out_path):
    tmp_path = f"{out_path}.tmp"
    parsed = urlparse(url)
    referer = f"{parsed.scheme}://{parsed.netloc}/" if parsed.netloc else url

    for attempt in range(1, 7):  # rotasi UA + retry
        ua = USER_AGENTS[(attempt - 1) % len(USER_AGENTS)]
        cmd = build_curl_cmd(url, tmp_path, ua, referer)
        proc = subprocess.run(cmd, capture_output=True, text=True)

        if proc.returncode == 0 and is_valid_m3u(tmp_path):
            os.replace(tmp_path, out_path)
            print(f"OK: {out_path} (attempt {attempt})")
            return True

        # Cetak cuplikan error/body singkat untuk debugging
        err_msg = (proc.stderr or "").strip().splitlines()
        last_err = err_msg[-1] if err_msg else f"rc={proc.returncode}"
        print(f"Retry {attempt}/6 gagal untuk {name}: {last_err}")

        if os.path.exists(tmp_path):
            os.remove(tmp_path)

        if attempt < 6:
            time.sleep(min(3 * attempt, 12))

    print(f"GAGAL fetch: {name}")
    return False


def main():
    os.makedirs("plx", exist_ok=True)
    entries = load_entries()

    ok_count = 0
    fail_count = 0

    for name, url in entries:
        out_path = os.path.join("plx", f"{name}.txt")
        print(f"Fetching {name}...")
        if fetch_one(name, url, out_path):
            ok_count += 1
        else:
            fail_count += 1

    print(f"Ringkasan: {ok_count} sukses, {fail_count} gagal.")

    if ok_count == 0:
        print("Semua playlist gagal diperbarui.")
        sys.exit(1)

    if fail_count > 0:
        print("Sebagian playlist gagal diperbarui; file lama dipertahankan.")
        # Opsional: aktifkan STRICT_FAIL=1 di env jika ingin workflow tetap merah saat ada yang gagal
        if os.environ.get("STRICT_FAIL") == "1":
            sys.exit(1)


if __name__ == "__main__":
    main()
