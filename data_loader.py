"""
data_loader.py
Loads and caches the Rappi operational data from the Excel file.
"""

import pandas as pd
import streamlit as st
from pathlib import Path

DATA_PATH = Path(__file__).parent / "data" / "dummy_data.xlsx"

WEEK_COLS_METRICS = ["L8W_ROLL", "L7W_ROLL", "L6W_ROLL", "L5W_ROLL",
                     "L4W_ROLL", "L3W_ROLL", "L2W_ROLL", "L1W_ROLL", "L0W_ROLL"]

WEEK_COLS_ORDERS = ["L8W", "L7W", "L6W", "L5W", "L4W", "L3W", "L2W", "L1W", "L0W"]

WEEK_LABELS = ["W-8", "W-7", "W-6", "W-5", "W-4", "W-3", "W-2", "W-1", "W0 (actual)"]

METRIC_DESCRIPTIONS = {
    "% PRO Users Who Breakeven": "Usuarios Pro cuyo valor generado cubre el costo de membresía / Total usuarios Pro",
    "% Restaurants Sessions With Optimal Assortment": "Sesiones con ≥40 restaurantes / Total sesiones",
    "Gross Profit UE": "Margen bruto de ganancia / Total de órdenes",
    "Lead Penetration": "Tiendas habilitadas en Rappi / (Leads + Habilitadas + Salidas)",
    "MLTV Top Verticals Adoption": "Usuarios con órdenes en múltiples verticales / Total usuarios",
    "Non-Pro PTC > OP": "Conversión No-Pro de Proceed to Checkout a Order Placed",
    "Perfect Orders": "Órdenes sin cancelaciones, defectos o demora / Total órdenes",
    "Pro Adoption (Last Week Status)": "Usuarios Pro / Total usuarios Rappi",
    "Restaurants Markdowns / GMV": "Descuentos totales en restaurantes / GMV Restaurantes",
    "Restaurants SS > ATC CVR": "Conversión en restaurantes de Select Store a Add to Cart",
    "Restaurants SST > SS CVR": "% usuarios que seleccionan una tienda tras ver lista de restaurantes",
    "Retail SST > SS CVR": "% usuarios que seleccionan una tienda tras ver Supermercados",
    "Turbo Adoption": "Usuarios que compran en Turbo / Total usuarios con Turbo disponible",
    "Orders": "Volumen total de órdenes por zona",
}

COUNTRY_NAMES = {
    "AR": "Argentina", "BR": "Brasil", "CL": "Chile", "CO": "Colombia",
    "CR": "Costa Rica", "EC": "Ecuador", "MX": "México", "PE": "Perú", "UY": "Uruguay",
}


@st.cache_data(show_spinner="Cargando datos...")
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (df_metrics, df_orders) — both cached for the session."""
    df_metrics = pd.read_excel(DATA_PATH, sheet_name="RAW_INPUT_METRICS")
    df_orders = pd.read_excel(DATA_PATH, sheet_name="RAW_ORDERS")

    # Normalize strings
    for col in ["COUNTRY", "CITY", "ZONE", "ZONE_TYPE", "ZONE_PRIORITIZATION", "METRIC"]:
        if col in df_metrics.columns:
            df_metrics[col] = df_metrics[col].astype(str).str.strip()

    for col in ["COUNTRY", "CITY", "ZONE", "METRIC"]:
        if col in df_orders.columns:
            df_orders[col] = df_orders[col].astype(str).str.strip()

    return df_metrics, df_orders


def get_combined_context_summary(df_metrics: pd.DataFrame, df_orders: pd.DataFrame) -> str:
    """Returns a compact text summary of the dataset for the LLM system prompt."""
    metrics = sorted(df_metrics["METRIC"].unique().tolist())
    countries = sorted(df_metrics["COUNTRY"].unique().tolist())
    zones_sample = df_metrics["ZONE"].unique()[:20].tolist()
    n_zones = df_metrics["ZONE"].nunique()
    n_rows_metrics = len(df_metrics)
    n_rows_orders = len(df_orders)

    summary = f"""
DATASET: Rappi Operational Metrics
- {n_rows_metrics} rows in metrics table, {n_rows_orders} rows in orders table
- Time range: 9 weeks (L8W_ROLL = oldest, L0W_ROLL = most recent)
- Countries: {', '.join([f'{c} ({COUNTRY_NAMES.get(c, c)})' for c in countries])}
- Total zones: {n_zones} (sample: {', '.join(zones_sample[:10])})
- Zone types: Wealthy, Non Wealthy
- Zone prioritization: High Priority, Prioritized, Not Prioritized

METRICS AVAILABLE (use exact names):
{chr(10).join(f'  - {m}: {METRIC_DESCRIPTIONS.get(m, "")}' for m in metrics)}
  - Orders: Volumen total de órdenes (en tabla RAW_ORDERS)

COLUMN NAMES:
- Metrics table: COUNTRY, CITY, ZONE, ZONE_TYPE, ZONE_PRIORITIZATION, METRIC, L8W_ROLL..L0W_ROLL
- Orders table:  COUNTRY, CITY, ZONE, METRIC (always "Orders"), L8W..L0W

WEEK LABELS: L8W=oldest, L0W=most recent (current week)
"""
    return summary.strip()
