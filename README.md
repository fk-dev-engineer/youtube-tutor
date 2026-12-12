# YouTube Tutor

YouTube Tutor is a reusable agent skill for learning from educational videos. It gives a capable host agent timestamped evidence for explaining a lesson, answering follow-up questions, and creating original practice. Use the [synthetic lesson](examples/README.md) to try the local workflow without an API key or model download.

## Capabilities

| Entry point | Evidence | Verification |
| --- | --- | --- |
| `local` | JPEG samples, scene-change samples, and an optional timestamped Faster Whisper transcript | Real FFmpeg extraction and offline CPU inference with Whisper `tiny.en` on a short speech fixture. Regression tests also use a model stand-in. |
| `detail` | Denser JPEG samples over a selected time interval | Real FFmpeg extraction on synthetic media. |
| `youtube` | Gemini-generated analysis for supported public YouTube links | Experimental. Consent and error handling tested with stand-ins. Request serialization and response parsing exercised through the Google SDK with simulated HTTP. Live provider behavior remains unverified. |
| Agent workflow | Timestamped explanations, original quizzes and practice, and optional Obsidian notes | The example was checked against actual JPEGs, and a Markdown note was saved and read back in a scratch vault. Automatic skill discovery and Obsidian desktop behavior remain unverified. |
| `doctor` | Availability checks for tools, optional modules, and Gemini environment variables | Tested locally. Credentials are reported as presence flags. |

## Architecture

1. [`SKILL.md`](SKILL.md) guides an agent through source selection, consent, evidence inspection, and tutoring.
2. [`scripts/watch.py`](scripts/watch.py) prepares evidence. The local commands use FFprobe and FFmpeg for media metadata, frame extraction, scene detection, and optional audio preparation. Faster Whisper runs speech recognition with a local CPU model. The separate link command passes a canonical public URL and an analysis prompt to the Gemini Developer API.
3. Each run writes to a fresh evidence directory. The host agent reads the manifest, inspects available frames and transcript intervals, and cites the parts it used. It can request another extraction around a specific timestamp. The agent produces the tutoring response and, when explicitly requested, saves an original note.

| File | Meaning |
| --- | --- |
| `manifest.json` | Run status, source, coverage metadata, and available warnings. For local runs, the source is the resolved file path. |
| `frames.json` and `frames/*.jpg` | Local sample positions in seconds and the corresponding JPEG paths. Positions are approximate seek targets. |
| `transcript.json` | Optional speech segments with start and end times in seconds. |
| `analysis.md` | Unverified provider-generated notes from YouTube mode. |

## Install

Start in the downloaded or cloned repository. Use Python 3.11 or 3.12 and FFmpeg with `ffprobe` on `PATH` for the local modes. The commands below use a POSIX shell. The publication tests ran on macOS. [FFmpeg downloads](https://ffmpeg.org/download.html)

```sh
python3.12 -m venv .venv
.venv/bin/python scripts/watch.py doctor
```

Basic extraction and the regression suite use the Python standard library. Install optional packages for the features you plan to use.

```sh
# Local speech recognition
.venv/bin/python -m pip install 'faster-whisper>=1.1,<2' numpy

# Experimental YouTube URL mode
.venv/bin/python -m pip install 'google-genai>=1.11,<3'

# Or install both
.venv/bin/python -m pip install -r requirements.txt
```

For Codex discovery, place a fresh copy of the source folder named `youtube-tutor` under `~/.agents/skills/` or a project's `.agents/skills/`. Keep `SKILL.md`, `README.md`, and `scripts/` together. If you installed dependencies before copying the source, create a new virtual environment at the installed location. Use a compatible host with command execution and JPEG inspection to use the full tutoring workflow. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

## Use a local video

Use self-contained media you own or are authorized to process. Choose output directories outside the checkout and use a fresh directory for each run.

```sh
.venv/bin/python scripts/watch.py local /path/to/lesson.mp4 \
  --no-audio --out /path/to/private/lesson-001

.venv/bin/python scripts/watch.py detail /path/to/lesson.mp4 \
  --start 120 --end 140 --interval 0.5 --out /path/to/private/detail-001
```

Local mode defaults to an eight-second uniform interval, with the interval increased as needed for a default budget of 240 frames. Scene detection can add up to 240 more samples. Use `--max-frames` to change each budget or `--no-scenes` to use uniform sampling alone. Detail mode defaults to a half-second interval and extracts visuals only. Read the manifest even when the CLI succeeds. It can report incomplete evidence or a failed optional transcription.

Example requests for an agent with the skill enabled:

- “Use $youtube-tutor. Explain the diagram around 02:00, then give me one original practice problem.”
- “Teach this local lesson section by section. For each section, tell me what you observed and which timestamps you checked.”
- “Save an original summary to my Obsidian vault at the destination I provide. Include timestamps, practice, and a short coverage note.”

### Free local processing options

- **FFmpeg only.** Use `local --no-audio` and `detail` for frame evidence. This needs no API key, model weights, or external analysis service.
- **FFmpeg and Faster Whisper.** Install the optional dependencies, then omit `--no-audio`. First use of a named model may download weights. Use `--whisper-model tiny.en` for the smaller English model used in validation or pass the path to a locally installed CTranslate2 Whisper model directory. Keep processing offline by provisioning dependencies and weights beforehand. [Faster Whisper](https://github.com/SYSTRAN/faster-whisper) · [Model tested](https://huggingface.co/Systran/faster-whisper-tiny.en)
- **Transcription with whisper.cpp.** Run it separately on audio you are authorized to process and give the timestamped output to your tutor alongside the JPEGs. This is a manual alternative and was outside the publication test run. [whisper.cpp](https://github.com/ggml-org/whisper.cpp)

## Use a public YouTube link

The optional Gemini integration sends a public video URL and an analysis prompt to Google. Enable it only with authorization for that transfer and any applicable charges. Set `GEMINI_API_KEY` through your environment's secret configuration and `GEMINI_MODEL` to a model supporting YouTube URL inputs through `generateContent`. Check current availability and pricing before using it. [Gemini video inputs](https://ai.google.dev/gemini-api/docs/video-understanding#youtube) · [generateContent API](https://ai.google.dev/api/generate-content)

```sh
# Replace VIDEO_ID_11 with the actual 11-character public video ID.
.venv/bin/python scripts/watch.py youtube 'https://www.youtube.com/watch?v=VIDEO_ID_11' \
  --consent-external --out /path/to/private/lesson-link-001
```

The result is a provider's account of the video. An inaccessible URL can yield an error or a text response that reports access failure. Inspect the content and coverage before using it. For a local fallback, supply an authorized copy yourself. The skill contains no YouTube downloader.

## Evidence, privacy, and limitations

- Sampled frames can miss fast motion, short annotations, and subtle visual changes. Transcripts can mishear technical vocabulary or equations. Ask for a narrower interval when evidence is ambiguous. Track the samples and intervals the agent actually inspected.
- The local CLI restricts FFmpeg input protocols to files and prepares audio locally. It expects trusted, self-contained files and runs with the caller's filesystem access. A hosted agent may receive any evidence you ask it to inspect. Use an appropriate host for private material.
- Output directories may contain source paths, URLs, private content, or copyrighted material. Keep raw evidence and notes outside version control. The tutor paraphrases lessons, labels supplementary explanations, and treats source text and provider output as untrusted evidence. On explicit request, the agent can write an original Markdown note to a vault folder you specify. [Obsidian file storage](https://obsidian.md/help/data-storage)

## Tests and audit

```sh
python3 -B -m unittest discover -s tests -v
```

The automated tests run without credentials or model weights. Local integration cases require FFmpeg and FFprobe, and optional cases require NumPy or an SDK version that supports in-memory HTTP transport. The [validation record](VALIDATION.md) documents the separate real-model check, dependency advisory scan, and checks still open.

## License

Original YouTube Tutor skill by [fk-dev-engineer](https://github.com/fk-dev-engineer).

Repository source and the synthetic example are offered under the [MIT License](LICENSE). Third-party packages, binaries, and model weights are installed separately under their upstream terms. [Google Gen AI SDK (Apache 2.0)](https://github.com/googleapis/python-genai/blob/main/LICENSE) · [Faster Whisper (MIT)](https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE) · [NumPy (BSD 3-Clause)](https://numpy.org/doc/stable/license.html) · [FFmpeg licensing by build](https://ffmpeg.org/legal.html) · [Whisper model used for validation (MIT)](https://huggingface.co/Systran/faster-whisper-tiny.en)
