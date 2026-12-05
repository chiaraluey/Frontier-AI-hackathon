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
- **Method and revision:** The original pilot covers three models on one dashboard task. Each saved design version is scored on eight stress datasets across three viewports; the sample is not in the survival denominator. GPT-5.2's first revision makes Amount and Close date reachable by scrolling, not visible at rest.
- **Stress sweep:** The phone plot uses saved lengths and break flags from four runs at `6036fa7`. A sweep break is a new layout flag relative to the shortest tested name, or any data-truth flag. No break through the maximum is not proof of survival beyond the tested range or of a clean baseline.
- **Numbers:** [`data.json`](data.json) lists the inputs. [`evidence.py`](evidence.py) reads the saved pilot rounds, stress sweeps, both Modal best-of-N summaries, and the published validity report. Best-of-N shows one pilot run per model, with selection on feedback views and results reported on held-out views.
