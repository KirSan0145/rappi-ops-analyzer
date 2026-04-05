"""
charts.py
Generates Plotly charts from query results.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data_loader import WEEK_COLS_METRICS, WEEK_COLS_ORDERS, WEEK_LABELS


def trend_chart(df_metrics: pd.DataFrame, zone: str, metric: str) -> go.Figure:
    """Line chart for a single zone + metric over 9 weeks."""
    row = df_metrics[
        (df_metrics["ZONE"].str.lower() == zone.lower()) &
        (df_metrics["METRIC"] == metric)
    ]
    if row.empty:
        return None

    values = row[WEEK_COLS_METRICS].values[0].tolist()
    is_pct = max(values) <= 1.5  # likely a ratio

    fig = px.line(
        x=WEEK_LABELS,
        y=[v * 100 if is_pct else v for v in values],
        markers=True,
        title=f"{metric} — {zone}",
        labels={"x": "Semana", "y": "%" if is_pct else "Valor"},
    )
    fig.update_traces(line_color="#FF441F", line_width=2.5)
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_family="Inter, sans-serif",
    )
    return fig


def top_zones_bar(df_metrics: pd.DataFrame, metric: str, n: int = 10,
                  ascending: bool = False) -> go.Figure:
    """Bar chart of top N zones for a given metric (current week)."""
    sub = df_metrics[df_metrics["METRIC"] == metric][
        ["COUNTRY", "ZONE", "L0W_ROLL"]
    ].dropna()
    sub = sub.sort_values("L0W_ROLL", ascending=ascending).head(n)
    sub["label"] = sub["ZONE"] + " (" + sub["COUNTRY"] + ")"

    is_pct = sub["L0W_ROLL"].max() <= 1.5
    sub["display"] = sub["L0W_ROLL"] * 100 if is_pct else sub["L0W_ROLL"]

    fig = px.bar(
        sub,
        x="display",
        y="label",
        orientation="h",
        title=f"{'Top' if not ascending else 'Bottom'} {n} zonas — {metric}",
        labels={"display": "%" if is_pct else "Valor", "label": "Zona"},
        color="display",
        color_continuous_scale=["#FF441F", "#FFB347"] if not ascending else ["#FFB347", "#FF441F"],
    )
    fig.update_layout(
        yaxis={"categoryorder": "total ascending"},
        showlegend=False,
        plot_bgcolor="white",
        paper_bgcolor="white",
        coloraxis_showscale=False,
        font_family="Inter, sans-serif",
    )
    return fig


def country_comparison_bar(df_metrics: pd.DataFrame, metric: str) -> go.Figure:
    """Bar chart comparing country averages for a metric."""
    sub = df_metrics[df_metrics["METRIC"] == metric].groupby("COUNTRY")["L0W_ROLL"].mean().reset_index()
    sub = sub.sort_values("L0W_ROLL", ascending=False)

    country_labels = {
        "AR": "Argentina", "BR": "Brasil", "CL": "Chile", "CO": "Colombia",
        "CR": "Costa Rica", "EC": "Ecuador", "MX": "México", "PE": "Perú", "UY": "Uruguay",
    }
    sub["country_name"] = sub["COUNTRY"].map(country_labels)

    is_pct = sub["L0W_ROLL"].max() <= 1.5
    sub["display"] = sub["L0W_ROLL"] * 100 if is_pct else sub["L0W_ROLL"]

    fig = px.bar(
        sub,
        x="country_name",
        y="display",
        title=f"Comparación por país — {metric}",
        labels={"display": "%" if is_pct else "Promedio", "country_name": "País"},
        color="display",
        color_continuous_scale=px.colors.sequential.Oranges,
    )
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        coloraxis_showscale=False,
        font_family="Inter, sans-serif",
    )
    return fig


def weekly_orders_trend(df_orders: pd.DataFrame, zones: list[str]) -> go.Figure:
    """Multi-line chart of order volume for selected zones."""
    fig = go.Figure()
    colors = px.colors.qualitative.Set2

    for i, zone in enumerate(zones[:6]):
        row = df_orders[df_orders["ZONE"].str.lower() == zone.lower()]
        if row.empty:
            continue
        values = row[WEEK_COLS_ORDERS].values[0].tolist()
        fig.add_trace(go.Scatter(
            x=WEEK_LABELS,
            y=values,
            mode="lines+markers",
            name=zone,
            line=dict(color=colors[i % len(colors)], width=2),
        ))

    fig.update_layout(
        title="Evolución de Órdenes",
        xaxis_title="Semana",
        yaxis_title="Órdenes",
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_family="Inter, sans-serif",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig
