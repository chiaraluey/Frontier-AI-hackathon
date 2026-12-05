def create_bracket_profile(z):
    # Define the top edge as a simple polygon (rectangle) with rounded corners
    # z=0, x=0 to x=220
    return [(x, 0) for x in range(0, 221)] + [(220, 0), (0, 0)]
    
def create_bracket_width(w):
    return [w, w, w, w, w, w]

def main():
    # Define the top edge of the bracket (z=0, x=0 to x=220, rectangle)
    PROFILE = [(x, 0) for x in range(0, 221)] + [(220, 0), (0, 0)]
    
    # Define the width of the extrusion/thickness in mm (to be printed lying flat)
    WIDTH = 5
    
    # Generate the 3D-printed profile (extruded side profile)
    BRACKET_PROFILE = create_bracket_profile(0)
    BRACKET_WIDTH = create_bracket_width(WIDTH)
    
    # Print the bracket profile in the required format
    for layer in range(1, 251):
        print(f"Layer {layer}:")
        for x in range(221):
            z_value = layer - 1
            for i in range(6):
                if PROFILE[x][1] == z_value:
                    print(f"  {BRACKET_WIDTH[i]} mm {BRACKET_WIDTH[(i+1) % 6] mm} mm")
                else:
                    print("  Skipped this layer")

if __name__ == "__main__":
    main()
