import os
import re
from datetime import datetime, timedelta, timezone
import requests

# ==================== KONFIGURASI ====================
SOURCE_URL = "https://maling.pl/dipidi2/newpidioya_ck.m3u"
OUTPUT_FOLDER = "px"
OUTPUT_FILE = os.path.join(OUTPUT_FOLDER, "anuux")

UPPERCASE_NAMES = True

# Debug log deteksi waktu upcoming vs live di GitHub Actions
DEBUG_TIME_DETECTION = True
DEBUG_MAX_LINES = 150  # Batas baris debug agar log GitHub Actions tidak membengkak

# Fallback video untuk siaran upcoming yang belum mulai
UPCOMING_REDIRECT_ENABLED = True
UPCOMING_FALLBACK_URL = "https://github.com/rohmanabdu/cloudd/raw/refs/heads/main/upcoming.mp4"
TIMEZONE_OFFSET_HOURS = 7  # WIB (+07:00)
GRACE_MINUTES_BEFORE_START = 0  # Misal 5 = 5 menit sebelum jam mulai sudah pakai URL asli

# 1. Mapping Kategori
CATEGORY_MAP = {
    "JADWAL VIDIO": "UPCOMING",
    "LIVE VIDEO": "LIVE NOW",
}

# Urutan kategori di file output (LIVE NOW di awal setelah Donasi ++)
CATEGORY_ORDER = [
    "LIVE NOW",
    "UPCOMING",
]

# 2. Mapping Prefix / Awalan Nama Siaran
PREFIX_MAP = {
    "[🔴LIVE]": "[ 🟢 LIVE ]",
    "🔴 [Live]": "[ 🟢 LIVE ]",
    "⏳ [Upcoming]": "[ ⏳ BELUM MULAI ]",
}

# 3. Ganti Nama Siaran Spesifik (Opsional)
NAME_OVERRIDE = {}

# 4. Pengaturan Logo Siaran
DEFAULT_LOGO = "https://defira.my.id/sett/ev-kecil.webp"
FORCE_DEFAULT_LOGO = True
CATEGORY_LOGO = {}
LOGO_OVERRIDE = {}

# 5. Siaran Pembuka (Donasi)
DONASI_NAME = "Donasi ++"
DONASI_LOGO = "https://static.vecteezy.com/system/resources/previews/054/224/335/non_2x/charity-icon-colored-outline-icon-style-hand-giving-money-icon-related-to-donation-and-charity-donation-elements-illustration-vector.jpg"
DONASI_URL = "https://github.com/rohmanabdu/cloudd/raw/refs/heads/main/awal.mp4"
# =====================================================

MONTH_MAP = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "MEI": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "AGU": 8, "SEP": 9, "OCT": 10, "OKT": 10,
    "NOV": 11, "DEC": 12, "DES": 12,
}

_debug_printed = 0
_debug_suppressed = 0


def log_debug(msg: str) -> None:
    global _debug_printed, _debug_suppressed
    if not DEBUG_TIME_DETECTION:
        return
    if _debug_printed < DEBUG_MAX_LINES:
        print(f"[DEBUG-TIME] {msg}")
        _debug_printed += 1
    else:
        _debug_suppressed += 1


def format_name_case(text: str) -> str:
    return text.upper() if UPPERCASE_NAMES else text


def get_attr(line: str, attr: str) -> str:
    match = re.search(rf'{attr}="([^"]*)"', line)
    return match.group(1) if match else ""


def set_attr(line: str, attr: str, value: str) -> str:
    if re.search(rf'{attr}="[^"]*"', line):
        return re.sub(rf'{attr}="[^"]*"', f'{attr}="{value}"', line)
    parts = line.rsplit(",", 1)
    if len(parts) == 2:
        return f'{parts[0]} {attr}="{value}",{parts[1]}'
    return line


def apply_text_replacements(text: str) -> str:
    for old_prefix, new_prefix in PREFIX_MAP.items():
        if old_prefix in text:
            text = text.replace(old_prefix, new_prefix)
        elif old_prefix.lower() in text.lower():
            text = re.sub(re.escape(old_prefix), new_prefix, text, flags=re.IGNORECASE)

    for old_name, new_name in NAME_OVERRIDE.items():
        if old_name.lower() in text.lower():
            text = re.sub(re.escape(old_name), new_name, text, flags=re.IGNORECASE)

    return format_name_case(text)


def parse_start_time(
    raw_text: str,
    now_tz: datetime,
    channel_label: str = "",
) -> tuple[datetime | None, str]:
    """Mengambil waktu mulai (DD/MM, DD Mon, atau HH:MM) + alasan parse untuk debug."""
    cleaned = re.sub(r'\b(WIB|WITA|WIT)\b', ' ', raw_text, flags=re.IGNORECASE)

    # 1. Tanggal + jam: 22/12 19:30 atau 22-12-2026 19.30
    m_date_time = re.search(
        r'\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\s+(\d{1,2})[:.](\d{2})\b',
        cleaned,
    )
    if m_date_time:
        day, month = int(m_date_time.group(1)), int(m_date_time.group(2))
        year_raw = m_date_time.group(3)
        year = int(year_raw) if year_raw else now_tz.year
        if year < 100:
            year += 2000
        hour, minute = int(m_date_time.group(4)), int(m_date_time.group(5))
        try:
            dt = datetime(year, month, day, hour, minute, tzinfo=now_tz.tzinfo)
            reason = f"date+time ({m_date_time.group(0).strip()})"
            log_debug(f"'{channel_label}' -> parsed {reason} => {dt.isoformat()}")
            return dt, reason
        except ValueError as exc:
            reason = f"date+time invalid ({exc})"
            log_debug(f"'{channel_label}' -> {reason}")
            return None, reason

    # 2. Nama bulan + jam: 22 Dec 19:30
    m_mon = re.search(
        r'\b(\d{1,2})\s+([A-Za-z]{3})\s+(\d{1,2})[:.](\d{2})\b',
        cleaned,
    )
    if m_mon:
        day = int(m_mon.group(1))
        month = MONTH_MAP.get(m_mon.group(2).upper())
        hour, minute = int(m_mon.group(3)), int(m_mon.group(4))
        if month:
            try:
                dt = datetime(now_tz.year, month, day, hour, minute, tzinfo=now_tz.tzinfo)
                if (now_tz - dt).days > 180:
                    dt = dt.replace(year=now_tz.year + 1)
                reason = f"mon+time ({m_mon.group(0).strip()})"
                log_debug(f"'{channel_label}' -> parsed {reason} => {dt.isoformat()}")
                return dt, reason
            except ValueError as exc:
                reason = f"mon+time invalid ({exc})"
                log_debug(f"'{channel_label}' -> {reason}")
                return None, reason

    # 3. Jam saja: 19:30 atau 19.30
    m_time = re.search(r'\b([01]?\d|2[0-3])[:.]([0-5]\d)\b', cleaned)
    if m_time:
        hour, minute = int(m_time.group(1)), int(m_time.group(2))
        dt = now_tz.replace(hour=hour, minute=minute, second=0, microsecond=0)
        reason = f"time-only ({m_time.group(0).strip()})"
        log_debug(f"'{channel_label}' -> parsed {reason} => {dt.isoformat()}")
        return dt, reason

    reason = "no-time-found"
    log_debug(f"'{channel_label}' -> {reason}")
    return None, reason


def should_use_upcoming_fallback(
    raw_group_upper: str,
    original_display_name: str,
    extinf_line: str,
    now_tz: datetime,
) -> tuple[bool, str]:
    if not UPCOMING_REDIRECT_ENABLED or not UPCOMING_FALLBACK_URL:
        return False, "redirect-disabled"

    lower_name = original_display_name.lower()
    has_live_marker = ("🟢" in original_display_name) or (
        "live" in lower_name and "upcoming" not in lower_name
    )
    has_upcoming_marker = (
        ("upcoming" in lower_name)
        or ("⏳" in original_display_name)
        or ("belum mulai" in lower_name)
    )

    if raw_group_upper == "LIVE VIDEO" and has_live_marker and not has_upcoming_marker:
        decision = False
        reason = "group=LIVE VIDEO + live-marker"
        log_debug(
            f"DECISION=LIVE | {reason} | now={now_tz.strftime('%Y-%m-%d %H:%M')} | "
            f"name='{original_display_name}'"
        )
        return decision, reason

    start_attr = get_attr(extinf_line, "tvg-start") or get_attr(extinf_line, "start-time")
    parsed_dt, parse_reason = parse_start_time(
        f"{start_attr} {original_display_name}",
        now_tz,
        channel_label=original_display_name,
    )

    if parsed_dt is not None:
        effective_start = parsed_dt - timedelta(minutes=GRACE_MINUTES_BEFORE_START)
        diff_mins = int((effective_start - now_tz).total_seconds() // 60)
        decision = now_tz < effective_start
        status = "UPCOMING_FALLBACK" if decision else "LIVE_ORIGINAL"
        reason = (
            f"{parse_reason} | start={effective_start.strftime('%Y-%m-%d %H:%M')} "
            f"| now={now_tz.strftime('%Y-%m-%d %H:%M')} | delta={diff_mins}m"
        )
        log_debug(f"DECISION={status} | {reason} | name='{original_display_name}'")
        return decision, reason

    if raw_group_upper == "JADWAL VIDIO" or has_upcoming_marker:
        decision = not has_live_marker
        status = "UPCOMING_FALLBACK" if decision else "LIVE_ORIGINAL"
        reason = f"fallback-marker ({parse_reason}, has_live={has_live_marker})"
        log_debug(f"DECISION={status} | {reason} | name='{original_display_name}'")
        return decision, reason

    reason = f"default-live ({parse_reason})"
    log_debug(f"DECISION=LIVE_ORIGINAL | {reason} | name='{original_display_name}'")
    return False, reason


def resolve_logo(channel_name: str, old_logo: str, raw_group: str, new_group: str) -> str:
    haystack = f"{channel_name} {old_logo}".lower()

    for key, logo_url in LOGO_OVERRIDE.items():
        if key.strip() and key.lower() in haystack:
            return logo_url

    for group_key in (new_group, raw_group):
        for k, logo_url in CATEGORY_LOGO.items():
            if k.strip().upper() == group_key.strip().upper():
                return logo_url

    if FORCE_DEFAULT_LOGO or not old_logo.strip():
        return DEFAULT_LOGO

    return old_logo


def build_donasi_entry(group_title: str) -> str:
    donasi_label = format_name_case(DONASI_NAME)
    group_label = format_name_case(group_title) if UPPERCASE_NAMES else group_title
    return (
        f'#EXTINF:-1 tvg-id="" tvg-name="{donasi_label}" '
        f'tvg-logo="{DONASI_LOGO}" group-title="{group_label}",{donasi_label}\n'
        f'{DONASI_URL}\n'
    )


def get_ordered_groups() -> list[str]:
    mapped_groups = list(dict.fromkeys(CATEGORY_MAP.values()))
    ordered = []
    seen = set()

    for group in CATEGORY_ORDER:
        key = group.strip().upper()
        for mapped in mapped_groups:
            if mapped.strip().upper() == key and mapped not in seen:
                ordered.append(mapped)
                seen.add(mapped)

    for mapped in mapped_groups:
        if mapped not in seen:
            ordered.append(mapped)
            seen.add(mapped)

    return ordered


def parse_m3u(content: str) -> tuple[dict, dict]:
    tz = timezone(timedelta(hours=TIMEZONE_OFFSET_HOURS))
    now_tz = datetime.now(tz)
    stats = {"fallback": 0, "live_original": 0, "now_tz": now_tz}

    log_debug(
        f"START RUN | now_tz={now_tz.isoformat()} | grace={GRACE_MINUTES_BEFORE_START}m"
    )

    lines = [line.strip() for line in content.splitlines() if line.strip()]
    category_lookup = {k.strip().upper(): v for k, v in CATEGORY_MAP.items()}
    grouped_entries = {new_name: [] for new_name in dict.fromkeys(CATEGORY_MAP.values())}

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#EXTINF"):
            extinf_line = line
            extra_lines = []
            i += 1

            while i < len(lines) and not lines[i].startswith("#EXTINF"):
                extra_lines.append(lines[i])
                if not lines[i].startswith("#"):
                    i += 1
                    break
                i += 1

            raw_group_attr = get_attr(extinf_line, "group-title").strip()
            raw_group_key = raw_group_attr.upper()

            if raw_group_key in category_lookup:
                new_group = category_lookup[raw_group_key]
                group_output = format_name_case(new_group) if UPPERCASE_NAMES else new_group

                if "," in extinf_line:
                    meta, display_name = extinf_line.rsplit(",", 1)
                else:
                    meta, display_name = extinf_line, ""

                old_tvg_name = get_attr(meta, "tvg-name")
                old_logo = get_attr(meta, "tvg-logo")

                use_fallback, _ = should_use_upcoming_fallback(
                    raw_group_upper=raw_group_key,
                    original_display_name=display_name,
                    extinf_line=extinf_line,
                    now_tz=now_tz,
                )

                if extra_lines and not extra_lines[-1].startswith("#") and use_fallback:
                    extra_lines[-1] = UPCOMING_FALLBACK_URL
                    stats["fallback"] += 1
                else:
                    stats["live_original"] += 1

                new_display_name = apply_text_replacements(display_name)
                new_tvg_name = (
                    apply_text_replacements(old_tvg_name)
                    if old_tvg_name
                    else new_display_name
                )
                new_logo = resolve_logo(
                    channel_name=display_name or old_tvg_name,
                    old_logo=old_logo,
                    raw_group=raw_group_attr,
                    new_group=new_group,
                )

                meta = set_attr(meta, "group-title", group_output)
                meta = set_attr(meta, "tvg-name", new_tvg_name)
                if new_logo:
                    meta = set_attr(meta, "tvg-logo", new_logo)

                updated_extinf = f"{meta},{new_display_name}"
                extra_block = "\n".join(extra_lines)
                entry_block = (
                    f"{updated_extinf}\n{extra_block}\n"
                    if extra_block
                    else f"{updated_extinf}\n"
                )
                grouped_entries[new_group].append(entry_block)
        else:
            i += 1

    return grouped_entries, stats


def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    headers = {"User-Agent": "Mozilla/5.0"}
    print(f"Mengambil playlist dari: {SOURCE_URL}")
    resp = requests.get(SOURCE_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    grouped, stats = parse_m3u(resp.text)

    output_lines = ["#EXTM3U\n"]
    total_channels = 0

    for new_group in get_ordered_groups():
        output_lines.append(build_donasi_entry(new_group))

        entries = grouped.get(new_group, [])
        output_lines.extend(entries)
        total_channels += len(entries)
        print(f"Kategori '{new_group}': {len(entries)} siaran (+ 1 Donasi ++)")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.writelines(output_lines)

    if _debug_suppressed > 0:
        print(f"[DEBUG-TIME] {_debug_suppressed} baris debug disembunyikan (naikkan DEBUG_MAX_LINES bila perlu).")

    print(
        f"Selesai! Total {total_channels} siaran disimpan ke: {OUTPUT_FILE} "
        f"(UPCOMING_FALLBACK={stats['fallback']}, LIVE_ORIGINAL={stats['live_original']})"
    )


if __name__ == "__main__":
    main()
