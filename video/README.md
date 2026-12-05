# Margin — Why do AI designs fall apart?

[Watch the 76-second demo](margin-demo.mp4). Four 1920×1080 stills are in [keyframes/](keyframes/).

## Render

From the repo root, after installing Python, FFmpeg (with libx264 and AAC), and Chromium's OS dependencies:

```sh
python -m pip install playwright 'kokoro-onnx==0.6.1'
python -m playwright install chromium
./video/render.sh
```

The script prefers the repo's `.venv`; use `PYTHON=python ./video/render.sh` for an active Python environment. The first render downloads Kokoro's neural voice assets to `~/.cache/margin-demo/`. All subsequent audio synthesis and capture run locally. The script writes the MP4 and four PNGs. For a quick visual check without audio or video encoding, run `./video/render.sh --preview-dir /path/to/preview`.

## Evidence

- **Footage:** Chromium loads the saved model HTML in real tablet-width frames. The repo's own injector puts the sample or real data into `window.__DATA__` before the model runs. The on-screen edit swaps between those two renders of the same HTML, then zooms in. The outline and widths come from the rendered table geometry, and the rule name comes from the saved pilot result.
- **Revision:** GPT-5.2's first feedback revision makes Amount and Close date reachable by horizontal scrolling. The camera records that scroll; it does not suggest the columns fit at rest. The survival chart reports the scores recorded by the original pilot checker.
- **Numbers:** [`data.json`](data.json) lists the source files. [`evidence.py`](evidence.py) reads the saved pilot rounds, runs the same leaderboard aggregator used by the site, and loads both Modal best-of-N summaries and the published validity report. Best-of-N shows one pilot run per model, with selection on feedback views and results reported on held-out views.
