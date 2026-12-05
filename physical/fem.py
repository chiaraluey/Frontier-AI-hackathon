"""2D plane-stress linear-elastic FEM of the bracket side profile (constant-strain triangles).

Mesh: structured grid over the profile's bounding box; a cell is kept if its centre lies inside
the profile; each kept cell is split into two CST triangles. Out-of-plane thickness t = WIDTH.
BCs: every node on the wall face (x = min x) fixed in x and z.
Loads: 'tip' = total force F spread over the nodes of the tip face (x = max x) by tributary length,
downward; 'mid' = F spread over top-surface nodes within +/- 5 mm of x = a.
Element: B from linear shape functions, D = E/(1-nu^2) [[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]],
K_e = t A B^T D B; sigma = D B u_e; von Mises (plane stress) = sqrt(sx^2 - sx sz + sz^2 + 3 txz^2).
Units: N, mm, MPa.
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from matplotlib.path import Path

NU = 0.35  # PLA Poisson ratio


def mesh(profile, h):
    P = np.asarray(profile, float)
    x0, z0 = P.min(0)
    x1, z1 = P.max(0)
    nx, nz = max(1, int(round((x1 - x0) / h))), max(1, int(round((z1 - z0) / h)))
    hx, hz = (x1 - x0) / nx, (z1 - z0) / nz
    ii, jj = np.meshgrid(np.arange(nx), np.arange(nz), indexing="ij")
    centres = np.c_[x0 + (ii.ravel() + 0.5) * hx, z0 + (jj.ravel() + 0.5) * hz]
    keep = Path(P).contains_points(centres)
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


def solve(profile, width, E, load="tip", a=None, F=1.0, h=1.5):
    xy, tris, (hx, hz) = mesh(profile, h)
    D = E / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    B, A = _b_matrices(xy, tris)
    Ke = width * A[:, None, None] * np.einsum("eki,kl,elj->eij", B, D, B)
    dofs = np.c_[2 * tris[:, 0], 2 * tris[:, 0] + 1, 2 * tris[:, 1], 2 * tris[:, 1] + 1, 2 * tris[:, 2], 2 * tris[:, 2] + 1]
    n = 2 * len(xy)
    K = sp.coo_matrix((Ke.ravel(), (np.repeat(dofs, 6, 1).ravel(), np.tile(dofs, (1, 6)).ravel())), (n, n)).tocsr()
    f = np.zeros(n)
    tol = 1e-6
    if load == "tip":
        sel = np.where(xy[:, 0] >= xy[:, 0].max() - tol)[0]
        zs = xy[sel, 1]
        order = np.argsort(zs)
        sel, zs = sel[order], zs[order]
        w = np.zeros(len(sel))
        if len(sel) == 1:
            w[:] = 1
        else:
            seg = np.diff(zs)
            w[:-1] += seg / 2
            w[1:] += seg / 2
    else:
        top = {}
        for k, (x, z) in enumerate(xy):
            if z > top.get(round(x, 6), (None, -np.inf))[1]:
                top[round(x, 6)] = (k, z)
        sel = np.array([k for x, (k, z) in top.items() if abs(x - a) <= 5.0 + tol])
        w = np.ones(len(sel))
    f[2 * sel + 1] = -F * w / w.sum()
    fixed = np.where(xy[:, 0] <= xy[:, 0].min() + tol)[0]
    fixed_dofs = np.r_[2 * fixed, 2 * fixed + 1]
    free = np.setdiff1d(np.arange(n), fixed_dofs)
    u = np.zeros(n)
    u[free] = spla.spsolve(K[free][:, free].tocsc(), f[free])
    s = np.einsum("kl,elj,ej->ek", D, B, u[dofs])
    vm = np.sqrt(s[:, 0] ** 2 - s[:, 0] * s[:, 1] + s[:, 1] ** 2 + 3 * s[:, 2] ** 2)
    cx = xy[tris, 0].mean(1)
    away = cx >= xy[:, 0].min() + 2 * hx      # skip the clamp-corner singularity (first 2 element columns)
    tip_nodes = np.where(xy[:, 0] >= xy[:, 0].max() - tol)[0]
    return {"xy": xy, "tris": tris, "u": u, "stress": s, "vm": vm, "away": away,
            "peak_vm": float(vm[away].max()), "tip_deflection": float(-u[2 * tip_nodes + 1].mean()),
            "n_elements": int(len(tris)), "h": (hx, hz)}


def cantilever_validation(L=200.0, H=45.0, t=2.5, F=49.05, E=3500.0, sizes=(4.0, 2.0, 1.0), x_probe=20.0):
    """Rectangular cantilever vs beam theory: delta = F L^3 / (3 E I), sigma(x) = 6 F (L - x) / (t H^2)."""
    I = t * H ** 3 / 12
    d_th = F * L ** 3 / (3 * E * I)
    s_th = 6 * F * (L - x_probe) / (t * H ** 2)
    rows = []
    prof = [(0, 0), (L, 0), (L, -H), (0, -H)]
    for h in sizes:
        r = solve(prof, t, E, "tip", F=F, h=h)
        cx = r["xy"][r["tris"], 0].mean(1)
        col = np.abs(cx - x_probe) <= r["h"][0] / 2 + 1e-9
        if not col.any():
            col = np.abs(cx - x_probe) == np.abs(cx - x_probe).min()
        s_fem = float(np.abs(r["stress"][col, 0]).max())
        rows.append({"h_mm": h, "elements": r["n_elements"], "delta_fem": round(r["tip_deflection"], 4),
                     "delta_theory": round(d_th, 4), "delta_err": round(r["tip_deflection"] / d_th - 1, 4),
                     "sigma_fem": round(s_fem, 3), "sigma_theory": round(s_th, 3), "sigma_err": round(s_fem / s_th - 1, 4)})
    return rows
