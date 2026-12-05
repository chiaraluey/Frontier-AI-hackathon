# 3D‑printed PLA wall shelf bracket
# ----------------------------------------------------------
# The shelf is 200 mm deep and is designed to hold up to 5 kg on its front edge.
# The bracket is represented as a simple 2‑D polygon (PROFILE) that is extruded
# in the Y direction by the given WIDTH to create the 3‑D model.
#
# Coordinate system:
#   x   : out from the wall (wall face at x = 0)
#   z   : vertical coordinate; top of the bracket is z = 0, positive
#         values are below the top edge.
# ----------------------------------------------------------

# --- extrusion thickness -------------------------------------------------------
# Pla printable thickness.  A width of 10 mm gives a good balance between strength
# and material usage for a PLA bracket of this size.
WIDTH = 10  # in mm

# --- side‑profile of the bracket (simple polygon) -----------------------------
#   Each tuple is (x, z).  The points must be ordered along the perimeter
#   (counter‑clockwise or clockwise – orientation is not critical for a plain list.)
#   The polygon is closed implicitly (the first point repeats as the last by convention).
PROFILE = [
    # 1. TOP left corner where the bracket meets the wall
    (0, 0),          # (x, z)

    # 2. Downward wall leg (vertical support from wall, 15 mm thick)
    (0, -15),

    # 3. Inner wall thickness (5 mm between wall face and support)
    (5, -15),

    # 4. Vertical leg that supports the shelf (35 mm deep into the wall area)
    (5, -35),

    # 5. Horizontal shelf support extending 200 mm out from the wall
    #    (from x=5 to x=205 gives a 200 mm length).
    (205, -35),

    # 6. Slight lip up to provide a more robust front edge
    (205, -15),

    # 7. Outer lip at the very front, 5 mm thick
    (210, -15),

    # 8. Back up to the top flange
    (210, 0),

    # 9. Close the polygon back to the starting point
    #    (implicitly required when extruding, but adding for clarity)
    (0, 0)
]

# End of script
