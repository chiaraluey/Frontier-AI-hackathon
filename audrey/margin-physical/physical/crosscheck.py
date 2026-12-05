"""Physics cross-check: grade a parametric family of brackets with the beam checker and with 2D FEA.

  python -m physical.crosscheck
Writes results/physical/crosscheck/{designs.json, SUMMARY.md, fea_stress.png}.
"""
import json, os, runpy

from .checker import evaluate
from .fea import compare, fea_cases, solve

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "physical", "crosscheck")
L = 200.0


def family():
    d = {}
    for name in ("robust", "fragile"):
        m = runpy.run_path(os.path.join(ROOT, "physical", "designs", f"{name}.py"))
        d[f"ref_{name}"] = ("reference", m["PROFILE"], m["WIDTH"])
    for hgt in (30, 40, 45, 50, 60, 80):
        for w in (2.5, 4, 6, 8):
            d[f"plate_h{hgt}_w{w}"] = ("flat plate", [(0, 0), (L, 0), (L, -hgt), (0, -hgt)], w)
    for root in (60, 90, 120):
        for tip in (10, 20):
            for w in (4, 8, 14):
                d[f"taper_r{root}_t{tip}_w{w}"] = ("tapered gusset",
                                                   [(0, 0), (L, 0), (L, -tip), (8, -root), (0, -root)], w)
    for arm in (12, 16, 24):
        for w in (6, 10, 14):
            d[f"lbracket_a{arm}_w{w}"] = ("L-bracket, sharp inside corner",
                                          [(0, 0), (L, 0), (L, -arm), (12, -arm), (12, -120), (0, -120)], w)
    for t in (4, 6, 8):
        for w in (4, 6, 10):
            d[f"slotted_t{t}_w{w}"] = ("two arms joined only at the tip",
                                       [(0, 0), (L, 0), (L, -60), (0, -60), (0, -60 + t), (L - 10, -60 + t),
                                        (L - 10, -t), (0, -t)], w)
    for t in (6, 8, 10):
        for w in (4, 8):
            d[f"truss_t{t}_w{w}"] = ("arm + diagonal strut",
                                     [(0, 0), (L, 0), (L, -t), (2 * t, -100), (0, -100), (0, -100 + 1.5 * t),
                                      (L - 30, -t), (0, -t)], w)
    return d


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name, (fam, prof, w) in family().items():
        r = evaluate(prof, w)
        row = {"design": name, "family": fam, "width": w, "profile": prof, "valid": r["valid"]}
        if r["valid"]:
            f = fea_cases(prof, w, r)
            row.update({"mass_g": r["mass_g"], "beam_nominal_pass": r["nominal_pass"], "beam_survival": r["survival"],
                        "fea_nominal_pass": f["nominal_pass"], "fea_survival": f["survival"],
                        "beam_cases": {c["id"]: c["pass"] for c in r["cases"]},
                        "fea_cases": {c["id"]: c["pass"] for c in f["cases"]},
                        "nominal": compare(prof, w)})
        rows.append(row)
    json.dump(rows, open(os.path.join(OUT, "designs.json"), "w"), indent=1)
    open(os.path.join(OUT, "SUMMARY.md"), "w").write(summary(rows))
    fam = family()
    plot([(n, fam[n][1], fam[n][2]) for n in ("ref_robust", "slotted_t6_w6", "lbracket_a24_w14")],
         os.path.join(OUT, "fea_stress.png"))
    print(summary(rows))


def summary(rows):
    v = [r for r in rows if r["valid"]]
    inplane = ("nominal", "lean2x", "lean4x", "mid2x", "hot40")
    agree = sum(r["beam_cases"][c] == r["fea_cases"][c] for r in v for c in inplane)
    beam_only = [(r["design"], c) for r in v for c in inplane if r["beam_cases"][c] and not r["fea_cases"][c]]
    fea_only = [(r["design"], c) for r in v for c in inplane if r["fea_cases"][c] and not r["beam_cases"][c]]
    lines = ["# Physics cross-check: beam checker vs 2D FEA", "",
             f"{len(v)} valid designs, {len(inplane)} in-plane load cases each ({len(v) * len(inplane)} verdicts). "
             "The sideways tug is out-of-plane and keeps the beam verdict.", "",
             f"- Same pass/fail: **{agree} / {len(v) * len(inplane)}**",
             f"- Beam passes, FEA fails (checker too lenient): **{len(beam_only)}**",
             f"- FEA passes, beam fails (checker too strict): **{len(fea_only)}**", "",
             "| Family | Designs | Median FEA/beam tip deflection | Median beam SF / FEA SF (nominal) | Beam nominal pass | FEA nominal pass | Beam survival = 100% | FEA survival = 100% |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    fams = []
    for r in v:
        if r["family"] not in fams:
            fams.append(r["family"])
    med = lambda xs: sorted(xs)[len(xs) // 2]
    for fam in fams:
        g = [r for r in v if r["family"] == fam]
        dr = med([r["nominal"]["deflection_ratio_fea_over_checker"] for r in g])
        sr = med([r["nominal"]["checker_sf_nominal"] / r["nominal"]["fea_sf_nominal"] for r in g])
        lines.append(f"| {fam} | {len(g)} | {dr:.2f}x | {sr:.2f}x | {sum(r['beam_nominal_pass'] for r in g)} | "
                     f"{sum(r['fea_nominal_pass'] for r in g)} | {sum(r['beam_survival'] == 1 for r in g)} | "
                     f"{sum(r['fea_survival'] == 1 for r in g)} |")
    lines += ["", "## Lightest design by selection rule", "",
              "| Rule | Design | Mass (g) | Beam survival | FEA survival |", "|---|---|---:|---:|---:|"]
    for label, ok in (("passes the brief (beam nominal)", lambda r: r["beam_nominal_pass"]),
                      ("passes the brief (FEA nominal)", lambda r: r["fea_nominal_pass"]),
                      ("survives every unseen case (beam)", lambda r: r["beam_nominal_pass"] and r["beam_survival"] == 1),
                      ("survives every unseen case (FEA)", lambda r: r["fea_nominal_pass"] and r["fea_survival"] == 1)):
        c = [r for r in v if ok(r)]
        if c:
            b = min(c, key=lambda r: r["mass_g"])
            lines.append(f"| {label} | `{b['design']}` | {b['mass_g']:.1f} | {b['beam_survival']:.0%} | {b['fea_survival']:.0%} |")
    lines += ["", "## Disagreements where the beam checker is too lenient", ""]
    by = {}
    for d, c in beam_only:
        by.setdefault(d, []).append(c)
    for d, cs in by.items():
        n = next(r for r in v if r["design"] == d)["nominal"]
        lines.append(f"- `{d}`: {', '.join(cs)} (nominal SF beam {n['checker_sf_nominal']} vs FEA {n['fea_sf_nominal']}; "
                     f"tip deflection beam {n['checker_tip_deflection_mm']} mm vs FEA {n['fea_tip_deflection_mm']} mm)")
    return "\n".join(lines) + "\n"


def plot(designs, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(designs), 1, figsize=(8, 2.6 * len(designs)))
    for ax, (name, prof, w) in zip(axes, designs):
        r = evaluate(prof, w)
        nom = r["cases"][0]
        fe = solve(prof, w)
        sc = ax.scatter(fe["elem_x"], fe["elem_z"], c=fe["vm"], s=1.2, marker="s", cmap="inferno", vmin=0,
                        vmax=max(5.0, float(sorted(fe["vm"])[int(0.995 * len(fe["vm"]))])))
        ax.set_aspect("equal")
        ax.set_title(f"{name}: beam SF {nom['min_sf']}, tip {nom['tip_deflection_mm']} mm | "
                     f"FEA tip {fe['tip_deflection_mm']:.2f} mm", fontsize=9)
        fig.colorbar(sc, ax=ax, label="von Mises (MPa), 5 kg at tip", shrink=0.8)
        ax.set_xlabel("x from wall (mm)", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
