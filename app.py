import db

try:
  db.iniciar_db()
except Exception:
  pass 



"""FinanzAI - interfaz en Streamlit (MVP).

Vista unica con:
  1. Cuatro tarjetas de resumen: ingresos, gastos, ahorro y tasa de ahorro.
  2. Dos graficas: tendencia mensual y gasto por categoria.
  3. Formulario de alta de movimientos.
  4. Tabla de movimientos del mes (con opcion de eliminar).
  5. Barra lateral: selector de periodo, datos demo, reinicio de la base e
     indicadores economicos de Banxico (si hay BANXICO_TOKEN en el .env).
  6. Clasificacion automatica del gasto por palabras clave, con sugerencia
     editable y nivel de confianza.
  7. Habitos financieros: alertas y observaciones sobre el historial.
  8. Recomendaciones personalizadas con la evidencia que las sustenta.
  9. Asistente conversacional (DeepSeek opcional, con motor local de respaldo).

Reglas de esta capa
-------------------
* Solo presenta: la logica y las validaciones viven en ``db.py``.
* No escribe SQL ni abre conexiones a mano.
* Se ejecuta SIEMPRE con el Python de la ``venv`` del proyecto.

Ejecutar:
    .\\venv\\Scripts\\Activate.ps1
    streamlit run app.py
"""

from __future__ import annotations

import calendar
import inspect
import math
import random
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from string import Template

# ---------------------------------------------------------------------------
# 1. Guardia de entorno: impedir la ejecucion fuera de la venv
# ---------------------------------------------------------------------------

RAIZ = Path(__file__).resolve().parent
RUTA_VENV = RAIZ / "venv"


def _ejecuta_dentro_de_venv() -> bool:
    """True si el interprete actual es el de la venv del proyecto."""
    try:
        ejecutable = Path(sys.executable).resolve()
        ejecutable.relative_to(RUTA_VENV.resolve())
        return True
    except (OSError, ValueError):
        return False


if not _ejecuta_dentro_de_venv():
    print("=" * 70)
    print("FinanzAI no puede ejecutarse fuera del entorno virtual del proyecto.")
    print()
    print(f"  Python en uso : {sys.executable}")
    print(f"  Esperado      : {RUTA_VENV / 'Scripts' / 'python.exe'}")
    print()
    print("Solucion (Windows PowerShell):")
    print("  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass")
    print("  .\\venv\\Scripts\\Activate.ps1")
    print("  python -m pip install -r requirements.txt")
    print("  streamlit run app.py")
    print()
    print("Si PowerShell bloquea la activacion, usa el interprete directo:")
    print("  .\\venv\\Scripts\\python.exe -m streamlit run app.py")
    print("=" * 70)
    raise SystemExit(1)

try:
    import pandas as pd
    import plotly.graph_objects as go
    import requests
    import streamlit as st

    import db
    from config import ajustes
except ModuleNotFoundError as error:  # dependencias no instaladas en la venv
    print("=" * 70)
    print(f"Falta una dependencia en la venv: '{error.name}'.")
    print()
    print("Instala las dependencias del proyecto:")
    print("  .\\venv\\Scripts\\Activate.ps1")
    print("  python -m pip install -r requirements.txt")
    print("=" * 70)
    raise SystemExit(1) from error

# ---------------------------------------------------------------------------
# 2. Paleta e identidad visual
# ---------------------------------------------------------------------------

VERDE = "#0B3D2E"
VERDE_MEDIO = "#1F7A5C"
VERDE_CLARO = "#8BBFA9"
BLANCO = "#FFFFFF"
GRIS_FONDO = "#F5F7F6"
GRIS_BORDE = "#E3E8E5"
GRIS_LINEA = "#EEF1EF"
TEXTO = "#1B1F1D"
TEXTO_SUAVE = "#5A6660"
NEGATIVO = "#B3261E"

PALETA_BARRAS = ("#0B3D2E", "#155E45", "#1F7A5C", "#3E9375", "#63A98F", "#8BBFA9", "#AECEBF")

MESES_LARGOS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

CSS = Template("""
<style>
:root {
    --fin-verde: $verde;
    --fin-verde-medio: $verde_medio;
    --fin-verde-claro: $verde_claro;
    --fin-blanco: $blanco;
    --fin-fondo: $fondo;
    --fin-borde: $borde;
    --fin-linea: $linea;
    --fin-texto: $texto;
    --fin-texto-suave: $texto_suave;
    --fin-negativo: $negativo;
}

html, body, [class*="css"] {
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
}

.block-container {
    padding-top: 2.2rem;
    padding-bottom: 3rem;
    max-width: 1180px;
}

#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }

[data-testid="stSidebar"] {
    background: var(--fin-blanco);
    border-right: 1px solid var(--fin-borde);
}
[data-testid="stSidebar"] hr {
    margin: 0.9rem 0;
    border-color: var(--fin-linea);
}

/* Marca */
.fin-brand { display: flex; align-items: center; gap: 0.7rem; margin: 0.2rem 0 0.2rem 0; }
.fin-brand__mark {
    width: 38px; height: 38px; border-radius: 11px;
    background: var(--fin-verde); color: var(--fin-blanco);
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; font-size: 18px; letter-spacing: -0.02em;
}
.fin-brand__name {
    margin: 0; font-size: 1.05rem; font-weight: 700;
    color: var(--fin-verde); line-height: 1.15;
}
.fin-brand__tag {
    margin: 0; font-size: 0.68rem; color: var(--fin-texto-suave);
    text-transform: uppercase; letter-spacing: 0.08em;
}

/* Encabezados */
.fin-h1 {
    margin: 0 0 0.15rem 0; font-size: 1.7rem; font-weight: 700;
    color: var(--fin-verde); letter-spacing: -0.015em;
}
.fin-sub { margin: 0 0 1.3rem 0; font-size: 0.85rem; color: var(--fin-texto-suave); }
.fin-h2 {
    margin: 0 0 0.2rem 0; font-size: 1.18rem; font-weight: 700;
    color: var(--fin-verde); letter-spacing: -0.01em;
}
.fin-h2-sub {
    margin: 0 0 1rem 0; font-size: 0.8rem; color: var(--fin-texto-suave);
}
.fin-h3 {
    margin: 0 0 0.7rem 0; font-size: 0.72rem; font-weight: 600;
    color: var(--fin-texto-suave); text-transform: uppercase; letter-spacing: 0.09em;
}

/* Tarjetas KPI */
.fin-card {
    background: var(--fin-blanco);
    border: 1px solid var(--fin-borde);
    border-radius: 14px;
    padding: 1rem 1.05rem;
    height: 100%;
    min-height: 7.4rem;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    box-shadow: 0 1px 2px rgba(11, 61, 46, 0.04);
}
.fin-card__label {
    margin: 0 0 0.4rem 0;
    font-size: clamp(0.6rem, 1.1vw, 0.7rem);
    font-weight: 600;
    color: var(--fin-texto-suave);
    text-transform: uppercase;
    letter-spacing: 0.07em;
    line-height: 1.3;
    /* Nunca partir una palabra a la mitad: solo saltos entre palabras */
    white-space: normal;
    overflow-wrap: normal;
    word-break: normal;
    hyphens: none;
}
.fin-card__value {
    margin: 0;
    font-size: clamp(1.2rem, 2vw, 1.5rem);
    font-weight: 700;
    color: var(--fin-verde);
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
}
.fin-card__value--neg { color: var(--fin-negativo); }
.fin-card__note {
    margin: auto 0 0 0;
    padding-top: 0.4rem;
    font-size: 0.72rem;
    color: #7A8A83;
    font-variant-numeric: tabular-nums;
    line-height: 1.35;
}

/* Pantallas medianas: menos aire y tipografia mas compacta */
@media (max-width: 1280px) {
    .fin-card { padding: 0.85rem 0.8rem; min-height: 6.9rem; }
    .fin-card__label { font-size: 0.6rem; letter-spacing: 0.03em; }
    .fin-card__value { font-size: 1.22rem; }
    .fin-card__note { font-size: 0.68rem; }
}

/* Ventanas angostas: tarjetas apiladas, rotulo completo y legible */
@media (max-width: 900px) {
    .fin-card { min-height: 0; }
    .fin-card__label { font-size: 0.66rem; letter-spacing: 0.06em; }
    .fin-card__value { font-size: 1.35rem; }
    .fin-card__note { font-size: 0.72rem; }
}

/* Indicadores economicos (barra lateral) */
.fin-ind {
    background: var(--fin-blanco);
    border: 1px solid var(--fin-borde);
    border-radius: 12px;
    padding: 0.7rem 0.8rem;
}
.fin-ind__row {
    display: flex; align-items: baseline; justify-content: space-between; gap: 0.6rem;
    padding: 0.35rem 0; border-bottom: 1px solid var(--fin-linea);
}
.fin-ind__row:last-of-type { border-bottom: 0; }
.fin-ind__name {
    display: block; font-size: 0.72rem; color: var(--fin-texto-suave); line-height: 1.3;
}
.fin-ind__date {
    display: block; font-size: 0.64rem; color: #8A968F;
    font-variant-numeric: tabular-nums;
}
.fin-ind__value {
    font-size: 0.94rem; font-weight: 700; color: var(--fin-verde);
    font-variant-numeric: tabular-nums; white-space: nowrap;
}
.fin-ind__foot { margin: 0.5rem 0 0 0; font-size: 0.64rem; color: #8A968F; }
.fin-ind--aviso {
    font-size: 0.72rem; color: var(--fin-texto-suave);
    line-height: 1.45; border-style: dashed;
}

/* Sugerencia de categoria (clasificador) */
.fin-sug {
    display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem 0.5rem;
    margin: -0.1rem 0 0.9rem 0; line-height: 1.4;
    font-size: 0.78rem; color: var(--fin-texto-suave);
}
.fin-sug--vacia { font-size: 0.74rem; color: #8A968F; }
.fin-sug__tag {
    background: #E8F1ED; color: var(--fin-verde);
    border: 1px solid #D5E5DD; border-radius: 999px;
    padding: 0.06rem 0.5rem; font-size: 0.64rem; font-weight: 700;
    letter-spacing: 0.05em;
}
.fin-sug strong { color: var(--fin-verde); font-weight: 700; }
.fin-sug__alias { color: #8A968F; font-weight: 400; font-size: 0.72rem; }
.fin-sug__detalle { color: #8A968F; font-size: 0.72rem; }

/* Insights de habitos financieros */
.fin-insight {
    background: var(--fin-blanco);
    border: 1px solid var(--fin-borde);
    border-left: 3px solid var(--fin-verde-medio);
    border-radius: 12px;
    padding: 0.8rem 0.95rem;
    margin-bottom: 0.6rem;
    height: 100%;
}
.fin-insight--alerta {
    border-left-color: #B26A00;
    background: #FFFDF7;
}
.fin-insight--positivo { border-left-color: #2E7D32; }
.fin-insight__tag {
    display: inline-block; margin-bottom: 0.15rem;
    font-size: 0.6rem; font-weight: 700; letter-spacing: 0.09em;
    text-transform: uppercase; color: var(--fin-verde-medio);
}
.fin-insight--alerta .fin-insight__tag { color: #B26A00; }
.fin-insight--positivo .fin-insight__tag { color: #2E7D32; }
.fin-insight__titulo {
    margin: 0 0 0.2rem 0; font-size: 0.88rem; font-weight: 700;
    color: var(--fin-texto); line-height: 1.35;
}
.fin-insight__texto {
    margin: 0; font-size: 0.79rem; color: var(--fin-texto-suave); line-height: 1.5;
}

/* Recomendaciones personalizadas */
.fin-rec {
    background: var(--fin-blanco);
    border: 1px solid var(--fin-borde);
    border-radius: 14px;
    padding: 1rem 1.15rem;
    margin-bottom: 0.7rem;
}
.fin-rec__tag {
    display: inline-block; margin-bottom: 0.25rem;
    font-size: 0.6rem; font-weight: 700; letter-spacing: 0.09em;
    text-transform: uppercase; color: var(--fin-verde-medio);
}
.fin-rec__titulo {
    margin: 0 0 0.35rem 0; font-size: 0.98rem; font-weight: 700;
    color: var(--fin-verde); line-height: 1.35;
}
.fin-rec__texto {
    margin: 0 0 0.55rem 0; font-size: 0.83rem; color: var(--fin-texto-suave);
    line-height: 1.55;
}
.fin-rec__base {
    margin: 0; padding-top: 0.55rem; border-top: 1px dashed var(--fin-linea);
    font-size: 0.74rem; color: #8A968F; line-height: 1.45;
}
.fin-rec__base strong { color: var(--fin-verde-medio); font-weight: 600; }

/* Asistente */
.fin-chat-vacio {
    border: 1px dashed #CFD9D3; border-radius: 12px; background: var(--fin-blanco);
    padding: 0.9rem 1.05rem; margin-bottom: 0.6rem;
    font-size: 0.82rem; color: var(--fin-texto-suave); line-height: 1.55;
}

/* Estado vacio */
.fin-vacio {
    border: 1px dashed #CFD9D3; border-radius: 14px; background: var(--fin-blanco);
    padding: 1.8rem 1.2rem; text-align: center; color: var(--fin-texto-suave);
    font-size: 0.9rem; line-height: 1.6;
}
.fin-vacio strong { color: var(--fin-verde); }

/* Botones */
.stButton > button, .stFormSubmitButton > button { border-radius: 9px; }
div[data-testid="stFormSubmitButton"] button {
    background: var(--fin-verde); color: var(--fin-blanco);
    border: 1px solid var(--fin-verde); font-weight: 600;
}
div[data-testid="stFormSubmitButton"] button:hover {
    background: #14503C; border-color: #14503C; color: var(--fin-blanco);
}

/* Contenedores con borde: fondo blanco y esquinas suaves */
[data-testid="stVerticalBlockBorderWrapper"] > div {
    border-radius: 14px;
}
</style>
""").substitute(
    verde=VERDE,
    verde_medio=VERDE_MEDIO,
    verde_claro=VERDE_CLARO,
    blanco=BLANCO,
    fondo=GRIS_FONDO,
    borde=GRIS_BORDE,
    linea=GRIS_LINEA,
    texto=TEXTO,
    texto_suave=TEXTO_SUAVE,
    negativo=NEGATIVO,
)


# ---------------------------------------------------------------------------
# 3. Utilidades de presentacion
# ---------------------------------------------------------------------------

def _etiqueta_larga(mes_iso: str) -> str:
    """``"2026-12"`` -> ``"diciembre 2026"``."""
    anio, mes = mes_iso.split("-")
    return f"{MESES_LARGOS[int(mes) - 1]} {anio}"


def _mxn(valor: float) -> str:
    """Formatea pesos con signo; admite negativos (a diferencia de db.a_centavos)."""
    signo = "-" if valor < 0 else ""
    return f"{signo}${abs(valor):,.2f}"


def _mes_anterior(mes_iso: str) -> str:
    anio, mes = (int(parte) for parte in mes_iso.split("-"))
    mes -= 1
    if mes == 0:
        anio, mes = anio - 1, 12
    return f"{anio:04d}-{mes:02d}"


def _opciones_periodo(cantidad: int = 12) -> list[tuple[str, str]]:
    """Ultimos N meses como (etiqueta, "AAAA-MM"), del mas reciente al mas antiguo."""
    anio, mes = date.today().year, date.today().month
    opciones: list[tuple[str, str]] = []
    for _ in range(cantidad):
        clave = f"{anio:04d}-{mes:02d}"
        opciones.append((_etiqueta_larga(clave), clave))
        mes -= 1
        if mes == 0:
            anio, mes = anio - 1, 12
    return opciones


def _variacion(actual: float, anterior: float) -> str:
    if not anterior:
        return "sin referencia del mes anterior"
    cambio = (actual - anterior) / abs(anterior) * 100
    flecha = "▲" if cambio > 0.05 else ("▼" if cambio < -0.05 else "▬")
    return f"{flecha} {abs(cambio):.1f} % vs mes anterior"


def _variacion_puntos(actual: float | None, anterior: float | None) -> str:
    if actual is None or anterior is None:
        return "sin referencia del mes anterior"
    cambio = actual - anterior
    flecha = "▲" if cambio > 0.05 else ("▼" if cambio < -0.05 else "▬")
    return f"{flecha} {abs(cambio):.1f} pp vs mes anterior"


def _tarjeta(etiqueta: str, valor: str, nota: str, negativo: bool = False) -> str:
    clase = "fin-card__value fin-card__value--neg" if negativo else "fin-card__value"
    return (
        '<div class="fin-card">'
        f'<p class="fin-card__label">{etiqueta}</p>'
        f'<p class="{clase}">{valor}</p>'
        f'<p class="fin-card__note">{nota}</p>'
        "</div>"
    )


def _kwargs_ancho(funcion: object) -> dict[str, object]:
    """Argumento de ancho completo segun la version de Streamlit instalada.

    Evita el aviso de ``use_container_width`` obsoleto en versiones nuevas y
    sigue funcionando en versiones antiguas.
    """
    try:
        parametros = inspect.signature(funcion).parameters
    except (TypeError, ValueError):
        return {}
    if "width" in parametros:
        if parametros["width"].default == "stretch":
            return {}
        return {"width": "stretch"}
    return {"use_container_width": True}


def _tema_grafica(fig: go.Figure, alto: int = 340) -> go.Figure:
    """Aplica el estilo minimalista de FinanzAI a una figura de Plotly."""
    fig.update_layout(
        height=alto,
        margin=dict(l=6, r=18, t=28, b=6),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, system-ui, sans-serif", size=12, color=TEXTO),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=BLANCO, bordercolor=GRIS_BORDE, font_size=12),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.0, x=0,
            bgcolor="rgba(0,0,0,0)", font=dict(size=11, color=TEXTO_SUAVE),
        ),
        showlegend=True,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, showline=True, linecolor=GRIS_BORDE)
    fig.update_yaxes(gridcolor=GRIS_LINEA, zeroline=False, showline=False)
    return fig


def _grafica_tendencia(meses: int = 6) -> go.Figure | None:
    serie = db.tendencia_mensual(meses)
    if serie.empty or float(serie[["ingresos", "gastos"]].to_numpy().sum()) == 0:
        return None

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=serie["etiqueta"], y=serie["ingresos"],
            mode="lines+markers", name="Ingresos",
            line=dict(color=VERDE_MEDIO, width=2.6, shape="spline", smoothing=0.6),
            marker=dict(size=6, color=VERDE_MEDIO, line=dict(width=0)),
            hovertemplate="Ingresos: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=serie["etiqueta"], y=serie["gastos"],
            mode="lines+markers", name="Gastos",
            line=dict(color="#9AA8A1", width=2.2, shape="spline", smoothing=0.6),
            marker=dict(size=6, color="#9AA8A1", line=dict(width=0)),
            hovertemplate="Gastos: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.update_yaxes(tickprefix="$", tickformat=",.0f", rangemode="tozero")
    return _tema_grafica(fig, alto=330)


def _grafica_categorias(mes: str) -> go.Figure | None:
    datos = db.gastos_por_categoria(mes)
    if datos.empty:
        return None

    colores = [PALETA_BARRAS[min(indice, len(PALETA_BARRAS) - 1)] for indice in range(len(datos))]
    etiquetas = [
        f"${total:,.0f} · {porcentaje:.0f} %"
        for total, porcentaje in zip(datos["total"], datos["porcentaje"])
    ]

    fig = go.Figure(
        go.Bar(
            x=datos["total"], y=datos["categoria"], orientation="h",
            marker=dict(color=colores, line=dict(width=0)),
            text=etiquetas, textposition="outside", cliponaxis=False,
            textfont=dict(size=11, color=TEXTO_SUAVE),
            hovertemplate="%{y}: $%{x:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(bargap=0.42, showlegend=False)
    fig.update_xaxes(showgrid=True, gridcolor=GRIS_LINEA, zeroline=False,
                     tickprefix="$", tickformat=",.0f",
                     range=[0, float(datos["total"].max()) * 1.35])
    fig.update_yaxes(showgrid=False, autorange="reversed")
    return _tema_grafica(fig, alto=max(300, 46 * len(datos) + 90))


def _mensaje(tipo: str, texto: str) -> None:
    """Guarda un aviso para mostrarlo despues del rerun."""
    st.session_state["_fin_flash"] = (tipo, texto)


# ---------------------------------------------------------------------------
# 4. Datos de ejemplo
# ---------------------------------------------------------------------------

SUPERMERCADOS = (
    "Supermercado Soriana",
    "Supermercado Walmart",
    "Mercado local",
    "Supermercado La Comer",
    "Supermercado Chedraui",
)

OCIO = (
    "Cine y palomitas",
    "Restaurante con amigos",
    "Café de especialidad",
    "Pizza en casa",
    "Concierto",
)

#: Un gasto o ingreso extra por mes, del mas antiguo al mas reciente.
#: (dia, monto, tipo, categoria, descripcion)
EXTRAS_DEMO: tuple[tuple[int, float, str, str, str], ...] = (
    (24, 2800, "ingreso", "Freelance", "Diseño de logotipo"),
    (24, 260, "gasto", "Salud", "Farmacia del barrio"),
    (24, 1200, "gasto", "Educación", "Curso en línea"),
    (24, 890, "gasto", "Compras", "Ropa de temporada"),
    (24, 700, "gasto", "Salud", "Consulta médica"),
    (24, 3500, "ingreso", "Freelance", "Landing page para cliente"),
)


def _fecha_demo(meses_atras: int, dia: int) -> date | None:
    """Fecha del dia indicado en un mes pasado, o None si cae en el futuro."""
    hoy = date.today()
    anio, mes = hoy.year, hoy.month - meses_atras
    while mes <= 0:
        anio, mes = anio - 1, mes + 12
    dia_valido = min(dia, calendar.monthrange(anio, mes)[1])
    fecha = date(anio, mes, dia_valido)
    return fecha if fecha <= hoy else None


def _movimientos_demo(semilla: int = 20261201) -> list[tuple[date, int, str, str, str]]:
    """Genera ~60 movimientos repartidos en los ultimos 6 meses.

    Devuelve tuplas ``(fecha, monto_centavos, tipo, categoria, descripcion)``.
    La semilla fija hace que el demo sea reproducible y sin duplicados exactos.
    """
    azar = random.Random(semilla)
    movimientos: list[tuple[date, int, str, str, str]] = []
    usados: set[tuple[str, str, str, int]] = set()

    for atras in range(5, -1, -1):
        super_uno, super_dos = azar.sample(SUPERMERCADOS, 2)

        plan: list[tuple[int, float, str, str, str]] = [
            (1, 9_250, "ingreso", "Nómina", "Pago de nómina quincenal"),
            (16, 9_250, "ingreso", "Nómina", "Pago de nómina quincenal"),
            (1, 4_200, "gasto", "Vivienda", "Renta departamento"),
            (5, 599, "gasto", "Servicios", "Internet Telmex"),
            (8, azar.uniform(380, 780), "gasto", "Servicios", "Recibo CFE"),
            (3, azar.uniform(900, 1_400), "gasto", "Alimentación", super_uno),
            (18, azar.uniform(850, 1_350), "gasto", "Alimentación", super_dos),
            (6, azar.uniform(520, 700), "gasto", "Transporte", "Gasolina Pemex"),
            (21, azar.uniform(450, 650), "gasto", "Transporte", "Gasolina Pemex"),
            (12, azar.uniform(250, 520), "gasto", "Ocio", azar.choice(OCIO)),
        ]
        plan.append(EXTRAS_DEMO[5 - atras])

        for dia, monto, tipo, categoria, descripcion in plan:
            fecha = _fecha_demo(atras, dia)
            if fecha is None:  # el dia aun no llega en el mes en curso
                continue

            # Variacion realista: los gastos oscilan mas que la nomina.
            factor = azar.uniform(0.92, 1.08) if tipo == "gasto" else azar.uniform(0.995, 1.005)
            centavos = db.a_centavos(round(monto * factor, 2))

            clave = (fecha.isoformat(), categoria, descripcion, centavos)
            while clave in usados:  # garantiza que no haya duplicados exactos
                centavos += 1
                clave = (fecha.isoformat(), categoria, descripcion, centavos)

            usados.add(clave)
            movimientos.append((fecha, centavos, tipo, categoria, descripcion))

    return movimientos


def _insertar_demo() -> int:
    """Guarda los movimientos de ejemplo usando ``db.guardar_transaccion``."""
    insertados = 0
    for fecha, centavos, tipo, categoria, descripcion in _movimientos_demo():
        monto_texto = f"{centavos // 100}.{centavos % 100:02d}"
        db.guardar_transaccion(
            monto=monto_texto,
            tipo=tipo,
            categoria=categoria,
            descripcion=descripcion,
            fecha=fecha,
        )
        insertados += 1
    return insertados


# ---------------------------------------------------------------------------
# 5. Indicadores economicos oficiales (Banxico SIE)
# ---------------------------------------------------------------------------

URL_BANXICO = (
    "https://www.banxico.org.mx/SieAPIRest/service/v1/series/"
    "SF43718,SF61745/datos/oportuno"
)

#: id de serie -> (nombre visible, formato del valor)
SERIES_BANXICO: dict[str, tuple[str, str]] = {
    "SF43718": ("Tipo de cambio FIX", "{:,.4f}"),
    "SF61745": ("Tasa objetivo", "{:.2f} %"),
}

MENSAJES_BANXICO = {
    "sin_token": "Indicadores Banxico: configura BANXICO_TOKEN en .env",
    "timeout": "Indicadores Banxico: la consulta tardó más de 5 s.",
    "red": "Indicadores Banxico: sin conexión con el servicio.",
    "formato": "Indicadores Banxico: respuesta no reconocida.",
    "sin_datos": "Indicadores Banxico: sin datos publicados.",
}


class ErrorIndicadores(Exception):
    """Fallo controlado al consultar Banxico: nunca interrumpe la app."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


@st.cache_data(ttl=3600, show_spinner=False)
def _consultar_banxico() -> dict[str, dict[str, object]]:
    """Ultimo dato disponible de las series configuradas (cache de 1 hora).

    Los errores se lanzan como ``ErrorIndicadores``: Streamlit no cachea
    excepciones, asi que un fallo de red se reintenta en la siguiente carga.
    """
    token = ajustes.token_banxico
    if not token:
        raise ErrorIndicadores("sin_token")

    try:
        respuesta = requests.get(
            URL_BANXICO,
            headers={"Bmx-Token": token, "Accept": "application/json"},
            timeout=5,
        )
        respuesta.raise_for_status()
    except requests.Timeout as error:
        raise ErrorIndicadores("timeout") from error
    except requests.RequestException as error:
        raise ErrorIndicadores("red") from error

    try:
        cuerpo = respuesta.json()
    except ValueError as error:
        raise ErrorIndicadores("formato") from error

    series = (cuerpo.get("bmx") or {}).get("series") or []
    resultado: dict[str, dict[str, object]] = {}

    for serie in series:
        identificador = serie.get("idSerie")
        if identificador not in SERIES_BANXICO:
            continue

        registros = serie.get("datos") or []
        if not registros:
            continue

        ultimo = registros[-1]
        texto = str(ultimo.get("dato", "")).strip().replace(",", "")
        if not texto or texto.upper() in {"N/E", "N/A", "NA"}:
            continue
        try:
            valor = float(texto)
        except ValueError:
            continue

        resultado[str(identificador)] = {
            "fecha": str(ultimo.get("fecha", "")),
            "valor": valor,
        }

    if not resultado:
        raise ErrorIndicadores("sin_datos")
    return resultado


@st.cache_data(ttl=300, show_spinner=False)
def _indicadores_banxico() -> tuple[dict[str, dict[str, object]] | None, str | None]:
    """Datos listos para la tarjeta, o ``(None, motivo)`` si algo fallo.

    Cachea tambien los fallos durante 5 minutos: sin esto, cada interaccion
    reintentaria la consulta y con la red caida la app esperaria 5 s por clic.
    """
    try:
        return _consultar_banxico(), None
    except ErrorIndicadores as error:
        return None, error.motivo


def _tarjeta_indicadores() -> None:
    """Tarjeta compacta con tipo de cambio y tasa objetivo, o un aviso discreto."""
    st.markdown('<p class="fin-h3">Indicadores económicos</p>', unsafe_allow_html=True)

    datos, motivo = _indicadores_banxico()
    if datos is None:
        aviso = MENSAJES_BANXICO.get(motivo or "red", MENSAJES_BANXICO["red"])
        st.markdown(
            f'<div class="fin-ind fin-ind--aviso">{aviso}</div>',
            unsafe_allow_html=True,
        )
        return

    filas: list[str] = []
    for identificador, (nombre, formato) in SERIES_BANXICO.items():
        registro = datos.get(identificador)
        if registro is None:
            continue
        filas.append(
            '<div class="fin-ind__row">'
            "<div>"
            f'<span class="fin-ind__name">{nombre}</span>'
            f'<span class="fin-ind__date">{registro["fecha"]}</span>'
            "</div>"
            f'<strong class="fin-ind__value">{formato.format(registro["valor"])}</strong>'
            "</div>"
        )

    st.markdown(
        '<div class="fin-ind">'
        + "".join(filas)
        + '<p class="fin-ind__foot">Fuente: Banxico</p>'
        "</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 6. Clasificacion automatica de gastos (reglas lexicas, sin dependencias)
# ---------------------------------------------------------------------------

class Sugerencia:
    """Resultado del clasificador: categoria, confianza (0-1) y palabras clave."""

    __slots__ = ("categoria", "confianza", "palabras")

    def __init__(self, categoria: str, confianza: float, palabras: tuple[str, ...]) -> None:
        self.categoria = categoria
        self.confianza = confianza
        self.palabras = palabras

    def __repr__(self) -> str:
        return f"Sugerencia({self.categoria!r}, {self.confianza!r}, {self.palabras!r})"


def _normalizar_texto(texto: str) -> str:
    """Minusculas, sin acentos y con espacios simples."""
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    sin_acentos = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return " ".join(sin_acentos.split())


#: (categoria real en db.py, peso de la evidencia, patron) — el peso alto gana.
#: Los patrones se escriben sin acentos porque el texto se normaliza antes.
_REGLAS: tuple[tuple[str, int, str], ...] = (
    # --- Alimentación ---
    ("Alimentación", 5, r"\b(uber eats|didi food|rappi)\b"),
    ("Alimentación", 3,
     r"\b(supermercado|soriana|walmart|chedraui|calimax|la comer|costco|sam'?s club|"
     r"oxxo|abarrotes|despensa|carniceria|panaderia|fruteria|mercado)\w*"),
    ("Alimentación", 2,
     r"\b(comida|restaurante|cena|desayuno|tacos|pizza|sushi|hamburguesa|pollo|"
     r"tortas|cafe|starbucks|helado|mcdonald|burger|subway|domino'?s)\w*"),
    # --- Transporte ---
    ("Transporte", 3,
     r"\b(gasolina|combustible|pemex|uber|didi|taxi|metrobus|autobus|camion|pasaje|"
     r"boleto de avion|vuelo|estacionamiento|peaje|caseta|mecanico|llantas|verificacion)\w*"),
    ("Transporte", 2, r"\b(metro|aeropuerto|transporte|traslado)\w*"),
    ("Transporte", 1, r"\b(auto|carro|moto)\b"),
    # --- Vivienda ---
    ("Vivienda", 3,
     r"\b(renta|alquiler|hipoteca|predial|departamento|mantenimiento|administracion|"
     r"muebles|ferreteria|colchon|escritorio|remodelacion)\w*"),
    ("Vivienda", 2, r"\b(casa|hogar|limpieza|jardin|plomero|electricista|pintura)\w*"),
    # --- Servicios ---
    ("Servicios", 3,
     r"\b(cfe|electricidad|internet|telmex|izzi|totalplay|telcel|movistar|netflix|"
     r"spotify|disney|prime video|hbo|max|streaming|suscripcion|celular|telefono|"
     r"megacable|recibo de luz|recibo de agua|recibo de gas)\b"),
    ("Servicios", 2, r"\b(recibo|plan|cable|luz|agua|gas|seguro)\b"),
    # --- Ocio (equivale a "Entretenimiento") ---
    ("Ocio", 3,
     r"\b(cine|cinemex|cinepolis|concierto|teatro|museo|videojuego|bowling|karaoke|"
     r"six flags|parque de diversiones)\w*"),
    ("Ocio", 2,
     r"\b(bar|cerveza|cervezas|fiesta|fiestas|antro|discoteca|juego|juegos|"
     r"salida|salidas)\b"),
    ("Ocio", 1, r"\b(diversion|entretenimiento)\w*"),
    # --- Salud ---
    ("Salud", 3,
     r"\b(farmacia|medicamento|medicina|doctor|medico|dentista|hospital|clinica|"
     r"laboratorio|gimnasio|simi|consultorio|terapia|psicologo|nutriologo)\w*"),
    ("Salud", 2, r"\b(consulta|analisis|vitaminas|suplemento|seguro medico|optica)\w*"),
    # --- Educación ---
    ("Educación", 3,
     r"\b(escuela|colegiatura|universidad|curso|diplomado|maestria|utiles|papeleria|"
     r"libro|colegio|prepa|preparatoria)\w*"),
    ("Educación", 2, r"\b(taller|clase|ingles|duolingo|platzi|udemy|capacitacion|examen)\w*"),
    # --- Otros gastos (equivale a "Otros") ---
    ("Otros gastos", 3,
     r"\b(regalo|donativo|multa|tramite|comision|notaria|abogado|impuesto|tenencia)\w*"),
    ("Otros gastos", 2, r"\b(banco|penalizacion|interes)\w*"),
    ("Otros gastos", 1, r"\b(otro|varios)\w*"),
)

REGLAS_CLASIFICACION: tuple[tuple[str, int, re.Pattern[str]], ...] = tuple(
    (categoria, peso, re.compile(patron))
    for categoria, peso, patron in _REGLAS
)

#: La app siempre guarda el nombre real del catalogo de db.py. Estos alias son
#: la terminologia con la que suele nombrarse cada categoria en el documento.
ALIAS_CATEGORIA = {"Ocio": "Entretenimiento", "Otros gastos": "Otros"}


def clasificar_descripcion(descripcion: str) -> Sugerencia | None:
    """Sugiere una categoria a partir de palabras clave del texto.

    Devuelve ``None`` si no hay ninguna coincidencia. La confianza combina la
    evidencia acumulada con una penalizacion cuando dos categorias empatan.
    """
    texto = _normalizar_texto(descripcion or "")
    if len(texto) < 3:
        return None

    puntajes: dict[str, int] = {}
    detectadas: dict[str, set[str]] = {}

    for categoria, peso, patron in REGLAS_CLASIFICACION:
        encontradas = {m.group(0) for m in patron.finditer(texto)}
        if not encontradas:
            continue
        puntajes[categoria] = puntajes.get(categoria, 0) + peso
        detectadas.setdefault(categoria, set()).update(encontradas)

    if not puntajes:
        return None

    orden = sorted(puntajes.items(), key=lambda par: (-par[1], par[0]))
    categoria, puntaje = orden[0]
    segundo = orden[1][1] if len(orden) > 1 else 0

    confianza = min(0.98, 0.55 + 0.11 * puntaje)
    if segundo >= puntaje - 1:  # dos categorias casi empatadas: baja la certeza
        confianza *= 0.75

    return Sugerencia(
        categoria=categoria,
        confianza=round(confianza, 2),
        palabras=tuple(sorted(detectadas[categoria])),
    )


def _aplicar_sugerencia() -> None:
    """Callback del campo Descripcion: mueve el selector a la categoria sugerida."""
    if st.session_state.get("fin_tipo_visible", "Gasto") != "Gasto":
        return
    sugerencia = clasificar_descripcion(st.session_state.get("fin_descripcion", ""))
    if sugerencia is not None:
        st.session_state["fin_categoria_gasto"] = sugerencia.categoria


def _mostrar_sugerencia(sugerencia: Sugerencia | None, categoria_elegida: str) -> None:
    """Pildora discreta con la sugerencia, su confianza y las palabras detectadas."""
    if sugerencia is None:
        st.markdown(
            '<div class="fin-sug fin-sug--vacia">'
            '<span class="fin-sug__tag">IA</span>'
            "Sin coincidencias claras: elige la categoría manualmente."
            "</div>",
            unsafe_allow_html=True,
        )
        return

    detalle = ", ".join(sugerencia.palabras[:3])
    alias = ALIAS_CATEGORIA.get(sugerencia.categoria)
    nombre = (
        f'{sugerencia.categoria} <span class="fin-sug__alias">({alias})</span>'
        if alias
        else sugerencia.categoria
    )
    editada = (
        '<span class="fin-sug__detalle">· categoría elegida manualmente</span>'
        if categoria_elegida and categoria_elegida != sugerencia.categoria
        else ""
    )
    st.markdown(
        '<div class="fin-sug">'
        '<span class="fin-sug__tag">IA</span>'
        f"<span>Sugerencia: <strong>{nombre}</strong> · "
        f"confianza {sugerencia.confianza:.0%}</span>"
        f'<span class="fin-sug__detalle">Detectado: {detalle}</span>'
        f"{editada}"
        "</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 7. Proyeccion financiera a 3 meses (promedios historicos)
# ---------------------------------------------------------------------------

DIAS_MINIMOS_HISTORIAL = 30

#: Escenario -> porcentaje del ahorro promedio que se proyecta cada mes.
FACTORES_ESCENARIO: tuple[tuple[str, float], ...] = (
    ("Conservador", 0.80),
    ("Moderado", 1.00),
    ("Optimista", 1.20),
)

COLORES_ESCENARIO = {
    "Conservador": VERDE_CLARO,
    "Moderado": VERDE_MEDIO,
    "Optimista": VERDE,
}


class Historial:
    """Resumen del comportamiento mensual real usado para proyectar."""

    __slots__ = ("meses", "ingresos", "gastos", "ahorro", "dias", "parcial")

    def __init__(
        self,
        meses: list[str],
        ingresos: float,
        gastos: float,
        ahorro: float,
        dias: int,
        parcial: bool,
    ) -> None:
        self.meses = meses
        self.ingresos = ingresos
        self.gastos = gastos
        self.ahorro = ahorro
        self.dias = dias
        self.parcial = parcial


def analizar_historial() -> Historial | None:
    """Promedios mensuales de ingresos, gastos y ahorro.

    Usa los meses ya cerrados; si solo existe el mes en curso, proyecta con el
    (marcando ``parcial``). Devuelve ``None`` si no hay ningun dato.
    """
    serie = db.tendencia_mensual(36)
    con_datos = serie[(serie["ingresos"] > 0) | (serie["gastos"] > 0)]
    if con_datos.empty:
        return None

    primer_mes = str(con_datos.iloc[0]["mes"])
    primeras = db.listar_transacciones(primer_mes)
    if primeras.empty:
        return None
    try:
        inicio = date.fromisoformat(str(primeras["fecha"].min()))
    except ValueError:
        return None

    mes_actual = date.today().strftime("%Y-%m")
    completos = con_datos[con_datos["mes"] != mes_actual]
    base = completos if not completos.empty else con_datos

    return Historial(
        meses=[str(mes) for mes in base["mes"]],
        ingresos=round(float(base["ingresos"].mean()), 2),
        gastos=round(float(base["gastos"].mean()), 2),
        ahorro=round(float(base["ahorro"].mean()), 2),
        dias=(date.today() - inicio).days,
        parcial=completos.empty,
    )


def construir_proyeccion(historial: Historial) -> pd.DataFrame:
    """Ahorro mensual estimado para los proximos 3 meses, por escenario."""
    filas: list[dict[str, object]] = []
    anio, mes = date.today().year, date.today().month

    for _ in range(3):
        mes += 1
        if mes > 12:
            anio, mes = anio + 1, 1
        clave = f"{anio:04d}-{mes:02d}"
        fila: dict[str, object] = {"mes": clave, "etiqueta": _etiqueta_larga(clave)}
        for nombre, factor in FACTORES_ESCENARIO:
            fila[nombre] = round(historial.ahorro * factor, 2)
        filas.append(fila)

    return pd.DataFrame(filas)


def _grafica_proyeccion(proyeccion: pd.DataFrame) -> go.Figure:
    """Lineas de ahorro acumulado: hoy (0) y el cierre de cada uno de los 3 meses."""
    etiquetas = ["Hoy", *proyeccion["etiqueta"].tolist()]

    fig = go.Figure()
    for nombre, _factor in FACTORES_ESCENARIO:
        acumulado = [0.0, *proyeccion[nombre].cumsum().round(2).tolist()]
        fig.add_trace(
            go.Scatter(
                x=etiquetas,
                y=acumulado,
                mode="lines+markers",
                name=nombre,
                line=dict(color=COLORES_ESCENARIO[nombre], width=2.4, shape="spline", smoothing=0.5),
                marker=dict(size=7, color=COLORES_ESCENARIO[nombre], line=dict(width=0)),
                hovertemplate=f"{nombre}: $%{{y:,.2f}}<extra></extra>",
            )
        )

    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _tema_grafica(fig, alto=320)


# ---------------------------------------------------------------------------
# 8. Habitos financieros (insights sobre el historial)
# ---------------------------------------------------------------------------

MESES_INSIGHTS = 12
UMBRAL_COMPRA_PEQUENA = 400.0
MIN_COMPRAS_PEQUENAS = 4
UMBRAL_PICO_GASTO = 0.25

ETIQUETAS_INSIGHT = {
    "alerta": "Alerta",
    "info": "Observación",
    "positivo": "Buen hábito",
}


class Insight:
    """Observación sobre los hábitos, con su tono y el texto para la interfaz."""

    __slots__ = ("tipo", "titulo", "texto")

    def __init__(self, tipo: str, titulo: str, texto: str) -> None:
        self.tipo = tipo
        self.titulo = titulo
        self.texto = texto


def _transacciones_del_periodo(serie: pd.DataFrame) -> pd.DataFrame:
    """Junta los movimientos de los meses con datos (una consulta por mes)."""
    partes: list[pd.DataFrame] = []
    for mes in serie["mes"].astype(str):
        tabla = db.listar_transacciones(mes)
        if not tabla.empty:
            partes.append(tabla)
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True)


def _historial_para_analisis() -> tuple[pd.DataFrame, pd.DataFrame, int] | None:
    """Serie mensual, movimientos y numero de meses, sin el mes en curso.

    Ese mes esta incompleto y promediarlo distorsiona cualquier conclusion.
    """
    serie = db.tendencia_mensual(MESES_INSIGHTS)
    con_datos = serie[(serie["ingresos"] > 0) | (serie["gastos"] > 0)]
    if con_datos.empty:
        return None

    mes_actual = date.today().strftime("%Y-%m")
    completos = con_datos[con_datos["mes"] != mes_actual]
    base = (completos if not completos.empty else con_datos).reset_index(drop=True)
    return base, _transacciones_del_periodo(base), len(base)


def _enumerar(elementos: list[str]) -> str:
    """``["a", "b", "c"]`` -> ``"a, b y c"``."""
    if not elementos:
        return ""
    if len(elementos) == 1:
        return elementos[0]
    return f"{', '.join(elementos[:-1])} y {elementos[-1]}"


def generar_insights() -> list[Insight]:
    """Detecta hábitos con reglas simples y redacta observaciones sin juzgar."""
    analisis = _historial_para_analisis()
    if analisis is None:
        return []

    base, transacciones, meses = analisis
    gastos = (
        transacciones[transacciones["tipo"] == "gasto"]
        if not transacciones.empty
        else pd.DataFrame(columns=["categoria", "monto"])
    )

    total_ingresos = float(base["ingresos"].sum())
    total_gastos = float(base["gastos"].sum())
    total_ahorro = total_ingresos - total_gastos
    insights: list[Insight] = []

    # 1. Meses con balance negativo (o el merito de no tenerlos).
    negativos = base[base["ahorro"] < 0]
    if not negativos.empty:
        detalle = _enumerar(
            [_etiqueta_larga(str(mes)) for mes in negativos["mes"].head(3)]
        )
        plural = "meses" if len(negativos) > 1 else "mes"
        insights.append(
            Insight(
                "alerta",
                f"{len(negativos)} {plural} con balance negativo",
                f"En {detalle} tus gastos superaron a tus ingresos. No es un fracaso: "
                "suele ocurrir en meses con gastos extraordinarios. Identificar qué los "
                "provocó te ayuda a anticiparlo la próxima vez.",
            )
        )
    else:
        insights.append(
            Insight(
                "positivo",
                "Ningún mes con balance negativo",
                f"En los últimos {meses} meses con datos tus ingresos cubrieron tus gastos. "
                "Ese margen es la base de todo lo demás; sostenerlo vale más que un mes "
                "excepcional de ahorro.",
            )
        )

    # 2. Categoria con mayor gasto acumulado.
    if not gastos.empty and total_gastos > 0:
        por_categoria = gastos.groupby("categoria")["monto"].sum().sort_values(ascending=False)
        categoria = str(por_categoria.index[0])
        monto_categoria = float(por_categoria.iloc[0])
        porcentaje = monto_categoria / total_gastos * 100
        insights.append(
            Insight(
                "info",
                f"{categoria} concentra el {porcentaje:.0f} % de tus egresos",
                f"Suma {_mxn(monto_categoria)} en {meses} meses. Es la categoría donde una "
                "optimización pequeña tiene más efecto: revisar si hay consumos recurrentes "
                "que puedas ajustar puede liberar margen sin cambiar tu estilo de vida.",
            )
        )

    # 3. Compras pequenas: monto bajo, muchas veces.
    if not gastos.empty and total_gastos > 0:
        pequenas = gastos[gastos["monto"] < UMBRAL_COMPRA_PEQUENA]
        if len(pequenas) >= MIN_COMPRAS_PEQUENAS:
            suma = float(pequenas["monto"].sum())
            porcentaje = suma / total_gastos * 100
            insights.append(
                Insight(
                    "info",
                    f"{len(pequenas)} compras pequeñas",
                    f"Los gastos menores a ${UMBRAL_COMPRA_PEQUENA:,.0f} suman {_mxn(suma)}, "
                    f"el {porcentaje:.0f} % de tus egresos. Por sí solos no son un problema; "
                    "revisarlos juntos una vez al mes muestra dónde se escapa el dinero sin "
                    "que lo notes.",
                )
            )

    # 4. Tasa de ahorro sobre el total del periodo.
    if total_ingresos > 0:
        tasa = total_ahorro / total_ingresos * 100
        if tasa >= 20:
            tipo, texto = (
                "positivo",
                f"Destinas el {tasa:.0f} % de tus ingresos al ahorro "
                f"({_mxn(total_ahorro)} de {_mxn(total_ingresos)}). Estás por encima de la "
                "referencia habitual del 20 %; lo valioso ahora es mantener el ritmo.",
            )
        elif tasa >= 0:
            tipo, texto = (
                "info",
                f"Destinas el {tasa:.0f} % de tus ingresos al ahorro "
                f"({_mxn(total_ahorro)} de {_mxn(total_ingresos)}). Subir cinco puntos de "
                "forma gradual suele funcionar mejor que un esfuerzo grande de un solo mes.",
            )
        else:
            tipo, texto = (
                "alerta",
                f"En el periodo gastaste {_mxn(abs(total_ahorro))} más de lo que ingresaste. "
                "No pasa nada por un mes así; si se repite, conviene revisar primero las "
                "categorías más grandes, no los gastos pequeños.",
            )
        insights.append(Insight(tipo, f"Tasa de ahorro: {tasa:.0f} %", texto))

    # 5. Pico de gasto: comparacion mes a mes y mes mas alto del periodo.
    orden = base.sort_values("mes").reset_index(drop=True)
    variaciones = orden["gastos"].pct_change()
    if variaciones.notna().any() and float(variaciones.max()) >= UMBRAL_PICO_GASTO:
        indice = int(variaciones.idxmax())
        salto = float(variaciones.iloc[indice]) * 100
        mes = str(orden["mes"].iloc[indice])
        diferencia = float(orden["gastos"].iloc[indice] - orden["gastos"].iloc[indice - 1])
        insights.append(
            Insight(
                "alerta",
                f"Tu gasto subió {salto:.0f} % en {_etiqueta_larga(mes)}",
                f"Ese mes gastaste {_mxn(diferencia)} más que el anterior. Un salto así "
                "normalmente viene de un gasto puntual; si se vuelve recurrente, apartarlo "
                "en el presupuesto evita que desordene los meses siguientes.",
            )
        )
    elif total_gastos > 0:
        indice = int(orden["gastos"].idxmax())
        mes = str(orden["mes"].iloc[indice])
        pico = float(orden["gastos"].iloc[indice])
        promedio = float(orden["gastos"].mean())
        exceso = (pico / promedio - 1) * 100 if promedio else 0
        insights.append(
            Insight(
                "info",
                f"Tu mes de mayor gasto fue {_etiqueta_larga(mes)}",
                f"Gastaste {_mxn(pico)}, un {exceso:.0f} % arriba de tu promedio mensual "
                f"({_mxn(promedio)}). Si ese pico vino de algo puntual, separarlo te da una "
                "lectura más real de tu mes típico.",
            )
        )

    prioridad = {"alerta": 0, "info": 1, "positivo": 2}
    return sorted(insights, key=lambda insight: prioridad.get(insight.tipo, 3))


def _html_insight(insight: Insight) -> str:
    etiqueta = ETIQUETAS_INSIGHT.get(insight.tipo, "Observación")
    return (
        f'<div class="fin-insight fin-insight--{insight.tipo}">'
        f'<span class="fin-insight__tag">{etiqueta}</span>'
        f'<p class="fin-insight__titulo">{insight.titulo}</p>'
        f'<p class="fin-insight__texto">{insight.texto}</p>'
        "</div>"
    )


# ---------------------------------------------------------------------------
# 9. Recomendaciones personalizadas
# ---------------------------------------------------------------------------

#: Categorias que cuentan como gasto esencial para el fondo de emergencia.
GASTOS_ESENCIALES = frozenset(
    {"Vivienda", "Servicios", "Alimentación", "Transporte", "Salud", "Educación"}
)

#: Consejo concreto segun la categoria con mayor gasto.
CONSEJOS_POR_CATEGORIA = {
    "Vivienda": (
        "renegociar el contrato al renovar, revisar los servicios incluidos y comparar "
        "opciones de renta en la zona"
    ),
    "Alimentación": (
        "planear el súper de la semana, comparar precios y reservar el delivery para "
        "ocasiones puntuales"
    ),
    "Transporte": (
        "combinar trayectos, comparar gasolineras y revisar si las apps de transporte te "
        "cuestan más que una alternativa fija"
    ),
    "Servicios": (
        "comparar proveedores de internet y telefonía, y cancelar las suscripciones que "
        "ya no usas"
    ),
    "Ocio": (
        "fijar un monto mensual para salidas y elegir dentro de ese límite las que más "
        "disfrutas"
    ),
    "Compras": (
        "esperar 48 horas antes de una compra no planeada y revisar si sigue teniendo sentido"
    ),
}


class Recomendacion:
    """Sugerencia practica con la evidencia que la sustenta."""

    __slots__ = ("etiqueta", "titulo", "texto", "justificacion")

    def __init__(self, etiqueta: str, titulo: str, texto: str, justificacion: str) -> None:
        self.etiqueta = etiqueta
        self.titulo = titulo
        self.texto = texto
        self.justificacion = justificacion


def generar_recomendaciones() -> list[Recomendacion]:
    """Cuatro sugerencias conectadas a las cifras reales del usuario."""
    analisis = _historial_para_analisis()
    if analisis is None:
        return []

    base, transacciones, meses = analisis
    if transacciones.empty:
        return []
    gastos = transacciones[transacciones["tipo"] == "gasto"]
    if gastos.empty:
        return []

    ingresos_prom = float(base["ingresos"].mean())
    gastos_prom = float(base["gastos"].mean())
    ahorro_prom = float(base["ahorro"].mean())

    por_categoria = gastos.groupby("categoria")["monto"].sum().sort_values(ascending=False)
    total_gastos = float(por_categoria.sum())
    if total_gastos <= 0:
        return []

    categoria = str(por_categoria.index[0])
    total_categoria = float(por_categoria.iloc[0])
    mensual_categoria = total_categoria / meses
    porcentaje_categoria = total_categoria / total_gastos * 100

    necesidades = sum(float(por_categoria.get(c, 0.0)) for c in GASTOS_ESENCIALES) / meses
    gustos = max(gastos_prom - necesidades, 0.0)
    recomendaciones: list[Recomendacion] = []

    # 1. Reduccion de gastos en la categoria con mayor egreso.
    recorte = mensual_categoria * 0.10
    consejo = CONSEJOS_POR_CATEGORIA.get(
        categoria,
        "revisar los dos o tres gastos recurrentes más grandes y ponerles un límite mensual",
    )
    recomendaciones.append(
        Recomendacion(
            "Reducción de gastos",
            f"Un ajuste del 10 % en {categoria}",
            f"Es tu mayor egreso: {_mxn(mensual_categoria)} al mes en promedio. Un recorte de una "
            f"décima parte liberaría {_mxn(recorte)} mensuales, que pueden ir directo a tu fondo de "
            f"emergencia. Una forma concreta de lograrlo es {consejo}.",
            f"tu categoría de mayor gasto es {categoria}: {_mxn(total_categoria)} acumulados en "
            f"{meses} meses ({porcentaje_categoria:.0f} % de tus egresos).",
        )
    )

    # 2. Presupuesto 50/30/20 aterrizado en sus cifras.
    if ingresos_prom > 0:
        proporcion_necesidades = necesidades / ingresos_prom * 100
        proporcion_gustos = gustos / ingresos_prom * 100
        proporcion_ahorro = max(ahorro_prom, 0.0) / ingresos_prom * 100

        cierre = ""
        if proporcion_necesidades > 50:
            cierre = (
                " Tus necesidades ya pasan del 50 %, así que el margen de ajuste está en los "
                "gustos y en el ahorro, no en recortar lo esencial."
            )
        elif proporcion_gustos > 30:
            cierre = " Tus gustos pasan del 30 %: ahí está el espacio más rápido para ajustar."

        recomendaciones.append(
            Recomendacion(
                "Presupuesto",
                "Un 50/30/20 aterrizado en tus cifras",
                f"Con un ingreso promedio de {_mxn(ingresos_prom)}, la referencia sería "
                f"{_mxn(ingresos_prom * 0.5)} en necesidades, {_mxn(ingresos_prom * 0.3)} en gustos y "
                f"{_mxn(ingresos_prom * 0.2)} al ahorro. Hoy tus proporciones son "
                f"{proporcion_necesidades:.0f} % / {proporcion_gustos:.0f} % / "
                f"{proporcion_ahorro:.0f} %." + cierre,
                f"tu ingreso promedio es {_mxn(ingresos_prom)} y tu gasto promedio por categoría "
                f"de los últimos {meses} meses.",
            )
        )

    # 3. Fondo de emergencia de 3 a 6 meses de gastos esenciales.
    meta_tres = necesidades * 3
    meta_seis = necesidades * 6
    if ahorro_prom > 0:
        meses_meta = math.ceil(meta_tres / ahorro_prom) if ahorro_prom else 0
        texto_fondo = (
            f"Tus gastos esenciales suman {_mxn(necesidades)} al mes, así que un colchón de 3 a 6 "
            f"meses equivale a {_mxn(meta_tres)}–{_mxn(meta_seis)}. Con tu ahorro promedio de "
            f"{_mxn(ahorro_prom)} cubrirías los 3 meses en unos {meses_meta} meses si mantienes el ritmo."
        )
        evidencia_fondo = (
            f"tus gastos esenciales son {_mxn(necesidades)} al mes y tu ahorro promedio "
            f"{_mxn(ahorro_prom)} al mes."
        )
    else:
        texto_fondo = (
            f"Tus gastos esenciales suman {_mxn(necesidades)} al mes: el objetivo de 3 a 6 meses "
            f"es {_mxn(meta_tres)}–{_mxn(meta_seis)}. Hoy tu balance no genera ahorro; el primer "
            "paso es estabilizar el mes y apartar una cantidad pequeña y constante."
        )
        evidencia_fondo = (
            f"tus gastos esenciales son {_mxn(necesidades)} al mes y tu balance mensual promedio "
            "es negativo."
        )

    recomendaciones.append(
        Recomendacion(
            "Fondo de emergencia",
            "De 3 a 6 meses de gastos esenciales",
            texto_fondo,
            evidencia_fondo,
        )
    )

    # 4. Alternativas de inversion de bajo riesgo (solo informativo).
    if ahorro_prom > 0:
        evidencia_inversion = (
            f"tu ahorro promedio es {_mxn(ahorro_prom)} al mes: ese es el flujo que suele "
            "destinarse a instrumentos líquidos de bajo riesgo."
        )
    else:
        evidencia_inversion = (
            f"tus gastos esenciales son {_mxn(necesidades)} al mes, la referencia para "
            "dimensionar el colchón que se mantiene disponible."
        )
    recomendaciones.append(
        Recomendacion(
            "Inversión de bajo riesgo",
            "Dónde suele guardarse el fondo de emergencia",
            "Instrumentos como los CETES (deuda del gobierno federal), los pagarés bancarios y las "
            "cuentas de ahorro con rendimiento son opciones de riesgo bajo que suelen usarse para el "
            "fondo de emergencia. Antes de elegir, compara tres cosas: rendimiento, liquidez (qué tan "
            "rápido dispones del dinero) y plazo. Las tasas de CETES se publican en cetesdirecto.com y "
            "la tasa objetivo de Banxico aparece en la barra lateral de esta app.",
            evidencia_inversion + " No se recomienda ningún instrumento en particular.",
        )
    )

    return recomendaciones


def _html_recomendacion(recomendacion: Recomendacion) -> str:
    return (
        '<div class="fin-rec">'
        f'<span class="fin-rec__tag">{recomendacion.etiqueta}</span>'
        f'<p class="fin-rec__titulo">{recomendacion.titulo}</p>'
        f'<p class="fin-rec__texto">{recomendacion.texto}</p>'
        f'<p class="fin-rec__base"><strong>Basado en:</strong> {recomendacion.justificacion}</p>'
        "</div>"
    )


# ---------------------------------------------------------------------------
# 10. Asistente conversacional (DeepSeek opcional + motor local)
# ---------------------------------------------------------------------------

URL_DEEPSEEK = "https://api.deepseek.com/chat/completions"
MODELO_DEEPSEEK = "deepseek-chat"

SISTEMA_ASISTENTE = (
    "Eres el asistente financiero de FinanzAI. Respondes en español, con un tono "
    "cercano, claro y educativo. Usas solamente las cifras del resumen que recibes; "
    "si un dato no aparece, lo dices en lugar de inventarlo. No das asesoría de "
    "inversión personalizada ni recomiendas instrumentos concretos: puedes explicar "
    "conceptos generales como CETES, fondo de emergencia o la regla 50/30/20. "
    "Respondes en tres a seis frases, sin tecnicismos innecesarios, y cierras "
    "recordando que tus consejos no sustituyen asesoría financiera certificada."
)

PREGUNTAS_SUGERIDAS = (
    "¿En qué gasto más?",
    "¿Cuánto he ahorrado?",
    "¿Cuál es mi balance?",
    "Consejos",
    "Tipo de cambio",
)


def _resumen_financiero(periodo: str) -> dict[str, object]:
    """Cifras reales que alimentan al asistente (mes elegido + historico)."""
    actual = db.resumen_mes(periodo)
    categorias_mes = db.gastos_por_categoria(periodo)

    top_mes: dict[str, object] | None = None
    if not categorias_mes.empty:
        fila = categorias_mes.iloc[0]
        top_mes = {
            "categoria": str(fila["categoria"]),
            "monto": float(fila["total"]),
            "porcentaje": float(fila["porcentaje"]),
        }

    historico: dict[str, object] | None = None
    analisis = _historial_para_analisis()
    if analisis is not None:
        base, transacciones, meses = analisis
        top_historico: dict[str, object] | None = None
        if not transacciones.empty:
            gastos = transacciones[transacciones["tipo"] == "gasto"]
            if not gastos.empty:
                por_categoria = gastos.groupby("categoria")["monto"].sum()
                por_categoria = por_categoria.sort_values(ascending=False)
                top_historico = {
                    "categoria": str(por_categoria.index[0]),
                    "monto": float(por_categoria.iloc[0]),
                }
        historico = {
            "meses": meses,
            "ingresos_prom": float(base["ingresos"].mean()),
            "gastos_prom": float(base["gastos"].mean()),
            "ahorro_prom": float(base["ahorro"].mean()),
            "ahorro_total": float(base["ahorro"].sum()),
            "ingresos_total": float(base["ingresos"].sum()),
            "top": top_historico,
        }

    indicadores, _motivo = _indicadores_banxico()

    return {
        "periodo": periodo,
        "etiqueta": _etiqueta_larga(periodo),
        "ingresos": float(actual["ingresos_centavos"]) / 100,
        "gastos": float(actual["gastos_centavos"]) / 100,
        "ahorro": float(actual["ahorro_centavos"]) / 100,
        "tasa": actual["tasa_ahorro"],
        "movimientos": int(actual["movimientos"]),
        "top_mes": top_mes,
        "historico": historico,
        "indicadores": indicadores,
    }


def _texto_contexto(resumen: dict[str, object]) -> str:
    """Resumen en texto plano para el modelo (corto: ~200 palabras)."""
    lineas = [
        f"Resumen de {resumen['etiqueta']}:",
        f"- Ingresos: {_mxn(float(resumen['ingresos']))} ({resumen['movimientos']} movimientos).",
        f"- Gastos: {_mxn(float(resumen['gastos']))}.",
        f"- Ahorro: {_mxn(float(resumen['ahorro']))} "
        f"(tasa {resumen['tasa'] if resumen['tasa'] is not None else 'sin ingresos'} %).",
    ]

    top_mes = resumen["top_mes"]
    if isinstance(top_mes, dict):
        lineas.append(
            f"- Mayor gasto del mes: {top_mes['categoria']} "
            f"({_mxn(float(top_mes['monto']))}, {float(top_mes['porcentaje']):.0f} % del gasto)."
        )

    historico = resumen["historico"]
    if isinstance(historico, dict):
        lineas.append(
            f"Historico de {historico['meses']} meses: ingresos promedio "
            f"{_mxn(float(historico['ingresos_prom']))}, gastos "
            f"{_mxn(float(historico['gastos_prom']))}, ahorro "
            f"{_mxn(float(historico['ahorro_prom']))} al mes."
        )
        top = historico["top"]
        if isinstance(top, dict):
            lineas.append(
                f"- Mayor gasto acumulado: {top['categoria']} ({_mxn(float(top['monto']))})."
            )

    indicadores = resumen["indicadores"]
    if isinstance(indicadores, dict):
        fix = indicadores.get("SF43718")
        tasa = indicadores.get("SF61745")
        partes = []
        if isinstance(fix, dict):
            partes.append(f"tipo de cambio FIX {float(fix['valor']):,.4f} ({fix['fecha']})")
        if isinstance(tasa, dict):
            partes.append(f"tasa objetivo {float(tasa['valor']):.2f} % ({tasa['fecha']})")
        if partes:
            lineas.append("Indicadores Banxico: " + "; ".join(partes) + ".")

    return "\n".join(lineas)


def _respuesta_deepseek(
    pregunta: str,
    contexto: str,
    historial: list[dict[str, str]],
) -> str | None:
    """Llama a DeepSeek. Devuelve ``None`` ante cualquier fallo (se usa el motor local)."""
    clave = ajustes.clave_deepseek
    if not clave:
        return None

    mensajes = [{"role": "system", "content": f"{SISTEMA_ASISTENTE}\n\n{contexto}"}]
    for mensaje in historial[-6:]:
        mensajes.append({"role": mensaje["rol"], "content": mensaje["contenido"]})
    mensajes.append({"role": "user", "content": pregunta})

    try:
        respuesta = requests.post(
            URL_DEEPSEEK,
            headers={
                "Authorization": f"Bearer {clave}",
                "Content-Type": "application/json",
            },
            json={
                "model": MODELO_DEEPSEEK,
                "messages": mensajes,
                "temperature": 0.4,
                "max_tokens": 400,
            },
            timeout=30,
        )
        respuesta.raise_for_status()
        contenido = respuesta.json()["choices"][0]["message"]["content"]
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
        return None

    texto = str(contenido).strip()
    return texto or None


def _respuesta_local(pregunta: str, resumen: dict[str, object]) -> str:
    """Motor de respaldo: contesta con las cifras reales, sin red ni API."""
    texto = _normalizar_texto(pregunta)
    etiqueta = str(resumen["etiqueta"])
    ingresos = float(resumen["ingresos"])
    gastos = float(resumen["gastos"])
    ahorro = float(resumen["ahorro"])
    tasa = resumen["tasa"]
    movimientos = int(resumen["movimientos"])

    def contiene(*claves: str) -> bool:
        return any(clave in texto for clave in claves)

    if contiene("hola", "buenas", "que puedes", "ayuda", "quien eres"):
        return (
            "Hola, soy el asistente de FinanzAI. Puedo leer tus cifras y responder "
            "cosas como «¿en qué gasto más?», «¿cuánto he ahorrado?», «¿cuál es mi "
            "balance?», «consejos» o «tipo de cambio». Todo se calcula con tus "
            "movimientos registrados."
        )

    if movimientos == 0:
        return (
            f"Todavía no tengo movimientos registrados en {etiqueta}. Cuando anotes "
            "algunos (o cargues los datos demo) puedo decirte en qué gastas más, "
            "cuánto ahorras y cómo va tu balance."
        )

    top_mes = resumen["top_mes"]

    if contiene("en que gasto", "en que se me va", "mayor gasto", "gasto mas", "donde gasto"):
        if isinstance(top_mes, dict):
            return (
                f"En {etiqueta} tu mayor gasto fue **{top_mes['categoria']}**: "
                f"{_mxn(float(top_mes['monto']))}, el "
                f"{float(top_mes['porcentaje']):.0f} % de lo que gastaste. "
                "Si quieres recortar sin sacrificar mucho, ahí es donde más se nota: "
                "revisa los dos o tres cargos más grandes de esa categoría."
            )
        return f"En {etiqueta} no tengo gastos registrados todavía."

    if contiene("ahorr"):
        detalle = f"En {etiqueta} tu ahorro fue **{_mxn(ahorro)}**"
        if tasa is not None:
            detalle += f" (tasa de ahorro del {float(tasa):.1f} %)"
        historico = resumen["historico"]
        if isinstance(historico, dict):
            detalle += (
                f". En los últimos {historico['meses']} meses acumulas "
                f"{_mxn(float(historico['ahorro_total']))} de ahorro, con un promedio de "
                f"{_mxn(float(historico['ahorro_prom']))} al mes"
            )
        return detalle + "."

    if contiene("balance", "como voy", "resultado"):
        if ahorro >= 0:
            comentario = "Vas en positivo: lo que entra cubre lo que sale."
        else:
            comentario = (
                "El mes cerró en déficit, algo normal cuando hay gastos puntuales; "
                "si se repite, conviene revisar las categorías más grandes antes que "
                "los gastos pequeños."
            )
        return (
            f"Tu balance de {etiqueta} es **{_mxn(ahorro)}**: ingresos de "
            f"{_mxn(ingresos)} menos gastos de {_mxn(gastos)}. {comentario}"
        )

    if contiene("tipo de cambio", "dolar", "banxico", "tasa objetivo", "cetes", "indicador"):
        indicadores = resumen["indicadores"]
        if isinstance(indicadores, dict) and indicadores:
            partes = []
            fix = indicadores.get("SF43718")
            objetivo = indicadores.get("SF61745")
            if isinstance(fix, dict):
                partes.append(
                    f"el tipo de cambio FIX está en **{float(fix['valor']):,.4f} MXN** "
                    f"por dólar (dato del {fix['fecha']})"
                )
            if isinstance(objetivo, dict):
                partes.append(
                    f"la tasa objetivo de Banxico es **{float(objetivo['valor']):.2f} %** "
                    f"(dato del {objetivo['fecha']})"
                )
            if partes:
                return "Según Banxico, " + " y ".join(partes) + "."
        return (
            "No pude consultar los indicadores de Banxico en este momento. Si tienes "
            "BANXICO_TOKEN configurado en el .env, revisa la conexión; mientras tanto, "
            "puedo ayudarte con tus propias cifras."
        )

    if contiene("presupuesto", "50/30/20", "regla"):
        if ingresos > 0:
            return (
                f"Con ingresos de {_mxn(ingresos)} en {etiqueta}, la regla 50/30/20 "
                f"sugiere {_mxn(ingresos * 0.5)} para necesidades, {_mxn(ingresos * 0.3)} "
                f"para gustos y {_mxn(ingresos * 0.2)} para ahorro. Ahora mismo estás "
                f"gastando {_mxn(gastos)} y ahorrando {_mxn(ahorro)}."
            )
        return "Sin ingresos registrados en el mes no puedo calcular proporciones."

    if contiene("consejo", "recomend", "que hago", "como ahorro", "tip"):
        ideas: list[str] = []
        if isinstance(top_mes, dict):
            ahorro_potencial = float(top_mes["monto"]) * 0.10
            ideas.append(
                f"prueba un ajuste del 10 % en {top_mes['categoria']}: liberarías unos "
                f"{_mxn(ahorro_potencial)} al mes"
            )
        if tasa is not None and float(tasa) < 20:
            ideas.append(
                "aparta una cantidad fija apenas recibas tu ingreso; subir cinco puntos "
                "de ahorro de forma gradual funciona mejor que un esfuerzo grande"
            )
        ideas.append(
            "define un fondo de emergencia de 3 meses de gastos esenciales y revísalo "
            "una vez al mes"
        )
        return "Ideas para {0}: {1}.".format(etiqueta, "; ".join(ideas[:3]))

    if contiene("ingreso", "cuanto gano", "gane"):
        return f"En {etiqueta} registraste ingresos por {_mxn(ingresos)}."

    if contiene("gasto total", "cuanto gaste", "gastos"):
        return (
            f"En {etiqueta} registraste gastos por {_mxn(gastos)} en "
            f"{movimientos} movimientos, con un ahorro de {_mxn(ahorro)}."
        )

    return (
        f"Esto es lo que veo en {etiqueta}: ingresos de {_mxn(ingresos)}, gastos de "
        f"{_mxn(gastos)} y un balance de {_mxn(ahorro)}. Puedes preguntarme «¿en qué "
        "gasto más?», «¿cuánto he ahorrado?», «¿cuál es mi balance?», «consejos» o "
        "«tipo de cambio»."
    )


def _responder(
    pregunta: str,
    resumen: dict[str, object],
    historial: list[dict[str, str]],
) -> tuple[str, str]:
    """Devuelve (respuesta, fuente) usando DeepSeek si hay clave y responde."""
    respuesta = _respuesta_deepseek(pregunta, _texto_contexto(resumen), historial)
    if respuesta is not None:
        return respuesta, "IA · DeepSeek"
    return _respuesta_local(pregunta, resumen), "Respuesta local"


# ---------------------------------------------------------------------------
# 11. Pagina
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="FinanzAI",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(CSS, unsafe_allow_html=True)

try:
    db.iniciar_db()
except Exception as error:  # base corrupta o sin permisos
    st.error(f"No se pudo abrir la base de datos: {error}")
    st.stop()

# --- Barra lateral ---
with st.sidebar:
    st.markdown(
        '<div class="fin-brand">'
        '<div class="fin-brand__mark">F</div>'
        '<div>'
        '<p class="fin-brand__name">FinanzAI</p>'
        '<p class="fin-brand__tag">Asistente financiero</p>'
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown("---")

    periodo = st.selectbox(
        "Periodo",
        options=[clave for _, clave in _opciones_periodo()],
        format_func=_etiqueta_larga,
        help="Mes que se muestra en el resumen, las graficas y la tabla.",
    )

    st.markdown("---")
    total_registros = db.contar_transacciones()
    st.caption(f"Movimientos registrados: **{total_registros}**")
    st.caption(f"Base de datos: `{db.ruta_bd()}`")

    st.markdown("---")
    _tarjeta_indicadores()

    st.markdown("---")
    st.caption("Datos de ejemplo")
    if st.button(
        "Cargar datos demo (6 meses)",
        help="Inserta unos 60 movimientos ficticios repartidos en los últimos 6 meses.",
    ):
        if db.contar_transacciones() > 0:
            _mensaje(
                "warning",
                "La base ya tiene movimientos. Usa «Limpiar base de datos» y vuelve a intentarlo.",
            )
        else:
            with st.spinner("Generando 6 meses de historial..."):
                try:
                    insertados = _insertar_demo()
                except db.ErrorDatos as error:
                    _mensaje("error", f"No se pudo cargar el demo: {error}")
                else:
                    _mensaje("success", f"{insertados} movimientos de ejemplo cargados.")
        st.rerun()

    with st.expander("Zona de riesgo"):
        st.caption(
            "Borra todos los movimientos y deja solo las categorías base. "
            "No se puede deshacer."
        )
        if st.button("Limpiar base de datos", type="secondary"):
            db.iniciar_db(reiniciar=True)
            _mensaje("success", "Base de datos reiniciada: 0 movimientos.")
            st.rerun()

    st.markdown("---")
    st.caption("FinanzAI · MVP v0.1")

# --- Aviso pendiente (alta o borrado) ---
aviso = st.session_state.pop("_fin_flash", None)
if aviso:
    getattr(st, aviso[0])(aviso[1])

# --- Encabezado ---
resumen = db.resumen_mes(periodo)
resumen_anterior = db.resumen_mes(_mes_anterior(periodo))

st.markdown(
    f'<h1 class="fin-h1">Resumen de {_etiqueta_larga(periodo)}</h1>'
    f'<p class="fin-sub">{resumen["movimientos"]} movimientos en el periodo · '
    "cifras en pesos mexicanos</p>",
    unsafe_allow_html=True,
)

# --- 4 tarjetas de resumen ---
tasa = resumen["tasa_ahorro"]
tasa_anterior = resumen_anterior["tasa_ahorro"]
ahorro = int(resumen["ahorro_centavos"])

columnas = st.columns(4, gap="medium")
columnas[0].markdown(
    _tarjeta(
        "Ingresos",
        db.formato_mxn(int(resumen["ingresos_centavos"])),
        _variacion(int(resumen["ingresos_centavos"]), int(resumen_anterior["ingresos_centavos"])),
    ),
    unsafe_allow_html=True,
)
columnas[1].markdown(
    _tarjeta(
        "Gastos",
        db.formato_mxn(int(resumen["gastos_centavos"])),
        _variacion(int(resumen["gastos_centavos"]), int(resumen_anterior["gastos_centavos"])),
    ),
    unsafe_allow_html=True,
)
columnas[2].markdown(
    _tarjeta(
        "Ahorro",
        db.formato_mxn(ahorro),
        _variacion(ahorro, int(resumen_anterior["ahorro_centavos"])),
        negativo=ahorro < 0,
    ),
    unsafe_allow_html=True,
)
columnas[3].markdown(
    _tarjeta(
        "Tasa de ahorro",
        f"{tasa:.1f} %" if tasa is not None else "—",
        _variacion_puntos(tasa, tasa_anterior),
        negativo=bool(tasa is not None and tasa < 0),
    ),
    unsafe_allow_html=True,
)

st.write("")

# --- Graficas ---
izquierda, derecha = st.columns([3, 2], gap="medium")

with izquierda:
    with st.container(border=True):
        st.markdown('<p class="fin-h3">Tendencia mensual</p>', unsafe_allow_html=True)
        fig_tendencia = _grafica_tendencia(6)
        if fig_tendencia is None:
            st.markdown(
                '<div class="fin-vacio"><strong>Aún no hay historial.</strong><br>'
                "Registra movimientos para ver la evolución de tus ingresos y gastos.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.plotly_chart(
                fig_tendencia,
                config={"displayModeBar": False},
                **_kwargs_ancho(st.plotly_chart),
            )

with derecha:
    with st.container(border=True):
        st.markdown('<p class="fin-h3">Gasto por categoría</p>', unsafe_allow_html=True)
        fig_categorias = _grafica_categorias(periodo)
        if fig_categorias is None:
            st.markdown(
                '<div class="fin-vacio"><strong>Sin gastos en el periodo.</strong><br>'
                "Cuando registres un gasto verás aquí su distribución.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.plotly_chart(
                fig_categorias,
                config={"displayModeBar": False},
                **_kwargs_ancho(st.plotly_chart),
            )

st.write("")

# --- Habitos financieros ---
st.markdown(
    '<h2 class="fin-h2">Hábitos financieros</h2>'
    '<p class="fin-h2-sub">Patrones detectados en tu historial, con ideas para '
    "aprovecharlos.</p>",
    unsafe_allow_html=True,
)

insights = generar_insights()
if not insights:
    st.info(
        "Aún no hay movimientos suficientes para detectar hábitos. Registra algunos "
        "y vuelve a esta sección."
    )
else:
    columnas_insights = st.columns(2, gap="medium")
    for posicion, insight in enumerate(insights):
        with columnas_insights[posicion % 2]:
            st.markdown(_html_insight(insight), unsafe_allow_html=True)

st.write("")

# --- Recomendaciones personalizadas ---
st.markdown(
    '<h2 class="fin-h2">Recomendaciones personalizadas</h2>'
    '<p class="fin-h2-sub">Acciones concretas a partir de tus propias cifras, con el dato '
    "que justifica cada una.</p>",
    unsafe_allow_html=True,
)

recomendaciones = generar_recomendaciones()
if not recomendaciones:
    st.info(
        "Necesitamos al menos un mes con gastos registrados para darte recomendaciones "
        "útiles. Registra algunos movimientos y vuelve a esta sección."
    )
else:
    for recomendacion in recomendaciones:
        st.markdown(_html_recomendacion(recomendacion), unsafe_allow_html=True)
    st.caption(
        "Nota: Esta información es educativa, no garantiza rendimientos ni constituye "
        "asesoría financiera personalizada."
    )

st.write("")

# --- Proyeccion financiera a 3 meses ---
st.markdown(
    '<h2 class="fin-h2">Proyección financiera · próximos 3 meses</h2>'
    '<p class="fin-h2-sub">Escenarios calculados con tu promedio mensual real de '
    "ingresos, gastos y ahorro.</p>",
    unsafe_allow_html=True,
)

historial = analizar_historial()

if historial is None or historial.dias < DIAS_MINIMOS_HISTORIAL:
    st.info(
        "Se requieren al menos 30 días de historial para proyectar escenarios "
        "confiables. Registra tus movimientos y vuelve a intentarlo."
    )
else:
    proyeccion = construir_proyeccion(historial)

    if historial.ahorro <= 0:
        st.warning(
            "Tu promedio histórico es negativo: en los últimos meses gastaste más "
            "de lo que ingresaste. La proyección refleja ese déficit, no un ahorro."
        )

    with st.container(border=True):
        rango_meses = (
            f"{_etiqueta_larga(historial.meses[0]).capitalize()} – "
            f"{_etiqueta_larga(historial.meses[-1]).capitalize()}"
        )
        base = f"Calculado con {len(historial.meses)} mes(es) con datos ({rango_meses})"
        if historial.parcial:
            base += " · incluye el mes en curso"
        st.caption(
            f"{base} · ingresos promedio {_mxn(historial.ingresos)} · "
            f"gastos {_mxn(historial.gastos)} · "
            f"ahorro {_mxn(historial.ahorro)} al mes"
        )

        st.plotly_chart(
            _grafica_proyeccion(proyeccion),
            config={"displayModeBar": False},
            **_kwargs_ancho(st.plotly_chart),
        )

        resumen_escenarios = pd.DataFrame(
            {
                "Escenario": [nombre for nombre, _ in FACTORES_ESCENARIO],
                "Ahorro mensual": [proyeccion[nombre].iloc[0] for nombre, _ in FACTORES_ESCENARIO],
                "Acumulado 3 meses": [
                    proyeccion[nombre].sum() for nombre, _ in FACTORES_ESCENARIO
                ],
            }
        )
        st.dataframe(
            resumen_escenarios,
            hide_index=True,
            column_config={
                "Escenario": st.column_config.TextColumn("Escenario", width="medium"),
                "Ahorro mensual": st.column_config.NumberColumn(
                    "Ahorro mensual", format="$%.2f"
                ),
                "Acumulado 3 meses": st.column_config.NumberColumn(
                    "Acumulado 3 meses", format="$%.2f"
                ),
            },
            **_kwargs_ancho(st.dataframe),
        )
        st.caption(
            "Nota: Esta es una simulación basada en tu comportamiento histórico y "
            "no constituye una garantía financiera."
        )

st.write("")

# --- Formulario de alta ---
with st.container(border=True):
    st.markdown('<p class="fin-h3">Nuevo movimiento</p>', unsafe_allow_html=True)

    tipo_visible = st.radio(
        "Tipo de movimiento",
        options=("Gasto", "Ingreso"),
        horizontal=True,
        captions=("Dinero que sale", "Dinero que entra"),
        key="fin_tipo_visible",
    )
    tipo = "gasto" if tipo_visible == "Gasto" else "ingreso"

    # Todos los campos viven fuera de un st.form: dentro, los widgets no
    # actualizan la pagina hasta enviar, y la sugerencia no se veria en vivo.
    if st.session_state.pop("_fin_limpiar_campos", False):
        st.session_state["fin_descripcion"] = ""
        st.session_state.pop("fin_monto", None)
        st.session_state.pop("fin_fecha", None)
        st.session_state.pop("fin_categoria_gasto", None)
        st.session_state.pop("fin_categoria_ingreso", None)

    descripcion = st.text_input(
        "Descripción (opcional)",
        key="fin_descripcion",
        max_chars=db.LARGO_MAX_DESCRIPCION,
        placeholder="Ej. Compré comida en Walmart",
        on_change=_aplicar_sugerencia,
    )

    opciones_categoria = db.categorias(tipo=tipo)
    clave_categoria = f"fin_categoria_{tipo}"
    if st.session_state.get(clave_categoria) not in opciones_categoria:
        st.session_state.pop(clave_categoria, None)

    if tipo == "gasto":
        sugerencia = clasificar_descripcion(descripcion)
        categoria_elegida = st.session_state.get(clave_categoria) or ""
        _mostrar_sugerencia(sugerencia, categoria_elegida)
    else:
        st.caption("La clasificación automática solo aplica a los gastos.")

    fila_uno = st.columns([1, 1.2, 1], gap="medium")
    fecha = fila_uno[0].date_input(
        "Fecha", value=date.today(), format="DD/MM/YYYY", key="fin_fecha"
    )
    categoria = fila_uno[1].selectbox(
        "Categoría", options=opciones_categoria, key=clave_categoria
    )
    monto = fila_uno[2].number_input(
        "Monto (MXN)",
        min_value=0.0,
        value=None,
        step=50.0,
        format="%.2f",
        placeholder="0.00",
        key="fin_monto",
    )

    guardar = st.button("Guardar movimiento", type="primary")

    if guardar:
        if monto is None or float(monto) <= 0:
            st.error("Escribe un monto mayor que cero.")
        else:
            try:
                db.guardar_transaccion(
                    monto=float(monto),
                    tipo=tipo,
                    categoria=categoria,
                    descripcion=descripcion,
                    fecha=fecha,
                )
            except db.ErrorDatos as error:
                st.error(str(error))
            else:
                st.session_state["_fin_limpiar_campos"] = True
                _mensaje("success", f"Movimiento guardado en {categoria}.")
                st.rerun()

st.write("")

# --- Tabla del mes ---
with st.container(border=True):
    st.markdown(
        f'<p class="fin-h3">Movimientos de {_etiqueta_larga(periodo)}</p>',
        unsafe_allow_html=True,
    )

    tabla = db.listar_transacciones(periodo)

    if tabla.empty:
        st.markdown(
            '<div class="fin-vacio"><strong>Sin movimientos registrados.</strong><br>'
            "Usa el formulario de arriba para anotar tu primer ingreso o gasto.</div>",
            unsafe_allow_html=True,
        )
    else:
        vista = tabla.rename(
            columns={
                "fecha": "Fecha",
                "categoria": "Categoría",
                "descripcion": "Descripción",
                "tipo": "Tipo",
                "monto": "Monto",
            }
        )[["Fecha", "Categoría", "Descripción", "Tipo", "Monto"]]
        vista["Tipo"] = vista["Tipo"].map({"gasto": "Gasto", "ingreso": "Ingreso"})

        st.dataframe(
            vista,
            hide_index=True,
            column_config={
                "Fecha": st.column_config.TextColumn("Fecha", width="small"),
                "Categoría": st.column_config.TextColumn("Categoría", width="medium"),
                "Descripción": st.column_config.TextColumn("Descripción", width="large"),
                "Tipo": st.column_config.TextColumn("Tipo", width="small"),
                "Monto": st.column_config.NumberColumn("Monto", format="$%.2f"),
            },
            **_kwargs_ancho(st.dataframe),
        )

        st.caption(
            f"{len(vista)} movimientos · "
            f"Ingresos {db.formato_mxn(int(resumen['ingresos_centavos']))} · "
            f"Gastos {db.formato_mxn(int(resumen['gastos_centavos']))} · "
            f"Ahorro {db.formato_mxn(int(resumen['ahorro_centavos']))}"
        )

        with st.expander("Eliminar un movimiento"):
            opciones = {
                (
                    f"{fila.id} · {fila.fecha} · {fila.categoria} · "
                    f"{db.formato_mxn(int(fila.monto_centavos))}"
                    + (f" · {fila.descripcion}" if fila.descripcion else "")
                ): int(fila.id)
                for fila in tabla.itertuples()
            }
            elegido = st.selectbox(
                "Selecciona el movimiento", options=list(opciones), key="fin_borrar"
            )
            if st.button("Eliminar movimiento", type="secondary"):
                if db.eliminar_transaccion(opciones[elegido]):
                    _mensaje("success", "Movimiento eliminado.")
                    st.rerun()

st.write("")

# --- Asistente FinanzAI ---
st.markdown(
    '<h2 class="fin-h2">Asistente FinanzAI</h2>'
    '<p class="fin-h2-sub">Pregunta por tus propias cifras. Responde con IA si hay '
    "DEEPSEEK_API_KEY configurada; si no, usa el motor local con tus datos.</p>",
    unsafe_allow_html=True,
)

if "fin_chat" not in st.session_state:
    st.session_state["fin_chat"] = []

with st.container(border=True):
    cabecera_chat = st.columns([4, 1])
    if st.session_state["fin_chat"]:
        if cabecera_chat[1].button("Limpiar", type="secondary", key="fin_limpiar_chat"):
            st.session_state["fin_chat"] = []
            st.rerun()

    if not st.session_state["fin_chat"]:
        st.markdown(
            '<div class="fin-chat-vacio">'
            "Puedes empezar con: «¿En qué gasto más?», «¿Cuánto he ahorrado?», "
            "«¿Cuál es mi balance?», «Consejos» o «Tipo de cambio»."
            "</div>",
            unsafe_allow_html=True,
        )

    for mensaje in st.session_state["fin_chat"]:
        with st.chat_message(mensaje["rol"]):
            st.markdown(mensaje["contenido"])
            if mensaje.get("motor"):
                st.caption(f"Fuente: {mensaje['motor']}")

    pregunta = st.chat_input("Escribe tu pregunta sobre tus finanzas…")
    if pregunta:
        resumen_chat = _resumen_financiero(periodo)
        with st.spinner("Revisando tus cifras…"):
            respuesta, motor = _responder(pregunta, resumen_chat, st.session_state["fin_chat"])
        st.session_state["fin_chat"].append({"rol": "user", "contenido": pregunta})
        st.session_state["fin_chat"].append(
            {"rol": "assistant", "contenido": respuesta, "motor": motor}
        )
        st.rerun()

    st.caption(
        "Los consejos del asistente son educativos y no sustituyen asesoría "
        "financiera certificada."
    )

st.write("")
st.caption(
    "FinanzAI es una herramienta de organizacion financiera con fines educativos. "
    "No constituye asesoria financiera ni de inversion."
)
