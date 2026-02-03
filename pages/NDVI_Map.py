# import os
# import rasterio
# import numpy as np
# from pyproj import Transformer
# import streamlit as st
# import folium
# from streamlit_folium import st_folium
# import geopandas as gpd
# from shapely.geometry import mapping
# import plotly.graph_objects as go
# from PIL import Image
# import tempfile
# from rasterio.mask import mask
# import requests

# # ==================================================
# # CONFIG
# # ==================================================
# CACHE_DIR = "cache"
# os.makedirs(CACHE_DIR, exist_ok=True)

# # 🔧 Google Drive IDs for shapefile components (replace with actual IDs)
# SHAPEFILE_IDS = {
#     "shp": "1ZsrkU-NFH9eG-3osNC5MIRW1mpdm-Tq8",
#     "shx": "1uFiJLm4Vy5OKOBKpq3wuJEw-E0nQtsur",
#     "dbf": "19SddwRnSlwGsPr41h4MNEYuWzCpERUe7",
#     "prj": "1HuoTxBRPFiQ7XL0IrfrpkORYAiojqL-j",
#     "cpg": "1jxmc_sJ18oFVDmFHfNiM5dV9u69TbNS9"
# }

# # NDVI stack file ID
# NDVI_STACK_ID = "1oiHFgBAZiCct7gwLINDb-bwqwRUukuFe"

# NDVI_STACK_PATH = f"{CACHE_DIR}/NDVI_stack.tif"
# SHAPEFILE_PATHS = {ext: f"{CACHE_DIR}/rabi_updated.{ext}" for ext in SHAPEFILE_IDS}

# TIME_LABELS = ["14 Nov", "16 Dec", "25 Jan", "23 Feb"]

# st.set_page_config(page_title="NDVI Map Viewer", layout="wide")
# st.title("🌍 NDVI Map Viewer")

# # ==================================================
# # UTILITIES
# # ==================================================
# @st.cache_data(show_spinner=False)
# def download_from_drive(file_id, output_path):
#     if os.path.exists(output_path):
#         return output_path
#     url = f"https://drive.google.com/uc?id={file_id}"
#     r = requests.get(url, timeout=60)
#     r.raise_for_status()
#     with open(output_path, "wb") as f:
#         f.write(r.content)
#     return output_path

# # ==================================================
# # DOWNLOAD DATA
# # ==================================================
# ndvi_stack_path = download_from_drive(NDVI_STACK_ID, NDVI_STACK_PATH)

# # Download all shapefile components
# for ext, file_id in SHAPEFILE_IDS.items():
#     download_from_drive(file_id, SHAPEFILE_PATHS[ext])

# # Load shapefile with UTF-8 encoding (fix Hindi text issue)
# try:
#     cadastral_gdf = gpd.read_file(SHAPEFILE_PATHS["shp"], encoding="utf-8").to_crs(epsg=4326)
# except Exception:
#     # fallback if encoding fails
#     cadastral_gdf = gpd.read_file(SHAPEFILE_PATHS["shp"]).to_crs(epsg=4326)

# # ==================================================
# # SIDEBAR TOGGLES
# # ==================================================
# mode = st.sidebar.radio("NDVI Extraction Mode", ["Polygon Average", "Pixel Value"])
# show_cadastral = st.sidebar.checkbox("Show Cadastral Overlay", value=True)

# # ==================================================
# # FUNCTION: Convert NDVI RGB raster → Transparent PNG
# # ==================================================
# def ndvi_to_transparent_png(ndvi_stack_path):
#     with rasterio.open(ndvi_stack_path) as src:
#         rgb = src.read([1, 2, 3]).astype("float32")
#         mask_arr = src.read_masks(1)

#         # Normalize
#         min_val, max_val = rgb.min(), rgb.max()
#         if max_val > min_val:
#             rgb = (rgb - min_val) / (max_val - min_val)
#         rgb = (rgb * 255).astype("uint8")

#         rgb = np.transpose(rgb, (1, 2, 0))
#         alpha = np.where(mask_arr > 0, 255, 0).astype("uint8")
#         rgba = np.dstack((rgb, alpha))

#         bounds = src.bounds
#         transformer = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
#         min_lon, min_lat = transformer.transform(bounds.left, bounds.bottom)
#         max_lon, max_lat = transformer.transform(bounds.right, bounds.top)
#         leaflet_bounds = [[min_lat, min_lon], [max_lat, max_lon]]

#     tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
#     Image.fromarray(rgba).save(tmp.name, format="PNG")
#     return tmp.name, leaflet_bounds

# # ==================================================
# # MAP
# # ==================================================
# st.subheader("🗺️ NDVI Overlay + Shapefile")

# png_path, leaflet_bounds = ndvi_to_transparent_png(ndvi_stack_path)

# m = folium.Map(
#     location=[(leaflet_bounds[0][0] + leaflet_bounds[1][0]) / 2,
#               (leaflet_bounds[0][1] + leaflet_bounds[1][1]) / 2],
#     zoom_start=12,
#     tiles="OpenStreetMap"
# )

# # NDVI overlay
# folium.raster_layers.ImageOverlay(
#     image=png_path,
#     bounds=leaflet_bounds,
#     opacity=1.0
# ).add_to(m)

# # Optional cadastral overlay
# if show_cadastral:
#     folium.GeoJson(
#         cadastral_gdf,
#         style_function=lambda x: {"fillColor": "transparent", "color": "black", "weight": 1},
#         highlight_function=lambda x: {"weight": 3, "color": "red"},
#         tooltip=folium.GeoJsonTooltip(
#             fields=["KHASRA_NO", "CROP_NAME", "Area_ha"],
#             aliases=["Khasra No", "Crop", "Area (ha)"]
#         )
#     ).add_to(m)

# map_data = st_folium(m, height=600, width="100%", returned_objects=["last_active_drawing", "last_clicked"])

# # ==================================================
# # NDVI EXTRACTION MODES
# # ==================================================
# if mode == "Polygon Average":
#     st.subheader("🌾 Field NDVI Time Series (Polygon Average)")
#     if map_data and map_data.get("last_active_drawing"):
#         props = map_data["last_active_drawing"]["properties"]
#         selected_khasra = props["KHASRA_NO"]
#         selected_crop = props["CROP_NAME"]

#         st.success(f"Selected Khasra: {selected_khasra} | Crop: {selected_crop}")

#         field = cadastral_gdf[cadastral_gdf["KHASRA_NO"] == selected_khasra]

#         mean_values = []
#         with rasterio.open(ndvi_stack_path) as src:
#             for i in range(src.count):
#                 field_proj = field.to_crs(src.crs)
#                 out, _ = mask(src, field_proj.geometry.apply(mapping), crop=True, indexes=i + 1)
#                 out = np.where(out == src.nodata, np.nan, out)
#                 mean_values.append(np.clip(np.nanmean(out), -1, 1))

#         fig = go.Figure()
#         fig.add_trace(go.Scatter(x=TIME_LABELS, y=mean_values, mode="lines+markers"))
#         fig.update_layout(
#             title=f"NDVI Time Series | Khasra {selected_khasra} ({selected_crop})",
#             yaxis=dict(range=[-1, 1])
#         )
#         st.plotly_chart(fig, use_container_width=True)

# elif mode == "Pixel Value":
#     st.subheader("🌾 NDVI Time Series (Pixel Click)")
#     if map_data and map_data.get("last_clicked"):
#         lat = map_data["last_clicked"]["lat"]
#         lon = map_data["last_clicked"]["lng"]

#         st.success(f"Clicked at Lat: {lat:.6f}, Lon: {lon:.6f}")

#         with rasterio.open(ndvi_stack_path) as src:
#             transformer = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
#             x, y = transformer.transform(lon, lat)

#             pixel_values = []
#             for i in range(src.count):
#                 val = list(src.sample([(x, y)], indexes=i+1))[0][0]
#                 if val == src.nodata:
#                     val = np.nan
#                 pixel_values.append(np.clip(val, -1, 1))

#         fig = go.Figure()
#         fig.add_trace(go.Scatter(x=TIME_LABELS, y=pixel_values, mode="lines+markers"))
#         fig.update_layout(
#             title=f"NDVI Time Series | Pixel ({lat:.4f}, {lon:.4f})",
#             yaxis=dict(range=[-1, 1])
#         )
#         st.plotly_chart(fig, use_container_width=True)
import os
import rasterio
import numpy as np
from pyproj import Transformer
import streamlit as st
import folium
from streamlit_folium import st_folium
import geopandas as gpd
from shapely.geometry import mapping
import plotly.graph_objects as go
from PIL import Image
import tempfile
from rasterio.mask import mask
import gdown   # ✅ use gdown instead of requests

# ==================================================
# CONFIG
# ==================================================
CACHE_DIR = "cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# 🔧 Google Drive IDs for shapefile components (replace with actual IDs)
SHAPEFILE_IDS = {
    "shp": "1ZsrkU-NFH9eG-3osNC5MIRW1mpdm-Tq8",
    "shx": "1uFiJLm4Vy5OKOBKpq3wuJEw-E0nQtsur",
    "dbf": "19SddwRnSlwGsPr41h4MNEYuWzCpERUe7",
    "prj": "1HuoTxBRPFiQ7XL0IrfrpkORYAiojqL-j",
    "cpg": "1jxmc_sJ18oFVDmFHfNiM5dV9u69TbNS9"
}

# NDVI stack file ID
NDVI_STACK_ID = "1oiHFgBAZiCct7gwLINDb-bwqwRUukuFe"

NDVI_STACK_PATH = f"{CACHE_DIR}/NDVI_stack.tif"
SHAPEFILE_PATHS = {ext: f"{CACHE_DIR}/rabi_updated.{ext}" for ext in SHAPEFILE_IDS}

TIME_LABELS = ["14 Nov", "16 Dec", "25 Jan", "23 Feb"]

st.set_page_config(page_title="NDVI Map Viewer", layout="wide")
st.title("🌍 NDVI Map Viewer")

# ==================================================
# UTILITIES
# ==================================================
@st.cache_data(show_spinner=False)
def download_from_drive(file_id, output_path):
    if os.path.exists(output_path):
        return output_path
    gdown.download(id=file_id, output=output_path, quiet=False)
    return output_path

# ==================================================
# DOWNLOAD DATA
# ==================================================
ndvi_stack_path = download_from_drive(NDVI_STACK_ID, NDVI_STACK_PATH)

# Download all shapefile components
for ext, file_id in SHAPEFILE_IDS.items():
    download_from_drive(file_id, SHAPEFILE_PATHS[ext])

# Load shapefile with UTF-8 encoding (fix Hindi text issue)
try:
    cadastral_gdf = gpd.read_file(SHAPEFILE_PATHS["shp"], encoding="utf-8").to_crs(epsg=4326)
except Exception:
    cadastral_gdf = gpd.read_file(SHAPEFILE_PATHS["shp"]).to_crs(epsg=4326)

# ==================================================
# SIDEBAR TOGGLES
# ==================================================
mode = st.sidebar.radio("NDVI Extraction Mode", ["Polygon Average", "Pixel Value"])
show_cadastral = st.sidebar.checkbox("Show Cadastral Overlay", value=True)

# ==================================================
# FUNCTION: Convert NDVI raster → Transparent PNG
# ==================================================
def ndvi_to_transparent_png(ndvi_stack_path):
    with rasterio.open(ndvi_stack_path) as src:
        if src.count >= 3:
            # Multi-band RGB composite
            rgb = src.read([1, 2, 3]).astype("float32")
            mask_arr = src.read_masks(1)
            min_val, max_val = rgb.min(), rgb.max()
            if max_val > min_val:
                rgb = (rgb - min_val) / (max_val - min_val)
            rgb = (rgb * 255).astype("uint8")
            rgb = np.transpose(rgb, (1, 2, 0))
            alpha = np.where(mask_arr > 0, 255, 0).astype("uint8")
            rgba = np.dstack((rgb, alpha))
        else:
            # Single-band NDVI
            ndvi = src.read(1).astype("float32")
            ndvi = np.clip(ndvi, -1, 1)
            ndvi_scaled = ((ndvi + 1) / 2 * 255).astype("uint8")
            alpha = np.where(ndvi != src.nodata, 255, 0).astype("uint8")
            rgba = np.dstack([ndvi_scaled]*3 + [alpha])

        bounds = src.bounds
        transformer = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
        min_lon, min_lat = transformer.transform(bounds.left, bounds.bottom)
        max_lon, max_lat = transformer.transform(bounds.right, bounds.top)
        leaflet_bounds = [[min_lat, min_lon], [max_lat, max_lon]]

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    Image.fromarray(rgba).save(tmp.name, format="PNG")
    return tmp.name, leaflet_bounds

# ==================================================
# MAP
# ==================================================
st.subheader("🗺️ NDVI Overlay + Shapefile")

png_path, leaflet_bounds = ndvi_to_transparent_png(ndvi_stack_path)

m = folium.Map(
    location=[(leaflet_bounds[0][0] + leaflet_bounds[1][0]) / 2,
              (leaflet_bounds[0][1] + leaflet_bounds[1][1]) / 2],
    zoom_start=12,
    tiles="OpenStreetMap"
)

# NDVI overlay
folium.raster_layers.ImageOverlay(
    image=png_path,
    bounds=leaflet_bounds,
    opacity=1.0
).add_to(m)

# Optional cadastral overlay
if show_cadastral:
    folium.GeoJson(
        cadastral_gdf,
        style_function=lambda x: {"fillColor": "transparent", "color": "black", "weight": 1},
        highlight_function=lambda x: {"weight": 3, "color": "red"},
        tooltip=folium.GeoJsonTooltip(
            fields=["KHASRA_NO", "CROP_NAME", "Area_ha"],
            aliases=["Khasra No", "Crop", "Area (ha)"]
        )
    ).add_to(m)

map_data = st_folium(m, height=600, width="100%", returned_objects=["last_active_drawing", "last_clicked"])

# ==================================================
# NDVI EXTRACTION MODES
# ==================================================
if mode == "Polygon Average":
    st.subheader("🌾 Field NDVI Time Series (Polygon Average)")
    if map_data and map_data.get("last_active_drawing"):
        props = map_data["last_active_drawing"]["properties"]
        selected_khasra = props["KHASRA_NO"]
        selected_crop = props["CROP_NAME"]

        st.success(f"Selected Khasra: {selected_khasra} | Crop: {selected_crop}")

        field = cadastral_gdf[cadastral_gdf["KHASRA_NO"] == selected_khasra]

        mean_values = []
        with rasterio.open(ndvi_stack_path) as src:
            for i in range(src.count):
                field_proj = field.to_crs(src.crs)
                out, _ = mask(src, field_proj.geometry.apply(mapping), crop=True, indexes=i + 1)
                out = np.where(out == src.nodata, np.nan, out)
                mean_values.append(np.clip(np.nanmean(out), -1, 1))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=TIME_LABELS, y=mean_values, mode="lines+markers"))
        fig.update_layout(
            title=f"NDVI Time Series | Khasra {selected_khasra} ({selected_crop})",
            yaxis=dict(range=[-1, 1])
        )
        st.plotly_chart(fig, use_container_width=True)

elif mode == "Pixel Value":
    st.subheader("🌾 NDVI Time Series (Pixel Click)")
    if map_data and map_data.get("last_clicked"):
        lat = map_data["last_clicked"]["lat"]
        lon = map_data["last_clicked"]["lng"]

        st.success(f"Clicked at Lat: {lat:.6f}, Lon: {lon:.6f}")

        with rasterio.open(ndvi_stack_path) as src:
            transformer = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
            x, y = transformer.transform(lon, lat)

            pixel_values = []
            for i in range(src.count):
                val = list(src.sample([(x, y)], indexes=i+1))[0][0]
                if val == src.nodata:
                    val = np.nan
                pixel_values.append(np.clip(val, -1, 1))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=TIME_LABELS, y=pixel_values, mode="lines+markers"))
        fig.update_layout(
            title=f"NDVI Time Series | Pixel ({lat:.4f}, {lon:.4f})",
            yaxis=dict(range=[-1, 1])
        )
        st.plotly_chart(fig, use_container_width=True)
