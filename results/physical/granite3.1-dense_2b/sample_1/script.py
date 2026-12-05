# Define the bracket as a list of (x, z) coordinates for the extruded side profile
PROFILE = [
    (0, 0),  # Start point on the wall face (x = 0)
    (220, 0),  # Point at the shelf's front edge (x = 220)
    (220, 250),  # Point on the top edge (z = 250)
    (0, 250),  # Point back to the wall face (z = 0)
]

# Set the extrusion thickness in mm (width of the shelf bracket)
WIDTH = 20  # Adjust this value as needed for your printer

# Calculate the depth of the bracket as the distance between the start and end points
BRIDGE_DEPTH = sum(abs(p[0] - q[0]) for p, q in zip(PROFILE[1:], PROFILE))

# Print the bracket design as a list of (x, z) coordinates for extrusion
print("Bracket Design:")
for x, z in PROFILE:
    if x >= 0:
        print(f"Extrude {WIDTH} mm at ({x}, {z}).")
print(f"Stop extruding at ({PROFILE[-1][0]}, 0).")

# Print the total depth of the bracket
print(f"\nTotal depth of the bracket: {BRIDGE_DEPTH} mm")
