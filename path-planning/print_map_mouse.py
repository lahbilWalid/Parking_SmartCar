import geopandas as gpd
import matplotlib.pyplot as plt
import shapely
from shapely.geometry import Point, LineString, box
import numpy as np
import heapq
import pandas as pd  
from shapely.ops import transform
import pyproj
import math
import json
import os
from alert_manager import declencher_alerte

# --- Chargement des fichiers ---
emplacements = gpd.read_file("rdj/Emplacements_v2.shp")
emplacements.set_crs(epsg=4326, inplace=True)

murs = gpd.read_file("rdj/Murs_rebuilt.shp")
murs.set_crs(epsg=4326, inplace=True)

obstacles = gpd.read_file("rdj/Obstacles_rebuilt.shp")
obstacles.set_crs(epsg=4326, inplace=True)


# Reprojection en système métrique (Lambert-93 pour la France métropolitaine)
emplacements = emplacements.to_crs(epsg=2154)
murs = murs.to_crs(epsg=2154)
obstacles = obstacles.to_crs(epsg=2154)

# Taille du véhicule :  environ 1.2 m de large, 2 m de long mais il faut vérifier 
# On simplifie avec un rayon de sécurité de 0.75 m
#SECURITY_MARGIN = 0.00000675  # rayon de sécurité autour des obstacles
#SECURITY_MARGIN = 0.000012  # rayon de sécurité autour des obstacles
SECURITY_MARGIN = 0.75  # rayon de sécurité autour des obstacles

from shapely.ops import unary_union


buffered_murs = murs.buffer(SECURITY_MARGIN)
buffered_obstacles_geom = obstacles.buffer(SECURITY_MARGIN)


if "statut" in emplacements.columns:
    occupes = emplacements[emplacements["statut"] == "occupé"]
    buffered_occupes = occupes.buffer(SECURITY_MARGIN)
    buffered_obstacles_geom = pd.concat([buffered_obstacles_geom, buffered_occupes])

all_obstacles = pd.concat([buffered_murs, buffered_obstacles_geom])


#all_obstacles = buffered_murs.append(buffered_obstacles_geom)
buffered_obstacles = unary_union(all_obstacles)


# --- Couleurs selon statut ---
color_map = {
    "libre": "green",
    "occupé": "red"
}

if "statut" in emplacements.columns:
    couleurs = emplacements["statut"].map(color_map).fillna("gray")
else:
    couleurs = "blue"

# --- Trouver une place libre ---
libres = emplacements[emplacements["statut"] == "libre"]
if len(libres) == 0:
    declencher_alerte("Place indisponible")
    raise Exception("Aucune place libre trouvée.")

# On prend la première place libre
destination_point = libres.geometry.iloc[0].centroid

# --- Coordonnées de départ ---
project = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True).transform
start_point = transform(project, Point(2.233308, 48.821379))  # en mètres
    
# --- Création de la grille ---
minx, miny, maxx, maxy = emplacements.total_bounds
#step = 0.000001  # taille de cellule (ajuster selon ton échelle)
step = 0.25  # taille de cellule (ajuster selon ton échelle)
cols = int((maxx - minx) // step)
rows = int((maxy - miny) // step)

if not shapely.geometry.box(minx, miny, maxx, maxy).contains(start_point):
    raise Exception("Le point de départ est en dehors des limites du shapefile.")
    
if buffered_obstacles.intersects(start_point):
    declencher_alerte("Obstacle détecté")
    raise Exception("Le point de départ est trop proche d’un obstacle (dans la marge de sécurité).")

# Génère la grille navigable
nodes = []
obstacle_union = murs.unary_union.union(obstacles.unary_union)
for i in range(cols):
    if i % 50 == 0:
        print(f"Ligne {i}/{cols}")
    for j in range(rows):
        x = minx + i * step + step / 2
        y = miny + j * step + step / 2
        p = Point(x, y)
        cell = box(x - step/2, y - step/2, x + step/2, y + step/2)
        if not buffered_obstacles.intersects(cell):
            nodes.append((i, j))

# --- Fonction de conversion coordonnées <-> grille ---
def point_to_grid(pt):
    i = int((pt.x - minx) // step)
    j = int((pt.y - miny) // step)
    return (i, j)

def grid_to_point(i, j):
    x = minx + i * step + step / 2
    y = miny + j * step + step / 2
    return Point(x, y)

# --- A* ---
def heuristic(a, b):
    return np.hypot(b[0] - a[0], b[1] - a[1])

def astar(start, goal, nodes):
    open_set = []
    heapq.heappush(open_set, (0, start))
    came_from = {}  # clé: node, valeur: (parent_node, direction)
    g_score = {node: float("inf") for node in nodes}
    g_score[start] = 0
    f_score = {node: float("inf") for node in nodes}
    f_score[start] = heuristic(start, goal)

    while open_set:
        _, current = heapq.heappop(open_set)
        if current == goal:
            path = []
            while current in came_from:
                parent, _ = came_from[current]
                path.append(current)
                current = parent
            path.append(start)
            path.reverse()
            return path

        i, j = current
        neighbors = [(i+dx, j+dy) for dx, dy in 
                     [(-1,0), (1,0), (0,-1), (0,1),
                      (-1,-1), (-1,1), (1,-1), (1,1)]
                     if (i+dx, j+dy) in nodes]

        for neighbor in neighbors:
            dx = neighbor[0] - i
            dy = neighbor[1] - j
            new_dir = (dx, dy)

            # Par défaut, coût 1
            tentative_g = g_score[current] + 1 + 0.5 # test pour rndre les changements de direction plus couteux

            # Si un parent existe, compare la direction actuelle avec la nouvelle
            if current in came_from:
                _, prev_dir = came_from[current]
                if prev_dir != new_dir:
                    tentative_g += 0.5  # 💡 coût du virage (ajuster)

            if tentative_g < g_score[neighbor]:
                came_from[neighbor] = (current, new_dir)
                g_score[neighbor] = tentative_g
                f_score[neighbor] = tentative_g + heuristic(neighbor, goal)
                heapq.heappush(open_set, (f_score[neighbor], neighbor))
    return []

start_grid = point_to_grid(start_point)
end_grid = point_to_grid(destination_point)
if start_grid not in nodes or end_grid not in nodes:
    raise Exception("Point de départ ou d'arrivée hors de la grille navigable.")

path_grid = astar(start_grid, end_grid, set(nodes))
path_coords = [grid_to_point(i, j) for i, j in path_grid]
path_line = LineString(path_coords)
smoothed_path = path_line.simplify(tolerance=step*1.5, preserve_topology=True)


##    -- Calcul des instructions avec les distances réelles --

def compute_kinematic_instructions(path, max_speed=1.39, max_angle_deg=35):
    coords = list(path.coords)
    instructions = []

    vitesse = 0.0  # m/s
    acceleration = 0.5  # m/s²

    for i in range(len(coords)-1):
        x1, y1 = coords[i]
        x2, y2 = coords[i+1]

        dx = x2 - x1
        dy = y2 - y1

        distance = math.hypot(dx, dy)

        # Angle de direction
        angle_rad = math.atan2(dy, dx)
        angle_deg = math.degrees(angle_rad)
        angle_deg = max(min(angle_deg, max_angle_deg), -max_angle_deg)

        # Accélération progressive
        if vitesse < max_speed:
            vitesse = min(vitesse + acceleration, max_speed)

        duree = distance / vitesse if vitesse > 0 else 0

        instructions.append({
            "vitesse_m_s": round(vitesse, 2),
            "angle_deg": round(angle_deg, 2),
            "duree_s": round(duree, 2)
        })

    return instructions
    
    
##         -- Écrire dans un fichier JSON  --

instructions = compute_kinematic_instructions(smoothed_path)

# Détermine le chemin absolu vers le dossier du script
script_dir = os.path.dirname(os.path.realpath(__file__))

# Chemin complet vers instructions.json dans le dossier du script
json_path = os.path.join(script_dir, "instructions.json")

try:
    with open(json_path, "w") as f:
        json.dump(instructions, f, indent=2)
    print(f"[✔] Fichier 'instructions.json' créé avec succès ici : {json_path}")
except Exception as e:
    print(f"[✘] Échec de l’écriture de 'instructions.json' : {e}")

    
    
# --- Tracé ---
fig, ax = plt.subplots(figsize=(12, 12))

emplacements.plot(ax=ax, color=couleurs, edgecolor="black", label="Emplacements")

if "num_place" in emplacements.columns:
    for _, row in emplacements.iterrows():
        if row.geometry and not row.geometry.is_empty:
            c = row.geometry.centroid
            ax.text(c.x, c.y, str(row["num_place"]), ha='center', va='center', fontsize=8, color='white', weight='bold')

murs.plot(ax=ax, color='black', linewidth=2, label='Murs')
obstacles.plot(ax=ax, color='red', alpha=0.5, label='Obstacles')

# Tracer le chemin
x, y = smoothed_path.xy
ax.plot(x, y, color='cyan', linewidth=2, label='Chemin A*')

# Départ / Arrivée
ax.plot(start_point.x, start_point.y, 'o', color='blue', markersize=8, label='Départ')
ax.plot(destination_point.x, destination_point.y, 'o', color='orange', markersize=8, label='Destination')

plt.legend()
plt.axis('equal')
plt.title("Carte du parking avec A*")

from alert_manager import declencher_alerte
from shapely.geometry import Point

# Fonction de détection d'obstacles avec la souris
def detect_obstacle(event):
    if event.xdata is None or event.ydata is None:
        return
    pt = Point(event.xdata, event.ydata)
    if buffered_obstacles.contains(pt):
        declencher_alerte("Obstacle détecté")
    elif "statut" in emplacements.columns:
        for _, row in emplacements.iterrows():
            if row.get("statut") == "occupé" and row.geometry.contains(pt):
                declencher_alerte("Place indisponible")
                break

fig.canvas.mpl_connect('motion_notify_event', detect_obstacle)

plt.show()



