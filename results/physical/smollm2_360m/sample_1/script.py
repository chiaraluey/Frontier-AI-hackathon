import math

def bracket(x, z, PROFILE, thickness, height):
    """
    Generate a 3D-printed PLA wall shelf bracket.

    Parameters:
    x: x coordinate (z >= 0 out from the wall face).
    z: height of the top face.
    PROFILE: extrusion profile in mm, [x, z].
    thickness: extrusion thickness in mm.
    height: height of the shelf, in mm.

    Returns:
    A 3D-printed bracket face.
    """
    x, z = x + z, z + thickness  # offset x and z from wall face
    return PROFILE + [(x, z)]

def draw_bracket(x, z, width):
    """
    Draw the 3D-printed bracket on a line graph (z=0) in mm.
    Parameters:
    x, z: x, z coordinate.
    width: extrusion thickness in mm.

    Returns:
    A 3D-printed bracket face (x, z).
    """
    y, z = x, width
    return [(x, z)] + [[y, z]]
