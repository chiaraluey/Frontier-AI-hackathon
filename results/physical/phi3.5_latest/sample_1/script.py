# Define the profile as a list of (x, z) coordinates in mm, with the top edge at z = thy
PROFILE = [
    (0, 0),   # Bottom left corner
    (220, 0), # Bottom right corner
    (220, 50), # Top right corner
    (0, 50),   # Top left corner
]

# Define the extrusion width in mm
WIDTH = 5

# Function to generate the bracket geometry
def generate_bracket_geometry():
    bracket_geometry = []

    # Iterate over each segment in the profile
    for i in range(len(PROFILE)):
        start_point = PROFILE[i]
        end_point = PROFILE[(i + 1) % len(PROFILE)]  # Wrap around to the first point after the last

        # Extend each line segment to the specified width
        for j in range(WIDTH):
            # Calculate the intermediate point
            interpolated_point = (
                start_point[0] + (end_point[0] - start_point[0]) * j / WIDTH,
                start_point[1] + (end_point[1] - start_point[1]) * j / WIDTH
            )

            # Add the point to the bracket geometry
            bracket_geometry.append(interpolated_point)

    return bracket_geometry

# Generate and print the bracket geometry
bracket_geometry = generate_bracket_geometry()
for point in bracket_geometry:
    print(point)
