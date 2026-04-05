"""
insights_engine.py
Automatically analyzes the data and generates an executive report using Claude.
"""

import anthropic
import pandas as pd
import numpy as np
from datetime import datetime

from data_loader import (
    load_data, WEEK_COLS_METRICS, WEEK_COLS_ORDERS,
    METRIC_DESCRIPTIONS, COUNTRY_NAMES,
)

MODEL = "claude-opus-4-5"


# ── Statistical analysis helpers ──────────────────────────────────────────────

def detect_anomalies(df: pd.DataFrame, threshold: float = 0.10) -> pd.DataFrame:
    """Zones with >10% change in any metric from L1W to L0W."""
    df = df.copy()
    df["last_week"] = df["L1W_ROLL"]
    df["this_week"] = df["L0W_ROLL"]
    df = df.dropna(subset=["last_week", "this_week"])
    df = df[df["last_week"] != 0]
    df["pct_change"] = (df["this_week"] - df["last_week"]) / df["last_week"].abs()
    df["abs_change"] = df["pct_change"].abs()
    anomalies = df[df["abs_change"] >= threshold].copy()
    anomalies = anomalies.sort_values("abs_change", ascending=False)
    return anomalies[["COUNTRY", "CITY", "ZONE", "ZONE_TYPE", "METRIC",
                       "last_week", "this_week", "pct_change"]].head(30)


def detect_declining_trends(df: pd.DataFrame, min_weeks: int = 3) -> pd.DataFrame:
    """Zones with metric declining consistently for 3+ consecutive weeks."""
    week_cols = WEEK_COLS_METRICS[-5:]
    results = []
    for _, row in df.iterrows():
        values = [row[c] for c in week_cols if pd.notna(row[c])]
        if len(values) < min_weeks:
            continue
        for n in range(len(values), min_weeks - 1, -1):
            segment = values[-n:]
            if all(segment[i] > segment[i + 1] for i in range(len(segment) - 1)):
                total_decline = (segment[-1] - segment[0]) / abs(segment[0]) if segment[0] != 0 else 0
                results.append({
                    "COUNTRY": row["COUNTRY"],
                    "CITY": row["CITY"],
                    "ZONE": row["ZONE"],
                    "ZONE_TYPE": row["ZONE_TYPE"],
                    "METRIC": row["METRIC"],
                    "consecutive_weeks_declining": n,
                    "total_decline_pct": total_decline,
                    "current_value": segment[-1],
                })
                break
    if not results:
        return pd.DataFrame()
    df_res = pd.DataFrame(results)
    return df_res.sort_values("total_decline_pct").head(25)


def detect_benchmarking_gaps(df: pd.DataFrame) -> pd.DataFrame:
    """Zones significantly below their country+type peers."""
    df = df.copy()
    df["current"] = df["L0W_ROLL"]
    df = df.dropna(subset=["current"])
    peer_stats = df.groupby(["COUNTRY", "ZONE_TYPE", "METRIC"])["current"].agg(
        peer_mean="mean", peer_std="std"
    ).reset_index()
    merged = df.merge(peer_stats, on=["COUNTRY", "ZONE_TYPE", "METRIC"])
    merged = merged[merged["peer_std"] > 0]
    merged["z_score"] = (merged["current"] - merged["peer_mean"]) / merged["peer_std"]
    laggards = merged[merged["z_score"] < -1.5].copy()
    laggards = laggards.sort_values("z_score")
    return laggards[["COUNTRY", "CITY", "ZONE", "ZONE_TYPE", "METRIC",
                      "current", "peer_mean", "z_score"]].head(25)


def detect_correlations(df: pd.DataFrame) -> list[dict]:
    """Find metric pairs with strong correlation at zone level."""
    pivot = df.pivot_table(
        index=["COUNTRY", "ZONE"], columns="METRIC", values="L0W_ROLL"
    )
    pivot = pivot.dropna(thresh=5)
    corr_matrix = pivot.corr()
    pairs = []
    metrics = corr_matrix.columns.tolist()
    for i, m1 in enumerate(metrics):
        for m2 in metrics[i + 1:]:
            val = corr_matrix.loc[m1, m2]
            if abs(val) >= 0.5:
                pairs.append({"metric_1": m1, "metric_2": m2, "correlation": round(val, 3)})
    pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
    return pairs[:10]


def detect_growth_opportunities(df_orders: pd.DataFrame, df_metrics: pd.DataFrame) -> pd.DataFrame:
    """Zones with strong order growth but low lead penetration."""
    orders = df_orders.copy()
    orders["order_growth"] = (orders["L0W"] - orders["L8W"]) / orders["L8W"].replace(0, np.nan)
    high_growth = orders[orders["order_growth"] > 0.05][["COUNTRY", "CITY", "ZONE", "order_growth"]]

    lead_pen = df_metrics[df_metrics["METRIC"] == "Lead Penetration"][
        ["COUNTRY", "CITY", "ZONE", "L0W_ROLL"]
    ].rename(columns={"L0W_ROLL": "lead_penetration"})

    merged = high_growth.merge(lead_pen, on=["COUNTRY", "CITY", "ZONE"], how="inner")
    opps = merged[merged["lead_penetration"] < 0.5].sort_values("order_growth", ascending=False)
    return opps.head(15)


# ── Build analytics payload ───────────────────────────────────────────────────

def build_analytics_payload(df_metrics: pd.DataFrame, df_orders: pd.DataFrame) -> dict:
    anomalies = detect_anomalies(df_metrics)
    declining = detect_declining_trends(df_metrics)
    benchmarking = detect_benchmarking_gaps(df_metrics)
    correlations = detect_correlations(df_metrics)
    opportunities = detect_growth_opportunities(df_orders, df_metrics)

    return {
        "anomalies": anomalies.to_dict("records"),
        "declining_trends": declining.to_dict("records") if not declining.empty else [],
        "benchmarking_gaps": benchmarking.to_dict("records"),
        "correlations": correlations,
        "opportunities": opportunities.to_dict("records"),
    }


def format_payload_for_prompt(payload: dict) -> str:
    lines = []

    lines.append("=== ANOMALÍAS (cambios >10% semana a semana) ===")
    for r in payload["anomalies"][:15]:
        pct = round(r["pct_change"] * 100, 1)
        direction = "↑" if pct > 0 else "↓"
        lines.append(f"  {direction} {r['ZONE']} ({r['COUNTRY']}) | {r['METRIC']}: {pct:+.1f}%")

    lines.append("\n=== TENDENCIAS DECRECIENTES (3+ semanas consecutivas) ===")
    for r in payload["declining_trends"][:15]:
        pct = round(r.get("total_decline_pct", 0) * 100, 1)
        lines.append(f"  📉 {r['ZONE']} ({r['COUNTRY']}) | {r['METRIC']}: {pct:.1f}% decline en {r['consecutive_weeks_declining']} semanas")

    lines.append("\n=== ZONAS POR DEBAJO DEL BENCHMARK DE PEERS ===")
    for r in payload["benchmarking_gaps"][:15]:
        lines.append(f"  ⚠️ {r['ZONE']} ({r['COUNTRY']}, {r['ZONE_TYPE']}) | {r['METRIC']}: valor={round(r['current'], 3)}, peer_avg={round(r['peer_mean'], 3)}, z={round(r['z_score'], 2)}")

    lines.append("\n=== CORRELACIONES ENTRE MÉTRICAS ===")
    for c in payload["correlations"]:
        direction = "positiva" if c["correlation"] > 0 else "negativa"
        lines.append(f"  🔗 {c['metric_1']} ↔ {c['metric_2']}: {c['correlation']} ({direction})")

    lines.append("\n=== OPORTUNIDADES DE CRECIMIENTO ===")
    for r in payload["opportunities"][:10]:
        growth = round(r["order_growth"] * 100, 1)
        lp = round(r["lead_penetration"] * 100, 1)
        lines.append(f"  🚀 {r['ZONE']} ({r['COUNTRY']}): órdenes +{growth}%, Lead Penetration {lp}%")

    return "\n".join(lines)


# ── Main report generator ─────────────────────────────────────────────────────

def generate_insights_report(df_metrics: pd.DataFrame, df_orders: pd.DataFrame) -> str:
    """
    Runs statistical analysis and asks Claude to generate an executive report.
    Returns markdown string.
    """
    client = anthropic.Anthropic()

    payload = build_analytics_payload(df_metrics, df_orders)
    data_summary = format_payload_for_prompt(payload)

    n_countries = df_metrics["COUNTRY"].nunique()
    n_zones = df_metrics["ZONE"].nunique()
    n_metrics = df_metrics["METRIC"].nunique()

    prompt = f"""Eres un analista senior de Strategy & Analytics en Rappi.

Analiza los siguientes datos operacionales de {n_countries} países, {n_zones} zonas y {n_metrics} métricas, y genera un REPORTE EJECUTIVO en Markdown.

DATOS ANALIZADOS:
{data_summary}

ESTRUCTURA DEL REPORTE (usa exactamente estos headers en Markdown):
# 🗂️ Reporte Ejecutivo de Operaciones Rappi
## Resumen Ejecutivo
(Top 5 hallazgos críticos en bullets, ordenados por impacto de negocio)

## 🚨 Anomalías Detectadas
(Las 5 más relevantes con contexto de negocio e impacto potencial)

## 📉 Tendencias Preocupantes
(Métricas en deterioro sostenido, riesgo para el negocio)

## 📊 Benchmarking por Zona
(Zonas que más se alejan negativamente de sus peers — mismo país/tipo)

## 🔗 Correlaciones Clave
(Relaciones entre métricas con implicaciones estratégicas)

## 🚀 Oportunidades de Crecimiento
(Zonas con alto crecimiento en órdenes pero bajo Lead Penetration)

## ✅ Recomendaciones Accionables
(5-7 acciones concretas priorizadas por impacto)

INSTRUCCIONES:
- Escribe en español profesional
- Cada hallazgo debe incluir: qué pasa, dónde, impacto de negocio
- Las recomendaciones deben ser específicas y accionables
- Usa nombres de países completos (Colombia, México, etc.)
- Incluye valores numéricos específicos de los datos
- Tono: ejecutivo, directo, orientado a decisiones
"""

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    report_text = response.content[0].text
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    footer = f"\n\n---\n*Reporte generado automáticamente el {timestamp}*"
    return report_text + footer
