# 🛵 Sistema de Análisis Inteligente para Operaciones Rappi

Sistema basado en IA que democratiza el acceso a métricas operacionales de Rappi a través de un **bot conversacional en lenguaje natural** y un **motor de insights automáticos**.

---

## 🏗️ Arquitectura

```
rappi-ops-analyzer/
├── app.py                # UI principal en Streamlit (3 tabs)
├── chat_engine.py        # Motor conversacional con Claude + tool use
├── insights_engine.py    # Análisis estadístico + reporte ejecutivo automático
├── data_loader.py        # Carga y caché del Excel
├── charts.py             # Gráficos Plotly reutilizables
├── data/
│   └── dummy_data.xlsx   # Dataset operacional (3 hojas)
├── requirements.txt
└── .env.example
```

### Componentes clave

| Componente | Descripción |
|-----------|-------------|
| **Claude claude-opus-4-5** | LLM principal (Anthropic). Genera respuestas y llama herramientas |
| **Tool Use** | Claude ejecuta queries pandas en tiempo real para obtener datos precisos |
| **Streamlit** | UI web interactiva con 3 secciones |
| **Plotly** | Visualizaciones interactivas (líneas, barras, comparaciones) |
| **openpyxl + pandas** | Lectura y procesamiento del dataset Excel |

---

## 🚀 Setup e instalación

### 1. Clonar el repositorio
```bash
git clone https://github.com/TU_USUARIO/rappi-ops-analyzer.git
cd rappi-ops-analyzer
```

### 2. Crear entorno virtual
```bash
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows
```

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Configurar API Key de Anthropic

**Opción A — Variable de entorno:**
```bash
export ANTHROPIC_API_KEY=sk-ant-api03-...   # Mac/Linux
set ANTHROPIC_API_KEY=sk-ant-api03-...      # Windows CMD
```

**Opción B — Streamlit secrets** (recomendado para deploy):
```bash
mkdir .streamlit
echo 'ANTHROPIC_API_KEY = "sk-ant-..."' > .streamlit/secrets.toml
```

### 5. Ejecutar la aplicación
```bash
streamlit run app.py
```

Abre tu navegador en `http://localhost:8501`

---

## 💬 Bot Conversacional — Casos de uso

El bot utiliza **Claude tool use** para ejecutar queries pandas en tiempo real. Puede responder:

| Tipo de query | Ejemplo |
|--------------|---------|
| **Filtrado** | "¿Cuáles son las 5 zonas con mayor Lead Penetration esta semana?" |
| **Comparación** | "Compara Perfect Orders entre Wealthy y Non Wealthy en México" |
| **Tendencias** | "Muestra la evolución de Gross Profit UE en Chapinero últimas 8 semanas" |
| **Agregaciones** | "¿Cuál es el promedio de Lead Penetration por país?" |
| **Multivariable** | "¿Qué zonas tienen alto Lead Penetration pero bajo Perfect Orders?" |
| **Inferencia** | "¿Cuáles son las zonas que más crecen en órdenes y qué podría explicarlo?" |

---

## 🔍 Insights Automáticos

El sistema analiza los datos estadísticamente en 5 dimensiones y genera un reporte ejecutivo en Markdown:

1. **Anomalías** — Zonas con cambios >10% semana a semana
2. **Tendencias decrecientes** — Métricas deterioradas 3+ semanas consecutivas
3. **Benchmarking** — Zonas que se alejan negativamente de sus peers (mismo país/tipo)
4. **Correlaciones** — Relaciones estadísticas entre métricas
5. **Oportunidades** — Zonas con alto crecimiento en órdenes pero baja penetración

---

## 📊 Dataset

| Hoja | Filas | Descripción |
|------|-------|-------------|
| `RAW_INPUT_METRICS` | 12,573 | 13 métricas operacionales por zona, 9 semanas |
| `RAW_ORDERS` | 1,242 | Volumen de órdenes por zona, 9 semanas |
| `RAW_SUMMARY` | 21 | Diccionario de columnas |

**Países:** AR, BR, CL, CO, CR, EC, MX, PE, UY  
**Métricas:** Lead Penetration, Perfect Orders, Gross Profit UE, Pro Adoption, Turbo Adoption, y 8 más.

---

## 💰 Costo estimado de API

| Escenario | Tokens aprox. | Costo estimado |
|-----------|--------------|---------------|
| Sesión de 10 preguntas al bot | ~30,000 tokens | ~$0.45 |
| Generar reporte de insights | ~8,000 tokens | ~$0.12 |
| Uso diario intensivo | ~100,000 tokens | ~$1.50 |

*Precios basados en Claude claude-opus-4-5: $3/MTok input, $15/MTok output (Abril 2025)*

---

## 🏛️ Decisiones técnicas

### ¿Por qué Claude con Tool Use en lugar de RAG?
Los datos son tabulares y estructurados. Tool Use permite que el LLM escriba queries pandas precisas en lugar de buscar en embeddings, lo que garantiza **100% de precisión numérica** sin alucinaciones.

### ¿Por qué Streamlit?
Permite iterar rápido con UI de calidad. El data scientist de operaciones puede usar la app sin instalación compleja.

### ¿Por qué análisis estadístico + LLM para insights?
El análisis estadístico (pandas) es determinístico y auditable. Claude convierte los números en **narrativa ejecutiva accionable** con contexto de negocio.

---

## 🔮 Próximos pasos (con más tiempo)

- [ ] Exportación de reportes a PDF
- [ ] Envío automático por email (Sendgrid)
- [ ] Alertas configurables por zona/métrica
- [ ] Deploy en Streamlit Cloud o Railway
- [ ] Integración con BigQuery/Snowflake para datos en vivo
- [ ] Soporte multimodal (subir CSVs directamente desde la UI)
