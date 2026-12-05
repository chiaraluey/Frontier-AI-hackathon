"""Independent 2D plane-stress finite-element cross-check of the beam-theory checker.

The profile is rasterised onto a square grid of bilinear (Q4) elements of size h, thickness WIDTH.
Every node on the wall face x = 0 is clamped (same idealisation as the checker). The tip load is
spread evenly over the top-edge nodes in the last `patch` mm of the shelf seat.
Only in-plane cases (vertical load, temperature derating) can be checked; the sideways tug is
out-of-plane plate bending and is not modelled here.
"""
import numpy as np
from matplotlib.path import Path
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from .checker import PLA_E, BRIEF, G

NU = 0.36  # PLA Poisson's ratio


def _q4_stiffness(h, E, nu, t):
    D = E / (1 - nu ** 2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    K = np.zeros((8, 8))
    g = 1 / np.sqrt(3)
    for xi in (-g, g):
        for eta in (-g, g):
            K += _B(xi, eta, h).T @ D @ _B(xi, eta, h) * (h / 2) ** 2 * t
    return K, D


def _B(xi, eta, h):
    # nodes: (-1,-1), (1,-1), (1,1), (-1,1); jacobian = h/2 * I
    dN = 0.25 * np.array([[-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)],
                          [-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]]) * (2 / h)
    B = np.zeros((3, 8))
    B[0, 0::2], B[1, 1::2] = dN[0], dN[1]
    B[2, 0::2], B[2, 1::2] = dN[1], dN[0]
    return B


def solve(profile, width, h=1.0, load_n=None, E=PLA_E, patch=5.0, load_x=None):
    """Returns tip deflection (mm, mean -uz of the top nodes in the last `patch` mm) and element stresses.
    The load is spread over the top nodes in the last `patch` mm, or within patch/2 of `load_x` if given."""
    if load_n is None:
        load_n = BRIEF["nominal_load_kg"] * G
    L = BRIEF["shelf_depth_mm"]
    poly = np.asarray(profile, float)
    xs, zs = poly[:, 0], poly[:, 1]
    nx, nz = int(np.ceil((xs.max() - xs.min()) / h - 1e-9)), int(np.ceil((zs.max() - zs.min()) / h - 1e-9))
    x0, z0 = xs.min(), zs.max() - nz * h      # grid anchored at the wall face and the shelf seat
    ci, cj = np.meshgrid(np.arange(nx), np.arange(nz), indexing="ij")
    cx, cz = x0 + (ci + 0.5) * h, z0 + (cj + 0.5) * h
    active = Path(poly).contains_points(np.c_[cx.ravel(), cz.ravel()]).reshape(nx, nz)
    ei, ej = np.nonzero(active)
    nid = lambda i, j: i * (nz + 1) + j
    conn = np.stack([nid(ei, ej), nid(ei + 1, ej), nid(ei + 1, ej + 1), nid(ei, ej + 1)], 1)
    used = np.unique(conn)
    remap = -np.ones((nx + 1) * (nz + 1), int)
    remap[used] = np.arange(len(used))
    conn = remap[conn]
    nodes_x = x0 + (used // (nz + 1)) * h
    nodes_z = z0 + (used % (nz + 1)) * h
    ndof = 2 * len(used)
    Ke, D = _q4_stiffness(h, E, NU, float(width))
    dofs = np.stack([2 * conn, 2 * conn + 1], 2).reshape(-1, 8)
    rows = np.repeat(dofs, 8, 1).ravel()
    cols = np.tile(dofs, (1, 8)).ravel()
    K = coo_matrix((np.tile(Ke.ravel(), len(dofs)), (rows, cols)), shape=(ndof, ndof)).tocsr()
    fixed = np.nonzero(np.isclose(nodes_x, 0.0))[0]
    fixed_dofs = np.r_[2 * fixed, 2 * fixed + 1]
    top = np.isclose(nodes_z, zs.max())
    if load_x is None:
        loaded = np.nonzero(top & (nodes_x >= L - patch - 1e-9))[0]
        load_x = L - patch / 2
    else:
        loaded = np.nonzero(top & (np.abs(nodes_x - load_x) <= patch / 2 + 1e-9))[0]
    tipn = np.nonzero(top & (nodes_x >= L - patch - 1e-9))[0]
    f = np.zeros(ndof)
    f[2 * loaded + 1] = -load_n / len(loaded)
    free = np.setdiff1d(np.arange(ndof), fixed_dofs)
    u = np.zeros(ndof)
    u[free] = spsolve(K[free][:, free].tocsc(), f[free])
    Bc = _B(0.0, 0.0, h)
    sig = (D @ (Bc @ u[dofs].T)).T            # per element: sx, sz, txz at centre
    vm = np.sqrt(sig[:, 0] ** 2 - sig[:, 0] * sig[:, 1] + sig[:, 1] ** 2 + 3 * sig[:, 2] ** 2)
    return {"tip_deflection_mm": float(np.mean(-u[2 * tipn + 1])), "load_x": load_x,
            "elem_x": cx[ei, ej], "elem_z": cz[ei, ej], "sx": sig[:, 0], "vm": vm,
            "n_elements": int(len(ei)), "h": h}


def compare(profile, width, h=1.0, skip=None):
    """FEA vs checker (nominal case). Peak stresses exclude elements within `skip` mm of the clamp and of
    the loaded patch, where point-support/point-load singularities make element stress mesh-dependent."""
    from .checker import evaluate
    r = evaluate(profile, width)
    nom = next(c for c in r["cases"] if c["id"] == "nominal")
    fe = solve(profile, width, h)
    L = BRIEF["shelf_depth_mm"]
    skip = 4 * h if skip is None else skip
    keep = (fe["elem_x"] > skip) & (fe["elem_x"] < L - 5 - skip)
    beam_peak = 50.0 / nom["min_sf"] if nom["min_sf"] else None   # sigma = yield / SF at critical x
    i = int(np.argmax(np.where(keep, fe["vm"], -1)))
    return {
        "checker_tip_deflection_mm": nom["tip_deflection_mm"],
        "fea_tip_deflection_mm": round(fe["tip_deflection_mm"], 4),
        "deflection_ratio_fea_over_checker": round(fe["tip_deflection_mm"] / nom["tip_deflection_mm"], 3),
        "checker_peak_bending_mpa": round(beam_peak, 3) if beam_peak else None,
        "checker_critical_x_mm": nom["critical_x_mm"],
        "fea_peak_von_mises_mpa": round(float(fe["vm"][i]), 3),
        "fea_peak_at_mm": [round(float(fe["elem_x"][i]), 1), round(float(fe["elem_z"][i]), 1)],
        "fea_sf_nominal": round(50.0 / float(fe["vm"][i]), 2),
        "checker_sf_nominal": nom["min_sf"],
        "excluded_within_mm_of_clamp_and_load": skip,
        "mesh_h_mm": h, "n_elements": fe["n_elements"],
    }


def fea_cases(profile, width, checker_result, h=1.0):
    """Re-run the in-plane load cases with FEA (linear: tip cases scale from one solve, mid-shelf needs
    a second). A case passes if the checker's geometry is ok, FEA SF >= MIN_SF and FEA tip deflection <= L/100.
    The sideways tug keeps the checker's beam verdict (out-of-plane, not modelled in 2D)."""
    from .checker import CASES, HOT_FACTOR, MIN_SF, PLA_YIELD
    L = BRIEF["shelf_depth_mm"]
    W = BRIEF["nominal_load_kg"] * G
    skip = 4 * h
    tip = solve(profile, width, h, load_n=W)
    mid = None
    out = []
    for case, cres in zip(CASES, checker_result["cases"]):
        if case["side"]:
            out.append({"id": case["id"], "method": "beam (out-of-plane)", "pass": cres["pass"]})
            continue
        if case["load_frac"] == 1.0:
            fe = tip
        else:
            if mid is None:
                mid = solve(profile, width, h, load_n=W, load_x=case["load_frac"] * L)
            fe = mid
        k = HOT_FACTOR if case["hot"] else 1.0
        keep = (fe["elem_x"] > skip) & (np.abs(fe["elem_x"] - fe["load_x"]) > 5 + skip)
        peak = float(np.max(np.where(keep, fe["vm"], 0.0))) * case["mult"]
        sf = PLA_YIELD * k / peak if peak > 0 else float("inf")
        defl = fe["tip_deflection_mm"] * case["mult"] / k
        ok = cres["geometry_ok"] and sf >= MIN_SF and defl <= L / 100
        out.append({"id": case["id"], "method": f"fea q4 h={h}", "min_sf": round(sf, 2),
                    "tip_deflection_mm": round(defl, 3), "pass": bool(ok)})
    unseen = [c for c, cs in zip(out, CASES) if not cs["seen"]]
    return {"cases": out, "nominal_pass": out[0]["pass"],
            "survival": round(sum(c["pass"] for c in unseen) / len(unseen), 3)}
