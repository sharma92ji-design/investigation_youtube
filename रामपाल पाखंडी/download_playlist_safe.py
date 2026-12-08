import os
import re
import sys
import json
import time
import glob
import shutil
import subprocess

BASE_DIR = r"I:\Sanjeev Kumar Sharma\Shwetank Flocky Ji Pandey\Sritantu\projects-2027\investigation_youtube\रामपाल पाखंडी"


def win_path(p):
    p = os.path.abspath(p)
    if not p.startswith("\\\\?\\"):
        return "\\\\?\\" + p
    return p


def sanitize_title(title):
    clean = re.sub(r'[\\/*?:"<>|]', "", title)
    clean = re.sub(r"\s+", " ", clean).strip()
    if len(clean) > 95:
        clean = clean[:95].strip()
    return clean


def srt_to_readable(srt_path, readable_path):
    with open(win_path(srt_path), "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    blocks = content.strip().split("\n\n")
    out_lines = []
    prev_text = ""
    time_re = re.compile(r"(\d{2}:\d{2}:\d{2}),\d{3}\s*-->\s*(\d{2}:\d{2}:\d{2}),\d{3}")
    for block in blocks:
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 2:
            continue
        t_idx = -1
        m = None
        for idx, line in enumerate(lines):
            mm = time_re.search(line)
            if mm:
                m = mm
                t_idx = idx
                break
        if not m:
            continue
        start_time = m.group(1)
        text = " ".join(re.sub(r"<[^>]+>", "", l) for l in lines[t_idx + 1 :]).strip()
        if text and text != prev_text:
            out_lines.append(f"[{start_time}] {text}")
            prev_text = text
    with open(win_path(readable_path), "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))
    return len(out_lines)


def download_playlist(playlist_url, folder_name, limit=80, sleep_sec=3.0, update_sources_md=False):
    target_dir = os.path.join(BASE_DIR, "transcripts", folder_name)
    srt_dir = os.path.join(target_dir, "SRT")
    txt_dir = os.path.join(target_dir, "TXT")
    temp_dir = os.path.join(BASE_DIR, "..", "temp_subs_shankhnaad")
    os.makedirs(srt_dir, exist_ok=True)
    os.makedirs(txt_dir, exist_ok=True)
    os.makedirs(temp_dir, exist_ok=True)

    res = subprocess.run(
        ["yt-dlp", "--flat-playlist", "--dump-single-json", playlist_url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    if res.returncode != 0:
        print("Failed to fetch playlist:", res.stderr[:300])
        return

    data = json.loads(res.stdout)
    entries = data.get("entries", [])

    existing_ids = set()
    for fn in os.listdir(srt_dir):
        m = re.search(r"\[([A-Za-z0-9_-]{11})\]", fn)
        if m:
            existing_ids.add(m.group(1))

    print(f"Folder: {folder_name} | Playlist total: {len(entries)} | Existing IDs: {len(existing_ids)}")

    if update_sources_md:
        md_lines = [f"# Playlist: {data.get('title', '')}", f"Total Videos: {len(entries)}\n"]
        for i, e in enumerate(entries, 1):
            vid = e.get("id")
            tit = e.get("title")
            dur = round((e.get("duration") or 0) / 60, 1)
            md_lines.append(f"{i}. [{tit}](https://www.youtube.com/watch?v={vid}) - {dur} min (ID: `{vid}`)")
        with open(os.path.join(BASE_DIR, "sources", "playlist_videos.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

    downloaded = 0
    for i, e in enumerate(entries, 1):
        vid = e.get("id")
        tit = e.get("title")
        if vid in existing_ids:
            continue
        if downloaded >= limit:
            print(f"Reached safe session limit ({limit}). Stopping cleanly.")
            break
        print(f"Downloading [{i}/{len(entries)}] {vid}: {tit[:70]}...")
        temp_tmpl = os.path.join(temp_dir, f"{vid}.%(ext)s")
        cmd = [
            "yt-dlp",
            "--skip-download",
            "--write-sub",
            "--write-auto-sub",
            "--sub-lang", "hi",
            "--convert-subs", "srt",
            "--no-warnings",
            "-o", temp_tmpl,
            f"https://www.youtube.com/watch?v={vid}",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        cand = os.path.join(temp_dir, f"{vid}.hi.srt")
        if not os.path.exists(cand):
            # Fallback: try hi-orig or auto-translated if needed, or print error
            matches = glob.glob(os.path.join(temp_dir, f"{vid}.*"))
            print(f"  NO .hi.srt! Temp matches: {matches} | stderr: {r.stderr[:120].strip()}")
        else:
            clean_tit = sanitize_title(tit)
            base = f"{clean_tit} [{vid}]"
            dst_srt = os.path.join(srt_dir, f"{base}.hi.srt")
            dst_txt = os.path.join(txt_dir, f"{base}.hi_readable.txt")
            shutil.move(cand, win_path(dst_srt))
            nlines = srt_to_readable(dst_srt, dst_txt)
            print(f"  OK -> {nlines} lines saved")
            downloaded += 1
        time.sleep(sleep_sec)

    print(f"Done. Newly downloaded: {downloaded}")


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "https://www.youtube.com/playlist?list=PLbsKPTQZinaY"
    folder = sys.argv[2] if len(sys.argv) > 2 else "livekistrampalpakhand"
    lim = int(sys.argv[3]) if len(sys.argv) > 3 else 80
    upd_md = (folder == "livekistrampalpakhand")
    download_playlist(url, folder, limit=lim, update_sources_md=upd_md)
