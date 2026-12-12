# Synthetic lesson on equal groups

This original six-second clip shows the same number of counters arranged in two ways. It has no audio. The generator uses FFmpeg drawing filters and requires no assets, API key, or model. Run these commands from the repository root.

```sh
demo_dir=$(mktemp -d)
sh examples/make-demo.sh "$demo_dir/counters.mp4"
python3 scripts/watch.py local "$demo_dir/counters.mp4" \
  --no-audio --out "$demo_dir/evidence"
python3 scripts/watch.py detail "$demo_dir/counters.mp4" \
  --start 2.5 --end 3.6 --out "$demo_dir/detail"
cat "$demo_dir/evidence/frames.json"
```

The default run sampled the first frame and detected the cut during validation.

| Approximate time | Inspected visual evidence | Tutor explanation |
| --- | --- | --- |
| 00:00 | Two rows of three yellow squares | Counting three per row gives `3 + 3 = 6`, or two groups of three. |
| 00:03 | Three rows of two blue squares | Counting two per row gives `2 + 2 + 2 = 6`, or three groups of two. The layout changes and the total stays six. |

**Sample learner request** — “Use $youtube-tutor. Explain what changes at 00:03, then give me one original practice question.”

**Original practice** — Twelve counters are arranged in three rows of four. How many rows would you need if you put two counters in every row? A tutor can ask the learner to draw both arrays before explaining that six rows of two still make twelve.

**Coverage** — The visual explanation was checked against JPEGs at 00:00 and 00:03. The detail run extracted frames at 2.5, 3.0, and 3.5 seconds. The equations and practice question are supplementary teaching. No narration was present.
