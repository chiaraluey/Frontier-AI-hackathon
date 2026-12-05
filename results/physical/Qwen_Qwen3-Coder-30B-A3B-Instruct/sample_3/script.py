import math

# Parameters
shelf_depth = 200  # mm
load_weight = 5    # kg
wall_thickness = 220  # mm
shelf_width = 220   # mm
printer_size = (220, 220, 250)  # mm

# Safety factor and material properties
safety_factor = 2
material_strength = 40  # MPa for PLA
load_factor = 9.81 * load_weight * safety_factor  # N

# Calculate required thickness based on bending stress
# For a cantilever beam: M = F * L, σ = M * c / I
# I = t * h^3 / 12, c = h/2
# σ = (F * L * h) / (2 * t * h^3 / 12) = 6 * F * L / (t * h^2)
# Solving for t: t = 6 * F * L / (σ * h^2)

h = 20  # assumed height of bracket in mm
L = shelf_depth  # mm
sigma = material_strength * 1000000  # convert MPa to Pa

# Calculate minimum thickness required
t_min = max(1, 6 * load_factor * L / (sigma * h * h))

# Add some margin for safety and manufacturing tolerance
WIDTH = max(3, math.ceil(t_min + 1))

# Define the bracket profile
# Simple triangular profile for structural efficiency
PROFILE = [
    (0, 0),                     # Top left corner
    (WIDTH, 0),                 # Top right corner
    (WIDTH, h),                 # Bottom right corner
    (0, h),                     # Bottom left corner
]

# Ensure the bracket fits within printer limits
if WIDTH > printer_size[0] or h > printer_size[1]:
    raise ValueError("Bracket dimensions exceed printer limits")

# Verify the bracket can support the load
# Simplified verification - ensure we have enough material
min_area = WIDTH * h
required_area = load_factor / (material_strength * 1000000)  # Simplified
if min_area < required_area:
    raise ValueError("Bracket not thick enough to support load")
