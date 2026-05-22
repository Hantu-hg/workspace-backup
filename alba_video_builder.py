#!/usr/bin/env python3
"""
Alba Video Builder — Auto merge scenes + audio jadi 1 video lengkap
Usage: python3 alba_video_builder.py --episode EP001
"""

import subprocess
import os
import json
import argparse
import glob
from pathlib import Path

WORKSPACE = "/home/work/.openclaw/workspace"
OUTPUT_DIR = f"{WORKSPACE}/output_videos"
SCENES_DIR = f"{WORKSPACE}/scene_clips"
AUDIO_DIR = f"{WORKSPACE}/audio"

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(SCENES_DIR, exist_ok=True)

def run(cmd, check=True):
    print(f"  ▶ {cmd[:80]}...")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"  ❌ Error: {result.stderr[:200]}")
    return result

def merge_video_clips(clip_files, output_path, bgm_path=None, voiceover_path=None):
    """Gabungkan semua clip jadi 1 video + mix audio"""
    
    print(f"\n🎬 Merging {len(clip_files)} clips...")
    
    # Step 1: Buat file list untuk concat
    list_file = f"{SCENES_DIR}/concat_list.txt"
    with open(list_file, 'w') as f:
        for clip in clip_files:
            f.write(f"file '{clip}'\n")
    
    # Step 2: Concat semua video clip
    merged_video = f"{SCENES_DIR}/merged_raw.mp4"
    run(f"ffmpeg -y -f concat -safe 0 -i '{list_file}' -c:v libx264 -preset fast -crf 22 -c:a aac -b:a 128k '{merged_video}'")
    
    if not os.path.exists(merged_video):
        print("❌ Merge gagal!")
        return False
    
    # Step 3: Pad/trim ke tepat 7 menit (420 detik)
    padded_video = f"{SCENES_DIR}/merged_padded.mp4"
    run(f"ffmpeg -y -i '{merged_video}' -t 420 -c:v libx264 -preset fast -crf 22 -c:a aac -b:a 128k '{padded_video}'")
    
    # Step 4: Mix audio (BGM + voiceover) jika ada
    if bgm_path and voiceover_path and os.path.exists(bgm_path) and os.path.exists(voiceover_path):
        print("🎵 Mixing audio...")
        mixed_audio = f"{SCENES_DIR}/mixed_audio.aac"
        # BGM 35% volume, voiceover 100%
        run(f"ffmpeg -y -i '{voiceover_path}' -i '{bgm_path}' -filter_complex '[0:a]volume=1.0[vo];[1:a]volume=0.35[bgm];[vo][bgm]amix=inputs=2:duration=longest[out]' -map '[out]' -c:a aac -b:a 192k '{mixed_audio}'")
        
        # Replace audio di video
        final = f"{SCENES_DIR}/with_audio.mp4"
        run(f"ffmpeg -y -i '{padded_video}' -i '{mixed_audio}' -c:v copy -c:a aac -map 0:v -map 1:a -shortest '{final}'")
        padded_video = final
    
    elif bgm_path and os.path.exists(bgm_path):
        print("🎵 Adding BGM only...")
        final = f"{SCENES_DIR}/with_bgm.mp4"
        run(f"ffmpeg -y -i '{padded_video}' -i '{bgm_path}' -filter_complex '[1:a]volume=0.35[bgm];[0:a][bgm]amix=inputs=2:duration=first[out]' -map 0:v -map '[out]' -c:v copy -c:a aac -b:a 192k '{final}'")
        padded_video = final

    # Step 5: Final encode ke 1080p YouTube ready
    print("📦 Final encoding untuk YouTube...")
    run(f"ffmpeg -y -i '{padded_video}' -vf 'scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2' -c:v libx264 -preset medium -crf 20 -c:a aac -b:a 192k -movflags +faststart '{output_path}'")
    
    if os.path.exists(output_path):
        size_mb = os.path.getsize(output_path) / (1024*1024)
        print(f"\n✅ Video selesai: {output_path}")
        print(f"   📦 Ukuran: {size_mb:.1f} MB")
        return True
    return False


def extend_clip_to_duration(input_clip, target_duration, output_clip):
    """Loop/extend clip ke durasi target"""
    run(f"ffmpeg -y -stream_loop -1 -i '{input_clip}' -t {target_duration} -c:v libx264 -preset fast -crf 22 -c:a aac '{output_clip}'")


def image_to_video(image_path, duration, output_path, zoom=True):
    """Convert gambar jadi video clip dengan Ken Burns effect"""
    if zoom:
        # Ken Burns zoom in effect
        run(f"ffmpeg -y -loop 1 -i '{image_path}' -vf \"scale=2*iw:-1,zoompan=z='min(zoom+0.0015,1.5)':d={int(duration*25)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',scale=1920:1080\" -t {duration} -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p '{output_path}'")
    else:
        run(f"ffmpeg -y -loop 1 -i '{image_path}' -vf 'scale=1920:1080' -t {duration} -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p '{output_path}'")


def add_fade_transitions(clip_files, fade_duration=0.5):
    """Tambah fade in/out di setiap clip"""
    faded_clips = []
    for i, clip in enumerate(clip_files):
        out = clip.replace('.mp4', '_faded.mp4')
        run(f"ffmpeg -y -i '{clip}' -vf 'fade=t=in:st=0:d={fade_duration},fade=t=out:st=0:d={fade_duration}' -c:v libx264 -preset fast -crf 22 -c:a copy '{out}'")
        faded_clips.append(out if os.path.exists(out) else clip)
    return faded_clips


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Alba Video Builder')
    parser.add_argument('--episode', default='EP001', help='Episode ID')
    parser.add_argument('--clips-dir', help='Directory berisi video clips')
    parser.add_argument('--bgm', help='Path background music file')
    parser.add_argument('--voiceover', help='Path voiceover file')
    parser.add_argument('--output', help='Output video path')
    args = parser.parse_args()

    episode = args.episode
    clips_dir = args.clips_dir or f"{SCENES_DIR}/{episode}"
    bgm = args.bgm or f"{AUDIO_DIR}/bgm_loop.mp3"
    voiceover = args.voiceover or f"{AUDIO_DIR}/{episode.lower()}_voiceover.mp3"
    output = args.output or f"{OUTPUT_DIR}/{episode}_final.mp4"

    print(f"\n🎬 Alba Video Builder")
    print(f"📺 Episode: {episode}")
    print(f"📁 Clips: {clips_dir}")
    print(f"🎵 BGM: {bgm}")
    print(f"🎙️ VO: {voiceover}")
    print(f"💾 Output: {output}\n")

    # Cari semua clip di folder episode
    clip_files = sorted(glob.glob(f"{clips_dir}/*.mp4"))
    
    if not clip_files:
        print(f"❌ Tidak ada clip di {clips_dir}")
        print("💡 Jalankan generate_scenes.py dulu untuk generate clip per scene")
        exit(1)

    print(f"✅ Ditemukan {len(clip_files)} clips:")
    for c in clip_files:
        print(f"   - {os.path.basename(c)}")

    # Merge semua
    success = merge_video_clips(
        clip_files,
        output,
        bgm_path=bgm if os.path.exists(bgm) else None,
        voiceover_path=voiceover if os.path.exists(voiceover) else None
    )

    if success:
        print(f"\n🎉 SELESAI! Video siap upload:")
        print(f"   📺 {output}")
    else:
        print("\n❌ Build gagal. Cek error di atas.")
