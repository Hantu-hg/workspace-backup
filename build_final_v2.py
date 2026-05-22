#!/usr/bin/env python3
import subprocess, os, json

WS = "/home/work/.openclaw/workspace"
TMP = f"{WS}/tmp_final_v2"
OUTPUT = f"{WS}/output_videos/GosokGigiYuk_FINAL_v2.mp4"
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

# Scene clips — SC1 SC2 dari lock (karakter bagus), SC3-SC5 dari final baru
SCENES = [
    ("sc1", f"{WS}/lock_anim_sc1.mp4",  18, f"{WS}/gosok_narasi_opening.mp3", f"{WS}/gosok_bgm_opening.mp3", 0.15),
    ("sc2", f"{WS}/lock_anim_sc2.mp4",  15, None,                              f"{WS}/gosok_bgm_opening.mp3", 0.30),
    ("sc3", f"{WS}/final_anim_sc3.mp4", 75, f"{WS}/gosok_lagu_vo.mp3",         f"{WS}/gosok_bgm_song.mp3",   0.25),
    ("sc4", f"{WS}/final_anim_sc4.mp4", 15, f"{WS}/gosok_dialog_sc4.mp3",      f"{WS}/gosok_bgm_opening.mp3",0.20),
    ("sc5", f"{WS}/final_anim_sc5.mp4", 18, f"{WS}/gosok_dialog_ending.mp3",   f"{WS}/gosok_bgm_opening.mp3",0.15),
]

SUBS = {
    "sc1": [(0,5,"Psst... jam 8 malam di rumah keluarga Alba!"),(5,10,"Alifah dan Acha masih asyik main!"),(10,15,"Ibu: Sudah jam 8, ayo gosok gigi sayang~"),(15,18,"Acha: Sebentar Buu~ Masih main!")],
    "sc2": [(0,5,"Ibu mengajarkan cara gosok gigi yang benar"),(5,10,"Odol cukup sebesar biji jagung!"),(10,15,"Atas, bawah, kiri, dan kanan~")],
    "sc3": [(0,8,"Gosok gigi~ gosok gigi~"),(8,16,"Sebelum tidur malam ini~"),(16,24,"Gosok gigi~ gosok gigi~"),(24,32,"Atas bawah kiri kanan~"),(32,50,"Biar gigi putih bersih, senyum manis setiap hari~"),(50,68,"Alhamdulillah selesai! Gigi Acha bersih!"),(68,75,"Gigi bersih, tidur nyenyak!")],
    "sc4": [(0,5,"Acha: Ibu! Lihat giginya, putih nggak?"),(5,10,"Ibu: Putih banget! Cantik sekali~"),(10,15,"Hahaha! Gigi Kimboy copot!")],
    "sc5": [(0,6,"Ibu: Selamat tidur... sudah gosok gigi?"),(6,9,"Alifah & Acha: Sudaah Buuu~ 😴"),(9,14,"Kalau belum, gosok gigi dulu ya!"),(14,18,"Gosok gigi 2x sehari = Senyum indah!")],
}

print("🎬 Building GosokGigiYuk FINAL v2...")

# Step 1: Intro card
print("\n[1] Intro card...")
run(f'ffmpeg -y -f lavfi -i "color=c=0x4FC3F7:size=1920x1080:rate=30" '
    f'-vf "drawtext=fontfile={FONT}:text=\'KELUARGA ALBA CERIA\':fontcolor=white:fontsize=56:borderw=4:bordercolor=0x0277BD:x=(w-text_w)/2:y=(h-text_h)/2-70,drawtext=fontfile={FONT}:text=\'Ayo Gosok Gigi!\':fontcolor=yellow:fontsize=88:borderw=5:bordercolor=0xE65100:x=(w-text_w)/2:y=(h-text_h)/2+10,fade=t=in:st=0:d=0.5,fade=t=out:st=2.5:d=0.5" '
    f'-t 3 -r 30 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p "{TMP}/intro.mp4"')

# Step 2: Build tiap scene
built = []
for name, vid, dur, vo, bgm, bgm_vol in SCENES:
    print(f"\n[2] Building {name} ({dur}s)...")
    
    # Extend video
    run(f'ffmpeg -y -stream_loop -1 -i "{vid}" '
        f'-vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=black,unsharp=3:3:0.5:3:3:0.3" '
        f'-t {dur} -r 30 -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p -an "{TMP}/{name}_v.mp4"')
    
    # Audio mix
    if vo and os.path.exists(vo):
        run(f'ffmpeg -y -i "{vo}" -i "{bgm}" '
            f'-filter_complex "[0:a]volume=1.0,apad=pad_dur={dur}[v];[1:a]volume={bgm_vol},aloop=loop=-1:size=2e+09[b];[v][b]amix=inputs=2:duration=first:normalize=0[out]" '
            f'-map "[out]" -t {dur} -c:a aac -b:a 192k -ar 44100 "{TMP}/{name}_a.aac"')
    else:
        run(f'ffmpeg -y -i "{bgm}" '
            f'-af "aloop=loop=-1:size=2e+09,atrim=0:{dur},volume={bgm_vol}" '
            f'-t {dur} -c:a aac -b:a 192k -ar 44100 "{TMP}/{name}_a.aac"')
    
    # Build subtitle filter
    sub_parts = []
    for ts, te, text in SUBS.get(name, []):
        safe = ''.join(c for c in text if c.isalnum() or c in ' ~!?,.-_')
        if safe.strip():
            sub_parts.append(
                f"drawtext=fontfile={FONT}:text='{safe.strip()}':fontcolor=white:fontsize=38:"
                f"borderw=3:bordercolor=black@0.8:x=(w-text_w)/2:y=h-90:"
                f"enable='between(t\\,{ts}\\,{te})'")
    
    sub_filter = ",".join(sub_parts) if sub_parts else "null"
    out = f"{TMP}/{name}_final.mp4"
    
    run(f'ffmpeg -y -i "{TMP}/{name}_v.mp4" -i "{TMP}/{name}_a.aac" '
        f'-vf "{sub_filter}" '
        f'-map 0:v -map 1:a -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p '
        f'-c:a copy -t {dur} -shortest "{out}"')
    built.append(out)
    print(f"  ✅ {name} done")

# Step 3: Outro
print("\n[3] Outro card...")
run(f'ffmpeg -y -f lavfi -i "color=c=0x66BB6A:size=1920x1080:rate=30" '
    f'-vf "drawtext=fontfile={FONT}:text=\'Jangan lupa gosok gigi setiap hari!\':fontcolor=white:fontsize=52:borderw=4:bordercolor=0x1B5E20:x=(w-text_w)/2:y=(h-text_h)/2-50,drawtext=fontfile={FONT}:text=\'2x sehari - Pagi dan Malam\':fontcolor=yellow:fontsize=46:borderw=3:bordercolor=0x1B5E20:x=(w-text_w)/2:y=(h-text_h)/2+40,fade=t=in:st=0:d=0.5,fade=t=out:st=4.5:d=0.5" '
    f'-t 5 -r 30 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p "{TMP}/outro.mp4"')

# Step 4: Re-encode semua untuk konsistensi + fade
print("\n[4] Fade + normalize all clips...")
all_clips = [f"{TMP}/intro.mp4"] + built + [f"{TMP}/outro.mp4"]
faded = []
for i, c in enumerate(all_clips):
    d = get_dur(c)
    fo_start = max(0, d - 0.4)
    has_audio = subprocess.run(f'ffprobe -v quiet -select_streams a -show_entries stream=codec_type -of csv=p=0 "{c}"',
                               shell=True, capture_output=True, text=True).stdout.strip()
    
    if has_audio:
        af = f"-af \"afade=t=in:st=0:d=0.3,afade=t=out:st={fo_start:.1f}:d=0.4\""
    else:
        # add silent audio
        run(f'ffmpeg -y -i "{c}" -f lavfi -i "anullsrc=r=44100:cl=stereo" '
            f'-map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest "{TMP}/with_audio_{i}.mp4"')
        c = f"{TMP}/with_audio_{i}.mp4"
        af = f"-af \"afade=t=in:st=0:d=0.3,afade=t=out:st={fo_start:.1f}:d=0.4\""
    
    out = f"{TMP}/faded_{i:02d}.mp4"
    run(f'ffmpeg -y -i "{c}" -vf "fade=t=in:st=0:d=0.4,fade=t=out:st={fo_start:.1f}:d=0.4" '
        f'{af} -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -ar 44100 -ac 2 "{out}"')
    faded.append(out)
    print(f"  Clip {i+1}/{len(all_clips)}: {d:.0f}s ✓")

# Step 5: Concat
print("\n[5] Concat final...")
lst = f"{TMP}/concat_list.txt"
with open(lst, 'w') as f:
    for c in faded: f.write(f"file '{c}'\n")

run(f'ffmpeg -y -f concat -safe 0 -i "{lst}" '
    f'-c:v libx264 -preset medium -crf 17 -c:a aac -b:a 192k -ar 44100 -ac 2 '
    f'-movflags +faststart "{OUTPUT}"')

# Verify
if os.path.exists(OUTPUT):
    d = get_dur(OUTPUT)
    s = os.path.getsize(OUTPUT)/1024/1024
    print(f"\n{'='*52}")
    print(f"✅ GOSOK GIGI YUK! FINAL v2 — SELESAI!")
    print(f"   📁 {OUTPUT}")
    print(f"   ⏱️  {d:.0f}s ({d/60:.1f} menit)")
    print(f"   📦 {s:.1f} MB")
    print(f"   📺 1920x1080 HD — YouTube Ready!")
    print(f"{'='*52}")
else:
    print("❌ Output gagal!")
