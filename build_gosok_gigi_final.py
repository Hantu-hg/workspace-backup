#!/usr/bin/env python3
"""
BUILD: GOSOK GIGI YUK! — Final Kids Video
Durasi target: ~2.5 menit
"""
import subprocess, os, json

WS = "/home/work/.openclaw/workspace"
TMP = f"{WS}/tmp_gosok_final"
OUTPUT = f"{WS}/output_videos/GosokGigiYuk_Final.mp4"
os.makedirs(TMP, exist_ok=True)
os.makedirs(f"{WS}/output_videos", exist_ok=True)

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ❌ {r.stderr[:200]}")
    return r.returncode == 0

def dur(f):
    r = subprocess.run(f'ffprobe -v quiet -print_format json -show_format "{f}"',
                       shell=True, capture_output=True, text=True)
    try: return float(json.loads(r.stdout)['format']['duration'])
    except: return 0

def extend_video(src, target_dur, out, scale="1920:1080"):
    """Loop video to target duration with upscale"""
    run(f'ffmpeg -y -stream_loop -1 -i "{src}" '
        f'-vf "scale={scale}:force_original_aspect_ratio=decrease,'
        f'pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black" '
        f'-t {target_dur} -r 30 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -an "{out}"')

def make_audio(vo, bgm, bgm_vol, target_dur, out):
    """Mix VO + BGM to target duration"""
    vo_dur = dur(vo) if vo and os.path.exists(vo) else 0
    
    if vo and os.path.exists(vo) and vo_dur > 0:
        # VO + BGM mix
        run(f'ffmpeg -y -i "{vo}" -i "{bgm}" '
            f'-filter_complex "[0:a]volume=1.0,apad=pad_dur={max(0,target_dur-vo_dur)}[v];'
            f'[1:a]volume={bgm_vol},aloop=loop=-1:size=2e+09[b];'
            f'[v][b]amix=inputs=2:duration=first:normalize=0[out]" '
            f'-map "[out]" -t {target_dur} -c:a aac -b:a 192k "{out}"')
    else:
        # BGM only
        run(f'ffmpeg -y -i "{bgm}" '
            f'-af "aloop=loop=-1:size=2e+09,atrim=0:{target_dur},volume={bgm_vol}" '
            f'-t {target_dur} -c:a aac -b:a 192k "{out}"')

# ============================================================
# SCENE DURATIONS (detik)
# Total target: ~150 detik = 2.5 menit
# ============================================================
#  Intro title card:  3s
#  SC1 (opening):    18s  — narasi 13.6s + dialog 8.8s = pakai 18s
#  SC2 (kamar mandi):15s  — dialog + tutorial
#  SC3 (lagu):       75s  — lagu VO 68.5s + sedikit lebih
#  SC4 (lucu):       15s  — dialog 8.3s
#  SC5 (ending):     18s  — dialog 10.8s
#  Outro title card:  5s
# ============================================================

print("🎬 Building GOSOK GIGI YUK! final video...")

# ─── STEP 1: INTRO TITLE CARD (3 detik) ───
print("\n[1/8] Intro title card...")
run(f'ffmpeg -y -f lavfi -i "color=c=0xFF6B6B:size=1920x1080:rate=30" '
    f'-vf "drawtext=fontfile={FONT}:text=\'KELUARGA ALBA CERIA\':fontcolor=white:fontsize=64:'
    f'borderw=4:bordercolor=0xFF4400:x=(w-text_w)/2:y=(h-text_h)/2-60,'
    f'drawtext=fontfile={FONT}:text=\'Ayo Gosok Gigi!\':fontcolor=yellow:fontsize=90:'
    f'borderw=5:bordercolor=0xAA2200:x=(w-text_w)/2:y=(h-text_h)/2+20,'
    f'fade=t=in:st=0:d=0.5,fade=t=out:st=2.5:d=0.5" '
    f'-t 3 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -an "{TMP}/intro_card.mp4"')

# ─── STEP 2: EXTEND SCENES ───
print("\n[2/8] Extending scenes to target durations...")
scenes_info = [
    ("sc1", f"{WS}/v2_anim_sc1.mp4", 18),
    ("sc2", f"{WS}/v2_anim_sc2.mp4", 15),
    ("sc3", f"{WS}/v2_anim_sc3.mp4", 75),
    ("sc4", f"{WS}/v2_anim_sc4.mp4", 15),
    ("sc5", f"{WS}/v2_anim_sc5.mp4", 18),
]
for name, src, d in scenes_info:
    print(f"  {name}: {d}s")
    extend_video(src, d, f"{TMP}/{name}_vid.mp4")

# ─── STEP 3: AUDIO PER SCENE ───
print("\n[3/8] Building audio per scene...")
BGM_OPEN = f"{WS}/gosok_bgm_opening.mp3"
BGM_SONG = f"{WS}/gosok_bgm_song.mp3"

# SC1: narasi + dialog sc1 + bgm opening
run(f'ffmpeg -y -i "{WS}/gosok_narasi_opening.mp3" -i "{WS}/gosok_dialog_sc1.mp3" '
    f'-filter_complex "[0:a][1:a]concat=n=2:v=0:a=1[vo]" '
    f'-map "[vo]" -c:a aac -b:a 192k "{TMP}/sc1_vo_combined.aac"')
make_audio(f"{TMP}/sc1_vo_combined.aac", BGM_OPEN, 0.15, 18, f"{TMP}/sc1_audio.aac")

# SC2: bgm opening saja (no VO khusus scene 2)
make_audio(None, BGM_OPEN, 0.3, 15, f"{TMP}/sc2_audio.aac")

# SC3: lagu VO + bgm song
make_audio(f"{WS}/gosok_lagu_vo.mp3", BGM_SONG, 0.25, 75, f"{TMP}/sc3_audio.aac")

# SC4: dialog lucu + bgm
make_audio(f"{WS}/gosok_dialog_sc4.mp3", BGM_OPEN, 0.2, 15, f"{TMP}/sc4_audio.aac")

# SC5: dialog ending + bgm lembut
make_audio(f"{WS}/gosok_dialog_ending.mp3", BGM_OPEN, 0.15, 18, f"{TMP}/sc5_audio.aac")

# ─── STEP 4: SUBTITLES + MUX PER SCENE ───
print("\n[4/8] Adding subtitles + muxing scenes...")

subs = {
    "sc1": [
        (0,   4,  "Psst... sudah jam delapan malam!"),
        (4,   8,  "Alifah dan Acha masih asyik main..."),
        (8,  12,  "Ibu: Sudah jam delapan, ayo gosok gigi!"),
        (12, 16,  "Acha: Sebentar Buu~ Masih main Lego!"),
    ],
    "sc2": [
        (0,   5,  "Ibu mengajari cara gosok gigi yang benar"),
        (5,  10,  "Odol cukup sebesar biji jagung saja!"),
        (10, 15,  "Gosok atas, bawah, kiri, dan kanan~"),
    ],
    "sc3": [
        (0,   8,  "🎵 Gosok gigi~ gosok gigi~"),
        (8,  16,  "🎵 Sebelum tidur malam ini~"),
        (16, 24,  "🎵 Gosok gigi~ gosok gigi~"),
        (24, 32,  "🎵 Atas bawah kiri kanan~"),
        (32, 40,  "🎵 Biar gigi putih bersih~"),
        (40, 50,  "🎵 Senyum manis setiap hari~"),
        (50, 60,  "🎵 Alhamdulillah selesai! Gigi bersih!"),
        (60, 75,  "🎵 Gigi bersih, tidur nyenyak~ ✨"),
    ],
    "sc4": [
        (0,   5,  "Acha: Ibu! Lihat giginya putih nggak?"),
        (5,  10,  "Ibu: Putih banget! Cantik sekali~"),
        (10, 15,  "Hahaha! Gigi Kimboy copot! 😹"),
    ],
    "sc5": [
        (0,   5,  "Ibu: Selamat tidur sayang... sudah gosok gigi?"),
        (5,   8,  "Alifah & Acha: Sudaah Buuu~ 😴"),
        (8,  12,  "Kalau belum, gosok gigi dulu ya!"),
        (12, 18,  "💛 Gosok gigi 2x sehari = Senyum indah!"),
    ],
}

for name, _, d in scenes_info:
    vf_parts = []
    for (ts, te, text) in subs.get(name, []):
        # Escape special chars for ffmpeg drawtext
        safe = text.replace("'", "").replace(":", "\\:").replace("~", "").replace("🎵","").replace("✨","").replace("😴","").replace("😹","").replace("💛","").strip()
        if safe:
            vf_parts.append(
                f"drawtext=fontfile={FONT}:text='{safe}':fontcolor=white:fontsize=36:"
                f"borderw=3:bordercolor=black@0.8:"
                f"x=(w-text_w)/2:y=h-80:enable='between(t\\,{ts}\\,{te})'"
            )
    
    vf_str = ",".join(vf_parts) if vf_parts else "null"
    
    run(f'ffmpeg -y -i "{TMP}/{name}_vid.mp4" -i "{TMP}/{name}_audio.aac" '
        f'-vf "{vf_str}" '
        f'-map 0:v -map 1:a '
        f'-c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p '
        f'-c:a copy -t {d} -shortest '
        f'"{TMP}/{name}_final.mp4"')
    print(f"  ✅ {name}: done")

# ─── STEP 5: OUTRO CARD ───
print("\n[5/8] Outro card...")
run(f'ffmpeg -y -f lavfi -i "color=c=0x4CAF50:size=1920x1080:rate=30" '
    f'-vf "drawtext=fontfile={FONT}:text=\'Jangan lupa gosok gigi setiap hari!\':fontcolor=white:fontsize=56:'
    f'borderw=4:bordercolor=0x1B5E20:x=(w-text_w)/2:y=(h-text_h)/2-40,'
    f'drawtext=fontfile={FONT}:text=\'2x sehari - Pagi dan Malam\':fontcolor=yellow:fontsize=48:'
    f'borderw=3:bordercolor=0x1B5E20:x=(w-text_w)/2:y=(h-text_h)/2+40,'
    f'fade=t=in:st=0:d=0.5,fade=t=out:st=4.5:d=0.5" '
    f'-t 5 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -an "{TMP}/outro_card.mp4"')

# Add silent audio to cards
for card in ["intro_card", "outro_card"]:
    d_val = 3 if "intro" in card else 5
    run(f'ffmpeg -y -f lavfi -i "anullsrc=r=44100:cl=stereo" '
        f'-t {d_val} -c:a aac -b:a 192k "{TMP}/{card}_audio.aac"')
    run(f'ffmpeg -y -i "{TMP}/{card}.mp4" -i "{TMP}/{card}_audio.aac" '
        f'-map 0:v -map 1:a -c:v copy -c:a copy -shortest "{TMP}/{card}_muxed.mp4"')

# ─── STEP 6: ADD TRANSITIONS (crossfade) ───
print("\n[6/8] Adding fade transitions between scenes...")
clips = [
    f"{TMP}/intro_card_muxed.mp4",
    f"{TMP}/sc1_final.mp4",
    f"{TMP}/sc2_final.mp4",
    f"{TMP}/sc3_final.mp4",
    f"{TMP}/sc4_final.mp4",
    f"{TMP}/sc5_final.mp4",
    f"{TMP}/outro_card_muxed.mp4",
]

# Re-encode each with matching params + fade in/out
faded = []
for i, clip in enumerate(clips):
    out = f"{TMP}/faded_{i:02d}.mp4"
    d_clip = dur(clip)
    fade_out_start = max(0, d_clip - 0.5)
    
    run(f'ffmpeg -y -i "{clip}" '
        f'-vf "fade=t=in:st=0:d=0.4,fade=t=out:st={fade_out_start:.1f}:d=0.4" '
        f'-af "afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_start:.1f}:d=0.4" '
        f'-c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p '
        f'-c:a aac -b:a 192k -ar 44100 -ac 2 '
        f'"{out}"')
    faded.append(out)
    print(f"  Faded clip {i+1}/{len(clips)}: {d_clip:.1f}s")

# ─── STEP 7: CONCAT ALL ───
print("\n[7/8] Concatenating all clips...")
concat_list = f"{TMP}/final_concat.txt"
with open(concat_list, 'w') as f:
    for clip in faded:
        f.write(f"file '{clip}'\n")

run(f'ffmpeg -y -f concat -safe 0 -i "{concat_list}" '
    f'-c:v libx264 -preset medium -crf 17 '
    f'-c:a aac -b:a 192k -ar 44100 -ac 2 '
    f'-movflags +faststart '
    f'"{OUTPUT}"')

# ─── STEP 8: VERIFY ───
print("\n[8/8] Verifying output...")
if os.path.exists(OUTPUT):
    total_dur = dur(OUTPUT)
    size_mb = os.path.getsize(OUTPUT) / 1024 / 1024
    print(f"\n{'='*50}")
    print(f"✅ GOSOK GIGI YUK! — SELESAI!")
    print(f"   📁 {OUTPUT}")
    print(f"   ⏱️  {total_dur:.1f}s ({total_dur/60:.1f} menit)")
    print(f"   📦 {size_mb:.1f} MB")
    print(f"   📺 1920x1080 Full HD, YouTube Ready")
    print(f"{'='*50}")
else:
    print("❌ Output tidak ditemukan!")
