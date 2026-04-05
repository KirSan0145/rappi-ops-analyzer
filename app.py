"""
app.py
Main Streamlit application — Rappi Intelligent Operations Analyzer.
"""

import re
import streamlit as st
import plotly.express as px
import pandas as pd

from data_loader import load_data, METRIC_DESCRIPTIONS, COUNTRY_NAMES
from chat_engine import chat
from insights_engine import generate_insights_report
from charts import (
    trend_chart, top_zones_bar, country_comparison_bar, weekly_orders_trend
)

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Rappi Ops Analyzer",
    page_icon="🛵",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
    }
    [data-testid="stSidebar"] * { color: #e0e0e0 !important; }
    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stButton button { color: #fff !important; }

    /* Chat bubbles */
    .user-bubble {
        background: #FF441F;
        color: white;
        padding: 12px 16px;
        border-radius: 18px 18px 4px 18px;
        margin: 8px 0 8px 60px;
        font-size: 14px;
        line-height: 1.5;
    }
    .assistant-bubble {
        background: #f7f7f8;
        color: #1a1a1a;
        padding: 14px 18px;
        border-radius: 18px 18px 18px 4px;
        margin: 8px 60px 8px 0;
        font-size: 14px;
        line-height: 1.6;
        border: 1px solid #e5e5e5;
    }
    .tool-badge {
        background: #fff3cd;
        color: #856404;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 12px;
        margin: 4px 0;
        display: inline-block;
    }

    /* Header */
    .rappi-header {
        background: linear-gradient(135deg, #FF441F 0%, #ff6b35 100%);
        padding: 20px 24px;
        border-radius: 12px;
        margin-bottom: 20px;
        color: white;
    }
    .rappi-header h1 { color: white; margin: 0; font-size: 24px; }
    .rappi-header p { color: rgba(255,255,255,0.85); margin: 4px 0 0; font-size: 14px; }

    /* Metric cards */
    .metric-card {
        background: white;
        border: 1px solid #e5e5e5;
        border-radius: 10px;
        padding: 16px;
        text-align: center;
    }

    /* Suggestion chips */
    .suggestion-chip {
        background: #fff0ec;
        border: 1px solid #FF441F;
        color: #FF441F;
        padding: 6px 14px;
        border-radius: 20px;
        font-size: 13px;
        cursor: pointer;
        display: inline-block;
        margin: 4px;
    }

    /* Insights report */
    .report-container {
        background: white;
        border: 1px solid #e5e5e5;
        border-radius: 12px;
        padding: 28px;
        line-height: 1.7;
    }
</style>
""", unsafe_allow_html=True)


# ── Session state init ────────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []          # display history
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []   # API history
if "insights_report" not in st.session_state:
    st.session_state.insights_report = None
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "💬 Bot Conversacional"


# ── Load data ─────────────────────────────────────────────────────────────────

df_metrics, df_orders = load_data()


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 🛵 Rappi Ops Analyzer")
    st.markdown("---")

    st.markdown("### 📊 Dataset")
    st.markdown(f"**Zonas:** {df_metrics['ZONE'].nunique():,}")
    st.markdown(f"**Países:** {df_metrics['COUNTRY'].nunique()}")
    st.markdown(f"**Métricas:** {df_metrics['METRIC'].nunique()}")
    st.markdown(f"**Registros:** {len(df_metrics):,}")

    st.markdown("---")
    st.markdown("### 🌎 Países")
    for code, name in COUNTRY_NAMES.items():
        n = df_metrics[df_metrics["COUNTRY"] == code]["ZONE"].nunique()
        st.markdown(f"- **{code}** {name} ({n} zonas)")

    st.markdown("---")
    st.markdown("### 💡 Preguntas sugeridas")
    suggestions = [
        "¿Top 5 zonas con mayor Lead Penetration?",
        "Muestra tendencia de Perfect Orders en Chapinero",
        "Compara Wealthy vs Non Wealthy en México",
        "¿Qué zonas crecen más en órdenes?",
        "¿Zonas con alto Lead Penetration pero bajo Perfect Orders?",
    ]
    for s in suggestions:
        if st.button(s, key=f"sug_{s[:20]}", use_container_width=True):
            st.session_state["pending_suggestion"] = s
            st.rerun()

    st.markdown("---")
    if st.button("🗑️ Limpiar conversación", use_container_width=True):
        st.session_state.messages = []
        st.session_state.conversation_history = []
        st.rerun()


# ── Header ────────────────────────────────────────────────────────────────────

st.markdown("""
<div class="rappi-header">
    <h1>🛵 Sistema de Análisis Inteligente — Rappi Operaciones</h1>
    <p>Consulta datos operacionales en lenguaje natural · 9 países · 13 métricas · 9 semanas</p>
</div>
""", unsafe_allow_html=True)


# ── Tabs ──────────────────────────────────────────────────────────────────────

tab1, tab2, tab3 = st.tabs(["💬 Bot Conversacional", "🔍 Insights Automáticos", "📈 Explorador de Datos"])


# ═══════════════════════════════════════════════════════════════════════
# TAB 1: CHATBOT
# ═══════════════════════════════════════════════════════════════════════

with tab1:
    # Display conversation
    chat_container = st.container()
    with chat_container:
        if not st.session_state.messages:
            st.markdown("""
            <div style="text-align:center; padding: 40px; color: #888;">
                <div style="font-size: 48px;">💬</div>
                <h3 style="color:#444">Hola! Soy tu analista de datos de Rappi</h3>
                <p>Puedes preguntarme sobre métricas operacionales, comparar zonas, ver tendencias y más.<br>
                Usa las sugerencias del panel izquierdo para empezar.</p>
            </div>
            """, unsafe_allow_html=True)
        else:
            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    st.markdown(f'<div class="user-bubble">🧑 {msg["content"]}</div>', unsafe_allow_html=True)
                else:
                    # Render tool badges if present
                    if "tools" in msg:
                        for tool in msg["tools"]:
                            st.markdown(f'<span class="tool-badge">🔧 {tool}</span>', unsafe_allow_html=True)
                    st.markdown(f'<div class="assistant-bubble">🤖 {msg["content"]}</div>', unsafe_allow_html=True)

                    # Render chart if attached
                    if "chart" in msg and msg["chart"] is not None:
                        st.plotly_chart(msg["chart"], use_container_width=True)

    # Input
    col_input, col_send = st.columns([5, 1])
    with col_input:
        pending = st.session_state.pop("pending_suggestion", None)
        user_input = st.chat_input("Escribe tu pregunta sobre operaciones Rappi...")

    # Process message
    final_input = pending or user_input
    if final_input:
        # Add user message
        st.session_state.messages.append({"role": "user", "content": final_input})

        with st.spinner("Analizando datos..."):
            response_text, updated_history, tool_logs = chat(
                final_input,
                st.session_state.conversation_history,
                df_metrics,
                df_orders,
            )

        st.session_state.conversation_history = updated_history

        # Build assistant message
        tool_descriptions = [t["description"] for t in tool_logs]

        # Auto-generate chart if response discusses a trend or comparison
        chart = None
        lower = final_input.lower()
        if any(kw in lower for kw in ["tendencia", "evolución", "semanas", "evolucio"]):
            # Try to extract zone and metric
            zone_match = df_metrics["ZONE"].str.lower()
            for z in df_metrics["ZONE"].unique():
                if z.lower() in lower:
                    for m in df_metrics["METRIC"].unique():
                        if any(w in lower for w in m.lower().split()):
                            chart = trend_chart(df_metrics, z, m)
                            if chart:
                                break
                    if chart:
                        break
        elif any(kw in lower for kw in ["órdenes", "orders", "pedidos"]) and any(
            z.lower() in lower for z in df_orders["ZONE"].unique()
        ):
            matched_zones = [z for z in df_orders["ZONE"].unique() if z.lower() in lower]
            if matched_zones:
                chart = weekly_orders_trend(df_orders, matched_zones[:3])

        st.session_state.messages.append({
            "role": "assistant",
            "content": response_text,
            "tools": tool_descriptions,
            "chart": chart,
        })
        st.rerun()


# ═══════════════════════════════════════════════════════════════════════
# TAB 2: INSIGHTS AUTOMÁTICOS
# ═══════════════════════════════════════════════════════════════════════

with tab2:
    st.markdown("### 🔍 Reporte Ejecutivo Automático")
    st.markdown(
        "El sistema analiza automáticamente anomalías, tendencias, benchmarking y oportunidades "
        "en todos los datos y genera un reporte ejecutivo accionable."
    )

    col_gen, col_dl = st.columns([2, 1])
    with col_gen:
        if st.button("⚡ Generar Reporte de Insights", type="primary", use_container_width=True):
            with st.spinner("Analizando datos y generando insights... (~30 segundos)"):
                st.session_state.insights_report = generate_insights_report(df_metrics, df_orders)

    if st.session_state.insights_report:
        with col_dl:
            st.download_button(
                label="⬇️ Descargar (MD)",
                data=st.session_state.insights_report,
                file_name="rappi_insights_report.md",
                mime="text/markdown",
                use_container_width=True,
            )

        st.markdown("---")
        st.markdown(
            f'<div class="report-container">{st.session_state.insights_report}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.info("Haz clic en **Generar Reporte** para analizar los datos automáticamente.")

        # Preview stats
        st.markdown("#### Vista previa de los datos")
        cols = st.columns(4)
        with cols[0]:
            st.metric("Países analizados", df_metrics["COUNTRY"].nunique())
        with cols[1]:
            st.metric("Zonas totales", df_metrics["ZONE"].nunique())
        with cols[2]:
            st.metric("Métricas", df_metrics["METRIC"].nunique())
        with cols[3]:
            st.metric("Semanas de historia", 9)


# ═══════════════════════════════════════════════════════════════════════
# TAB 3: DATA EXPLORER
# ═══════════════════════════════════════════════════════════════════════

with tab3:
    st.markdown("### 📈 Explorador Interactivo de Datos")

    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        selected_metric = st.selectbox(
            "Métrica",
            options=sorted(df_metrics["METRIC"].unique()),
            index=list(sorted(df_metrics["METRIC"].unique())).index("Perfect Orders")
            if "Perfect Orders" in df_metrics["METRIC"].unique() else 0,
        )
    with col_f2:
        country_options = ["Todos"] + sorted(df_metrics["COUNTRY"].unique().tolist())
        selected_country = st.selectbox("País", country_options)
    with col_f3:
        view_type = st.selectbox("Vista", ["Top 10 zonas", "Bottom 10 zonas", "Comparación por país"])

    # Filter
    sub = df_metrics[df_metrics["METRIC"] == selected_metric]
    if selected_country != "Todos":
        sub = sub[sub["COUNTRY"] == selected_country]

    if view_type == "Top 10 zonas":
        fig = top_zones_bar(sub, selected_metric, n=10, ascending=False)
    elif view_type == "Bottom 10 zonas":
        fig = top_zones_bar(sub, selected_metric, n=10, ascending=True)
    else:
        fig = country_comparison_bar(df_metrics, selected_metric)

    if fig:
        st.plotly_chart(fig, use_container_width=True)

    # Metric description
    if selected_metric in METRIC_DESCRIPTIONS:
        st.info(f"**{selected_metric}:** {METRIC_DESCRIPTIONS[selected_metric]}")

    # Zone trend drill-down
    st.markdown("---")
    st.markdown("#### 📉 Tendencia por Zona")
    col_z1, col_z2 = st.columns(2)
    with col_z1:
        zone_options = sorted(sub["ZONE"].unique().tolist())
        selected_zone = st.selectbox("Zona", zone_options)
    with col_z2:
        st.markdown("<br>", unsafe_allow_html=True)

    if selected_zone:
        trend_fig = trend_chart(sub, selected_zone, selected_metric)
        if trend_fig:
            st.plotly_chart(trend_fig, use_container_width=True)
        else:
            st.warning("No hay datos disponibles para esta zona/métrica.")
