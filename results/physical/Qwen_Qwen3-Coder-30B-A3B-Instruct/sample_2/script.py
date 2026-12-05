import math

# Parameters
shelf_depth = 200  # mm
load_weight = 5    # kg
wall_thickness = 220  # mm
shelf_width = 220   # mm
printer_bed_size = (220, 220, 250)  # mm

# Safety factor and material properties
safety_factor = 2
max_bending_stress = 40  # MPa for PLA
beam_width = 10  # mm - typical PLA extrusion width
beam_height = 3  # mm - estimated thickness

# Calculate required moment of inertia for strength
# For a rectangular beam: M = sigma * I / (h/2)
# Where M is bending moment, sigma is stress, I is moment of inertia, h is height
# I = b*h^3/12 for rectangular cross-section
# M = w*L where w is load per unit length, L is length
# We'll simplify by assuming point load at end
# Load at end = 5kg * 9.81 m/s^2 = 49.05 N
# Moment = 49.05 N * 0.2 m = 9.81 Nm = 9810 Nmm
# Rearranging: I = (M * h) / (2 * sigma)
# I = (9810 * 3) / (2 * 40) = 367.875 mm^4
# For rectangle: I = b*h^3/12 = b*3^3/12 = 27b/12 = 9b/4
# So: 9b/4 = 367.875 => b = 163.5 mm (too wide!)
# This means we need to increase the height, not the width
# Let's instead use beam theory with proper geometry

# Let's approach this differently:
# We want the bracket to support 5kg at 200mm distance
# Assume the bracket is fixed at the wall, cantilevered
# Bending moment = F * L = 5 * 9.81 * 200 = 9810 Nmm

# Required section modulus S = M / sigma = 9810 / 40 = 245.25 mm^3
# For rectangular section S = bh^2/6
# Using beam_width = 10mm: h = sqrt(6*S/b) = sqrt(6*245.25/10) = sqrt(147.15) ≈ 12.1 mm
# That's too thick! Let's design based on structural efficiency and printing constraints.

# For a cantilever bracket with uniform thickness but variable depth:
# A simple efficient bracket would be:
# - Wide base at wall (thickness = 10mm)
# - Gradually tapering toward the shelf edge
# - Height needs to be sufficient for bending resistance

# We'll make it rectangular with increasing height
# To keep within 220x220x250 limits, we'll limit the total width to 100mm
# This is still conservative but keeps it printable

# Simplified approach:
# Make a triangular bracket that tapers from base to shelf edge
# Use standard dimensions that are structurally adequate
# Width will vary from 10mm to 100mm over the depth

# Create the profile
PROFILE = [
    (0, 0),                          # Shelf seat top left
    (0, 20),                         # Vertical rise
    (30, 50),                        # Taper to wider base
    (100, 50),                       # Bottom of bracket
    (100, 0)                         # Back to shelf seat bottom right
]

# Extrusion thickness - how thick the bracket is in the third dimension
WIDTH = 10  # mm

# Check if dimensions fit within printer bed
total_width = max(p[0] for p in PROFILE)
if total_width > printer_bed_size[0] or max(p[1] for p in PROFILE) > printer_bed_size[1]:
    raise ValueError("Bracket dimensions exceed printer bed size")
