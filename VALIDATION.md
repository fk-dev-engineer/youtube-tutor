# Validation record

The pre-publication review ran on December 12, 2026, on macOS Apple Silicon with FFmpeg and FFprobe 9.1. The release test environment used Python 3.12.16, Google Gen AI SDK 2.34.0, Faster Whisper 1.2.1, NumPy 2.5.5, and CTranslate2 4.9.3.

| Check | Result |
| --- | --- |
| Automated tests with both optional modes installed | **13 passed.** Real FFmpeg covered uniform sampling, scene cuts, interval clipping, JPEG output, and PCM decoding. |
| Automated tests on system Python 3.9.6 without optional packages | **11 passed, 2 skipped.** The cases for NumPy-backed audio handoff and the installed SDK require those optional packages. |
| Real local speech recognition | With the public Whisper `tiny.en` model stored locally and Hugging Face offline mode enabled, the regular `local` command generated JPEG evidence and two timestamped English segments from a short speech fixture. The segment times were ordered within the media duration, and a spot check matched spoken words. The fixture and outputs stay outside the repository. [Test model](https://huggingface.co/Systran/faster-whisper-tiny.en) · [Speech fixture source](https://github.com/ggml-org/whisper.cpp/blob/master/samples/jfk.wav) |
| Simulated Gemini requests | Stand-ins tested consent, canonical URLs, and error redaction. The installed SDK serialized the request and parsed a response over in-memory HTTP. Live Gemini calls, model access, and provider coverage remain unverified. |
| Timestamp tutoring example | Visually checked JPEGs at 00:00 and 00:03. Detail extraction returned samples at 2.5, 3.0, and 3.5 seconds. |
| Codex skill validation and discovery | The skill frontmatter validator passed. Codex CLI 0.177.3 returned a sandbox permission error during startup before returning a skill list for the isolated project. Automatic discovery and invocation remain unverified. |
| Obsidian note workflow | Wrote and read back an original Markdown lesson note in a scratch vault. An unrelated note retained its checksum. The check exercised the agent's file-writing workflow. Obsidian desktop rendering and synchronization remain unverified. [Obsidian file storage](https://obsidian.md/help/data-storage) |
| Python dependency advisories | PyPA `pip-audit` 2.10.1 found **zero known advisories** on the scan date. It checked 45 packages with zero skips in each of two environments, the existing installation and a fresh resolution of `requirements.txt`. The fresh environment also passed `pip check`. [PyPA pip-audit](https://github.com/pypa/pip-audit) |
| Git and publication contents | Reviewed reachable commits and the local draft history for credentials, private paths, personal contact information, and copied media or transcripts. Checked ignore rules against common private paths. The installed source files matched their pre-edit checksums. |

## Reproduce the core checks

```sh
python3 -B -m unittest discover -s tests -v
.venv/bin/python -m pip check
```

To repeat the advisory scan, install `pip-audit` in a separate environment and run the following command with the path to the release environment's `site-packages`. The scan covers the installed Python package versions at the time it runs. FFmpeg and native libraries bundled inside wheels are outside that advisory scan's coverage.

```sh
pip-audit --vulnerability-service pypi --path /path/to/release/site-packages
```

For real inference, provision Faster Whisper, NumPy, and the local model first. Then use a short recording you have permission to process and a fresh private output directory. Check `manifest.json` for `transcript_status` and review the resulting timestamps and text against the recording.

```sh
HF_HUB_OFFLINE=1 .venv/bin/python scripts/watch.py local /path/to/authorized-video.mp4 \
  --whisper-model /path/to/tiny.en --out /path/to/private/evidence
```

## Source audit

- Rejected non-finite sampling values and invalid detail ranges before creating output. Added a readable error for media without a usable duration.
- Restricted FFprobe and FFmpeg input protocols to files. FFmpeg still has the caller's filesystem permissions, so use trusted, self-contained media.
- Real inference exposed a Faster Whisper/PyAV incompatibility. The release now hands FFmpeg-decoded mono 16 kHz PCM samples directly to Faster Whisper as a NumPy array.
- Kept shell-free subprocess calls, explicit Gemini consent, canonical URL construction, sanitized provider errors, and fresh output directories. The evidence directory is owner-only on POSIX.
- The review covered this macOS setup. Transcription accuracy across different speakers and media formats, video comprehension, and performance remain unmeasured. The validation used no paid API calls.
