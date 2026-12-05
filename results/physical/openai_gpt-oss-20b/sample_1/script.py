#!/usr/bin/env python3
"""
3D‑Printed PLA wall‑shelf bracket
---------------------------------

* Shelf depth: 200 mm  
* Load: 5 kg (distributed over the 200 mm front edge)  
* Top edge of bracket (z = 0) is the shelf seat  
* Wall face is x = 0  

The bracket is modelled as a simple L‑shaped extrusion described by the
closed polygon *PROFILE* in the XZ plane (x ≥ 0).  The extrusion
thickness in the Y direction is *WIDTH*.

The design purposefully keeps the shape compact so that it fits on
a 220 × 220 × 250 mm printer.  A rectangular L shape (200 mm × 30 mm)
with a 20 mm extrusion width provides sufficient stiffness for the
5 kg load while remaining printable in a single layer.

No external libraries are required; this script only defines the
parametric data that can be imported by a CAD routine.
"""

# Bracket geometry

# The profile is a closed polygon in the XZ plane.
#   x   : distance out from the wall (wall face at x = 0)
#   z   : vertical coordinate (z = 0 is the shelf seat)
#   The order of vertices matters; the last vertex need not repeat the
#   first one because the shape is automatically closed.
PROFILE = [
    (0, 0),          # Start at wall, shelf seat
    (0, -30),        # Downwards vertical arm to wall
    (200, -30),      # Horizontal outwards arm
    (200, 0),        # Up to shelf seat along the far edge
    (0, 0),          # Return to start to close the loop
]

# Extrusion width (thickness in the Y direction) in millimetres.
# The width should be at least 20 mm to give enough material
# for a solid wall‑attachment and a sturdy shelf seat.
WIDTH = 20
