# 3D‑printed PLA wall shelf bracket design
#
# The bracket holds a 200 mm deep, 5 kg front–edge shelf.
# The extruded side profile is defined in the XY plane.
#   * The wall face is along x = 0.
#   * The top of the bracket (shelf seat) is at z = 0.
#   * All z‑coordinates are measured downwards (z ≤ 0).
#   * WIDTH is the extrusion thickness in the Y direction
#     (the print lies flat on this face).

# Extrusion thickness (Y direction)
WIDTH = 10  # mm

# 2‑D polygon (list of (x, z) tuples, clockwise or counter‑clockwise)
PROFILE = [
    # Start at the top left corner on the wall
    (0, 0),
    # Wall vertical cutaway
    (0, -15),
    # Wall thickness (inner lip)
    (5, -15),
    # Vertical support extending under the shelf
    (5, -35),
    # Horizontal shelf support extending 200 mm from the wall
    (205, -35),  # 200 mm front + 5 mm extra to close polygon
    # Slight lip up at the front to aid shelf insertion
    (205, -15),
    # Outer lip thickness
    (210, -15),
    # Back up to the top of the bracket
    (210, 0),
    # Close the polygon back to the start point
    (0, 0),
]
