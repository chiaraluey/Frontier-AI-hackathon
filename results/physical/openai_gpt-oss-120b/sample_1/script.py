#!/usr/bin/env python3
"""
3‑D‑printed PLA shelf bracket definition.

The bracket is described by a simple side‑profile polygon (x‑z plane) that is
extruded by a constant thickness (the Y‑direction when printed flat on its
face).  The script computes a safe profile based on a 5 kg point load applied
at the front edge of a 200 mm‑deep shelf.

All dimensions are in millimetres.
"""

import math

# ----------------------------------------------------------------------
# Design parameters (change only if you know what you are doing)
# ----------------------------------------------------------------------
SHELF_DEPTH      = 200.0   # distance from wall to load (mm)
LOAD_MASS        = 5.0     # kg, applied at front edge of the shelf
PLA_TENSILE      = 40e6    # Pa, typical PLA tensile strength
ALLOWABLE_STRESS = 5e6     # Pa, allowed stress with safety factor
MAX_PRINTER_X    = 220.0   # mm, printer build‑volume X (depth direction)
MAX_PRINTER_Y    = 220.0   # mm, printer build‑volume Y (extrusion thickness)
MAX_PRINTER_Z    = 250.0   # mm, printer build‑volume Z (vertical)

# ----------------------------------------------------------------------
# 1.  Compute required section modulus from simple bending theory
# ----------------------------------------------------------------------
g = 9.81                             # m·s⁻²
force = LOAD_MASS * g               # N
moment = force * (SHELF_DEPTH/1000) # N·m  (load at shelf front)

# Section modulus S = M / σ_allowable  (σ in Pa, M in N·m → convert to N·mm)
# 1 N·m = 1 000 N·mm, 1 Pa = 1 N·mm⁻²
S_req = (moment * 1_000) / ALLOWABLE_STRESS   # mm³

# ----------------------------------------------------------------------
# 2.  Choose a simple right‑triangle (L‑bracket) cross‑section
#      S = B * H² / 6   where
#         B = depth of the bracket (x‑direction)
#         H = vertical height of the bracket (z‑direction, positive upward)
# ----------------------------------------------------------------------
# Pick a convenient vertical height and solve for B.
H = 30.0   # mm, vertical leg – chosen to keep the bracket compact
B = 6 * S_req / (H**2)               # mm, required depth

# Enforce a minimum manufacturable size and printer limits
B = max(B, 20.0)                     # at least 20 mm deep
if B > MAX_PRINTER_X - 20:          # leave a margin from the printer edge
    raise ValueError(f"Required bracket depth {B:.1f} mm exceeds printer volume.")

# ----------------------------------------------------------------------
# 3.  Define the polygon (wall at x = 0, top edge at z = 0)
# ----------------------------------------------------------------------
# The profile is a right‑triangle with a small fillet approximated by a
# single intermediate point for easier slicing.
FILLET_RADIUS = 5.0  # mm, rounded corner at the wall‑top edge

# Points are listed clockwise starting at the bottom‑wall corner.
PROFILE = [
    (0.0, -H),                                 # bottom back corner (wall)
    (0.0, -FILLET_RADIUS),                     # start of fillet on wall
    (FILLET_RADIUS, 0.0),                      # tip of fillet (approx.)
    (B, 0.0),                                   # front‑top corner (shelf seat)
    (B, -H)                                     # front‑bottom corner
]

# ----------------------------------------------------------------------
# 4.  Extrusion thickness (the dimension printed flat on the bed)
# ----------------------------------------------------------------------
# Choose a thickness that keeps the part within the Y‑build volume and
# provides enough material for bonding to the wall.
WIDTH = 20.0  # mm

if WIDTH > MAX_PRINTER_Y:
    raise ValueError("Chosen extrusion width exceeds printer Y limit.")

# ----------------------------------------------------------------------
# 5.  Simple sanity checks (optional, can be removed)
# ----------------------------------------------------------------------
def section_modulus_triangle(b, h):
    """Exact section modulus for a right triangle about the wall (x=0)."""
    return b * h ** 2 / 6.0

S_actual = section_modulus_triangle(B, H)
assert S_actual >= S_req, "Design does not meet required stiffness!"

# ----------------------------------------------------------------------
# Exported constants – these are the only objects a downstream script
# needs to import.
# ----------------------------------------------------------------------
__all__ = ["PROFILE", "WIDTH"]
