#!/usr/bin/env python3
"""Capture the deterministic film timeline in Chromium and mux a mastered voice track."""

import argparse
import base64
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
from threading import Thread
from urllib.request import urlretrieve
import wave
from array import array

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parent
FPS = 30
SAMPLE_RATE = 24000
WIDTH, HEIGHT = 1920, 1080
VOICE = "en_US-lessac-medium.onnx"
VOICE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/"
KEYFRAMES = {
    "01-tablet-break.png": ("reveal", 13.4),
    "02-pilot-survival.png": ("rounds", 13.5),
    "03-checker-validity.png": ("proof", 6.7),
}
PREVIEWS = {**KEYFRAMES, **{
    "hook.png": ("hook", 5.5),
    "sample.png": ("reveal", 5.8),
    "devices.png": ("devices", 8.3),
    "measure.png": ("measure", 9.5),
    "curve.png": ("curve", 7.2),
    "end.png": ("end", 3.7),
}}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


@contextmanager
def local_server():
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=ROOT)) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/?t=0"
        finally:
            server.shutdown()
            worker.join()


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def ffmpeg(*args, **kwargs):
    return run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args, **kwargs)


def piper_synthesizer():
    try:
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError:
        return None
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "margin-demo"
    model = Path(os.environ.get("PIPER_MODEL", cache / VOICE))
    if "PIPER_MODEL" not in os.environ:
        cache.mkdir(parents=True, exist_ok=True)
        for name in (VOICE, VOICE + ".json"):
            target = cache / name
            if not target.exists():
                print(f"Downloading Piper voice asset: {name}", flush=True)
                partial_file = target.with_suffix(target.suffix + ".partial")
                urlretrieve(VOICE_URL + name, partial_file)
                partial_file.replace(target)
    voice = PiperVoice.load(model)
    config = SynthesisConfig(length_scale=0.96, sentence_silence=0.13)

    def synthesize(line):
        out = io.BytesIO()
        with wave.open(out, "wb") as wav:
            voice.synthesize_wav(line, wav, config)
        return out.getvalue()

    return synthesize


def narration(scenes, seconds, output):
    try:
        synthesize = piper_synthesizer()
    except OSError as exc:
        print(f"Piper voice unavailable: {exc}", flush=True)
        synthesize = None
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    engine = "Piper (Lessac)"
    if not synthesize and espeak:
        engine = "eSpeak"
        temporary_wav = output.with_name("espeak-cue.wav")

        def synthesize(line):
            run(espeak, "-w", str(temporary_wav), "-v", "en-us", "-s", "163", line)
            return temporary_wav.read_bytes()
    if not synthesize:
        raise SystemExit("Narration requires piper-tts or eSpeak NG. See video/README.md.")
    print(f"Narration: {engine}", flush=True)
    track = bytearray(round(seconds * SAMPLE_RATE) * 2)
    for scene in scenes:
        for start, end, line in scene["cues"]:
            spoken = (line.replace("GPT-5.2", "G P T five point two")
                          .replace("CRM", "C R M")
                          .replace("Close date", "close date"))
            wav = synthesize(spoken)
            with wave.open(io.BytesIO(wav), "rb") as source:
                spoken_seconds = source.getnframes() / source.getframerate()
            window = end - start
            tempo = max(1, spoken_seconds / (window - 0.1))
            if tempo > 1.4:
                print(f"Compressed narration {tempo:.2f}× ({scene['id']}): {line}", flush=True)
            pcm = ffmpeg(
                "-i", "pipe:0", "-af", f"highpass=f=80,atempo={tempo:.5f},alimiter=limit=0.84:level=0",
                "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1",
                input=wav, capture_output=True,
            ).stdout
            pcm = pcm[:round(window * SAMPLE_RATE) * 2]
            offset = round((scene["start"] + start) * SAMPLE_RATE) * 2
            track[offset:offset + len(pcm)] = pcm
    with wave.open(str(output), "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(track)


def soundtrack(scenes, seconds, output):
    """Original low-volume synth bed: sub pulse, moving partials and cut accents."""
    notes = [55, 55, 65.406, 49, 55, 58.27, 65.406, 55]
    rng = random.Random(520)
    pcm = array("h")
    scene = 0
    cuts = [s["start"] for s in scenes] + [seconds]
    for i in range(int(seconds * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        if t >= cuts[scene + 1]:
            scene += 1
        local = t - cuts[scene]
        freq = notes[scene % len(notes)]
        phase = math.tau * freq * local
        pulse = (local * 1.51) % 1
        pad = (math.sin(phase) + 0.42 * math.sin(phase * 2) + 0.34 * math.sin(phase * 2.994))
        pad *= 0.018 + 0.013 * (1 - pulse)**3
        kick = 0.043 * math.sin(math.tau * (42 * pulse + 9 * (1 - math.exp(-pulse * 37)))) * math.exp(-pulse * 22)
        near = min(local, cuts[scene + 1] - t)
        pad *= min(1, max(0, near * 9))
        accent = 0
        if local < 0.42 and scene:
            accent = (0.021 * rng.uniform(-1, 1) + 0.033 * math.sin(math.tau * 104 * local)) * math.exp(-local * 10)
        if scene == 1 and 7.74 < local < 8.74:
            scan = local - 7.74
            accent += .055 * math.sin(math.tau * (134 * scan + 510 * scan * scan)) * math.sin(math.pi * scan)**2
        fade = min(1, t * 1.4, max(0, (seconds - t) * .9))
        mid = (pad + kick + accent) * fade
        side = .0065 * math.sin(phase * 4.019) * math.sin(t * 1.3) * fade * min(1, max(0, near * 9))
        pcm.extend((int((mid + side) * 32767), int((mid - side) * 32767)))
    if os.sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(output), "wb") as wav:
        wav.setparams((2, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())


def capture_images(page, frames, starts, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (scene, offset) in frames.items():
        page.evaluate("t => window.seek(t)", starts[scene] + offset)
        page.screenshot(path=folder / name)


def capture_video(page, session, seconds, video):
    argv = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "image2pipe", "-framerate", str(FPS), "-vcodec", "mjpeg", "-i", "pipe:0",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-maxrate", "3700k", "-bufsize", "7400k",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-movflags", "+faststart", str(video),
    ]
    with subprocess.Popen(argv, stdin=subprocess.PIPE) as encode:
        frames = round(seconds * FPS)
        for frame in range(frames):
            if frame % (FPS * 10) == 0:
                print(f"Capturing {frame / FPS:.0f}/{seconds:.0f} s", flush=True)
            page.evaluate("t => window.seek(t)", frame / FPS)
            shot = session.send("Page.captureScreenshot", {
                "format": "jpeg", "quality": 91, "optimizeForSpeed": True,
            })
            encode.stdin.write(base64.b64decode(shot["data"]))
        encode.stdin.close()
        if encode.wait():
            raise RuntimeError("FFmpeg video encoding failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview-dir", type=Path, help="Write preview PNGs and skip audio/video encoding")
    parser.add_argument("--output", default=ROOT / "margin-demo.mp4", type=Path)
    args = parser.parse_args()
    data = json.loads((ROOT / "data.json").read_text())
    starts = {}
    seconds = 0
    for scene in data["scenes"]:
        scene["start"] = starts[scene["id"]] = seconds
        seconds += scene["seconds"]
        previous = 0
        for a, b, _ in scene["cues"]:
            if not previous <= a < b <= scene["seconds"]:
                raise ValueError(f"Overlapping or out-of-bounds cues in {scene['id']}")
            previous = b
    with tempfile.TemporaryDirectory(prefix=".margin-build-", dir=ROOT) as build:
        build = Path(build)
        if not args.preview_dir:
            narration(data["scenes"], seconds, build / "voice.wav")
            soundtrack(data["scenes"], seconds, build / "music.wav")
        with local_server() as url, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url)
            page.wait_for_function("window.filmReady || window.filmError")
            if error := page.evaluate("window.filmError"):
                raise RuntimeError(error)
            if args.preview_dir:
                capture_images(page, PREVIEWS, starts, args.preview_dir)
            else:
                capture_images(page, KEYFRAMES, starts, ROOT / "keyframes")
                capture_video(page, page.context.new_cdp_session(page), seconds, build / "picture.mp4")
            if errors:
                raise RuntimeError("; ".join(errors))
        if args.preview_dir:
            print(f"Preview frames: {args.preview_dir}")
            return
        ffmpeg(
            "-i", str(build / "picture.mp4"), "-i", str(build / "voice.wav"), "-i", str(build / "music.wav"),
            "-filter_complex", "[1:a]aformat=channel_layouts=stereo[v];[2:a][v]amix=inputs=2:normalize=0,"
            "loudnorm=I=-17:LRA=8:TP=-1.5[a]", "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "160k",
            "-t", str(seconds), "-movflags", "+faststart",
            "-metadata", "title=" + data["title"], str(args.output),
        )
    print(f"Rendered {args.output} ({WIDTH}×{HEIGHT}, {FPS} fps, {seconds}s, {args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
