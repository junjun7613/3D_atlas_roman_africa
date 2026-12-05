#!/bin/sh
# Web copies of the narrated videos for the site (web/video/): ~40 MB each, under GitHub's 50 MB warning.
set -e
cd "$(dirname "$0")/.."
mkdir -p ../web/video
for l in ja en; do
  s=""; [ "$l" = en ] && s=_en
  ffmpeg -v error -y -i out/promo_narrated$s.mp4 -c:v libx264 -preset slow -crf 27 -pix_fmt yuv420p \
    -c:a aac -b:a 128k -movflags +faststart ../web/video/promo_$l.mp4
  ffmpeg -v error -y -ss 4 -i out/promo_narrated$s.mp4 -frames:v 1 -vf scale=1280:-1 -q:v 4 ../web/video/poster_$l.jpg
done
ls -l ../web/video/*.mp4
