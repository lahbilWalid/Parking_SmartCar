
import geopandas as gpd
import matplotlib.pyplot as plt
from shapely.geometry import Polygon

# Créer un GeoDataFrame avec un polygone
poly = Polygon([(1, 1), (4, 1), (4, 4), (1, 4)])
gdf = gpd.GeoDataFrame({'geometry': [poly]})

# Calculer le centroïde
centroid = gdf.geometry.iloc[0].centroid

# Créer un buffer autour du polygone
buffer = gdf.geometry.iloc[0].buffer(0.5)

# Préparer la figure
fig, ax = plt.subplots()

# Tracer le polygone
gdf.plot(ax=ax, edgecolor='green', facecolor='none', linewidth=2, label='Polygon')

# Tracer le buffer
gpd.GeoSeries([buffer]).plot(ax=ax, edgecolor='red', facecolor='red', alpha=0.3)

# Tracer le centroïde
ax.plot(centroid.x, centroid.y, 'bo', label='Centroid')

# Ajustements
ax.legend()
ax.set_title("Polygon, Buffer and Centroid")
ax.set_aspect('equal')

# Afficher le graphique
plt.show()
