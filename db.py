"""Capa de datos de FinanzAI: SQLite + Pandas.

Reglas de esta capa
-------------------
* El dinero se guarda en **centavos enteros** (INTEGER). Nunca ``float`` en la
  base de datos: 0.1 + 0.2 != 0.3 y los totales dejarian de cuadrar.
* Todo el SQL usa **parametros** (``?``). Ningun dato del usuario se concatena
  en la consulta.
* **No importa Streamlit**: se puede probar desde la consola y reutilizar en
  cualquier otra interfaz.
* Las funciones de escritura validan monto, tipo, fecha y categoria *antes* de
  tocar la base de datos.

Uso rapido
----------
    >>> import db
    >>> db.iniciar_db()
    >>> db.guardar_transaccion(250.50, "gasto", "Alimentación", "Comida")
    >>> db.resumen_mes()["ahorro_centavos"]
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Iterator

import pandas as pd

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

RUTA_POR_DEFECTO = Path("data") / "finanzai.db"
TIPOS_VALIDOS: tuple[str, ...] = ("ingreso", "gasto")
CENTAVO = Decimal("0.01")
LARGO_MAX_DESCRIPCION = 200

#: Catalogo inicial. Se inserta una sola vez al llamar a :func:`iniciar_db`.
CATEGORIAS_BASE: dict[str, tuple[str, ...]] = {
    "ingreso": (
        "Nómina",
        "Freelance",
        "Ventas",
        "Intereses",
        "Otros ingresos",
    ),
    "gasto": (
        "Alimentación",
        "Transporte",
        "Vivienda",
        "Servicios",
        "Salud",
        "Ocio",
        "Educación",
        "Compras",
        "Otros gastos",
    ),
}

_MESES_ES = (
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
)


class ErrorDatos(ValueError):
    """Dato de entrada invalido. El mensaje esta listo para mostrar al usuario."""


# ---------------------------------------------------------------------------
# Conexion y esquema
# ---------------------------------------------------------------------------

def ruta_bd(ruta: str | Path | None = None) -> Path:
    """Devuelve la ruta del archivo SQLite y crea la carpeta si no existe.

    Orden de busqueda: argumento explicito -> variable de entorno
    ``FINANZAI_DB_PATH`` -> ``data/finanzai.db``.
    """
    if ruta is not None:
        camino = Path(ruta)
    else:
        camino = Path(os.environ.get("FINANZAI_DB_PATH") or RUTA_POR_DEFECTO)
    camino.parent.mkdir(parents=True, exist_ok=True)
    return camino


@contextmanager
def conectar(ruta: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Conexion transaccional a la base: commit al salir bien, rollback al fallar."""
    conexion = sqlite3.connect(ruta_bd(ruta), timeout=10.0)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.execute("PRAGMA busy_timeout = 5000")
    conexion.execute("PRAGMA journal_mode = WAL")
    try:
        yield conexion
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def iniciar_db(ruta: str | Path | None = None, reiniciar: bool = False) -> Path:
    """Crea las tablas y el catalogo de categorias si no existen.

    Es idempotente: se puede llamar en cada arranque de la aplicacion.
    Con ``reiniciar=True`` borra la base anterior (util en pruebas).
    """
    camino = ruta_bd(ruta)

    if reiniciar:
        for sufijo in ("", "-wal", "-shm"):
            archivo = Path(str(camino) + sufijo)
            if archivo.exists():
                archivo.unlink()

    with conectar(camino) as conexion:
        conexion.executescript(
            """
            CREATE TABLE IF NOT EXISTS categorias (
                id     INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                tipo   TEXT NOT NULL CHECK (tipo IN ('ingreso', 'gasto')),
                UNIQUE (nombre, tipo)
            );

            CREATE TABLE IF NOT EXISTS transacciones (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha          TEXT    NOT NULL,
                tipo           TEXT    NOT NULL CHECK (tipo IN ('ingreso', 'gasto')),
                categoria      TEXT    NOT NULL,
                descripcion    TEXT    NOT NULL DEFAULT '',
                monto_centavos INTEGER NOT NULL CHECK (monto_centavos > 0),
                creado_en      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE INDEX IF NOT EXISTS idx_transacciones_fecha
                ON transacciones (fecha);
            CREATE INDEX IF NOT EXISTS idx_transacciones_tipo
                ON transacciones (tipo);
            """
        )
        conexion.executemany(
            "INSERT OR IGNORE INTO categorias (nombre, tipo) VALUES (?, ?)",
            [(nombre, tipo) for tipo, nombres in CATEGORIAS_BASE.items() for nombre in nombres],
        )
    return camino


# ---------------------------------------------------------------------------
# Conversion y formato de dinero
# ---------------------------------------------------------------------------

def a_centavos(monto: str | int | float | Decimal) -> int:
    """Convierte un monto en pesos a centavos enteros.

    Acepta ``"$1,234.50"``, ``1234.5`` o ``Decimal("1234.50")``.
    Redondea a dos decimales (mitad hacia arriba) para evitar 12.345 -> 12.34.
    """
    if isinstance(monto, bool):
        raise ErrorDatos("El monto debe ser un numero, no un valor booleano.")

    if isinstance(monto, str):
        limpio = monto.strip().replace("$", "").replace(",", "").replace(" ", "")
        if not limpio:
            raise ErrorDatos("El monto esta vacio.")
        try:
            valor = Decimal(limpio)
        except InvalidOperation as error:
            raise ErrorDatos(f"'{monto}' no es un monto valido.") from error
    elif isinstance(monto, Decimal):
        valor = monto
    elif isinstance(monto, (int, float)):
        # str() intermedio evita el ruido binario de float (0.1 -> "0.1").
        valor = Decimal(str(monto))
    else:
        raise ErrorDatos("El monto debe ser un numero o texto con digitos.")

    if not valor.is_finite():
        raise ErrorDatos("El monto debe ser un numero finito.")

    centavos = int((valor * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if centavos <= 0:
        raise ErrorDatos("El monto debe ser mayor que cero.")
    return centavos


def a_pesos(centavos: int) -> Decimal:
    """Convierte centavos enteros a ``Decimal`` con dos decimales."""
    return (Decimal(int(centavos)) / 100).quantize(CENTAVO)


def formato_mxn(centavos: int) -> str:
    """Formatea centavos como moneda mexicana: ``$1,234.50`` / ``-$980.00``."""
    valor = a_pesos(abs(int(centavos)))
    signo = "-" if int(centavos) < 0 else ""
    return f"{signo}${valor:,.2f}"


# ---------------------------------------------------------------------------
# Validaciones internas
# ---------------------------------------------------------------------------

def _normalizar_tipo(tipo: str) -> str:
    if not isinstance(tipo, str):
        raise ErrorDatos("El tipo debe ser texto: 'ingreso' o 'gasto'.")
    limpio = tipo.strip().lower()
    if limpio not in TIPOS_VALIDOS:
        raise ErrorDatos("El tipo debe ser 'ingreso' o 'gasto'.")
    return limpio


def _normalizar_fecha(fecha: str | date | datetime | None) -> str:
    """Devuelve la fecha como ``YYYY-MM-DD``."""
    if fecha is None or (isinstance(fecha, str) and not fecha.strip()):
        return date.today().isoformat()
    if isinstance(fecha, datetime):
        return fecha.date().isoformat()
    if isinstance(fecha, date):
        return fecha.isoformat()
    if isinstance(fecha, str):
        texto = fecha.strip()
        for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(texto, formato).date().isoformat()
            except ValueError:
                continue
        raise ErrorDatos("La fecha debe tener el formato AAAA-MM-DD o DD/MM/AAAA.")
    raise ErrorDatos("La fecha debe ser texto, date o datetime.")


def _normalizar_mes(mes: str | date | datetime | None) -> str:
    """Devuelve el mes como ``YYYY-MM``. Sin argumento, el mes actual."""
    if mes is None or (isinstance(mes, str) and not mes.strip()):
        return date.today().strftime("%Y-%m")
    if isinstance(mes, (date, datetime)):
        return mes.strftime("%Y-%m")
    if isinstance(mes, str):
        texto = mes.strip()
        for formato in ("%Y-%m", "%Y-%m-%d", "%m/%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(texto, formato).strftime("%Y-%m")
            except ValueError:
                continue
        raise ErrorDatos("El mes debe tener el formato AAAA-MM.")
    raise ErrorDatos("El mes debe ser texto, date o datetime.")


def _normalizar_descripcion(descripcion: str | None) -> str:
    if descripcion is None:
        return ""
    if not isinstance(descripcion, str):
        raise ErrorDatos("La descripcion debe ser texto.")
    limpio = " ".join(descripcion.split())
    if len(limpio) > LARGO_MAX_DESCRIPCION:
        raise ErrorDatos(
            f"La descripcion no puede superar {LARGO_MAX_DESCRIPCION} caracteres."
        )
    return limpio


def _categoria_canonica(conexion: sqlite3.Connection, tipo: str, categoria: str) -> str:
    """Valida que la categoria exista y corresponda al tipo. Devuelve su nombre oficial."""
    if not isinstance(categoria, str) or not categoria.strip():
        raise ErrorDatos("Debes elegir una categoria.")
    buscada = categoria.strip()

    fila = conexion.execute(
        "SELECT nombre FROM categorias WHERE tipo = ? AND lower(nombre) = lower(?)",
        (tipo, buscada),
    ).fetchone()
    if fila is not None:
        return str(fila["nombre"])

    otra = conexion.execute(
        "SELECT tipo FROM categorias WHERE lower(nombre) = lower(?) LIMIT 1",
        (buscada,),
    ).fetchone()
    if otra is not None:
        raise ErrorDatos(
            f"La categoria '{buscada}' es de tipo '{otra['tipo']}', no de tipo '{tipo}'."
        )
    raise ErrorDatos(
        f"La categoria '{buscada}' no existe. Usa categorias(tipo='{tipo}') para ver las validas."
    )


def _ultimos_meses(cantidad: int) -> list[str]:
    """Lista de los ultimos N meses en formato ``YYYY-MM``, terminando en el actual."""
    if cantidad < 1:
        raise ErrorDatos("La cantidad de meses debe ser al menos 1.")
    hoy = date.today()
    anio, mes = hoy.year, hoy.month
    meses: list[str] = []
    for _ in range(cantidad):
        meses.append(f"{anio:04d}-{mes:02d}")
        mes -= 1
        if mes == 0:
            anio, mes = anio - 1, 12
    return list(reversed(meses))


# ---------------------------------------------------------------------------
# Escritura
# ---------------------------------------------------------------------------

def guardar_transaccion(
    monto: str | int | float | Decimal,
    tipo: str,
    categoria: str,
    descripcion: str = "",
    fecha: str | date | datetime | None = None,
    ruta: str | Path | None = None,
) -> int:
    """Valida y guarda un movimiento. Devuelve el id generado.

    Lanza :class:`ErrorDatos` si el monto, el tipo, la fecha o la categoria no
    son validos. En ese caso no se escribe nada en la base.
    """
    tipo_limpio = _normalizar_tipo(tipo)
    centavos = a_centavos(monto)
    fecha_limpia = _normalizar_fecha(fecha)
    descripcion_limpia = _normalizar_descripcion(descripcion)

    with conectar(ruta) as conexion:
        categoria_oficial = _categoria_canonica(conexion, tipo_limpio, categoria)
        cursor = conexion.execute(
            """
            INSERT INTO transacciones (fecha, tipo, categoria, descripcion, monto_centavos)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fecha_limpia, tipo_limpio, categoria_oficial, descripcion_limpia, centavos),
        )
        return int(cursor.lastrowid)


def eliminar_transaccion(id_transaccion: int, ruta: str | Path | None = None) -> bool:
    """Borra un movimiento por id. Devuelve ``True`` si existia."""
    try:
        identificador = int(id_transaccion)
    except (TypeError, ValueError) as error:
        raise ErrorDatos("El id de la transaccion debe ser un numero entero.") from error

    with conectar(ruta) as conexion:
        cursor = conexion.execute("DELETE FROM transacciones WHERE id = ?", (identificador,))
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------------

def listar_transacciones(
    mes: str | date | datetime | None = None,
    limite: int | None = None,
    ruta: str | Path | None = None,
) -> pd.DataFrame:
    """Movimientos del mes (por defecto el actual), del mas reciente al mas antiguo.

    Columnas: ``id, fecha, tipo, categoria, descripcion, monto_centavos, monto``.
    ``monto`` esta en pesos (float) solo para mostrar y graficar.
    """
    mes_limpio = _normalizar_mes(mes)

    consulta = """
        SELECT id, fecha, tipo, categoria, descripcion, monto_centavos
        FROM transacciones
        WHERE substr(fecha, 1, 7) = ?
        ORDER BY fecha DESC, id DESC
    """
    parametros: list[object] = [mes_limpio]
    if limite is not None:
        consulta += " LIMIT ?"
        parametros.append(int(limite))

    with conectar(ruta) as conexion:
        datos = pd.read_sql_query(consulta, conexion, params=parametros)

    datos["monto"] = (datos["monto_centavos"] / 100).round(2)
    return datos


def resumen_mes(
    mes: str | date | datetime | None = None,
    ruta: str | Path | None = None,
) -> dict[str, object]:
    """Totales del mes en centavos, mas la tasa de ahorro en porcentaje.

    ``tasa_ahorro`` es ``None`` cuando no hay ingresos registrados (no se puede
    dividir entre cero y mostrarla como 0 % seria enganoso).
    """
    mes_limpio = _normalizar_mes(mes)

    with conectar(ruta) as conexion:
        fila = conexion.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN tipo = 'ingreso' THEN monto_centavos END), 0) AS ingresos,
                COALESCE(SUM(CASE WHEN tipo = 'gasto'   THEN monto_centavos END), 0) AS gastos,
                COUNT(*) AS movimientos
            FROM transacciones
            WHERE substr(fecha, 1, 7) = ?
            """,
            (mes_limpio,),
        ).fetchone()

    ingresos = int(fila["ingresos"])
    gastos = int(fila["gastos"])
    ahorro = ingresos - gastos
    tasa = round(ahorro / ingresos * 100, 1) if ingresos else None

    return {
        "mes": mes_limpio,
        "ingresos_centavos": ingresos,
        "gastos_centavos": gastos,
        "ahorro_centavos": ahorro,
        "tasa_ahorro": tasa,
        "movimientos": int(fila["movimientos"]),
    }


def tendencia_mensual(
    meses: int = 6,
    ruta: str | Path | None = None,
) -> pd.DataFrame:
    """Serie de los ultimos N meses, con los meses vacios en cero.

    Columnas: ``mes, etiqueta, ingresos, gastos, ahorro`` (pesos, float, para graficar).
    """
    lista_meses = _ultimos_meses(int(meses))

    with conectar(ruta) as conexion:
        datos = pd.read_sql_query(
            """
            SELECT
                substr(fecha, 1, 7) AS mes,
                COALESCE(SUM(CASE WHEN tipo = 'ingreso' THEN monto_centavos END), 0) AS ingresos,
                COALESCE(SUM(CASE WHEN tipo = 'gasto'   THEN monto_centavos END), 0) AS gastos
            FROM transacciones
            WHERE substr(fecha, 1, 7) >= ?
            GROUP BY mes
            """,
            conexion,
            params=[lista_meses[0]],
        )

    datos = datos.set_index("mes").reindex(lista_meses, fill_value=0).reset_index()
    datos[["ingresos", "gastos"]] = datos[["ingresos", "gastos"]].astype(int)
    datos["ahorro"] = datos["ingresos"] - datos["gastos"]
    datos["etiqueta"] = datos["mes"].map(_etiqueta_mes)
    datos[["ingresos", "gastos", "ahorro"]] = (datos[["ingresos", "gastos", "ahorro"]] / 100).round(2)
    return datos[["mes", "etiqueta", "ingresos", "gastos", "ahorro"]]


def gastos_por_categoria(
    mes: str | date | datetime | None = None,
    ruta: str | Path | None = None,
) -> pd.DataFrame:
    """Gasto del mes agrupado por categoria, de mayor a menor.

    Columnas: ``categoria, total, porcentaje`` (pesos y % del gasto total).
    """
    mes_limpio = _normalizar_mes(mes)

    with conectar(ruta) as conexion:
        datos = pd.read_sql_query(
            """
            SELECT categoria, SUM(monto_centavos) AS monto_centavos
            FROM transacciones
            WHERE tipo = 'gasto' AND substr(fecha, 1, 7) = ?
            GROUP BY categoria
            ORDER BY monto_centavos DESC
            """,
            conexion,
            params=[mes_limpio],
        )

    if datos.empty:
        return pd.DataFrame(columns=["categoria", "total", "porcentaje"])

    total_centavos = int(datos["monto_centavos"].sum())
    datos["total"] = (datos["monto_centavos"] / 100).round(2)
    datos["porcentaje"] = (datos["monto_centavos"] / total_centavos * 100).round(1)
    return datos[["categoria", "total", "porcentaje"]]


def categorias(
    tipo: str | None = None,
    ruta: str | Path | None = None,
) -> list[str]:
    """Nombres de las categorias del catalogo, opcionalmente filtradas por tipo."""
    consulta = "SELECT nombre FROM categorias"
    parametros: list[object] = []
    if tipo is not None:
        consulta += " WHERE tipo = ?"
        parametros.append(_normalizar_tipo(tipo))
    consulta += " ORDER BY tipo DESC, nombre ASC"

    with conectar(ruta) as conexion:
        filas = conexion.execute(consulta, parametros).fetchall()
    return [str(fila["nombre"]) for fila in filas]


def contar_transacciones(ruta: str | Path | None = None) -> int:
    """Numero total de movimientos guardados."""
    with conectar(ruta) as conexion:
        fila = conexion.execute("SELECT COUNT(*) AS total FROM transacciones").fetchone()
    return int(fila["total"])


def _etiqueta_mes(mes_iso: str) -> str:
    """``"2026-12"`` -> ``"dic 2026"`` (para ejes de graficas)."""
    anio, mes = mes_iso.split("-")
    return f"{_MESES_ES[int(mes) - 1]} {anio}"


# ---------------------------------------------------------------------------
# Prueba autonoma:  python db.py
# ---------------------------------------------------------------------------

def _prueba() -> None:
    """Crea una base temporal, ejercita todas las funciones y la borra."""
    ruta_prueba = Path("data") / "_prueba.db"
    print("== FinanzAI: prueba de la capa de datos ==\n")

    print("[1] iniciar_db()")
    camino = iniciar_db(ruta_prueba, reiniciar=True)
    print(f"    base creada en: {camino}")
    print(f"    categorias: {len(categorias(ruta=ruta_prueba))}")

    print("\n[2] guardar_transaccion()")
    hoy = date.today()
    movimientos = [
        (18500.00, "ingreso", "Nómina", "Sueldo del mes"),
        (950.00, "ingreso", "Freelance", "Diseno de logo"),
        (4200.00, "gasto", "Vivienda", "Renta"),
        (1250.75, "gasto", "Alimentación", "Super de la semana"),
        (380.00, "gasto", "Transporte", "Gasolina"),
        (240.00, "gasto", "Ocio", "Cine"),
        (899.99, "gasto", "Servicios", "Internet"),
    ]
    for monto, tipo, categoria, descripcion in movimientos:
        identificador = guardar_transaccion(monto, tipo, categoria, descripcion, fecha=hoy, ruta=ruta_prueba)
        print(f"    id={identificador:<2} {tipo:<7} {categoria:<14} {formato_mxn(a_centavos(monto)):>12}")

    mes_anterior = _ultimos_meses(2)[0]
    guardar_transaccion(
        1500,
        "gasto",
        "alimentación",
        "Mes anterior (minusculas)",
        fecha=f"{mes_anterior}-15",
        ruta=ruta_prueba,
    )
    print(f"    id extra del mes anterior ({mes_anterior}) con categoria en minusculas: ok")

    print("\n[3] Validaciones (deben rechazarse)")
    casos = [
        ("monto negativo", lambda: guardar_transaccion(-50, "gasto", "Ocio", ruta=ruta_prueba)),
        ("monto cero", lambda: guardar_transaccion(0, "gasto", "Ocio", ruta=ruta_prueba)),
        ("monto no numerico", lambda: guardar_transaccion("abc", "gasto", "Ocio", ruta=ruta_prueba)),
        ("tipo invalido", lambda: guardar_transaccion(100, "transferencia", "Ocio", ruta=ruta_prueba)),
        ("categoria inexistente", lambda: guardar_transaccion(100, "gasto", "Cripto", ruta=ruta_prueba)),
        ("categoria de otro tipo", lambda: guardar_transaccion(100, "gasto", "Nómina", ruta=ruta_prueba)),
        ("fecha invalida", lambda: guardar_transaccion(100, "gasto", "Ocio", fecha="32/13/2026", ruta=ruta_prueba)),
    ]
    for nombre, accion in casos:
        try:
            accion()
        except ErrorDatos as error:
            print(f"    [OK] {nombre:<24} -> {error}")
        else:
            raise SystemExit(f"    [FALLO] no se rechazo: {nombre}")

    print("\n[4] listar_transacciones() del mes actual")
    tabla = listar_transacciones(ruta=ruta_prueba)
    print(tabla.to_string(index=False, max_colwidth=28))

    print("\n[5] resumen_mes()")
    resumen = resumen_mes(ruta=ruta_prueba)
    print(f"    mes:       {resumen['mes']}")
    print(f"    ingresos:  {formato_mxn(resumen['ingresos_centavos'])}")
    print(f"    gastos:    {formato_mxn(resumen['gastos_centavos'])}")
    print(f"    ahorro:    {formato_mxn(resumen['ahorro_centavos'])}")
    print(f"    tasa:      {resumen['tasa_ahorro']} %")
    print(f"    movimientos: {resumen['movimientos']}")

    print("\n[6] tendencia_mensual(3)")
    print(tendencia_mensual(3, ruta=ruta_prueba).to_string(index=False))

    print("\n[7] gastos_por_categoria()")
    print(gastos_por_categoria(ruta=ruta_prueba).to_string(index=False))

    print("\n[8] eliminar_transaccion()")
    tabla = listar_transacciones(ruta=ruta_prueba)
    primer_id = int(tabla.iloc[0]["id"])
    print(f"    borrado id={primer_id}: {eliminar_transaccion(primer_id, ruta=ruta_prueba)}")
    print(f"    borrado id={primer_id} otra vez: {eliminar_transaccion(primer_id, ruta=ruta_prueba)}")

    print("\n[9] categoria obligatoria")
    try:
        guardar_transaccion(100, "gasto", "   ", ruta=ruta_prueba)
    except ErrorDatos as error:
        print(f"    [OK] -> {error}")
    else:
        raise SystemExit("    [FALLO] se acepto una categoria vacia")

    print(f"\n[10] contar_transacciones(): {contar_transacciones(ruta=ruta_prueba)}")

    for sufijo in ("", "-wal", "-shm"):
        archivo = Path(str(ruta_prueba) + sufijo)
        if archivo.exists():
            archivo.unlink()

    print("\n== Todas las pruebas pasaron ==")


if __name__ == "__main__":
    _prueba()
