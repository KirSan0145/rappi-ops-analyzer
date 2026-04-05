"""
chat_engine.py
Manages conversation with Claude using tool use to run pandas queries.
"""

import json
import re
import traceback
import anthropic
import pandas as pd

from data_loader import (
    load_data, get_combined_context_summary,
    WEEK_COLS_METRICS, WEEK_COLS_ORDERS, WEEK_LABELS,
    METRIC_DESCRIPTIONS, COUNTRY_NAMES,
)

MODEL = "claude-opus-4-5"
MAX_TOKENS = 4096

TOOLS = [
    {
        "name": "run_data_query",
        "description": (
            "Executes a Python/pandas expression to query the Rappi operational data. "
            "Use `df_metrics` for metrics data and `df_orders` for orders data. "
            "Always return a value (DataFrame, Series, scalar, or dict). "
            "Do NOT import anything — pandas (pd), numpy (np) are already available. "
            "Week columns for metrics: L8W_ROLL..L0W_ROLL (L0W_ROLL = most recent). "
            "Week columns for orders: L8W..L0W (L0W = most recent). "
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Single Python expression or multi-line code block.",
                },
                "description": {
                    "type": "string",
                    "description": "One-line explanation of what this query does.",
                },
            },
            "required": ["code", "description"],
        },
    }
]


def build_system_prompt(df_metrics: pd.DataFrame, df_orders: pd.DataFrame) -> str:
    dataset_summary = get_combined_context_summary(df_metrics, df_orders)
    return f"""Eres un analista de datos experto en operaciones de Rappi.
Tienes acceso a datos operacionales de 9 países de Latinoamérica.
Tu objetivo es responder preguntas de negocio en español de forma clara, precisa y accionable.

DATOS DISPONIBLES:
{dataset_summary}

INSTRUCCIONES:
1. Para responder preguntas sobre datos, SIEMPRE usa la herramienta run_data_query.
2. Usa la herramienta múltiples veces si necesitas combinar información.
3. Después de obtener los datos, interpreta los resultados con contexto de negocio.
4. Si la pregunta es vaga (ej: zonas problemáticas), interpreta como zonas con métricas deterioradas.
5. Cuando pregunten por tendencias, calcula el cambio entre L8W y L0W.
6. Sé conciso pero insightful. Usa bullet points cuando listes múltiples items.
7. Si una métrica es porcentaje (valor entre 0 y 1), preséntala como % (multiplica x100).

FORMATO:
- Responde siempre en español
- Al final sugiere: "También podrías preguntar: [2 preguntas relevantes]"
"""


def execute_query(code: str, df_metrics: pd.DataFrame, df_orders: pd.DataFrame) -> str:
    import numpy as np
    local_vars = {
        "df_metrics": df_metrics.copy(),
        "df_orders": df_orders.copy(),
        "pd": pd,
        "np": np,
        "WEEK_COLS_METRICS": WEEK_COLS_METRICS,
        "WEEK_COLS_ORDERS": WEEK_COLS_ORDERS,
        "WEEK_LABELS": WEEK_LABELS,
        "METRIC_DESCRIPTIONS": METRIC_DESCRIPTIONS,
        "COUNTRY_NAMES": COUNTRY_NAMES,
    }
    try:
        try:
            result = eval(code, {"__builtins__": {}}, local_vars)
        except SyntaxError:
            exec_globals = {"__builtins__": __builtins__}
            exec_globals.update(local_vars)
            exec(code, exec_globals)
            result = exec_globals.get("result", "OK")

        if isinstance(result, pd.DataFrame):
            return result.head(50).to_string(index=True)
        elif isinstance(result, pd.Series):
            return result.head(50).to_string()
        elif isinstance(result, (dict, list)):
            return json.dumps(result, ensure_ascii=False, default=str, indent=2)
        else:
            return str(result)
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}\n{traceback.format_exc()[-500:]}"


def chat(
    user_message: str,
    conversation_history: list[dict],
    df_metrics: pd.DataFrame,
    df_orders: pd.DataFrame,
) -> tuple[str, list[dict], list[dict]]:
    client = anthropic.Anthropic()
    system_prompt = build_system_prompt(df_metrics, df_orders)
    messages = conversation_history + [{"role": "user", "content": user_message}]
    tool_calls_log = []

    while True:
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        )

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            text_parts = [b.text for b in response.content if hasattr(b, "text")]
            return "\n".join(text_parts), messages, tool_calls_log

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                code = block.input.get("code", "")
                description = block.input.get("description", "Consultando datos...")
                query_result = execute_query(code, df_metrics, df_orders)
                tool_calls_log.append({
                    "description": description,
                    "code": code,
                    "result_preview": query_result[:300],
                })
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": query_result,
                })
            messages.append({"role": "user", "content": tool_results})
            continue

        break

    return "Error procesando la consulta.", messages, tool_calls_log
