import os
import re
import requests

# ==================== KONFIGURASI ====================
SOURCE_URL = "https://maling.pl/dipidi2/newpidioya_ck.m3u"
OUTPUT_FOLDER = "px"
OUTPUT_FILE = os.path.join(OUTPUT_FOLDER, "anuux")

# 1. Mapping Kategori (Kiri: nama asli di sumber, Kanan: nama baru)
# Hanya kategori yang terdaftar di sini yang akan diambil
CATEGORY_MAP = {
    "JADWAL VIDIO": "UPCOMING",   # Ubah nilai kanan sesuai keinginan
    "LIVE VIDEO": "LIVE NOW",       # Ubah nilai kanan sesuai keinginan
}

# 2. Mapping Prefix / Awalan Nama Siaran
PREFIX_MAP = {
    "[🔴LIVE]": "[🔴 LIVE ]",           # Contoh ganti jadi: "[ON AIR]"
    "⏳ [Upcoming]": "⏳ [ SEGERA ]",  # Contoh ganti jadi: "[SEGERA]"
}

# 3. Ganti Nama Siaran Spesifik (Opsional)
# Format -> "Nama Asli (atau potongan nama)": "Nama Baru"
NAME_OVERRIDE = {
    # "Contoh Channel Asli": "Nama Baru Channel",
}

# 4. Ganti Logo Siaran Spesifik (Opsional)
# Format -> "Nama Asli (atau potongan nama)": "https://defira.my.id/sett/ev-kecil.webp"
LOGO_OVERRIDE = {
    # "Contoh Channel Asli": "https://contoh.com/logo-baru.png",
}

# 5. Siaran Pembuka (Donasi) di awal masing-masing kategori
DONASI_NAME = "Donasi ++"
DONASI_LOGO = "https://static.vecteezy.com/system/resources/previews/054/224/335/non_2x/charity-icon-colored-outline-icon-style-hand-giving-money-icon-related-to-donation-and-charity-donation-elements-illustration-vector.jpg"
DONASI_URL = "https://github.com/rohmanabdu/cloudd/raw/refs/heads/main/awal.mp4"
# =====================================================


def get_attr(line: str, attr: str) -> str:
    """Mengambil nilai atribut dari baris #EXTINF."""
    match = re.search(rf'{attr}="([^"]*)"', line)
    return match.group(1) if match else ""


def set_attr(line: str, attr: str, value: str) -> str:
    """Mengubah atau menambahkan atribut pada baris #EXTINF."""
    if re.search(rf'{attr}="[^"]*"', line):
        return re.sub(rf'{attr}="[^"]*"', f'{attr}="{value}"', line)
    # Jika atribut belum ada, sisipkan sebelum koma terakhir
    parts = line.rsplit(",", 1)
    if len(parts) == 2:
        return f'{parts[0]} {attr}="{value}",{parts[1]}'
    return line


def apply_text_replacements(text: str) -> str:
    """Mengganti prefix dan nama siaran sesuai konfigurasi."""
    for old_prefix, new_prefix in PREFIX_MAP.items():
        if old_prefix in text:
            text = text.replace(old_prefix, new_prefix)

    for old_name, new_name in NAME_OVERRIDE.items():
        if old_name.lower() in text.lower():
            text = re.sub(re.escape(old_name), new_name, text, flags=re.IGNORECASE)
    return text


def find_logo_override(channel_name: str, default_logo: str) -> str:
    """Mencari apakah ada logo pengganti untuk nama siaran tertentu."""
    for key, new_logo in LOGO_OVERRIDE.items():
        if key.lower() in channel_name.lower():
            return new_logo
    return default_logo


def build_donasi_entry(group_title: str) -> str:
    """Membuat baris siaran Donasi ++ untuk ditaruh di awal kategori."""
    return (
        f'#EXTINF:-1 tvg-id="" tvg-name="{DONASI_NAME}" '
        f'tvg-logo="{DONASI_LOGO}" group-title="{group_title}",{DONASI_NAME}\n'
        f'{DONASI_URL}\n'
    )


def parse_m3u(content: str) -> dict:
    """Memparsing M3U dan mengelompokkan entry berdasarkan kategori yang dipilih."""
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    # Buat lookup case-insensitive untuk kategori
    category_lookup = {k.strip().upper(): v for k, v in CATEGORY_MAP.items()}
    grouped_entries = {new_name: [] for new_name in CATEGORY_MAP.values()}

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#EXTINF"):
            extinf_line = line
            extra_lines = []
            i += 1

            # Kumpulkan semua tag pendukung (#KODIPROP, #EXTVLCOPT, dll.) sampai URL
            while i < len(lines) and not lines[i].startswith("#EXTINF"):
                extra_lines.append(lines[i])
                if not lines[i].startswith("#"):
                    i += 1
                    break
                i += 1

            raw_group = get_attr(extinf_line, "group-title").strip().upper()
            if raw_group in category_lookup:
                new_group = category_lookup[raw_group]

                # Pisahkan bagian metadata dan nama tampil (setelah koma terakhir)
                if "," in extinf_line:
                    meta, display_name = extinf_line.rsplit(",", 1)
                else:
                    meta, display_name = extinf_line, ""

                # Update nama tampil, tvg-name, tvg-logo, dan group-title
                old_tvg_name = get_attr(meta, "tvg-name")
                old_logo = get_attr(meta, "tvg-logo")

                new_display_name = apply_text_replacements(display_name)
                new_tvg_name = apply_text_replacements(old_tvg_name) if old_tvg_name else new_display_name
                new_logo = find_logo_override(display_name or old_tvg_name, old_logo)

                meta = set_attr(meta, "group-title", new_group)
                meta = set_attr(meta, "tvg-name", new_tvg_name)
                if new_logo:
                    meta = set_attr(meta, "tvg-logo", new_logo)

                updated_extinf = f"{meta},{new_display_name}"
                entry_block = updated_extinf + "\n" + "\n".join(extra_lines) + "\n"
                grouped_entries[new_group].append(entry_block)
        else:
            i += 1

    return grouped_entries


def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    headers = {"User-Agent": "Mozilla/5.0"}
    print(f"Mengambil pl")
    resp = requests.get(SOURCE_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    grouped = parse_m3u(resp.text)

    output_lines = ["#EXTM3U\n"]
    total_channels = 0

    for new_group in CATEGORY_MAP.values():
        # Tambahkan siaran Donasi ++ di awal setiap kategori
        output_lines.append(build_donasi_entry(new_group))

        entries = grouped.get(new_group, [])
        output_lines.extend(entries)
        total_channels += len(entries)
        print(f"Kategori '{new_group}': {len(entries)} siaran (+ 1 Donasi ++)")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.writelines(output_lines)

    print(f"Selesai! Total {total_channels} siaran disimpan ke: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
