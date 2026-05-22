#!/usr/bin/env python3
"""
Alba Sync Builder — Audio menyesuaikan scene (Opsi A)
Setiap scene punya durasi fixed, audio di-trim/pad sesuai durasi scene
"""

import subprocess
import os
import json

WORKSPACE = "/home/work/.openclaw/workspace"

def run(cmd):
    print(f"  ▶ {cmd[:100]}...")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  ❌ {result.stderr[:300]}")
    return result.returncode == 0

def get_duration(filepath):
    """Get duration of audio/video file in seconds"""
    cmd = f'ffprobe -v quiet -print_format json -show_format "{filepath}"'
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    try:
        d = json.loads(result.stdout)
        return float(d['format']['duration'])
    except:
        return 0

def trim_or_pad_audio(input_audio, target_duration, output_audio):
    """Trim audio if too long, pad with silence if too short"""
    audio_dur = get_duration(input_audio)
    
    if audio_dur <= target_duration:
        # Pad dengan silence di akhir
        silence_dur = target_duration - audio_dur
        run(f'ffmpeg -y -i "{input_audio}" -af "apad=pad_dur={silence_dur}" -t {target_duration} -c:a aac -b:a 192k "{output_audio}"')
    else:
        # Trim ke durasi target dengan fade out
        fade_start = target_duration - 0.3
        run(f'ffmpeg -y -i "{input_audio}" -af "afade=t=out:st={fade_start}:d=0.3" -t {target_duration} -c:a aac -b:a 192k "{output_audio}"')

def extend_video(input_video, target_duration, output_video):
    """Loop video ke durasi target"""
    run(f'ffmpeg -y -stream_loop -1 -i "{input_video}" '
        f'-vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2" '
        f'-t {target_duration} -c:v libx264 -preset fast -crf 22 -an "{output_video}"')

def build_episode(episode_id, scenes, intro_path, bgm_path, output_path):
    """
    scenes = [
        {
            'name': 'sc1_hook',
            'video': 'path/to/video.mp4',
            'audio': 'path/to/audio.mp3',  # None jika tidak ada VO
            'duration': 8  # detik
        },
        ...
    ]
    """
    
    tmp_dir = f"{WORKSPACE}/tmp_{episode_id}"
    os.makedirs(tmp_dir, exist_ok=True)
    
    print(f"\n🎬 Building {episode_id}...")
    print(f"   Scenes: {len(scenes)}")
    total_dur = sum(s['duration'] for s in scenes)
    print(f"   Total scene duration: {total_dur}s ({total_dur/60:.1f} min)")
    
    # Step 1: Prepare setiap scene (video + audio sync)
    scene_video_files = []
    scene_audio_files = []
    
    for i, scene in enumerate(scenes):
        name = scene['name']
        dur = scene['duration']
        
        print(f"\n  📹 Scene {i+1}: {name} ({dur}s)")
        
        # Extend/loop video ke durasi target
        video_out = f"{tmp_dir}/{name}_video.mp4"
        if os.path.exists(scene['video']):
            extend_video(scene['video'], dur, video_out)
            scene_video_files.append(video_out)
        else:
            print(f"  ⚠️ Video tidak ada: {scene['video']}")
            continue
        
        # Trim/pad audio ke durasi yang sama persis dengan scene
        audio_out = f"{tmp_dir}/{name}_audio.aac"
        if scene.get('audio') and os.path.exists(scene['audio']):
            trim_or_pad_audio(scene['audio'], dur, audio_out)
        else:
            # Generate silence jika tidak ada VO
            run(f'ffmpeg -y -f lavfi -i anullsrc=r=44100:cl=stereo -t {dur} -c:a aac -b:a 192k "{audio_out}"')
        scene_audio_files.append(audio_out)
    
    # Step 2: Gabung video semua scene
    print(f"\n  🔗 Merging {len(scene_video_files)} scene videos...")
    video_list = f"{tmp_dir}/video_list.txt"
    with open(video_list, 'w') as f:
        for v in scene_video_files:
            f.write(f"file '{v}'\n")
    
    scenes_video = f"{tmp_dir}/scenes_video.mp4"
    run(f'ffmpeg -y -f concat -safe 0 -i "{video_list}" -c:v copy "{scenes_video}"')
    
    # Step 3: Gabung audio semua scene (sudah sync!)
    print(f"  🎵 Merging {len(scene_audio_files)} scene audios...")
    audio_list = f"{tmp_dir}/audio_list.txt"
    with open(audio_list, 'w') as f:
        for a in scene_audio_files:
            f.write(f"file '{a}'\n")
    
    scenes_audio = f"{tmp_dir}/scenes_audio.aac"
    run(f'ffmpeg -y -f concat -safe 0 -i "{audio_list}" -c:a copy "{scenes_audio}"')
    
    # Step 4: Mix scenes_audio + BGM
    print("  🎼 Mixing VO + BGM...")
    mixed_audio = f"{tmp_dir}/mixed_audio.aac"
    if bgm_path and os.path.exists(bgm_path):
        run(f'ffmpeg -y '
            f'-i "{scenes_audio}" '
            f'-i "{bgm_path}" '
            f'-filter_complex "[0:a]volume=1.0[vo];[1:a]volume=0.25,aloop=loop=-1:size=2e+09[bgm];[vo][bgm]amix=inputs=2:duration=first[out]" '
            f'-map "[out]" -c:a aac -b:a 192k "{mixed_audio}"')
    else:
        mixed_audio = scenes_audio
    
    # Step 5: Gabung video + mixed audio
    print("  📦 Muxing video + audio...")
    scenes_muxed = f"{tmp_dir}/scenes_muxed.mp4"
    run(f'ffmpeg -y -i "{scenes_video}" -i "{mixed_audio}" '
        f'-map 0:v -map 1:a -c:v copy -c:a copy "{scenes_muxed}"')
    
    # Step 6: Prepend intro
    print("  🎬 Prepending intro...")
    if intro_path and os.path.exists(intro_path):
        concat_list = f"{tmp_dir}/final_list.txt"
        with open(concat_list, 'w') as f:
            f.write(f"file '{intro_path}'\n")
            f.write(f"file '{scenes_muxed}'\n")
        
        run(f'ffmpeg -y -f concat -safe 0 -i "{concat_list}" '
            f'-c:v libx264 -preset medium -crf 20 '
            f'-c:a aac -b:a 192k '
            f'-movflags +faststart "{output_path}"')
    else:
        run(f'ffmpeg -y -i "{scenes_muxed}" -c copy -movflags +faststart "{output_path}"')
    
    # Verify
    if os.path.exists(output_path):
        dur = get_duration(output_path)
        size = os.path.getsize(output_path) / 1024 / 1024
        print(f"\n✅ SELESAI: {output_path}")
        print(f"   ⏱️  Durasi: {dur/60:.1f} menit ({dur:.0f}s)")
        print(f"   📦 Ukuran: {size:.1f} MB")
        return True
    else:
        print(f"\n❌ GAGAL: {output_path} tidak ditemukan")
        return False


# ============================================================
# EP001 v3 — Red Color Song
# Opsi A: Audio menyesuaikan scene (durasi scene fixed)
# ============================================================

if __name__ == "__main__":
    EP = "EP001v3"
    AUDIO = f"{WORKSPACE}/audio/EP001v2"
    CLIPS = f"{WORKSPACE}/scene_clips/EP001v2"
    
    scenes = [
        {
            'name': 'sc1_hook',
            'video': f"{CLIPS}/sc1_video.mp4",
            'audio': f"{AUDIO}/sc1_hook.mp3",
            'duration': 8
        },
        {
            'name': 'sc2_intro',
            'video': f"{CLIPS}/sc2_video.mp4",
            'audio': f"{AUDIO}/sc2_alifah_intro.mp3",
            'duration': 30
        },
        {
            'name': 'sc2b_acha',
            'video': f"{CLIPS}/sc2_video.mp4",
            'audio': f"{AUDIO}/sc2_acha_intro.mp3",
            'duration': 15
        },
        {
            'name': 'sc3_apple',
            'video': f"{CLIPS}/sc3_video.mp4",
            'audio': f"{AUDIO}/sc3_apple.mp3",
            'duration': 45
        },
        {
            'name': 'sc4_flower',
            'video': f"{CLIPS}/sc4_video.mp4",
            'audio': f"{AUDIO}/sc4_flower.mp3",
            'duration': 45
        },
        {
            'name': 'sc5_song',
            'video': f"{CLIPS}/sc5_video.mp4",
            'audio': f"{AUDIO}/song_red.mp3",
            'duration': 120
        },
        {
            'name': 'sc6_review',
            'video': f"{CLIPS}/sc6_video.mp4",
            'audio': f"{AUDIO}/sc6_review.mp3",
            'duration': 60
        },
        {
            'name': 'sc7_closing',
            'video': f"{CLIPS}/sc7_video.mp4",
            'audio': f"{AUDIO}/sc7_closing.mp3",
            'duration': 90
        },
    ]
    
    build_episode(
        episode_id=EP,
        scenes=scenes,
        intro_path=f"{WORKSPACE}/intro_v4_final.mp4",
        bgm_path=f"{AUDIO}/bgm.mp3",
        output_path=f"{WORKSPACE}/output_videos/{EP}_Red_Color_Song.mp4"
    )
