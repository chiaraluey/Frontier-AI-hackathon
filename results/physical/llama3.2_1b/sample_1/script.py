import math

WIDTH = 2
EPSILON = 1e-6

def calculate extrusion_radius(profile):
    """Calculate extrusion radius from given profile."""
    min_edge = min(profile, key=lambda x: x[0])[0]
    return (max(0, min_edge - WIDTH) / 2 + EPSILON) / WIDTH

def calculate_extrude_length(profile, extrusion_radius):
    """Calculate extrude length for given profile."""
    min_edge = min(profile, key=lambda x: x[0])[0]
    return (max(0, min_edge - WIDTH) + EPSILON) / WIDTH

def get_bracket_parameters(length):
    """Get bracket parameters."""
    x = 0
    for i, edge_length in enumerate(length):
        y = edge_length * calculate_extrude_length(profile, calculate_extrusion_radius(profile), x)
        x += y + 1
    return [x, y]

PROFILE = [(x, y) for x in range(220) for y in range(220)]
WIDTH = calculate_extrude_length(PROFILE, WIDTH)
bracket_parameters = get_bracket_parameters(WIDTH)
print([bracket_parameters[i] for i in range(6)])  # front edge, shelf seat, top edge
