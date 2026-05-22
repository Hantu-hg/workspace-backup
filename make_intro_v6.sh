#!/bin/bash
set -e
WORKSPACE="/home/work/.openclaw/workspace"
INPUT="$WORKSPACE/intro_v6_fullpose.png"
OUTPUT="$WORKSPACE/intro_v6_video.mp4"
TEMP="$WORKSPACE/tmp_intro_v6"
mkdir -p "$TEMP"

echo "=== Step 1: Buat video base dengan zoom bounce effect ==="
# 7 detik, 30fps = 210 frame
# Efek: fade in (0-0.5s), zoom in slight (100%->110%), bounce karakter
ffmpeg -y -loop 1 -i "$INPUT" \
  -vf "
    scale=1920:1080:force_original_aspect_ratio=decrease,
    pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#FFD700,
    zoompan=z='if(lte(on,15),1.0+on*0.003,1.0+15*0.003)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=210:s=1920x1080:fps=30,
    fade=t=in:st=0:d=0.5
  " \
  -t 7 -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p \
  -r 30 "$TEMP/base_video.mp4"

echo "=== Done base video ==="
echo "Base video: $TEMP/base_video.mp4"
