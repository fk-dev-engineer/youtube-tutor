#!/bin/sh
# Create an original six-second visual lesson on grouping counters.
set -eu

output=${1:?Usage: sh examples/make-demo.sh OUTPUT.mp4}
first="drawbox=x=92:y=44:w=40:h=40:color=gold:t=fill"
first="$first,drawbox=x=140:y=44:w=40:h=40:color=gold:t=fill"
first="$first,drawbox=x=188:y=44:w=40:h=40:color=gold:t=fill"
first="$first,drawbox=x=92:y=108:w=40:h=40:color=gold:t=fill"
first="$first,drawbox=x=140:y=108:w=40:h=40:color=gold:t=fill"
first="$first,drawbox=x=188:y=108:w=40:h=40:color=gold:t=fill"

second="drawbox=x=116:y=24:w=40:h=40:color=0x125BA8:t=fill"
second="$second,drawbox=x=164:y=24:w=40:h=40:color=0x125BA8:t=fill"
second="$second,drawbox=x=116:y=76:w=40:h=40:color=0x125BA8:t=fill"
second="$second,drawbox=x=164:y=76:w=40:h=40:color=0x125BA8:t=fill"
second="$second,drawbox=x=116:y=128:w=40:h=40:color=0x125BA8:t=fill"
second="$second,drawbox=x=164:y=128:w=40:h=40:color=0x125BA8:t=fill"
ffmpeg -nostdin -v error -n \
  -f lavfi -i "color=c=0x17213A:s=320x192:r=10:d=3,$first" \
  -f lavfi -i "color=c=white:s=320x192:r=10:d=3,$second" \
  -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v]" -map '[v]' \
  -c:v mpeg4 -q:v 2 -pix_fmt yuv420p "$output"
