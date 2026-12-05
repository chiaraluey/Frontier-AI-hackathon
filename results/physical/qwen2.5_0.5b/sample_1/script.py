import math
from matplotlib import pyplot as plt

# Define the extrusion parameters for the wall face
EXTRUSION = (10, 10)
# Define the side profile in the extrusion plane
PROFILE = [(200 - 10, 10), (100 - 10, 10), (80 - 10, 10), (60 - 10, 10), (40 - 10, 10),
           (20 - 10, 10), (0 - 10, 10), (20 - 10, 10), (10 - 10, 10)]

# Define the face width for the wall face
WIDTH = 200

# Define the extrusion thickness
EXTRUSION = (EXTRUSION[0] - EXTRUSION[2]) / 2  # 50% reduction

# Calculate the position of the face on the wall
face_position = (EXTRUSION[1] - WIDTH / 2, WIDTH / 2)

# Calculate the extrusion width and depth
extrusion_width = EXTRUSION[1] - EXTRUSION[0]
extrusion_depth = EXTRUSION[1] - EXTRUSION[3]

# Plot the side profile in the extrusion plane
plt.figure(figsize=(10, 10))
plt.plot(*map(lambda x: (x[0], x[1]), EXTRUSION), label='Wall face')
plt.plot(*map(lambda x: (face_position[0], x[1]), EXTRUSION), label='Top edge of the bracket')
plt.plot(*map(lambda x: (EXTRUSION[0], x[1]), EXTRUSION), label='Side of the wall', linestyle='--')
plt.xlabel('x (mm)')
plt.ylabel('z (mm)')
plt.title('Extruded wall face with bracket')
plt.legend()
plt.grid(True)
plt.show()

# Function to calculate the position of the wall face on the printer
def calculate_wall_face_position(width, height):
    wall_face_position = (width - 10, height)
    return wall_face_position

wall_face_position = calculate_wall_face_position(WIDTH, EXTRUSION[1])
print(f"The position of the wall face on the printer is: {wall_face_position}")
