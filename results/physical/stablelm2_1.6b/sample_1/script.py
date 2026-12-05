import numpy as np

def create_profile(x, z):
    return [(x, 0), (x, z)]  # Simple polygon with x>=0 out from the wall, top edge at z=0

def profile_to_mm(profile):
    x, z = profile
    width = z - 0  # Wall height, assuming the back face is flat

    return (width + 10) * x  # Scale the x-coordinate by a factor to get the corresponding length in mm

x = 5
z = 0

profile = create_profile(x, z)
width = profile[1][1]

print(f"Profile coordinates: {profile}")
mm_length = profile_to_mm(profile)
print(f"Scale the x-coordinate by {mm_length//width} to get the corresponding length in mm.")
