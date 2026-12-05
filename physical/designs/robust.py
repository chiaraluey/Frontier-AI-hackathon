# Tapered solid gusset: 120 mm deep at the wall, 20 mm at the shelf tip, 14 mm thick,
# with an 8 mm flat foot so no knife-edge corner prints thinner than 1.2 mm.
DEPTH, ROOT_H, TIP_H, FOOT, WIDTH = 200.0, 120.0, 20.0, 8.0, 14.0
PROFILE = [(0, 0), (DEPTH, 0), (DEPTH, -TIP_H), (FOOT, -ROOT_H), (0, -ROOT_H)]
