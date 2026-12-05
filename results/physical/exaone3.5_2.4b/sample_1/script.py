def define_wall_shelf_bracket():
    # Dimensions and parameters
    shelf_depth = 200  # mm depth of the shelf
    max_load = 5000  # kg maximum load at front edge, converted to Newton for units consistency (assuming g = 9.81)
    printer_size = (220, 220, 250)  # mm x mm x mm for printer dimensions
    width_extrusion = 3.5  # mm thickness of the extrusion for structural integrity (standard PLA value)
    
    # Define the profile points parametrically (simplified polygonal shape)
    PROFILE = [
        (-10, 0),  # Starting point, assumes bracket extends slightly outward from wall origin
        (10, 0),   # Left to right extension, centered on depth
        (10, width_extrusion),  # Bottom part extending vertically
        (-10, width_extrusion), # Mirrored to complete square shape
        (-10, 0)   # Closing point mirroring starting point
    ]
    
    return {
        'PROFILE': PROFILE,
        'WIDTH': width_extrusion  # Extrusion width in mm
    }

# Example usage to retrieve bracket parameters
bracket_params = define_wall_shelf_bracket()
print("Bracket Profile Points (x, z):", bracket_params['PROFILE'])
print("Extrusion Width (mm):", bracket_params['WIDTH'])
