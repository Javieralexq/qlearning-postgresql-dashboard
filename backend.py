import math
import os
from pathlib import Path
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI(title="API Q-Learning Casos Prácticos + PostgreSQL")

PG_HOST = "localhost"
PG_PORT = 5432
PG_DB = "ia_ciberseguridad"
PG_USER = "postgres"
PG_PASSWORD = os.getenv("PGPASSWORD", "TU_CONTRASEÑA")

HTML_PATH = Path(__file__).parent / "index.html"

ESCENARIOS = {
    "libro": [
        ("S0", "a", "S1", 2.0),
        ("S0", "b", "S2", -3.0),
        ("S1", "b", "S3", -1.0),
        ("S2", "a", "S1", 6.0),
        ("S2", "b", "S4", 10.0),
        ("S3", "a", "S1", -3.0),
        ("S3", "b", "S4", 6.0),
    ],
    "soc": [
        ("S0", "a", "S1", 1.0),
        ("S0", "b", "S2", -3.0),
        ("S1", "b", "S3", -8.0),
        ("S2", "a", "S1", 2.0),
        ("S2", "b", "S4", 15.0),
        ("S3", "a", "S1", -5.0),
        ("S3", "b", "S4", 6.0),
    ],
    "it_ot": [
        ("S0", "a", "S1", -1.0),
        ("S0", "b", "S2", -4.0),
        ("S1", "b", "S3", -2.0),
        ("S2", "a", "S1", -2.0),
        ("S2", "b", "S4", -5.0),
        ("S3", "a", "S1", -5.0),
        ("S3", "b", "S4", 10.0),
    ],
}


def conectar():
    return psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
    )


def limpiar_float(valor) -> float:
    f = float(valor)
    return f if math.isfinite(f) else 0.0


class CambioEntorno(BaseModel):
    estado: str
    accion: str
    estado_siguiente: str
    recompensa: float


class ParamsEntrenar(BaseModel):
    episodios: int = Field(default=200, ge=1, le=5000)
    alpha: float = Field(default=0.5, gt=0.0, le=1.0)
    gamma: float = Field(default=1.0, ge=0.0, le=1.0)
    epsilon: float = Field(default=0.3, ge=0.0, le=1.0)


class ParamsReiniciar(BaseModel):
    q_init: float = Field(default=0.0, ge=-10000.0, le=10000.0)


@app.get("/")
def servir_html():
    return FileResponse(HTML_PATH)


@app.get("/api/health")
def health():
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), COUNT(*) FROM entorno;")
                db, total = cur.fetchone()
        return {"ok": True, "database": db, "transiciones": total}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/datos")
def obtener_datos():
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT estado, accion, estado_siguiente, recompensa "
                    "FROM entorno ORDER BY estado, accion;"
                )
                entorno = [
                    {
                        "estado": r[0],
                        "accion": r[1],
                        "sig": r[2],
                        "r": limpiar_float(r[3]),
                    }
                    for r in cur.fetchall()
                ]
                cur.execute(
                    "SELECT estado, accion, valor_q "
                    "FROM q_table ORDER BY estado, accion;"
                )
                q_table = [
                    {
                        "estado": r[0],
                        "accion": r[1],
                        "valor_q": limpiar_float(r[2]),
                    }
                    for r in cur.fetchall()
                ]
        return {"entorno": entorno, "q_table": q_table}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/entorno")
def actualizar_entorno(cambio: CambioEntorno):
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE entorno
                    SET estado_siguiente = %s, recompensa = %s::numeric
                    WHERE estado = %s AND accion = %s;
                    """,
                    (
                        cambio.estado_siguiente,
                        cambio.recompensa,
                        cambio.estado,
                        cambio.accion,
                    ),
                )
            conn.commit()
        return obtener_datos()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/entrenar")
def entrenar(p: ParamsEntrenar):
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "CALL entrenar_q_learning(%s::int, %s::numeric, %s::numeric, %s::numeric);",
                    (p.episodios, p.alpha, p.gamma, p.epsilon),
                )
            conn.commit()
        return obtener_datos()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/reiniciar")
def reiniciar(p: ParamsReiniciar):
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE q_table SET valor_q = %s::numeric;",
                    (p.q_init,),
                )
            conn.commit()
        return obtener_datos()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/escenario/{nombre}")
def cargar_escenario(nombre: str):
    if nombre not in ESCENARIOS:
        raise HTTPException(status_code=404, detail="Escenario no válido")
    try:
        with conectar() as conn:
            with conn.cursor() as cur:
                for estado, accion, sig, r in ESCENARIOS[nombre]:
                    cur.execute(
                        """
                        UPDATE entorno
                        SET estado_siguiente = %s, recompensa = %s::numeric
                        WHERE estado = %s AND accion = %s;
                        """,
                        (sig, r, estado, accion),
                    )
                cur.execute("UPDATE q_table SET valor_q = 0;")
            conn.commit()
        return obtener_datos()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))