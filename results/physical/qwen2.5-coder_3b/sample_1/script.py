def generate_bracket(width):
    # Define the basic dimensions and structure of the bracket
    depth = 200
    shelf_seat = (depth / 2, 0)
    wall_edge = (depth, 0)
    bracket_edge = (width, 0)
    shelf_top_edge = (depth / 2, depth)
    wall_top_edge = (depth, depth)

    # Define the profiles for each side of the bracket
    top_profile = [shelf_seat, bracket_edge, wall_edge]
    front_profile = [shelf_seat, bracket_edge, shelf_top_edge]
    back_profile = [shelf_seat, wall_top_edge, bracket_edge]
    bottom_profile = [wall_top_edge, bracket_edge, shelf_top_edge]

    # Return the profiles as a dictionary
    return {
        'top': top_profile,
        'front': front_profile,
        'back': back_profile,
        'bottom': bottom_profile
    }

# Example usage:
bracket = generate_bracket(width=30)
print(bracket)
