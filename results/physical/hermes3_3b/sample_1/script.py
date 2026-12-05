PROFILE = (
    (150, 0),
    (150, 20),
    (190, 20),
    (190, 30),
    (130, 30),
    (130, 40),
    (160, 40)
)

WIDTH = 3

def create_shelf_bracket():
    return PROFILE

if __name__ == "__main__":
    shelf_bracket = create_shelf_bracket()
    # The shelf_bracket list contains (x, z) coordinates as tuples
    # To use in 3D printing, adjust the 220x220x250 mm constraint according to the
    # needed profile length to fit your specified profile coordinates.
