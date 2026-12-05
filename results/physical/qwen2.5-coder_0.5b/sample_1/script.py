from sympy import symbols, solve, diff, integrate

# Define the variables
x, z = symbols('x z')

# Define the profile of the shelf
PROFILE = [(x, z), (x, 0), (0, z), (0, 0), (0, 0)]

# Define the extrusion thickness
WIDTH = 220  # in mm

# Define the parametric equations for the shelf
x = symbols('x')
y = symbols('y')
z = symbols('z')
s = symbols('s')

# Define the extrusion function
extraction = WIDTH * integrate(1, (s, 0, 1))

# Parametric equations for the shelf wall
wall = [PROFILE[i] + extraction * (PROFILE[i + 1] - PROFILE[i]) for i in range(len(PROFILE) - 1)]

# Define the constraint that the shelf must fit within a 220x220x250 mm printer
constraint = (wall[0][0] - 0)**2 + (wall[0][1] - 0)**2 + (wall[0][2] - 0)**2 <= 220**2 + 220**2 + 250**2

# Solve the constraint
solution = solve(constraint, (x, y, z), dict=True)

# Print the solution
print(solution)
