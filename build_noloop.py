#!/usr/bin/env python3
import subprocess, os, json

WS = "/home/work/.openclaw/workspace"
TMP = f"{WS}/tmp_noloop"
OUTPUT = f"{WS}/output_videos/GosokGigiYuk_NOLOOP_v3.mp4"
os.makedirs(TMP, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode != 0: print(f"  ❌ {r.stderr[:150]}")
    return r.returncode == 0

def get_dur(f):
    r = subprocess.run(f'ffprobe -v quiet -print_format json -show_format "{f}"', shell=True, capture_output=True, text=True)
    try: return float(json.loads(r.stdout)['format']['duration'])
    except: return 0

def norm(src, out):
    """Re-encode ke 1920x1080, 30fps, konsisten"""
    run(f'ffmpeg -y -i "{src}" '
        f'-vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black" '
        f'-r 30 -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p -an "{out}"')

BGM_OPEN = f"{WS}/gosok_bgm_opening.mp3"
BGM_SONG = f"{WS}/gosok_bgm_song.mp3"

def mux(vid, bgm, bgm_vol, vo, dur_target, out):
    if vo and os.path.exists(vo):
        run(f'ffmpeg -y -i "{vid}" -i "{vo}" -i "{bgm}" '
            f'-filter_complex "[1:a]volume=1.0,apad=pad_dur={dur_target}[v];'
            f'[2:a]volume={bgm_vol},aloop=loop=-1:size=2e+09,atrim=0:{dur_target}[b];'
            f'[v][b]amix=inputs=2:duration=first:normalize=0[out]" '
            f'-map 0:v -map "[out]" -c:v copy -c:a aac -b:a 192k -ar 44100 -t {dur_target} -shortest "{out}"')
    else:
        run(f'ffmpeg -y -i "{vid}" -i "{bgm}" '
            f'-filter_complex "[1:a]volume={bgm_vol},aloop=loop=-1:size=2e+09,atrim=0:{dur_target}[out]" '
            f'-map 0:v -map "[out]" -c:v copy -c:a aac -b:a 192k -ar 44100 -t {dur_target} -shortest "{out}"')

print("🎬 Building NO-LOOP version v3...")

# ── INTRO CARD ──
print("\n[INTRO] Title card...")
run(f'ffmpeg -y -f lavfi -i "color=c=0x4FC3F7:size=1920x1080:rate=30" '
    f'-i "{BGM_OPEN}" '
    f'-filter_complex "[1:a]volume=0.4,atrim=0:3[a]" '
    f'-map 0:v -map "[a]" '
    f'-vf "drawtext=fontfile={FONT}:text=\'KELUARGA ALBA CERIA\':fontcolor=white:fontsize=56:'
    f'borderw=4:bordercolor=0x0277BD:x=(w-text_w)/2:y=(h-text_h)/2-70,'
    f'drawtext=fontfile={FONT}:text=\'Ayo Gosok Gigi!\':fontcolor=yellow:fontsize=88:'
    f'borderw=5:bordercolor=0xE65100:x=(w-text_w)/2:y=(h-text_h)/2+10,'
    f'fade=t=in:st=0:d=0.5,fade=t=out:st=2.5:d=0.5" '
    f'-t 3 -r 30 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p '
    f'-c:a aac -b:a 192k "{TMP}/00_intro.mp4"')

# ── SCENE 1: Bedroom (sc1a + sc1b = 10s) ──
print("\n[SC1] Bedroom...")
for tag in ["sc1a", "sc1b"]:
    norm(f"{WS}/new_{tag}.mp4", f"{TMP}/{tag}_v.mp4")

# Concat sc1a + sc1b
run(f'echo "file \'{TMP}/sc1a_v.mp4\'\nfile \'{TMP}/sc1b_v.mp4\'" > {TMP}/sc1_list.txt')
run(f'ffmpeg -y -f concat -safe 0 -i {TMP}/sc1_list.txt -c copy "{TMP}/sc1_raw.mp4"')
mux(f"{TMP}/sc1_raw.mp4", BGM_OPEN, 0.15, f"{WS}/gosok_narasi_opening.mp3", 10, f"{TMP}/01_sc1.mp4")

# ── SCENE 2: Bathroom tutorial (sc2a + sc2b = 10s) ──
print("\n[SC2] Bathroom tutorial...")
for tag in ["sc2a", "sc2b"]:
    norm(f"{WS}/new_{tag}.mp4", f"{TMP}/{tag}_v.mp4")

run(f'echo "file \'{TMP}/sc2a_v.mp4\'\nfile \'{TMP}/sc2b_v.mp4\'" > {TMP}/sc2_list.txt')
run(f'ffmpeg -y -f concat -safe 0 -i {TMP}/sc2_list.txt -c copy "{TMP}/sc2_raw.mp4"')
mux(f"{TMP}/sc2_raw.mp4", BGM_OPEN, 0.25, f"{WS}/gosok_dialog_sc1.mp3", 10, f"{TMP}/02_sc2.mp4")

# ── SCENE 3: Lagu (sc3a+b+c+d = 20s) ──
print("\n[SC3] Lagu utama...")
for tag in ["sc3a", "sc3b", "sc3c", "sc3d"]:
    norm(f"{WS}/new_{tag}.mp4", f"{TMP}/{tag}_v.mp4")

with open(f"{TMP}/sc3_list.txt", 'w') as f:
    for t in ["sc3a","sc3b","sc3c","sc3d"]:
        f.write(f"file '{TMP}/{t}_v.mp4'\n")
run(f'ffmpeg -y -f concat -safe 0 -i {TMP}/sc3_list.txt -c copy "{TMP}/sc3_raw.mp4"')
mux(f"{TMP}/sc3_raw.mp4", BGM_SONG, 0.25, f"{WS}/gosok_lagu_vo.mp3", 20, f"{TMP}/03_sc3.mp4")

# ── SCENE 4: Lucu (sc4a + sc4b = 10s) ──
print("\n[SC4] Lucu Kimboy...")
for tag in ["sc4a", "sc4b"]:
    norm(f"{WS}/new_{tag}.mp4", f"{TMP}/{tag}_v.mp4")

run(f'echo "file \'{TMP}/sc4a_v.mp4\'\nfile \'{TMP}/sc4b_v.mp4\'" > {TMP}/sc4_list.txt')
run(f'ffmpeg -y -f concat -safe 0 -i {TMP}/sc4_list.txt -c copy "{TMP}/sc4_raw.mp4"')
mux(f"{TMP}/sc4_raw.mp4", BGM_OPEN, 0.20, f"{WS}/gosok_dialog_sc4.mp3", 10, f"{TMP}/04_sc4.mp4")

# ── SCENE 5: Ending (sc5a + sc5b = 10s) ──
print("\n[SC5] Ending...")
for tag in ["sc5a", "sc5b"]:
    norm(f"{WS}/new_{tag}.mp4", f"{TMP}/{tag}_v.mp4")

run(f'echo "file \'{TMP}/sc5a_v.mp4\'\nfile \'{TMP}/sc5b_v.mp4\'" > {TMP}/sc5_list.txt')
run(f'ffmpeg -y -f concat -safe 0 -i {TMP}/sc5_list.txt -c copy "{TMP}/sc5_raw.mp4"')
mux(f"{TMP}/sc5_raw.mp4", BGM_OPEN, 0.15, f"{WS}/gosok_dialog_ending.mp3", 10, f"{TMP}/05_sc5.mp4")

# ── OUTRO CARD ──
print("\n[OUTRO] Outro card...")
run(f'ffmpeg -y -f lavfi -i "color=c=0x66BB6A:size=1920x1080:rate=30" '
    f'-i "{BGM_OPEN}" '
    f'-filter_complex "[1:a]volume=0.3,atrim=0:5[a]" '
    f'-map 0:v -map "[a]" '
    f'-vf "drawtext=fontfile={FONT}:text=\'Jangan lupa gosok gigi setiap hari!\':fontcolor=white:fontsize=52:'
    f'borderw=4:bordercolor=0x1B5E20:x=(w-text_w)/2:y=(h-text_h)/2-50,'
    f'drawtext=fontfile={FONT}:text=\'2x sehari - Pagi dan Malam!\':fontcolor=yellow:fontsize=46:'
    f'borderw=3:bordercolor=0x1B5E20:x=(w-text_w)/2:y=(h-text_h)/2+40,'
    f'fade=t=in:st=0:d=0.5,fade=t=out:st=4.5:d=0.5" '
    f'-t 5 -r 30 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p '
    f'-c:a aac -b:a 192k "{TMP}/06_outro.mp4"')

# ── FADE ALL + CONCAT ──
print("\n[FINAL] Adding fades + concat...")
clips = [f"{TMP}/0{i}_{n}.mp4" for i,n in enumerate(["intro","sc1","sc2","sc3","sc4","sc5","outro"])]
faded = []
for i, c in enumerate(clips):
    d = get_dur(c)
    fo = max(0, d - 0.4)
    out = f"{TMP}/f{i:02d}.mp4"
    run(f'ffmpeg -y -i "{c}" '
        f'-vf "fade=t=in:st=0:d=0.4,fade=t=out:st={fo:.1f}:d=0.4" '
        f'-af "afade=t=in:st=0:d=0.3,afade=t=out:st={fo:.1f}:d=0.4" '
        f'-c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p '
        f'-c:a aac -b:a 192k -ar 44100 -ac 2 "{out}"')
    faded.append(out)
    print(f"  ✓ Clip {i+1}: {d:.0f}s")

lst = f"{TMP}/final_list.txt"
with open(lst,'w') as f:
    for c in faded: f.write(f"file '{c}'\n")

run(f'ffmpeg -y -f concat -safe 0 -i "{lst}" '
    f'-c:v libx264 -preset medium -crf 17 '
    f'-c:a aac -b:a 192k -ar 44100 -ac 2 '
    f'-movflags +faststart "{OUTPUT}"')

if os.path.exists(OUTPUT):
    d = get_dur(OUTPUT)
    s = os.path.getsize(OUTPUT)/1024/1024
    print(f"\n{'='*55}")
    print(f"✅ GOSOK GIGI YUK! NO-LOOP v3 — SELESAI!")
    print(f"   📁 {OUTPUT}")
    print(f"   ⏱️  {d:.0f}s ({d/60:.1f} menit) — TIDAK ADA LOOP!")
    print(f"   📦 {s:.1f} MB | 📺 1920x1080 HD")
    print(f"{'='*55}")
