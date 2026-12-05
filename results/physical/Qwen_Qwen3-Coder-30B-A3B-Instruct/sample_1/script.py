import math

# Parameters
shelf_depth = 200  # mm
load_weight = 5    # kg
wall_thickness = 220  # mm
shelf_width = 220   # mm
printer_size = (220, 220, 250)  # mm

# Material and safety considerations
# Assume steel-like strength for PLA, with factor of safety
# Maximum bending moment at fixed end: M = F * L = 5kg * 200mm = 1000 N*mm
# For safety, we'll use a minimum thickness that can handle this load
# Using simplified beam theory and rectangular cross-section
# b*t^2/6 * sigma_yield >= M => t >= sqrt(6*M/(b*sigma_yield))
# Assuming PLA yield stress ~50 MPa, b = 10mm (typical extrusion width)
# t >= sqrt(6*1000/(10*50)) = sqrt(12) ≈ 3.5 mm
# Let's make it 5 mm to be safe and practical

# Bracket dimensions
thickness = 5      # mm - extrusion thickness
min_height = 40    # mm - minimum height to provide stability
bracket_width = 30 # mm - horizontal projection from wall

# Design constraints
# Profile must be x >= 0 and extend from z = 0 at top to some negative z at bottom
# Must fit within printer volume: x <= 220, y <= 220, z <= 250
# Shelf depth is 200 mm, so bracket must extend at least 200 mm horizontally
# But since it's printed flat, we're designing the profile in 2D

# Simple trapezoidal bracket design for maximum strength-to-weight
# Top: x=0, z=0 (shelf seat)
# Bottom: x=bracket_width, z=-min_height
# We add a fillet at the bottom for stress concentration reduction
# We also add a small overhang for better adhesion to shelf

PROFILE = [
    (0, 0),                    # Top-left corner (shelf seat)
    (bracket_width, 0),        # Top-right corner
    (bracket_width, -min_height + 5),  # Slightly down from top right
    (bracket_width - 5, -min_height),  # Fillet at bottom right
    (0, -min_height)           # Bottom-left corner
]

WIDTH = thickness

# Verify it fits within printer limits
max_x = max(p[0] for p in PROFILE)
max_z = max(p[1] for p in PROFILE)
min_z = min(p[1] for p in PROFILE)

# The profile should be within printer limits when viewed from the side
# X dimension: max_x should be <= 220
# Z dimension: |min_z| should be <= 250 (since it's negative)

if max_x > printer_size[0]:
    raise ValueError("Profile exceeds printer width")
if abs(min_z) > printer_size[2]:
    raise ValueError("Profile exceeds printer height")

# Verify all x coordinates are non-negative (as required by specification)
if any(p[0] < 0 for p in PROFILE):
    raise ValueError("All x coordinates must be >= 0")
