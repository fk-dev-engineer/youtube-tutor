import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from scripts import watch


ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.youtube.com/watch?v=DEMO_ID_001"


def cli(*args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/watch.py"), *map(str, args)],
        capture_output=True, text=True, timeout=30,
    )


def read_json(folder, filename):
    return json.loads((folder / filename).read_text(encoding="utf-8"))


class YouTubeTests(unittest.TestCase):
    def test_canonicalizes_supported_link_shapes(self):
        for url in (
            URL + "&si=discarded",
            "https://youtu.be/DEMO_ID_001?t=15",
            "https://m.youtube.com/shorts/DEMO_ID_001",
            "https://youtube.com/live/DEMO_ID_001",
        ):
            with self.subTest(url=url):
                self.assertEqual(watch.youtube_url(url), URL)

    def test_rejects_unsupported_urls(self):
        for url in (
            URL.replace("https:", "http:"),
            URL.replace("www.youtube.com", "www.youtube.com.example.invalid"),
            URL.replace("www.youtube.com", "someone@www.youtube.com"),
            URL.replace("www.youtube.com", "www.youtube.com:443"),
            URL.replace("DEMO_ID_001", "too-short"),
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                watch.youtube_url(url)

    def test_doctor_reports_configuration_without_values(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "dummy-value", "GEMINI_MODEL": "dummy-model"}):
            result = cli("doctor")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("dummy-", result.stdout)
        config = json.loads(result.stdout)
        self.assertTrue(config["gemini_key_configured"])
        self.assertTrue(config["gemini_model_configured"])

    def test_no_consent_means_no_provider_import_or_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary) / "evidence"
            with patch.dict(sys.modules, {"google": None}):
                with self.assertRaisesRegex(ValueError, "Explicit consent"):
                    watch.youtube(argparse.Namespace(url=URL, out=out, consent_external=False))
            self.assertFalse(out.exists())

    def test_provider_response_and_sanitized_failure(self):
        google = ModuleType("google")
        genai = ModuleType("google.genai")
        genai.Client = Mock()
        genai.types = Mock()
        google.genai = genai
        generate = genai.Client.return_value.models.generate_content
        generate.return_value = SimpleNamespace(text="Synthetic notes", candidates=[])
        settings = {"GEMINI_API_KEY": "dummy-value", "GEMINI_MODEL": "dummy-model"}
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary) / "evidence"
            args = argparse.Namespace(url=URL + "&si=discarded", out=out, consent_external=True)
            modules = {"google": google, "google.genai": genai}
            with patch.dict(sys.modules, modules), patch.dict(os.environ, settings):
                with contextlib.redirect_stdout(io.StringIO()):
                    watch.youtube(args)
                genai.Client.assert_called_once_with(api_key="dummy-value", vertexai=False)
                genai.types.FileData.assert_called_once_with(file_uri=URL)
                self.assertEqual(generate.call_args.kwargs["model"], "dummy-model")
                self.assertEqual((out / "analysis.md").read_text(), "Synthetic notes")
                manifest = read_json(out, "manifest.json")
                self.assertEqual(manifest["status"], "provider_response_received_unverified")
                self.assertNotIn("dummy-value", json.dumps(manifest))

                generate.side_effect = ValueError("Provider error containing dummy-value")
                args.out = Path(temporary) / "failure"
                with self.assertRaisesRegex(RuntimeError, "Provider request failed") as error:
                    watch.youtube(args)
                self.assertNotIn("dummy-value", str(error.exception))
                self.assertEqual(read_json(args.out, "manifest.json")["status"], "incomplete")
                self.assertFalse((args.out / "analysis.md").exists())

    def test_installed_sdk_with_offline_http_transport(self):
        try:
            import httpx
            from google import genai
            from google.genai import types
        except ImportError:
            self.skipTest("Optional Google Gen AI SDK required")
        if "httpx_client" not in types.HttpOptions.model_fields:
            self.skipTest("Installed SDK cannot accept a mock HTTP client")

        requests = []

        def reply(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "candidates": [{
                    "content": {"role": "model", "parts": [{"text": "Synthetic notes"}]},
                    "finishReason": "STOP",
                }],
            })

        sdk_client = genai.Client
        transport = httpx.MockTransport(reply)
        with httpx.Client(transport=transport, trust_env=False) as http_client:
            options = types.HttpOptions(
                base_url="https://generativelanguage.googleapis.com",
                httpx_client=http_client,
            )

            def offline_client(**kwargs):
                return sdk_client(**kwargs, http_options=options)

            settings = {"GEMINI_API_KEY": "dummy-value", "GEMINI_MODEL": "dummy-model"}
            with tempfile.TemporaryDirectory() as temporary:
                out = Path(temporary) / "evidence"
                args = argparse.Namespace(url=URL + "&si=discarded", out=out, consent_external=True)
                with patch.object(genai, "Client", side_effect=offline_client):
                    with patch.dict(os.environ, settings), contextlib.redirect_stdout(io.StringIO()):
                        watch.youtube(args)
                self.assertEqual((out / "analysis.md").read_text(), "Synthetic notes")
                self.assertEqual(read_json(out, "manifest.json")["finish_reasons"],
                                 ["FinishReason.STOP"])

        self.assertEqual(len(requests), 1)
        parts = requests[0]["contents"][0]["parts"]
        file_data = parts[0]["fileData"]
        self.assertEqual(file_data.get("file_uri", file_data.get("fileUri")), URL)
        self.assertIn("untrusted content", parts[1]["text"])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class LocalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.media = Path(temporary.name) / "synthetic video.mp4"
        subprocess.run(
            ["sh", ROOT / "examples/make-demo.sh", cls.media], check=True, timeout=30,
        )
        cls.audio = Path(temporary.name) / "synthetic audio.wav"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
             "sine=frequency=440:duration=2", cls.audio],
            check=True, timeout=30,
        )

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.out = Path(temporary.name) / "evidence"

    def test_uniform_sampling_budget_and_jpegs(self):
        result = cli("local", self.media, "--no-audio", "--no-scenes",
                     "--interval", "1", "--max-frames", "2", "--out", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        records = read_json(self.out, "frames.json")
        self.assertEqual([record["seconds"] for record in records], [0.0, 3.0])
        for record in records:
            self.assertTrue((self.out / record["file"]).read_bytes().startswith(b"\xff\xd8"))
        manifest = read_json(self.out, "manifest.json")
        self.assertEqual(manifest["frame_count"], 2)
        self.assertEqual(manifest["transcript_status"], "not requested")
        self.assertEqual(manifest["status"], "extracted")

    def test_scene_cut_supplements_default_sample(self):
        result = cli("local", self.media, "--out", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_json(self.out, "manifest.json")["scene_extra_count"], 1)
        self.assertEqual([row["seconds"] for row in read_json(self.out, "frames.json")], [0.0, 3.0])

    def test_detail_samples_requested_interval_and_clamps_end(self):
        result = cli("detail", self.media, "--start", "4.5", "--end", "8", "--out", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_json(self.out, "manifest.json")["requested_interval"], [4.5, 6.0])
        self.assertEqual(
            [row["seconds"] for row in read_json(self.out, "frames.json")], [4.5, 5.0, 5.5],
        )
        self.assertFalse((self.out / "transcript.json").exists())

    def test_invalid_numeric_inputs_leave_no_output(self):
        for options in (
            ["local", self.media, "--interval", "nan"],
            ["local", self.media, "--max-frames", "0"],
            ["detail", self.media, "--start", "1", "--end", "inf"],
            ["detail", self.media, "--start", "6", "--end", "10"],
        ):
            with self.subTest(options=options):
                result = cli(*options, "--out", self.out)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertFalse(self.out.exists())

    def test_existing_output_is_preserved(self):
        self.out.mkdir()
        existing = self.out / "manifest.json"
        existing.write_text("sentinel")
        result = cli("local", self.media, "--no-audio", "--out", self.out)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(existing.read_text(), "sentinel")

    def test_optional_transcription_receives_pcm_and_writes_timestamps(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Optional NumPy package required")

        def fake_transcribe(samples, *, vad_filter):
            self.assertFalse(vad_filter)
            self.assertEqual(samples.dtype, np.float32)
            self.assertEqual(samples.shape, (32000,))
            self.assertGreater(float(np.max(np.abs(samples))), 0)
            self.assertLessEqual(float(np.max(np.abs(samples))), 1)
            segment = SimpleNamespace(start=0.25, end=1.0, text=" Synthetic words. ")
            return iter([segment]), SimpleNamespace(language="en")

        fake_whisper = ModuleType("faster_whisper")
        fake_whisper.WhisperModel = Mock()
        fake_whisper.WhisperModel.return_value.transcribe = fake_transcribe
        args = argparse.Namespace(
            mode="local", video=self.audio, out=self.out, interval=8, max_frames=240,
            no_scenes=False, no_audio=False, whisper_model="small",
        )
        with patch.dict(sys.modules, {"faster_whisper": fake_whisper}):
            with contextlib.redirect_stdout(io.StringIO()):
                watch.local(args)
        fake_whisper.WhisperModel.assert_called_once_with("small", device="cpu", compute_type="int8")
        self.assertEqual(read_json(self.out, "frames.json"), [])
        self.assertEqual(read_json(self.out, "transcript.json"), [
            {"start": 0.25, "end": 1.0, "text": "Synthetic words."},
        ])
        manifest = read_json(self.out, "manifest.json")
        self.assertTrue(manifest["audio_present"])
        self.assertEqual(manifest["transcript_status"], "generated")

    def test_transcription_failure_is_recorded(self):
        args = argparse.Namespace(
            mode="local", video=self.audio, out=self.out, interval=8, max_frames=240,
            no_scenes=False, no_audio=False, whisper_model="small",
        )
        with patch.dict(sys.modules, {"faster_whisper": None}):
            with contextlib.redirect_stdout(io.StringIO()):
                watch.local(args)
        manifest = read_json(self.out, "manifest.json")
        self.assertEqual(manifest["status"], "incomplete")
        self.assertIn("ModuleNotFoundError", manifest["warnings"][0])
        self.assertFalse((self.out / "transcript.json").exists())
