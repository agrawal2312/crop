
import streamlit as st
import rasterio
import numpy as np
import plotly.graph_objects as go
import requests
import os
import json
from rasterio.transform import rowcol
from PIL import Image

# --------------------------------------------------
# PAGE CONFIG
# --------------------------------------------------
st.set_page_config(page_title="NDVI Viewer", layout="wide")
st.title("🌱 NDVI Viewer with Interactive NDVI Values")

# --------------------------------------------------
# CONFIG
# --------------------------------------------------
RED_BAND = 3
NIR_BAND = 4

CACHE_DIR = "cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# 🔧 Manually set display size for both PNG and Heatmap
MANUAL_WIDTH = 1200
MANUAL_HEIGHT = 1000

DOWNSAMPLE = 5

IMAGE_FILES = {
    "14_Nov 2024": {
        "tif_id": "1ASG8zzrokTj-76jqP696a0A4tv_Kq9BU",
        "png_id": "1pRiuBdDo1pqkAetFZ0eSJEQRNkQMeacy",
        "tif_local": f"{CACHE_DIR}/14_nov.tif",
        "png_local": f"{CACHE_DIR}/14_nov.png",
    },
    "16_Dec 2024": {
        "tif_id": "1_pF2SE2y6afE3lAznouQqOekYPVhY3kE",
        "png_id": "1h3McjMhpfRjvUJj3bYlbJp5GyzodgH5y",
        "tif_local": f"{CACHE_DIR}/16_dec.tif",
        "png_local": f"{CACHE_DIR}/16_dec.png",
    },
    "25_Jan 2025": {
        "tif_id": "1KYmeWd79s3RVTV-gRlczR6vNmQuMF0Ik",
        "png_id": "1MlEdUQlribfj-GgeZ38lWkBG06KwTNyG",
        "tif_local": f"{CACHE_DIR}/25_jan.tif",
        "png_local": f"{CACHE_DIR}/25_jan.png",
    },
    "23_Feb 2025": {
        "tif_id": "1aOKGIRoqAlYXKc4lVi18qwkkYZyru_br",
        "png_id": "1b2MngZ7wL2TIWqWPJSuaM0x_rBdLB5M4",
        "tif_local": f"{CACHE_DIR}/23_feb.tif",
        "png_local": f"{CACHE_DIR}/23_feb.png",
    },
}

TIME_LABELS = list(IMAGE_FILES.keys())

# 🔧 GeoJSON from Google Drive
CADASTRAL_ID = "1SR7ISfFx7XQ5jxJnZoTJ83pNlCm0FwHM"   # <-- replace with actual ID
CADASTRAL_LOCAL = f"{CACHE_DIR}/shape.geojson"

# --------------------------------------------------
# CACHED UTILITIES
# --------------------------------------------------
@st.cache_data(show_spinner=False)
def download_from_drive(file_id, output_path):
    if os.path.exists(output_path):
        return output_path
    url = f"https://drive.google.com/uc?id={file_id}"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    with open(output_path, "wb") as f:
        f.write(r.content)
    return output_path

@st.cache_data(show_spinner=False)
def calculate_ndvi(image_path):
    with rasterio.open(image_path) as src:
        red = src.read(RED_BAND).astype(np.float32)
        nir = src.read(NIR_BAND).astype(np.float32)
        ndvi = (nir - red) / (nir + red + 1e-6)
    return ndvi

@st.cache_data(show_spinner=False)
def load_png_resized(png_path, width, height):
    img = Image.open(png_path)
    return img.resize((width, height))

@st.cache_data(show_spinner=False)
def load_cadastral(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return json.load(f)

@st.cache_data(show_spinner=False)
def cadastral_traces_pixel(geojson, raster_path, factor):
    traces = []
    with rasterio.open(raster_path) as src:
        transform = src.transform
        for feat in geojson["features"]:
            geom = feat["geometry"]
            if geom["type"] == "Polygon":
                rings = geom["coordinates"]
            elif geom["type"] == "MultiPolygon":
                rings = [r for poly in geom["coordinates"] for r in poly]
            else:
                continue
            for ring in rings:
                xs, ys = [], []
                for lon, lat in ring:
                    r, c = rowcol(transform, lon, lat)
                    xs.append(c // factor)
                    ys.append(r // factor)
                traces.append(
                    go.Scatter(
                        x=xs,
                        y=ys,
                        mode="lines",
                        line=dict(color="black", width=0.9),
                        hoverinfo="skip",
                        showlegend=False,
                    )
                )
    return traces

# --------------------------------------------------
# UI
# --------------------------------------------------
selected_date = st.selectbox("📅 Select date:", TIME_LABELS)
info = IMAGE_FILES[selected_date]

with st.spinner("Loading satellite data..."):
    tif_path = download_from_drive(info["tif_id"], info["tif_local"])
    png_path = download_from_drive(info["png_id"], info["png_local"])
    cadastral_path = download_from_drive(CADASTRAL_ID, CADASTRAL_LOCAL)
    ndvi_full = calculate_ndvi(tif_path)

# Downsample NDVI for fast display
ndvi = ndvi_full[::DOWNSAMPLE, ::DOWNSAMPLE]

png_img = load_png_resized(png_path, MANUAL_WIDTH, MANUAL_HEIGHT)
cadastral = load_cadastral(cadastral_path)

# --------------------------------------------------
# DISPLAY
# --------------------------------------------------
col1, col2 = st.columns(2)

with col1:
    st.subheader(f" {selected_date}")
    st.image(png_img)  # already resized to manual width/height

with col2:
    st.subheader("🌿 NDVI Heatmap + Cadastral Boundary")
    fig = go.Figure()
    fig.add_trace(
        go.Heatmap(
            z=ndvi,
            colorscale="RdYlGn",
            zmin=-1,
            zmax=1,
            hovertemplate="Row: %{y}<br>Col: %{x}<br>NDVI: %{z:.3f}<extra></extra>",
            colorbar=dict(title="NDVI"),
        )
    )
    for t in cadastral_traces_pixel(cadastral, tif_path, DOWNSAMPLE):
        fig.add_trace(t)
    fig.update_layout(
        xaxis=dict(scaleanchor="y", scaleratio=1),
        yaxis=dict(autorange="reversed"),
        height=MANUAL_HEIGHT,
        width=MANUAL_WIDTH,
        margin=dict(l=30, r=20, t=40, b=30),
    )
    st.plotly_chart(fig, use_container_width=False, config={"displayModeBar": False})
