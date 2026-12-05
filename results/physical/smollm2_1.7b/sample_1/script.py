from __future__ import annotations

from typing import List
import math

class WallShelfBracket:
    def __init__(self, profile: List[tuple[float, float]], width: float):
        self.profile = profile
        self.width = width
        self.depth = max(profile, key=lambda x: x[0])[0] - width
        self.center = (width + 0.5 * self.depth, 0)

    def project_on_wall(self, x: float, z: float) -> tuple[float, float]:
        return x, max(0, z - self.center[1] - self.depth / 2)

    def project_on_shelf(self, x: float, z: float) -> tuple[float, float]:
        return x, max(0, z - self.center[1] - self.depth / 2)

# Create a wall profile for a 200 mm deep bracket
# With 5 kg weight on the front edge at z = 0
# 220x220x250 mm printer, 220 mm as the wall height
wall_profile = [
    (0, 0),
    (0, 200),
    (0, 220),
    (0, 220),
    (0, 220),
    (0, 200),
    (0, 0),
]

# Extrude the profile to create the bracket
# Width is 220 mm
bracket = WallShelfBracket(wall_profile, 220)

# Find the minimum x-coordinate, representing the distance from the wall
min_x = min(bracket.profile, key=lambda x: x[0])[0]

# Find the maximum z-coordinate, representing the depth
max_z = max(bracket.profile, key=lambda x: x[0])[0]

# Define the extrusion thickness
extrusion_thickness = 5

# Define the x and y coordinates for the bracket
bracket_coordinates = []

# Loop through the extrusion thickness for the bracket
for i in range(1, max_z, extrusion_thickness):
    bracket_coordinates.append([
        bracket.project_on_wall(min_x + i, 0),
        bracket.project_on_wall(min_x + i, max_z - i),
    ])

# Define the x and y coordinates for the wall (bottom)
wall_coordinates = []
for i in range(extrusion_thickness, max_z, extrusion_thickness):
    wall_coordinates.append([
        bracket.project_on_wall(min_x, i),
        bracket.project_on_wall(min_x + i, max_z - i),
    ])

# Define the x and y coordinates for the wall (top)
top_coordinates = []
for i in range(0, max_z, extrusion_thickness):
    top_coordinates.append([
        bracket.project_on_shelf(min_x + i, 0),
        bracket.project_on_shelf(min_x + i, max_z - i),
    ])

# Print the bracket coordinates
for point in bracket_coordinates:
    print(f"bracket_coordinates: {point}")

for point in wall_coordinates:
    print(f"wall_coordinates: {point}")

for point in top_coordinates:
    print(f"top_coordinates: {point}")
