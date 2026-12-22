import os
import re
import requests

# ==================== KONFIGURASI ====================
SOURCE_URL = "https://maling.pl/dipidi2/newpidioya_ck.m3u"
OUTPUT_FOLDER = "px"
OUTPUT_FILE = os.path.join(OUTPUT_FOLDER, "anuux")

# Ubah nama siaran & tvg-name menjadi HURUF KAPITAL SEMUA
UPPERCASE_NAMES = True

# 1. Mapping Kategori (Kiri: nama asli di sumber, Kanan: nama baru)
CATEGORY_MAP = {
    "JADWAL VIDIO": "UPCOMING",
    "LIVE VIDEO": "LIVE NOW",
}

# 2. Mapping Prefix / Awalan Nama Siaran
PREFIX_MAP = {
    "[🔴LIVE]": "[ 🟢 LIVE ]",
    "🔴 [Live]": "[ 🟢 LIVE ]",
    "⏳ [Upcoming]": "[ ⏳ BELUM MULAI ]",
}

# 3. Ganti Nama Siaran Spesifik (Opsional)
# Format -> "Nama Asli (atau potongan nama)": "Nama Baru"
NAME_OVERRIDE = {
    # "Contoh Channel Asli": "Nama Baru Channel",
}

# 4. Pengaturan Logo Siaran
# - DEFAULT_LOGO: dipakai jika logo asli kosong (atau jika FORCE_DEFAULT_LOGO = True)
# - FORCE_DEFAULT_LOGO: True = semua siaran pakai DEFAULT_LOGO (kecuali kena override)
#                       False = pakai logo asli, kecuali kena CATEGORY_LOGO / LOGO_OVERRIDE
DEFAULT_LOGO = "https://defira.my.id/sett/ev-kecil.webp"
FORCE_DEFAULT_LOGO = True

# - CATEGORY_LOGO: ganti logo berdasarkan nama kategori BARU (atau nama asli)
CATEGORY_LOGO = {
    # "UPCOMING": "https://defira.my.id/sett/ev-kecil.webp",
    # "LIVE NOW": "https://defira.my.id/sett/ev-kecil.webp",
}

# - LOGO_OVERRIDE: ganti logo berdasarkan potongan nama siaran ATAU URL logo lama
#   Prioritas paling tinggi (mengalahkan DEFAULT_LOGO & CATEGORY_LOGO)
LOGO_OVERRIDE = {
    # "BRI Liga 1": "https://defira.my.id/sett/ev-kecil.webp",
    # "logo-lama.png": "https://defira.my.id/sett/ev-kecil.webp",
}

# 5. Siaran Pembuka (Donasi) di awal masing-masing kategori
DONASI_NAME = "Donasi ++"
DONASI_LOGO = "https://static.vecteezy.com/system/resources/previews/054/224/335/non_2x/charity-icon-colored-outline-icon-style-hand-giving-money-icon-related-to-donation-and-charity-donation-elements-illustration-vector.jpg"
DONASI_URL = "https://github.com/rohmanabdu/cloudd/raw/refs/heads/main/awal.mp4"
# =====================================================


def format_name_case(text: str) -> str:
    """Mengubah teks ke huruf kapital semua jika UPPERCASE_NAMES aktif."""
    return text.upper() if UPPERCASE_NAMES else text


def get_attr(line: str, attr: str) -> str:
    """Mengambil nilai atribut dari baris #EXTINF."""
    match = re.search(rf'{attr}="([^"]*)"', line)
    return match.group(1) if match else ""


def set_attr(line: str, attr: str, value: str) -> str:
    """Mengubah atau menambahkan atribut pada baris #EXTINF."""
    if re.search(rf'{attr}="[^"]*"', line):
        return re.sub(rf'{attr}="[^"]*"', f'{attr}="{value}"', line)
    parts = line.rsplit(",", 1)
    if len(parts) == 2:
        return f'{parts[0]} {attr}="{value}",{parts[1]}'
    return line


def apply_text_replacements(text: str) -> str:
    """Mengganti prefix, nama siaran, lalu menyeragamkan kapitalisasi."""
    for old_prefix, new_prefix in PREFIX_MAP.items():
        if old_prefix in text:
            text = text.replace(old_prefix, new_prefix)
        elif old_prefix.lower() in text.lower():
            text = re.sub(re.escape(old_prefix), new_prefix, text, flags=re.IGNORECASE)

    for old_name, new_name in NAME_OVERRIDE.items():
        if old_name.lower() in text.lower():
            text = re.sub(re.escape(old_name), new_name, text, flags=re.IGNORECASE)

    return format_name_case(text)


def resolve_logo(
    channel_name: str,
    old_logo: str,
    raw_group: str,
    new_group: str,
) -> str:
    """Menentukan logo final sesuai urutan prioritas."""
    haystack = f"{channel_name} {old_logo}".lower()

    # 1. Override spesifik nama siaran / URL logo lama
    for key, logo_url in LOGO_OVERRIDE.items():
        if key.strip() and key.lower() in haystack:
            return logo_url

    # 2. Override per kategori (cek nama baru lalu nama asli)
    for group_key in (new_group, raw_group):
        for k, logo_url in CATEGORY_LOGO.items():
            if k.strip().upper() == group_key.strip().upper():
                return logo_url

    # 3. Logo global jika dipaksa atau logo asli kosong
    if FORCE_DEFAULT_LOGO or not old_logo.strip():
        return DEFAULT_LOGO

    return old_logo


def build_donasi_entry(group_title: str) -> str:
    """Membuat baris siaran Donasi ++ untuk ditaruh di awal kategori."""
    donasi_label = format_name_case(DONASI_NAME)
    group_label = format_name_case(group_title) if UPPERCASE_NAMES else group_title
    return (
        f'#EXTINF:-1 tvg-id="" tvg-name="{donasi_label}" '
        f'tvg-logo="{DONASI_LOGO}" group-title="{group_label}",{donasi_label}\n'
        f'{DONASI_URL}\n'
    )


def parse_m3u(content: str) -> dict:
    """Memparsing M3U dan mengelompokkan entry berdasarkan kategori yang dipilih."""
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    category_lookup = {k.strip().upper(): v for k, v in CATEGORY_MAP.items()}
    grouped_entries = {new_name: [] for new_name in CATEGORY_MAP.values()}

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

    return grouped_entries


def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    headers = {"User-Agent": "Mozilla/5.0"}
    print(f"Mengambil playlist dari: {SOURCE_URL}")
    resp = requests.get(SOURCE_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    grouped = parse_m3u(resp.text)

    output_lines = ["#EXTM3U\n"]
    total_channels = 0

    for new_group in CATEGORY_MAP.values():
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
