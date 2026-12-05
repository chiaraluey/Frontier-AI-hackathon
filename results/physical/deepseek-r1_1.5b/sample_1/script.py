import scipy.interpolate
import matplotlib.pyplot as plt

def create_shelf_profile(profile_points, width_mm):
    """Create a side profile from a set of points and extrude to a given width.
    
    Args:
        profile_points: List of (x, z) tuples defining the profile.
        width_mm: Extrusion thickness in mm.
        
    Returns:
        (x, z) coordinates of the profile at the surface (x=0 face).
    """
    x = range(len(profile_points) + 1)
    z = scipy.interpolate.interp(x, profile_points, [0.0]*len(profile_points)+[0.0])
    
    surface_points = [(0, z_i) for z_i in z]
    
    return surface_points

def calculate_mass(profile_points, thickness_mm):
    """Calculate the mass of the shelf based on its profile.
    
    Args:
        profile_points: List of (x, z) tuples defining the profile.
        thickness_mm: Extrusion thickness in mm.
        
    Returns:
        Mass in grams, rounded to nearest integer.
    """
    from scipy.integrate import quad
    import math

    def area(x):
        return quad(lambda z: 1.0, profile_points[0][0], profile_points[-1][0])[0]
    
    total_area = area(thickness_mm / 100.0)
    volume = total_area * thickness_mm
    density = 0.9 g/cm³ (approximate density of PLA)
    
    mass = volume * 1000 * density / 1000  # Convert to grams
    
    return round(mass)

def print_profile(x, z, width_mm=250, thickness_mm=250):
    """Print the profile to a specified thickness.
    
    Args:
        x: The width (x) dimension in mm.
        z: The depth (z) dimension in mm.
        thickness_mm: Extrusion thickness in mm.
        
    Raises:
        ValueError: If the printed thickness is incompatible with the wall face dimensions.
    """
    if x < width_mm or z < thickness_mm:
        raise ValueError("Printed thickness must match the wall face dimensions.")

    if x < width_mm:
        raise ValueError("Printed thickness must match the wall face dimensions.")

    print(f"Printed dimensions: x={width_mm}mm (width), z={thickness_mm}mm (thickness)")
    plt.figure()
    plt.plot(x, z, 'b-', linewidth=2)
    plt.xlabel('x (mm)', fontsize=10)
    plt.ylabel('z (mm)', fontsize=10)
    plt.title('Profile of Shelf Profile', fontsize=14)
    plt.grid(True)
    plt.show()

def main():
    """Main function to create and print the shelf profile."""
    x = 220  # Print width (x) dimension in mm
    thickness_mm = 250  # Extrusion thickness in mm
    profile_points = [(0, 0), (250, 0), (250, 200), (0, 200)]  # Rectangle profile
    
    surface_points = create_shelf_profile(profile_points, thickness_mm)
    print_profile(x, z=surface_points[-1][1])
    
    mass = calculate_mass(profile_points, thickness_mm)
    print(f"Mass: {mass} grams")

if __name__ == "__main__":
    main()
