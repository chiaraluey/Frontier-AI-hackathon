#!/usr/bin/env python3
"""Capture the deterministic film timeline in Chromium and mux an original score."""

import argparse
import base64
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
from urllib.parse import urlsplit
import wave
from array import array

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from video.evidence import load_evidence, load_images  # noqa: E402

FPS = 30
SAMPLE_RATE = 24000
WIDTH, HEIGHT = 1920, 1080
KEYFRAMES = {
    "01-the-eval.png": ("eval", 8.5),
    "02-heavy-lean.png": ("loads", 9.5),
    "03-physics-suite.png": ("suite", 8.0),
    "04-beam-validation.png": ("validity", 4.5),
}
PREVIEWS = {**KEYFRAMES, **{
    "hook.png": ("hook", 3),
    "stated-load.png": ("brief", 4),
    "light-lean.png": ("loads", 3.5),
    "heavy-lean-comparison.png": ("loads", 6.6),
    "hot-load.png": ("loads", 15),
    "leaderboard.png": ("board", 4.5),
    "end.png": ("end", 3.7),
}}


class QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, routes, **kwargs):
        self.routes = routes
        super().__init__(*args, **kwargs)

    def do_GET(self):
        response = self.routes.get(urlsplit(self.path).path)
        if response is None:
            return super().do_GET()
        content_type, content = response
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, fmt, *args):
        pass


def load_film():
    config = json.loads((ROOT / "data.json").read_text())
    evidence = load_evidence(config)
    if not evidence["leaderboard"]:
        config["scenes"] = [scene for scene in config["scenes"] if scene["id"] != "board"]
    return config, evidence


@contextmanager
def local_server(film=None):
    config, evidence = film if film is not None else load_film()
    routes = {
        "/data.json": ("application/json", json.dumps(config).encode()),
        "/evidence.json": ("application/json", json.dumps(evidence).encode()),
        **load_images(config),
    }
    handler = partial(QuietHandler, directory=ROOT, routes=routes)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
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


def new_capture_page(browser):
    return browser.new_page(
        viewport={"width": WIDTH, "height": HEIGHT},
        device_scale_factor=1,
        timezone_id="UTC",
        locale="en-US",
    )


def soundtrack(scenes, seconds, output):
    """A quiet original piano-like bed, with short cues at editorial cuts."""
    notes = [261.626, 329.628, 293.665, 261.626, 329.628, 293.665, 261.626]
    pcm = array("h")
    scene = 0
    cuts = [s["start"] for s in scenes] + [seconds]
    for i in range(int(seconds * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        if t >= cuts[scene + 1]:
            scene += 1
        local = t - cuts[scene]
        phase = math.tau * notes[scene % len(notes)] * local
        beat = t % .5
        pitch = (1., 1.5, 1.25, 2.)[int(t*2) % 4]
        soft = .015 * (math.sin(phase/2) + .23*math.sin(phase*.75))
        tone = math.tau * notes[scene % len(notes)] * pitch * beat
        pluck = .05 * (math.sin(tone) + .23*math.sin(tone*2)) * (1-math.exp(-90*beat))*math.exp(-10*beat)
        fade = min(1, 4*local, 4*(cuts[scene+1]-t))
        mid = (soft + pluck) * fade
        side = .004 * math.sin(phase*1.002) * math.exp(-1.7*local) * fade
        pcm.extend((int((mid + side) * 32767), int((mid - side) * 32767)))
    if os.sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(output), "wb") as wav:
        wav.setparams((2, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())


def capture_images(page, frames, starts, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (scene, offset) in frames.items():
        if scene not in starts:
            continue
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
    film = load_film()
    data, _ = film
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
            soundtrack(data["scenes"], seconds, build / "music.wav")
        with local_server(film) as url, sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = new_capture_page(browser)
            local_host = urlsplit(url).netloc
            page.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).netloc == local_host else route.abort())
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
            "-i", str(build / "picture.mp4"), "-i", str(build / "music.wav"),
            "-af", "loudnorm=I=-17:LRA=8:TP=-1.5", "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "160k",
            "-t", str(seconds), "-movflags", "+faststart",
            "-metadata", "title=" + data["title"], str(args.output),
        )
    print(f"Rendered {args.output} ({WIDTH}×{HEIGHT}, {FPS} fps, {seconds}s, {args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
