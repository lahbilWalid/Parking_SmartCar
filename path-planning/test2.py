
from shapely.geometry import LineString, Polygon
import matplotlib.pyplot as plt

# Créer un LineString et un Polygon
line = LineString([(0, 0), (2, 1), (4, 0)])
polygon = Polygon([(1, 1), (3, 1), (3, 3), (1, 3)])

buffered_line = line.buffer(0.5)

# Préparer la figure
fig, ax = plt.subplots()

# Tracer le LineString
x_line, y_line = line.xy
ax.plot(x_line, y_line, color='blue', linewidth=2, label='LineString')

# Tracer le Polygon
x_poly, y_poly = polygon.exterior.xy
ax.plot(x_poly, y_poly, color='green', linewidth=2, label='Polygon')


x_buf, y_buf = buffered_line.exterior.xy
ax.plot(x_buf, y_buf, color='red', linewidth=2, label='Buffer')
ax.fill(x_buf, y_buf, color='red', alpha=0.3)  # Remplir la zone du buffer


# Ajouter des détails
ax.set_title("Visualisation de LineString et Polygon")
ax.legend()
ax.set_aspect('equal')

# Sauvegarder la figure
plt.savefig("geometry_visualization.png")

print("La visualisation des objets géométriques a été enregistrée dans 'geometry_visualization.png'.")
