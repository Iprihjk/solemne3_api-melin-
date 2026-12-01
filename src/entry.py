"""API REST de ejemplo - Taller de Programacion II (Solemne 3).

Recurso: estaciones de monitoreo de calidad del aire (datos ficticios).
Base de datos: Cloudflare D1 (SQLite), conectada con el nombre DB.

Metodos:
  GET    /                         informacion de la API
  GET    /estaciones               lista todas
  GET    /estaciones/{id}          obtiene una
  POST   /estaciones               crea una
  PUT    /estaciones/{id}          reemplaza una
  PATCH  /estaciones/{id}          modifica campos
  DELETE /estaciones/{id}          elimina una
"""
import json
import math
from urllib.parse import urlparse, parse_qs

from js import Object
from pyodide.ffi import to_js
from workers import Response, WorkerEntrypoint

VERSION = "1.1.0"
CAMPOS = ["nombre", "comuna", "tipo", "pm25"]
TIPOS_VALIDOS = ["Urbana", "Rural"]

MAX_ESTACIONES = 100
MAX_TEXTO = 60
MAX_PM25 = 1000
MAX_CUERPO = 2048

CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
}

CREAR_TABLA = """
CREATE TABLE IF NOT EXISTS estaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    comuna TEXT NOT NULL,
    tipo TEXT NOT NULL,
    pm25 REAL NOT NULL
)
"""


# ------------------------------------------------ utilidades

def responder(datos, estado=200, extra=None):
    """Convierte un diccionario de Python en una respuesta HTTP con JSON."""
    cabeceras = dict(CORS)
    if extra:
        cabeceras.update(extra)
    return Response.json(datos, status=estado, headers=cabeceras)


def clasificar_episodio(pm25):
    """Nivel de episodio segun el PM2.5 diario (ug/m3)."""
    if pm25 >= 170:
        return "Emergencia"
    if pm25 >= 110:
        return "Preemergencia"
    if pm25 >= 80:
        return "Alerta"
    return "Sin episodio"


def con_episodio(fila):
    """Agrega a la fila un campo calculado."""
    fila["episodio"] = clasificar_episodio(fila["pm25"])
    return fila


def validar(datos, parcial=False):
    """Revisa el cuerpo JSON."""
    if not isinstance(datos, dict):
        return "El cuerpo debe ser un objeto JSON"

    desconocidos = [c for c in datos if c not in CAMPOS]
    if desconocidos:
        return f"Campos no permitidos: {desconocidos}. Use {CAMPOS}"

    if parcial and not datos:
        return f"Envie al menos un campo de {CAMPOS}"

    if not parcial:
        faltan = [c for c in CAMPOS if c not in datos]
        if faltan:
            return f"Faltan campos: {faltan}"

    for campo in ["nombre", "comuna"]:
        if campo in datos and (
            not isinstance(datos[campo], str) or not datos[campo].strip()
        ):
            return f"'{campo}' debe ser un texto no vacio"

        if campo in datos and len(datos[campo].strip()) > MAX_TEXTO:
            return f"'{campo}' admite como maximo {MAX_TEXTO} caracteres"

    if "tipo" in datos and datos["tipo"] not in TIPOS_VALIDOS:
        return f"'tipo' debe ser uno de {TIPOS_VALIDOS}"

    if "pm25" in datos:
        valor = datos["pm25"]
        if (
            isinstance(valor, bool)
            or not isinstance(valor, (int, float))
            or not math.isfinite(valor)
            or not 0 <= valor <= MAX_PM25
        ):
            return f"'pm25' debe ser un numero entre 0 y {MAX_PM25}"

    return None
  # ------------------------------------------------ Worker

def rechazar_constante(nombre):
    """Rechaza NaN e Infinity porque no son JSON estandar."""
    raise ValueError(nombre)


class Default(WorkerEntrypoint):
    tabla_lista = False

    async def consultar(self, sql, *parametros):
        """Ejecuta SQL en D1 y devuelve las filas."""
        consulta = self.env.DB.prepare(sql)
        if parametros:
            consulta = consulta.bind(*parametros)
        resultado = await consulta.run()
        return resultado.results.to_py()

    async def buscar(self, id_estacion):
        filas = await self.consultar(
            "SELECT * FROM estaciones WHERE id = ?", id_estacion
        )
        return filas[0] if filas else None

    async def leer_json(self, request):
        """Lee y valida el cuerpo de la peticion."""
        largo = request.headers.get("Content-Length")
        if largo and largo.isdigit() and int(largo) > MAX_CUERPO:
            return None, f"El cuerpo supera {MAX_CUERPO} bytes", 413

        texto = await request.text()
        if len(texto.encode("utf-8")) > MAX_CUERPO:
            return None, f"El cuerpo supera {MAX_CUERPO} bytes", 413

        try:
            return json.loads(
                texto, parse_constant=rechazar_constante
            ), None, 400
        except Exception:
            return None, "El cuerpo no es JSON valido", 400

    async def preparar_tabla(self):
        if not Default.tabla_lista:
            await self.consultar(CREAR_TABLA)
            Default.tabla_lista = True

    async def permitido(self, request):
        """Limite de peticiones por IP."""
        ip = request.headers.get("CF-Connecting-IP") or "desconocida"
        resultado = await self.env.LIMITADOR.limit(
            to_js({"key": ip}, dict_converter=Object.fromEntries)
        )
        return resultado.success

    async def fetch(self, request):
        metodo = request.method

        # Limite de velocidad
        if not await self.permitido(request):
            return responder(
                {"error": "Demasiadas peticiones. Espere 10 segundos."},
                429,
                {"Retry-After": "10"}
            )

        url = urlparse(request.url)
        partes = [p for p in url.path.split("/") if p]

        # Preflight CORS
        if metodo == "OPTIONS":
            return Response(None, status=204, headers=CORS)

        # Ruta principal
        if not partes:
            if metodo != "GET":
                return responder(
                    {"error": "Metodo no permitido"},
                    405,
                    {"Allow": "GET"}
                )

            return responder({
                "api": "Estaciones de calidad del aire (demo)",
                "version": VERSION,
                "endpoints": [
                    "GET /estaciones",
                    "GET /estaciones?tipo=Urbana",
                    "GET /estaciones/{id}",
                    "POST /estaciones",
                    "PUT /estaciones/{id}",
                    "PATCH /estaciones/{id}",
                    "DELETE /estaciones/{id}",
                ],
            })

        if partes[0] != "estaciones" or len(partes) > 2:
            return responder(
                {"error": "Ruta no encontrada", "ruta": url.path}, 404
            )

        try:
            await self.preparar_tabla()

            # Coleccion de estaciones
            if len(partes) == 1:
                if metodo == "GET":
                    tipo = parse_qs(url.query).get("tipo", [None])[0]

                    if tipo:
                        filas = await self.consultar(
                            "SELECT * FROM estaciones "
                            "WHERE lower(tipo) = lower(?) "
                            "ORDER BY id LIMIT ?",
                            tipo, MAX_ESTACIONES
                        )
                    else:
                        filas = await self.consultar(
                            "SELECT * FROM estaciones "
                            "ORDER BY id LIMIT ?",
                            MAX_ESTACIONES
                        )

                    return responder({
                        "total": len(filas),
                        "estaciones": [con_episodio(f) for f in filas]
                    })

                if metodo == "POST":
                    datos, error, codigo = await self.leer_json(request)

                    if error:
                        return responder({"error": error}, codigo)

                    error = validar(datos)
                    if error:
                        return responder({"error": error}, 400)

                    total = (
                        await self.consultar(
                            "SELECT COUNT(*) AS n FROM estaciones"
                        )
                    )[0]["n"]

                    if total >= MAX_ESTACIONES:
                        return responder({
                            "error": (
                                f"Se alcanzo el maximo de "
                                f"{MAX_ESTACIONES} estaciones. "
                                "Elimine alguna antes de crear otra."
                            )
                        }, 409)

                    filas = await self.consultar(
                        "INSERT INTO estaciones "
                        "(nombre, comuna, tipo, pm25) "
                        "VALUES (?, ?, ?, ?) RETURNING *",
                        datos["nombre"].strip(),
                        datos["comuna"].strip(),
                        datos["tipo"],
                        float(datos["pm25"])
                    )

                    nueva = con_episodio(filas[0])
                    return responder(
                        nueva, 201,
                        {"Location": f"/estaciones/{nueva['id']}"}
                    )

                return responder(
                    {"error": "Metodo no permitido"},
                    405,
                    {"Allow": "GET, POST"}
                )

            # Estacion individual
            if not partes[1].isdigit():
                return responder(
                    {"error": "El id debe ser un numero entero"}, 400
                )

            id_estacion = int(partes[1])
            actual = await self.buscar(id_estacion)

            if actual is None:
                return responder(
                    {"error": f"No existe la estacion {id_estacion}"},
                    404
                )

            if metodo == "GET":
                return responder(con_episodio(actual))

            # Actualizar estacion
            if metodo in ("PUT", "PATCH"):
                datos, error, codigo = await self.leer_json(request)

                if error:
                    return responder({"error": error}, codigo)

                error = validar(datos, parcial=(metodo == "PATCH"))
                if error:
                    return responder({"error": error}, 400)

                nuevo = {**actual, **datos}

                filas = await self.consultar(
                    "UPDATE estaciones SET "
                    "nombre = ?, comuna = ?, tipo = ?, pm25 = ? "
                    "WHERE id = ? RETURNING *",
                    nuevo["nombre"].strip(),
                    nuevo["comuna"].strip(),
                    nuevo["tipo"],
                    float(nuevo["pm25"]),
                    id_estacion
                )

                return responder(con_episodio(filas[0]))

            # Eliminar estacion
            if metodo == "DELETE":
                await self.consultar(
                    "DELETE FROM estaciones WHERE id = ?", id_estacion
                )

                return responder({
                    "mensaje": f"Estacion {id_estacion} eliminada",
                    "eliminada": actual
                })

            return responder(
                {"error": "Metodo no permitido"},
                405,
                {"Allow": "GET, PUT, PATCH, DELETE"}
            )

        except Exception as e:
            print("Error interno:", repr(e))
            return responder(
                {"error": "Error interno del servidor"}, 500
            ) 
