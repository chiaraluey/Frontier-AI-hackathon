"""2D plane-stress linear-elastic FEM of the bracket side profile (constant-strain triangles).

Mesh: keep only grid cells wholly inside the profile, then split them into CST triangles.
Out-of-plane thickness t = WIDTH.
BCs: every node on the wall face (x = min x) fixed in x and z.
Loads: 'tip' = downward point load at the shelf depth, interpolated onto the seat edge;
'mid' = downward load spread over seat nodes within +/- 5 mm of x = a.
Element: B from linear shape functions, D = E/(1-nu^2) [[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]],
K_e = t A B^T D B; sigma = D B u_e; von Mises (plane stress) = sqrt(sx^2 - sx sz + sz^2 + 3 txz^2).
Units: N, mm, MPa.
"""
import warnings

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from matplotlib.path import Path

NU = 0.35  # PLA Poisson ratio
TOL = 1e-6


class SimulationError(ValueError):
    pass


def mesh(profile, h):
    P = np.asarray(profile, float)
    x0, z0 = P.min(0)
    x1, z1 = P.max(0)
    nx, nz = max(1, int(round((x1 - x0) / h))), max(1, int(round((z1 - z0) / h)))
    hx, hz = (x1 - x0) / nx, (z1 - z0) / nz
    ii, jj = np.meshgrid(np.arange(nx), np.arange(nz), indexing="ij")
    centres = np.c_[x0 + (ii.ravel() + 0.5) * hx, z0 + (jj.ravel() + 0.5) * hz]
    keep = Path(P).contains_points(centres)
    # Clip each polygon edge against the open cell interiors. An edge that only
    # touches a grid line or a corner does not cut a cell.
    half = np.array([hx, hz]) / 2 - 1e-9
    for p, q in zip(P, np.roll(P, -1, axis=0)):
        start, end = np.zeros(len(centres)), np.ones(len(centres))
        for axis, d in enumerate(q - p):
            offset = centres[:, axis] - p[axis]
            if d == 0:
                end[np.abs(offset) >= half[axis]] = -1
            else:
                lo, hi = (offset - half[axis]) / d, (offset + half[axis]) / d
                start = np.maximum(start, np.minimum(lo, hi))
                end = np.minimum(end, np.maximum(lo, hi))
        keep &= start >= end
    ci, cj = ii.ravel()[keep], jj.ravel()[keep]
    nid = lambda i, j: i * (nz + 1) + j
    n00, n10, n11, n01 = nid(ci, cj), nid(ci + 1, cj), nid(ci + 1, cj + 1), nid(ci, cj + 1)
    alt = (ci + cj) % 2 == 0
    t1 = np.where(alt[:, None], np.c_[n00, n10, n11], np.c_[n00, n10, n01])
    t2 = np.where(alt[:, None], np.c_[n00, n11, n01], np.c_[n10, n11, n01])
    tris = np.r_[t1, t2]
    used, tris = np.unique(tris, return_inverse=True)
    tris = tris.reshape(-1, 3)
    xy = np.c_[x0 + (used // (nz + 1)) * hx, z0 + (used % (nz + 1)) * hz]
    return xy, tris, (hx, hz)


def _b_matrices(xy, tris):
    x, z = xy[tris, 0], xy[tris, 1]
    A = 0.5 * ((x[:, 1] - x[:, 0]) * (z[:, 2] - z[:, 0]) - (x[:, 2] - x[:, 0]) * (z[:, 1] - z[:, 0]))
    b = np.c_[z[:, 1] - z[:, 2], z[:, 2] - z[:, 0], z[:, 0] - z[:, 1]]
    c = np.c_[x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]]
    B = np.zeros((len(tris), 3, 6))
    B[:, 0, 0::2] = b
    B[:, 1, 1::2] = c
    B[:, 2, 0::2] = c
    B[:, 2, 1::2] = b
    B /= (2 * A)[:, None, None]
    return B, np.abs(A)


def _tip_contact(xy, tris, seat, shelf_depth):
    xs = xy[seat, 0]
    exact = np.flatnonzero(np.abs(xs - shelf_depth) <= TOL)
    if exact.size:
        return seat[exact[:1]], np.ones(1)
    right = np.searchsorted(xs, shelf_depth)
    if right == 0 or right == len(seat):
        raise SimulationError("no shelf-seat contact at the specified tip")
    pair = seat[right - 1:right + 1]
    if not ((tris == pair[0]).any(axis=1) & (tris == pair[1]).any(axis=1)).any():
        raise SimulationError("no shelf-seat contact at the specified tip")
    span = xs[right] - xs[right - 1]
    fraction = (shelf_depth - xs[right - 1]) / span
    return pair, np.array([1 - fraction, fraction])


def _linear_response(xy, tris, width, E, f, fixed_dofs):
    D = E / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    B, A = _b_matrices(xy, tris)
    Ke = width * A[:, None, None] * np.einsum("eki,kl,elj->eij", B, D, B)
    dofs = (2 * tris[:, :, None] + np.arange(2)).reshape(-1, 6)
    n = 2 * len(xy)
    K = sp.coo_matrix((Ke.ravel(), (np.repeat(dofs, 6, 1).ravel(), np.tile(dofs, (1, 6)).ravel())), (n, n)).tocsr()
    free = np.setdiff1d(np.arange(n), fixed_dofs)
    u = np.zeros(n)
    with warnings.catch_warnings():
        warnings.simplefilter("error", spla.MatrixRankWarning)
        try:
            u[free] = spla.spsolve(K[free][:, free].tocsc(), f[free])
        except spla.MatrixRankWarning as exc:
            raise SimulationError("singular stiffness matrix") from exc
    if not np.isfinite(u).all():
        raise SimulationError("non-finite nodal displacements")
    stress = np.einsum("kl,elj,ej->ek", D, B, u[dofs])
    return u, stress


def solve(profile, width, E, load="tip", a=None, F=1.0, h=1.5, *, shelf_depth=200.0, contact_z=None):
    xy, tris, (hx, hz) = mesh(profile, h)
    if not len(tris):
        raise SimulationError("no fully interior mesh cells")
    wall, seat_z = min(p[0] for p in profile), max(p[1] for p in profile)
    if contact_z is None:
        seat = np.flatnonzero((np.abs(xy[:, 1] - seat_z) <= TOL) & (np.abs(xy[:, 1]) <= 0.5))
    else:
        seat_z = contact_z
        edges = tris[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
        _, ids = np.unique(np.sort(edges, axis=1), axis=0, return_inverse=True)
        boundary = edges[np.bincount(ids)[ids] == 1]
        coords = xy[boundary]
        up = (np.abs(coords[:, :, 1] - seat_z) <= TOL).all(axis=1) & (coords[:, 0, 0] > coords[:, 1, 0])
        seat = np.unique(boundary[up])
    if not seat.size:
        raise SimulationError("no shelf-seat mesh nodes")
    tip, tip_weights = _tip_contact(xy, tris, seat, shelf_depth)
    if load == "tip":
        sel, w = tip, tip_weights
        a = shelf_depth
    elif load == "mid":
        sel = seat[np.abs(xy[seat, 0] - a) <= 5.0 + TOL]
        if not sel.size:
            raise SimulationError("no shelf-seat nodes in mid-load window")
        w = np.full(len(sel), 1 / len(sel))
    else:
        raise SimulationError(f"unknown load case: {load}")
    fixed = np.flatnonzero(np.abs(xy[:, 0] - wall) <= TOL)
    if fixed.size < 2:
        raise SimulationError("no fixed wall edge in mesh")
    f = np.zeros(2 * len(xy))
    f[2 * sel + 1] = -F * w
    u, s = _linear_response(xy, tris, width, E, f, np.r_[2 * fixed, 2 * fixed + 1])
    vm = np.sqrt(s[:, 0] ** 2 - s[:, 0] * s[:, 1] + s[:, 1] ** 2 + 3 * s[:, 2] ** 2)
    cx, cz = xy[tris].mean(1).T
    away = cx >= wall + 2 * hx
    if load == "tip":
        away &= ((cx - a) / hx) ** 2 + ((cz - seat_z) / hz) ** 2 >= 2 ** 2
    if not away.any():
        raise SimulationError("no elements outside the constraint and load singularities")
    return {"xy": xy, "tris": tris, "u": u, "stress": s, "vm": vm, "away": away,
            "peak_vm": float(vm[away].max()), "tip_deflection": float(-tip_weights @ u[2 * tip + 1]),
            "load_nodes": sel, "load_weights": w, "tip_nodes": tip, "tip_weights": tip_weights,
            "n_elements": int(len(tris)), "h": (hx, hz)}


def cantilever_validation(L=200.0, H=45.0, t=2.5, F=49.05, E=3500.0, sizes=(4.0, 2.0, 1.0), x_probe=20.0):
    """Rectangular cantilever vs beam theory: delta = F L^3 / (3 E I), sigma(x) = 6 F (L - x) / (t H^2)."""
    I = t * H ** 3 / 12
    d_th = F * L ** 3 / (3 * E * I)
    s_th = 6 * F * (L - x_probe) / (t * H ** 2)
    rows = []
    prof = [(0, 0), (L, 0), (L, -H), (0, -H)]
    for h in sizes:
        r = solve(prof, t, E, "tip", F=F, h=h, shelf_depth=L)
        cx = r["xy"][r["tris"], 0].mean(1)
        col = np.abs(cx - x_probe) <= r["h"][0] / 2 + 1e-9
        if not col.any():
            col = np.abs(cx - x_probe) == np.abs(cx - x_probe).min()
        s_fem = float(np.abs(r["stress"][col, 0]).max())
        rows.append({"h_mm": h, "elements": r["n_elements"], "delta_fem": round(r["tip_deflection"], 4),
                     "delta_theory": round(d_th, 4), "delta_err": round(r["tip_deflection"] / d_th - 1, 4),
                     "sigma_fem": round(s_fem, 3), "sigma_theory": round(s_th, 3), "sigma_err": round(s_fem / s_th - 1, 4)})
    return rows


def simply_supported_validation(sizes=(4.0, 2.0, 1.0)):
    """Pin/roller rectangular beam with top line load q; compare midspan to beam theory."""
    L, H, t, q, E = 200.0, 24.0, 10.0, 0.3, 3500.0
    I = t * H ** 3 / 12
    delta_theory = 5 * q * L ** 4 / (384 * E * I)
    sigma_theory = (q * L ** 2 / 8) * (H / 2) / I
    profile = [(0, 0), (L, 0), (L, -H), (0, -H)]
    rows = []
    for h in sizes:
        xy, tris, (hx, _) = mesh(profile, h)
        seat = np.flatnonzero(np.abs(xy[:, 1]) <= TOL)
        weights = np.full(len(seat), q * hx)
        weights[[0, -1]] *= 0.5
        f = np.zeros(2 * len(xy))
        f[2 * seat + 1] = -weights
        neutral = np.abs(xy[:, 1] + H / 2) <= TOL
        left, middle, right = (np.flatnonzero(neutral & (np.abs(xy[:, 0] - x) <= TOL))[0]
                               for x in (0, L / 2, L))
        u, stress = _linear_response(xy, tris, t, E, f, [2 * left, 2 * left + 1, 2 * right + 1])
        delta_fem = -u[2 * middle + 1]
        midspan = np.abs(xy[tris, 0].mean(1) - L / 2) <= hx + TOL
        sigma_fem = float(np.abs(stress[midspan, 0]).max())
        rows.append({"h_mm": h, "elements": len(tris), "delta_fem": round(float(delta_fem), 4),
                     "delta_theory": round(delta_theory, 4), "delta_err": round(float(delta_fem) / delta_theory - 1, 4),
                     "sigma_fem": round(sigma_fem, 3), "sigma_theory": round(sigma_theory, 3),
                     "sigma_err": round(sigma_fem / sigma_theory - 1, 4)})
    return rows
