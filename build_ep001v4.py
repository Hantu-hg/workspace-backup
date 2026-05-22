#!/usr/bin/env python3
"""EP001 v4 — dengan BGM per scene yang sesuai suasana + intro resmi"""
import subprocess, os, json

WORKSPACE = "/home/work/.openclaw/workspace"
AUDIO = f"{WORKSPACE}/audio/EP001v2"
BGM = f"{AUDIO}/bgm_scenes"
CLIPS = f"{WORKSPACE}/scene_clips/EP001v2"
TEMP = f"{WORKSPACE}/tmp_EP001v4"
os.makedirs(TEMP, exist_ok=True)

def run(cmd, silent=False):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0 and not silent:
        print(f"  ❌ ERR: {result.stderr[:200]}")
    return result.returncode == 0

def get_dur(f):
    r = subprocess.run(f'ffprobe -v quiet -print_format json -show_format "{f}"', shell=True, capture_output=True, text=True)
    try: return float(json.loads(r.stdout)['format']['duration'])
    except: return 0

def mix_scene(name, video, vo_audio, bgm_audio, duration, out_video):
    """Mix VO + BGM, extend video, produce final scene"""
    print(f"\n  📹 {name} ({duration}s)")
    vid_out = f"{TEMP}/{name}_vid.mp4"
    mix_out = f"{TEMP}/{name}_mix.aac"
    final   = f"{TEMP}/{name}_final.mp4"

    # Extend/loop video
    run(f'ffmpeg -y -stream_loop -1 -i "{video}" '
        f'-vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2" '
        f'-t {duration} -c:v libx264 -preset fast -crf 20 -an "{vid_out}"')

    # Mix VO (vol 1.0) + scene BGM (vol 0.20) trim ke durasi
    if os.path.exists(vo_audio):
        run(f'ffmpeg -y -i "{vo_audio}" -i "{bgm_audio}" '
            f'-filter_complex "[0:a]volume=1.0,apad=pad_dur={duration}[vo];'
            f'[1:a]volume=0.20,aloop=loop=-1:size=2e+09,atrim=0:{duration}[bgm];'
            f'[vo][bgm]amix=inputs=2:duration=first:normalize=0[out]" '
            f'-map "[out]" -t {duration} -c:a aac -b:a 192k "{mix_out}"')
    else:
        run(f'ffmpeg -y -i "{bgm_audio}" '
            f'-af "aloop=loop=-1:size=2e+09,atrim=0:{duration},afade=t=out:st={duration-0.5}:d=0.5" '
            f'-t {duration} -c:a aac -b:a 192k "{mix_out}"')

    # Mux
    run(f'ffmpeg -y -i "{vid_out}" -i "{mix_out}" '
        f'-map 0:v -map 1:a -c:v copy -c:a copy "{final}"')
    print(f"     ✅ {name} done — {os.path.getsize(final)//1024//1024}MB")
    return final

scenes = [
    ("sc1_hook",    f"{CLIPS}/sc1_video.mp4",   f"{AUDIO}/sc1_hook.mp3",         f"{BGM}/bgm_sc1_hook.mp3",    8),
    ("sc2_intro",   f"{CLIPS}/sc2_video.mp4",   f"{AUDIO}/sc2_alifah_intro.mp3", f"{BGM}/bgm_sc2_dialog.mp3",  30),
    ("sc2b_acha",   f"{CLIPS}/sc2_video.mp4",   f"{AUDIO}/sc2_acha_intro.mp3",   f"{BGM}/bgm_sc2_dialog.mp3",  15),
    ("sc3_apple",   f"{CLIPS}/sc3_video.mp4",   f"{AUDIO}/sc3_apple.mp3",        f"{BGM}/bgm_sc3_explore.mp3", 45),
    ("sc4_flower",  f"{CLIPS}/sc4_video.mp4",   f"{AUDIO}/sc4_flower.mp3",       f"{BGM}/bgm_sc3_explore.mp3", 45),
    ("sc5_song",    f"{CLIPS}/sc5_video.mp4",   f"{AUDIO}/song_red.mp3",         f"{BGM}/bgm_sc5_song.mp3",   120),
    ("sc6_review",  f"{CLIPS}/sc6_video.mp4",   f"{AUDIO}/sc6_review.mp3",       f"{BGM}/bgm_sc6_review.mp3",  60),
    ("sc7_closing", f"{CLIPS}/sc7_video.mp4",   f"{AUDIO}/sc7_closing.mp3",      f"{BGM}/bgm_sc7_closing.mp3", 90),
]

print("🎬 Building EP001v4 — BGM per scene...")
finals = []
for name, vid, vo, bgm, dur in scenes:
    f = mix_scene(name, vid, vo, bgm, dur, f"{TEMP}/{name}_final.mp4")
    finals.append(f)

# Concat semua scene
print("\n🔗 Concat semua scene...")
list_file = f"{TEMP}/concat_list.txt"
with open(list_file, 'w') as f:
    for x in finals:
        f.write(f"file '{x}'\n")

scenes_mp4 = f"{TEMP}/all_scenes.mp4"
run(f'ffmpeg -y -f concat -safe 0 -i "{list_file}" -c copy "{scenes_mp4}"')

# Prepend intro resmi
print("\n🎬 Prepend intro resmi...")
INTRO = f"{WORKSPACE}/INTRO_RESMI_Keluarga_Alba_Ceria.mp4"
final_list = f"{TEMP}/final_list.txt"
with open(final_list, 'w') as f:
    f.write(f"file '{INTRO}'\n")
    f.write(f"file '{scenes_mp4}'\n")

OUTPUT = f"{WORKSPACE}/output_videos/EP001v4_Red_Color_Song.mp4"
run(f'ffmpeg -y -f concat -safe 0 -i "{final_list}" '
    f'-c:v libx264 -preset medium -crf 18 '
    f'-c:a aac -b:a 192k '
    f'-movflags +faststart "{OUTPUT}"')

if os.path.exists(OUTPUT):
    dur = get_dur(OUTPUT)
    size = os.path.getsize(OUTPUT)/1024/1024
    print(f"\n✅ EP001v4 SELESAI!")
    print(f"   ⏱️  {dur/60:.1f} menit ({dur:.0f}s)")
    print(f"   📦 {size:.1f} MB")
    print(f"   📁 {OUTPUT}")
else:
    print("❌ GAGAL!")
