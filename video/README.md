# Margin Physical — Does the bracket hold?

[Watch the 62-second physics demo](margin-demo.mp4). Four 1920×1080 stills are in [keyframes/](keyframes/).

## Render

From the repo root, after installing Python, FFmpeg (with libx264 and AAC), and Chromium's OS dependencies:

```sh
python -m pip install playwright 'kokoro-onnx==0.6.1'
python -m playwright install chromium
./video/render.sh
```

The script prefers the repo's `.venv`; use `PYTHON=python ./video/render.sh` for an active Python environment. The first render downloads Kokoro's neural voice assets to `~/.cache/margin-demo/`. All subsequent audio synthesis and capture run locally. The script writes the MP4 and four PNGs. For a quick visual check without audio or video encoding, run `./video/render.sh --preview-dir /path/to/preview`.

## Evidence

- **Reference comparison:** The original FEM images and case reports are copied from the physical branch at the commit recorded in [`data.json`](data.json). The thin and gusseted parts are reference designs, not AI model entries. Red on a stress map means stress above the case's allowable value; excessive deflection can fail independently.
- **Solver check:** The validation table reads the three saved cantilever comparisons in `fem_validation.json`. This is a comparison of a linear-elastic simulation with beam theory, not a load test of a printed part.
- **Leaderboard:** The render includes a leaderboard only when `results/physical/*/summary.json` files exist, ranked by their recorded survival. It does not rank the references or substitute other file types.
