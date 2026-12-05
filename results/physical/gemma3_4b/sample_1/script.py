def design_shelf_bracket():
    """
    Designs a 3D-printed PLA wall shelf bracket parametrically.

    Returns:
        tuple: A tuple containing the profile and width of the bracket.
    """

    # Dimensions (in mm) - adjusted for 220x220x250 printer and 200mm deep shelf
    shelf_depth = 200
    shelf_load = 5000  # 5 kg in Newtons (approximate)
    wall_thickness = 20  # Wall thickness for safety
    
    # Bracket dimensions - these are estimations, refined by calculations
    bracket_width = 30
    bracket_height = 75 
    bracket_depth = 75 
    
    # Profile - a simple polygon.  This needs to be refined based on load and safety factor.
    # It's a basic, robust shape. More complex shapes could be added for aesthetics.
    # The polygon is defined as a series of (x, z) coordinates.
    # x is the distance from the wall (x=0)
    # z is the height from the shelf seat (z=0)
    PROFILE = [
        (0, -10),
        (bracket_width, -10),
        (bracket_width, -40),
        (30, -40),
        (30, -75),
        (0, -75)
    ]

    WIDTH = 30  # Extrusion thickness

    return PROFILE, WIDTH


if __name__ == "__main__":
    profile, width = design_shelf_bracket()
    print(f"Profile: {profile}")
    print(f"Width: {width}")
