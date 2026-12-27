import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Q-Learning Casos Prácticos + PostgreSQL", layout="wide")
API_URL = "http://127.0.0.1:8000"

ETIQUETAS = {
    "it_ot": {"S0": "Switch Campo", "S1": "Nodo A (Fibra)", "S2": "Nodo B (Resp.)", "S3": "Firewall", "S4": "Servidor Central"},
    "soc": {"S0": "Alerta IDS", "S1": "Análisis", "S2": "Host Aislado", "S3": "Firewall", "S4": "Red Segura"},
    "libro": {"S0": "Inicio", "S1": "Estado 1", "S2": "Estado 2", "S3": "Estado 3", "S4": "Meta"},
}


def generar_svg(df_entorno: pd.DataFrame, df_q: pd.DataFrame, nombres: dict) -> str:
    pos = {"S0": (100, 140), "S1": (320, 65), "S2": (320, 215), "S3": (560, 65), "S4": (700, 185)}
    q_map = {(r["estado"], r["accion"]): r["valor_q"] for _, r in df_q.iterrows()}
    mejores = df_q.groupby("estado")["valor_q"].max().to_dict()

    svg = [
        '<svg viewBox="0 0 800 300" style="width:100%; height:305px; background:#0b1120; border-radius:10px; border:1px solid #334155; font-family:Segoe UI,sans-serif;">',
        '<defs>',
        '<marker id="ag" viewBox="0 0 10 10" refX="26" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b"/></marker>',
        '<marker id="av" viewBox="0 0 10 10" refX="26" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#34d399"/></marker>',
        '</defs>',
    ]
    for _, row in df_entorno.iterrows():
        e, a, sig, r = row["estado"], row["accion"], row["sig"], row["r"]
        if e not in pos or sig not in pos:
            continue
        x1, y1 = pos[e]
        x2, y2 = pos[sig]
        q_val = q_map.get((e, a), 0.0)
        opt = q_val == mejores.get(e)
        color = "#34d399" if opt else "#64748b"
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        dist = (dx**2 + dy**2) ** 0.5 or 1
        offset = -24 if (e, sig) in [("S1", "S3"), ("S3", "S1")] else 0
        cx, cy = mx - (dy / dist) * offset, my + (dx / dist) * offset

        svg.append(f'<path d="M {x1} {y1} Q {cx} {cy} {x2} {y2}" fill="none" stroke="{color}" stroke-width="{3 if opt else 1.8}" marker-end="url(#{"av" if opt else "ag"})"/>')
        lx, ly = (cx, cy - 6) if offset else (mx, my - 8)
        svg.append(f'<rect x="{lx-60}" y="{ly-12}" width="120" height="18" rx="4" fill="#0f172a" stroke="{color}" stroke-width="0.8"/>')
        svg.append(f'<text x="{lx}" y="{ly+1}" text-anchor="middle" fill="{"#6ee7b7" if opt else "#cbd5e1"}" font-size="11" font-weight="600">{a} / r={r:g} | Q={q_val:.1f}</text>')

    for n, (x, y) in pos.items():
        fill = "#065f46" if n == "S4" else ("#0369a1" if n == "S0" else "#1e293b")
        svg.append(f'<circle cx="{x}" cy="{y}" r="24" fill="{fill}" stroke="{"#34d399" if n=="S4" else "#38bdf8"}" stroke-width="2.5"/>')
        svg.append(f'<text x="{x}" y="{y+5}" text-anchor="middle" fill="#f8fafc" font-size="14" font-weight="bold">{n}</text>')
        svg.append(f'<text x="{x}" y="{y+40}" text-anchor="middle" fill="#94a3b8" font-size="11" font-weight="600">{nombres.get(n, "")}</text>')

    svg.append("</svg>")
    return "".join(svg)


st.title("Q-Learning — Casos Prácticos (Streamlit + PostgreSQL)")

with st.sidebar:
    st.header("Escenario Práctico")
    escenario = st.selectbox(
        "Seleccionar caso",
        options=["it_ot", "soc", "libro"],
        format_func=lambda x: {"it_ot": "Red IT/OT (Enrutamiento)", "soc": "Ciberseguridad (Ransomware SOC)", "libro": "Libro (Figura 11.2)"}[x],
    )
    if st.button("Cargar Escenario en PostgreSQL", use_container_width=True):
        requests.post(f"{API_URL}/api/escenario/{escenario}").raise_for_status()
        st.rerun()

    st.divider()
    st.header("Hiperparámetros")
    episodios = st.number_input("Episodios", 1, 5000, 200, 10)
    alpha = st.slider("Alpha", 0.05, 1.0, 0.5, 0.05)
    gamma = st.slider("Gamma", 0.0, 1.0, 1.0, 0.05)
    epsilon = st.slider("Epsilon", 0.0, 1.0, 0.3, 0.05)
    q_init = st.number_input("Valor Q inicial", value=0.0, step=1.0)

    st.divider()
    if st.button("Entrenar en PostgreSQL", type="primary", use_container_width=True):
        requests.post(f"{API_URL}/api/entrenar", json={"episodios": int(episodios), "alpha": alpha, "gamma": gamma, "epsilon": epsilon}).raise_for_status()
        st.rerun()
    if st.button("Reiniciar Tabla Q", use_container_width=True):
        requests.post(f"{API_URL}/api/reiniciar", json={"q_init": float(q_init)}).raise_for_status()
        st.rerun()
    if st.button("Recargar desde PostgreSQL", use_container_width=True):
        st.rerun()

try:
    data = requests.get(f"{API_URL}/api/datos", timeout=5).json()
    df_entorno = pd.DataFrame(data["entorno"])
    df_q = pd.DataFrame(data["q_table"])

    st.subheader("Gráfico del Entorno y Política Óptima (π*)")
    components.html(generar_svg(df_entorno, df_q, ETIQUETAS[escenario]), height=315)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("1. Tabla `entorno` (Editable)")
        df_editado = st.data_editor(
            df_entorno,
            use_container_width=True,
            hide_index=True,
            disabled=["estado", "accion"],
            column_config={
                "sig": st.column_config.SelectboxColumn("estado_siguiente", options=["S0", "S1", "S2", "S3", "S4"], required=True),
                "r": st.column_config.NumberColumn("recompensa", step=1.0, required=True),
            },
        )
        if st.button("Guardar cambios en PostgreSQL", use_container_width=True):
            for _, row in df_editado.iterrows():
                requests.post(
                    f"{API_URL}/api/entorno",
                    json={"estado": row["estado"], "accion": row["accion"], "estado_siguiente": row["sig"], "recompensa": float(row["r"])},
                ).raise_for_status()
            st.toast("Guardado en PostgreSQL")
            st.rerun()

    with col2:
        st.subheader("2. Tabla `q_table` (PostgreSQL)")
        mejores = df_q.groupby("estado")["valor_q"].transform("max")
        df_q["óptima"] = df_q["valor_q"].eq(mejores).map({True: "Sí (π*)", False: "-"})
        st.dataframe(df_q, use_container_width=True, hide_index=True)

except Exception as e:
    st.error(f"No se pudo conectar al Backend ({API_URL}). Asegúrate de tener uvicorn corriendo. Detalle: {e}")