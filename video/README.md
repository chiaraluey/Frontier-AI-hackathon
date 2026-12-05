# Where AI designs break

[Watch the 60-second physics demo](margin-demo.mp4). Four 1920×1080 stills are in [keyframes/](keyframes/).

## Render

From the repo root, after installing Python, FFmpeg (with libx264 and AAC), and Chromium's OS dependencies:

```sh
python -m pip install playwright
python -m playwright install chromium
./video/render.sh
```

The script prefers the repo's `.venv`; use `PYTHON=python ./video/render.sh` for an active Python environment. Browser capture and the music-only score are generated locally. The script writes the MP4 and four PNGs. For a quick visual check without audio or video encoding, run `./video/render.sh --preview-dir /path/to/preview`.

## Evidence

- **Reference comparison:** The original FEM images and case reports are copied from the physical branch at the commit recorded in [`data.json`](data.json). The thin and gusseted parts are reference designs, not AI model entries. Red on a stress map means stress above the case's allowable value; excessive deflection can fail independently.
- **Wider eval suite:** The checked-in suite manifest records the tasks and held-out conditions. The wall hook, phone stand and truss bridge panels use saved reference plots and case reports. The outline drawings and exaggerated deflection sketch are illustrations, not simulation output.
- **Solver check:** The validation table reads the three saved cantilever comparisons in `fem_validation.json`. This is a comparison of a linear-elastic simulation with beam theory, not a load test of a printed part.
- **Leaderboard:** The render includes a leaderboard only when `results/physical/*/summary.json` files exist, ranked by their recorded survival. It does not rank the references or substitute other file types.
