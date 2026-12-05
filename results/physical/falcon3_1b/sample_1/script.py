from mpl_toolkits.mplot3d import proj3d
import numpy as np

# Define the geometry of the bracket
# The bracket is an extruded side profile
PROFILE = [(x, z) for x in np.linspace(0, 200, 20), z in np.linspace(0, 0, 10)]  # 200 mm deep
WIDTH = 22.0

# Define the projection function for 3D coordinates
def project_profile(x, z, w):
    """
    Project a 2D profile from a 3D coordinate (x, z) onto a 2D plane (x = 0, z = 0).
    """
    return w * (x + z) / 2

# Define the script to create the bracket
def create_bracket():
    """
    Generate the 3D-printed bracket by extruding the side profile along the wall.
    """
    base_coords = np.c_[PROFILE[0][::-1], -PROFILE[1][::-1]]  # Reverse the coordinates for the 2D projection

    for (x, z) in profile:
        z = profile[-1][0]
        proj_x, proj_z = project_profile(x, z, WIDTH)
        z -= (proj_z - profile[-1][0]) / 2

        x_out = x
        z_out = z
        z -= (proj_z - profile[-1][0]) / 2
        x_in = proj_x

        return x_in, z_out

# Call the function to create the bracket
bracket_size = 250  # 250 mm in the x direction (width of the bracket)
bracket_depth = 200  # 200 mm in the z direction (depth of the shelf)

bracket_x, bracket_z = create_bracket()

# The bracket's front edge (z = 0)
front_edge_x = bracket_x * (bracket_depth / (2 * WIDTH))
front_edge_z = bracket_z * (2 * WIDTH)

# Assuming the wall face is at x = 0
front_edge_x *= 2
front_edge_z *= 2

# Return the script
return """
from mpl_toolkits.mplot3d import proj3d
import numpy as np

# Define the geometry of the bracket
# The bracket is an extruded side profile
PROFILE = [(x, z) for x in np.linspace(0, 200, 20), z in np.linspace(0, 0, 10)]  # 200 mm deep
WIDTH = 22.0

# Define the projection function for 3D coordinates
def project_profile(x, z, w):
    """
    Project a 2D profile from a 3D coordinate (x, z) onto a 2D plane (x = 0, z = 0).
    """
    return w * (x + z) / 2

# Define the script to create the bracket
def create_bracket():
    """
    Generate the 3D-printed bracket by extruding the side profile along the wall.
    """
    base_coords = np.c_[PROFILE[0][::-1], -PROFILE[1][::-1]]  # Reverse the coordinates for the 2D projection

    for (x, z) in profile:
        z = profile[-1][0]
        proj_x, proj_z = project_profile(x, z, WIDTH)
        z -= (proj_z - profile[-1][0]) / 2

        x_out = x
        z_out = z
        z -= (proj_z - profile[-1][0]) / 2
        x_in = proj_x

        return x_in, z_out

# Call the function to create the bracket
bracket_size = 250  # 250 mm in the x direction (width of the bracket)
bracket_depth = 200  # 200 mm in the z direction (depth of the shelf)

bracket_x, bracket_z = create_bracket()

# The bracket's front edge (z = 0)
front_edge_x = bracket_x * (bracket_depth / (2 * WIDTH))
front_edge_z = bracket_z * (2 * WIDTH)

# Assuming the wall face is at x = 0
front_edge_x *= 2
front_edge_z *= 2

# Return the script
return """
from mpl_toolkits.mplot3d import proj3d
import numpy as np

# Define the geometry of the bracket
# The bracket is an extruded side profile
PROFILE = [(x, z) for x in np.linspace(0, 200, 20), z in np.linspace(0, 0, 10)]  # 200 mm deep
WIDTH = 22.0

# Define the projection function for 3D coordinates
def project_profile(x, z, w):
    """
    Project a 2D profile from a 3D coordinate (x, z) onto a 2D plane (x = 0, z = 0).
    """
    return w * (x + z) / 2

# Define the script to create the bracket
def create_bracket():
    """
    Generate the 3D-printed bracket by extruding the side profile along the wall.
    """
    base_coords = np.c_[PROFILE[0][::-1], -PROFILE[1][::-1]]  # Reverse the coordinates for the 2D projection

    for (x, z) in profile:
        z = profile[-1][0]
        proj_x, proj_z = project_profile(x, z, WIDTH)
        z -= (proj_z - profile[-1][0]) / 2

        x_out = x
        z_out = z
        z -= (proj_z - profile[-1][0]) / 2
        x_in = proj_x

        return x_in, z_out

"""
