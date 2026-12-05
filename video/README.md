# Margin — The real-data test

The 86-second narrated hackathon demo is [margin-demo.mp4](margin-demo.mp4). Three 1920×1080 stills are in [keyframes/](keyframes/).

## Render

After installing the prerequisites, run from the repo root:

```sh
./video/render.sh
```

The render is driven by absolute time at 30 fps, not real-time screen recording. It writes the MP4 and the three keyframes. No external web app or API is called to draw the film.

Prerequisites: Python 3.10+, FFmpeg with libx264 and AAC, and Noto Sans CJK for the multilingual type. In a Python environment:

```sh
python -m pip install playwright 'piper-tts>=1.9,<2'
python -m playwright install chromium
PYTHON=python ./video/render.sh
```

The script prefers the repo's `.venv` if present. Piper's Lessac voice downloads to `~/.cache/margin-demo/` on first render. To render offline, set `PIPER_MODEL` to a local model (with its adjacent `.onnx.json`), or install eSpeak NG as an offline fallback. Captions are burned in either way. The score and transitions are synthesized locally by the renderer.

For a quick proof sheet, use `./video/render.sh --preview-dir /path/to/preview`. For an interactive preview, serve `video/` over HTTP (e.g. `python -m http.server 8900 --directory video`). Add `?t=21.4` to inspect a single moment.

## Evidence and updates

- **Tablet break:** the PNGs are Chromium captures of [GPT-5.2's saved pilot round 0](../results/design_pilot/pipeline_openai_gpt-5.2/round_0.html), rendered via `app.make_example.shot` with `sample` and `long_names` from `realdata/screens.py`. The film draws its own annotations over the unmodified screenshots. Browser-measured table widths and the positions of the Amount/Close date columns are in `data.json`; the side diagram expands the clipped region for legibility. The browser's table viewport is 738 px inside the 768 px tablet.
- **Pilot survival:** [GPT-5.2](../results/design_pilot/pipeline_openai_gpt-5.2/) and [Muse Spark Open](../results/design_pilot/pipeline_meta_muse-spark-open/), from the `round_*.json` cells. These are pilot runs, not the main leaderboard. Each round counts passing views out of 24 dataset × device combinations.
- **Stress curve:** `stressCurve` in `data.json` is marked TODO and illustrative. Swap in measured `points` and `breakAt`, set `illustrative` to false, and update `status` and the `curve` narration cues in the same file; rerun `./video/render.sh`.
- **Validity:** [paired planted-defect tests](../tests/test_realdata.py) and [checker results](../README.md#is-the-checker-right). Nine caught and zero false alarms refer specifically to that controlled clean-twin protocol, not to every dashboard. The separate [blind checker audit](../results/checker_audit/AUDIT.md) documents limitations.
