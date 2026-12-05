# Margin Physical — website

Static site for the Margin Physical CAD crash-test eval: an interactive design lab, a survival leaderboard, a Design Arena comparison and the beam-theory vs FEA cross-check.

Live: https://margin-physical.vercel.app

- `index.html`, `style.css`, `app.js`: the page (no build step)
- `data/physical.json`: eval results ([margin-physical](https://github.com/audreyywan/margin-physical))
- `data/designs.json`: 68 cross-check designs
- `data/designarena.json`: Design Arena leaderboard snapshot
- `img/`: FEM stress renders

Run locally: `python3 -m http.server` and open http://localhost:8000.
