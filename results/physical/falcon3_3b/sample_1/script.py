def design_bracket(profile, width, height):
    """
    Designs a 3D-printed PLA wall shelf bracket.

    Args:
        profile (list of tuples): A list of (x, z) tuples representing the side profile of the bracket in mm.
        width (int): The extrusion thickness in mm.
        height (int): The height of the bracket in mm.

    Returns:
        str: A 3D-printed bracket design in G-code format suitable for a 220x220x250 mm printer.
    """
    # Define G-code commands
    def g_code(x, z, width, height):
        return f"G1 X{x:.1f} Y0 Z{z:.1f} F1000"
    
    # Initialize the G-code string
    g_code_str = ""
    
    # Process each point in the profile
    for x, z in profile:
        g_code_str += g_code(x, z, width, height)
    
    # Add return to the end of the path to close the loop
    g_code_str += f"G0 X0 Y0 Z{height:.1f} F2000"
    
    # Create a unique bracket identifier
    bracket_id = f"Bracket_{len(profile)}"
    
    # Define a typical G-code template for a PLA print
    g_code_template = f"""
    ; {bracket_id}
    L100: G90 ; Use Absolute Coordinates
    L101: M100 S0000000 ; Set Layer Temperature to 0°C (optional)
    L102: M103 ; Set Print Speed to 100 mm/s
    L103: M201 P0.5; Set Print Speed to 0.5 mm/s (for PLA, as PLA is very slow)
    
    L104: M201 P5000; Increase print speed to 5000 mm/s
    L105: G1 F1000; Move to the bottom of the bracket
    L106: G1 X{width} Y0 Z0; Move to the start of the profile
    """ + g_code_str
    
    return g_code_template

# Example usage:
profile = [(0, 0), (50, 50), (100, 0), (150, 50), (200, 0)]
width = 20
height = 250
print(design_bracket(profile, width, height))
