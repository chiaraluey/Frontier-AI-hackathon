import math

PROFILE = [
    (0, 0),  # wall
    (150, -50),  # left edge of shelf
    (200, 0),  # shelf seat
    (200, 50),  # right edge of shelf
    (150, 0)  # left edge of shelf
]

WIDTH = 2.5  # in mm

def calculate_length(x):
    return math.sqrt((x - 150)**2 + 50**2)

def calculate_width(x):
    if x < 150:
        return (200 - x) * 50 / 150
    elif x > 150:
        return (200 - x) * 50 / 150
    else:
        return 0

def calculate_bracket_angle(x):
    if x < 150:
        return math.atan(50 / (200 - x))
    elif x > 150:
        return math.atan(50 / (200 - x))
    else:
        return 0

def calculate_bracket_length(x):
    angle = calculate_bracket_angle(x)
    return math.sqrt(x**2 + 50**2)

def print_bracket(length, x, y):
    # print left side
    print(f" M190 S{WIDTH} 60")
    for i in range(100):
        t = i / 100
        x_t = x * t + 150
        z_t = -50 * t
        y_t = 0
        print(f" G1 F100 X{x_t:.2f} Y{y_t:.2f} Z{z_t:.2f}")
    print(f" G92 E0")
    print(f" M104 S100")
    # print left edge of shelf
    print(f" M190 S{WIDTH} 60")
    for i in range(100):
        t = i / 100
        x_t = x * t + 150
        z_t = -50 * t + 50
        y_t = 0
        print(f" G1 F100 X{x_t:.2f} Y{y_t:.2f} Z{z_t:.2f}")
    print(f" G92 E0")
    print(f" M104 S100")
    # print shelf
    print(f" M190 S{WIDTH} 60")
    for i in range(200):
        t = i / 200
        x_t = x + 150 * t
        z_t = -50 * t
        y_t = 0
        print(f" G1 F100 X{x_t:.2f} Y{y_t:.2f} Z{z_t:.2f}")
    print(f" G92 E0")
    print(f" M104 S100")
    # print right edge of shelf
    print(f" M190 S{WIDTH} 60")
    for i in range(100):
        t = i / 100
        x_t = x * t + 150
        z_t = -50 * t
        y_t = 0
        print(f" G1 F100 X{x_t:.2f} Y{y_t:.2f} Z{z_t:.2f}")
    print(f" G92 E0")
    print(f" M104 S100")
    # print right side
    print(f" M190 S{WIDTH} 60")
    for i in range(100):
        t = i / 100
        x_t = x * t + 150
        z_t = -50 * t
        y_t = 0
        print(f" G1 F100 X{x_t:.2f} Y{y_t:.2f} Z{z_t:.2f}")
    print(f" G92 E0")
    print(f" M104 S100")
    # print top plate
    print(f" M190 S{WIDTH} 60")
    for i in range(100):
        t = i / 100
        x_t = x + 150 * t
        z_t = 0
        y_t = 0
        print(f" G1 F100 X{x_t:.2f} Y{y_t:.2f} Z{z_t:.2f}")
    print(f" G92 E0")
    print(f" M104 S100")

print_bracket(150, 0, 60)
