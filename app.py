# -*- coding: utf-8 -*-
"""
app.py — SkyLED: sintetizador de espectro do flat-field

Rodar:  streamlit run app.py

O tema (off-white, texto preto) vem de .streamlit/config.toml — nada de CSS injetado.
"""
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from scipy.optimize import lsq_linear

from leds import Banco, GRADE
from resposta import Resposta

st.set_page_config(page_title="SkyLED — sintetizador de espectro", layout="wide")

# ======================================================================
# PALETA — tudo o que e cor esta aqui.
# ======================================================================
PAPEL   = "#F4F1EA"   # fundo da figura (igual ao da pagina)
PLOTBG  = "#FBFAF7"   # area de plotagem, um tom mais claro que o papel
TXT     = "#1A1A1A"   # TODO o texto dos graficos
GRID    = "#D6D0C4"
EIXO    = "#8A8272"
SOMA    = "#000000"   # a curva resultante
BARRA   = "#2F6690"

# 30 cores FORTES para os LEDs.
# Geradas por selecao gulosa "ponto mais distante" em CIELAB, partindo de um pool
# apenas com cores de saturacao alta -> nenhuma cor pastel, dE minimo = 23.
PALETA = [
    "#0000F2", "#00F200", "#F20000", "#24BFF2", "#F224AE",
    "#F2CA00", "#179958", "#173799", "#995817", "#991742",
    "#D024F2", "#24F2E1", "#8FC71E", "#00F28D", "#F27900",
    "#008DF2", "#0051F2", "#F20051", "#998E17", "#7F0099",
    "#990000", "#009999", "#006699", "#00990D", "#000099",
    "#DEF200", "#990073", "#C78500", "#8DF200", "#F20079",
]


def cor_lambda(l):
    """Cor amostrada de um mapa espectral, de 250 a 1150 nm."""
    t = float(np.clip((l - 250.0) / 900.0, 0, 1))
    return px.colors.sample_colorscale("Turbo", t)[0]


def estilizar(fig, xt="λ [nm]", yt="", altura=520, xrange=(250, 1150), legenda=True):
    """Aplica o tema a uma figura. Uma funcao so, sem duplicar argumentos."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor=PAPEL,
        plot_bgcolor=PLOTBG,
        height=altura,
        hovermode="x unified",
        font=dict(color=TXT, size=13),
        title_font=dict(color=TXT),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=EIXO, font=dict(color=TXT)),
        margin=dict(l=75, r=25, t=35, b=60),
        showlegend=legenda,
        legend=dict(orientation="h", y=-0.22, font=dict(color=TXT, size=11)),
    )
    eixo = dict(title_font=dict(color=TXT, size=14), tickfont=dict(color=TXT, size=12),
                gridcolor=GRID, linecolor=EIXO, zerolinecolor=GRID,
                showline=True, mirror=True, ticks="outside", tickcolor=EIXO)
    fig.update_xaxes(title_text=xt, range=list(xrange), **eixo)
    fig.update_yaxes(title_text=yt, **eixo)
    return fig


# ======================================================================
# DADOS
# ======================================================================
CSV = st.sidebar.text_input("leds.csv", "leds.csv")
DIR = st.sidebar.text_input("pasta das curvas", "curvas/")
RSP = st.sidebar.text_input("pasta da resposta (CCD/filtros)", "resposta/")


@st.cache_resource
def carregar(csv, dirc, rsp):
    return Banco(csv, dirc), Resposta(rsp)


b, resp = carregar(CSV, DIR, RSP)
if b.erros:
    st.sidebar.error("LEDs com erro: " + ", ".join(i for i, _ in b.erros))

ids = sorted(b.leds, key=lambda i: b.leds[i].lam_pico)   # ordena por comprimento de onda

# ======================================================================
# BARRA LATERAL
# ======================================================================
st.sidebar.markdown("### Atalhos")
c1, c2 = st.sidebar.columns(2)
if c1.button("Tudo 0%", use_container_width=True):
    st.session_state.update({f"d_{i}": 0.0 for i in ids}); st.rerun()
if c2.button("Tudo 100%", use_container_width=True):
    st.session_state.update({f"d_{i}": 1.0 for i in ids}); st.rerun()

c3, c4 = st.sidebar.columns([2, 1])
mestre = c3.number_input("PWM mestre (%)", 0, 100, 50, 1, label_visibility="collapsed")
if c4.button("Aplicar", use_container_width=True):
    st.session_state.update({f"d_{i}": mestre / 100.0 for i in ids}); st.rerun()
st.sidebar.caption("PWM mestre: mesmo duty cycle para todos os LEDs de uma vez.")

st.sidebar.markdown("---")
modo_cor = st.sidebar.radio("Cor das curvas",
                            ["Cores distintas", "Por comprimento de onda"],
                            horizontal=False)

CORES = ({i: PALETA[k % len(PALETA)] for k, i in enumerate(ids)}
         if modo_cor == "Cores distintas"
         else {i: cor_lambda(b.leds[i].lam_pico) for i in ids})

st.sidebar.markdown("---")
st.sidebar.markdown("### Duty cycle por LED (PWM)")
duty = {}
for i in ids:
    L = b.leds[i]
    duty[i] = st.sidebar.slider(f"{i} — {L.part[:18]} ({L.lam_pico:.0f} nm)",
                                0.0, 1.0, st.session_state.get(f"d_{i}", 0.0),
                                0.01, key=f"d_{i}")

lam, Se, Sn = b.combinar(duty)

# ======================================================================
# ABAS
# ======================================================================
t1, t2 = st.tabs(["Espectro emitido", "No detector (CCD + filtros)"])

with t1:
    unid = st.radio("Unidade", ["Fótons (fótons/s/nm)", "Energia (mW/nm)"],
                    horizontal=True)
    foton = unid.startswith("Fótons")
    rot = "fótons/s/nm" if foton else "mW/nm"

    fig = go.Figure()
    for i in ids:
        if duty[i] > 0:
            L = b.leds[i]
            y = duty[i] * (L.Sn if foton else L.Se * 1e3)
            fig.add_trace(go.Scatter(x=lam, y=y, name=f"{i} · {L.lam_pico:.0f} nm",
                                     line=dict(width=2.3, color=CORES[i]), opacity=1.0))
    fig.add_trace(go.Scatter(x=lam, y=(Sn if foton else Se * 1e3), name="SOMA",
                             line=dict(width=3.6, color=SOMA)))
    st.plotly_chart(estilizar(fig, yt=rot), use_container_width=True)

    k1, k2, k3 = st.columns(3)
    k1.metric("Potência óptica total", f"{np.trapezoid(Se, lam)*1e3:.1f} mW")
    k2.metric("Fluxo de fótons total", f"{np.trapezoid(Sn, lam):.3e} fótons/s")
    k3.metric("LEDs ligados", f"{sum(1 for d in duty.values() if d > 0)} / {len(ids)}")

with t2:
    if not resp.ok:
        st.warning("Coloque `ccd_qe.csv` e `filtro_*.csv` na pasta da resposta.")
    else:
        st.info("⚠️ As curvas que acompanham o pacote são **aproximações** do sistema "
                "SDSS e uma QE típica de CCD de silício. **Substitua pelas curvas reais "
                "do seu instrumento no LNA** — é só trocar os CSVs em `resposta/`.")

        f0 = go.Figure()
        f0.add_trace(go.Scatter(x=GRADE, y=resp.qe, name="QE do CCD",
                                line=dict(width=2.6, color=SOMA, dash="dash")))
        for k, bn in enumerate(sorted(resp.filtros)):
            f0.add_trace(go.Scatter(x=GRADE, y=resp.filtros[bn], name=f"filtro {bn}",
                                    fill="tozeroy", opacity=.40,
                                    line=dict(width=1.5, color=PALETA[k * 3])))
        st.plotly_chart(estilizar(f0, yt="transmissão / QE", altura=310),
                        use_container_width=True)

        f1 = go.Figure()
        f1.add_trace(go.Scatter(x=lam, y=Sn, name="emitido",
                                line=dict(width=1.4, color=EIXO, dash="dot")))
        for k, bn in enumerate(sorted(resp.filtros)):
            f1.add_trace(go.Scatter(x=lam, y=resp.detectado(Sn, bn), name=f"banda {bn}",
                                    fill="tozeroy", opacity=.50,
                                    line=dict(width=1.4, color=PALETA[k * 3])))
        f1.add_trace(go.Scatter(x=lam, y=resp.detectado(Sn), name="detectado (× QE)",
                                line=dict(width=3.2, color=SOMA)))
        st.plotly_chart(estilizar(f1, yt="e⁻/s/nm", altura=460), use_container_width=True)

        e = resp.eletrons(Sn)
        tot = sum(e.values()) or 1.0
        cols = st.columns(len(e))
        for col, bn in zip(cols, sorted(e)):
            col.metric(f"banda {bn}", f"{e[bn]:.2e} e⁻/s", f"{100*e[bn]/tot:.1f}%")

        f2 = go.Figure(go.Bar(x=sorted(e), y=[e[k] for k in sorted(e)],
                              marker_color=BARRA))
        st.plotly_chart(estilizar(f2, xt="banda", yt="e⁻/s", altura=270,
                                  xrange=(-0.5, len(e) - 0.5), legenda=False),
                        use_container_width=True)

# ======================================================================
# OTIMIZADOR
# ======================================================================
with st.expander("🎯 Otimizador — achar os duty cycles para um alvo"):
    st.caption("Mínimos quadrados com 0 ≤ Dᵢ ≤ 1:   Σ Dᵢ·Sᵢ(λ) ≈ alvo(λ)")

    modo = st.radio("O que otimizar",
                    ["Espectro emitido", "Espectro no detector (× QE)"], horizontal=True)
    alvo_tipo = st.selectbox("Alvo", ["Plano em fótons", "Plano em energia",
                                      "Corpo negro 5800 K"])
    lo, hi = st.slider("Faixa de ajuste [nm]", 250, 1150, (350, 1000))
    nivel = st.slider("Nível do alvo (fração do máximo alcançável)", 0.1, 1.0, 0.5, .05)

    m = (lam >= lo) & (lam <= hi)
    if alvo_tipo == "Plano em energia":
        alvo, usa_foton = np.ones_like(lam), False
    elif alvo_tipo == "Plano em fótons":
        alvo, usa_foton = np.ones_like(lam), True
    else:
        T, h, c, kB = 5800.0, 6.626e-34, 2.998e8, 1.381e-23
        l = lam * 1e-9
        alvo = (2 * h * c ** 2 / l ** 5) / (np.exp(h * c / (l * kB * T)) - 1) * lam
        usa_foton = True

    base = {i: (b.leds[i].Sn if usa_foton else b.leds[i].Se) for i in ids}
    if modo.startswith("Espectro no detector") and resp.ok:
        base = {i: v * resp.qe for i, v in base.items()}

    if st.button("Otimizar", type="primary"):
        A = np.column_stack([base[i][m] for i in ids])
        alvo_m = alvo[m] / alvo[m].max()
        esc = np.trapezoid(A.sum(1), lam[m]) / np.trapezoid(alvo_m, lam[m])
        y = alvo_m * esc * nivel
        r = lsq_linear(A, y, bounds=(0, 1))
        rms = float(np.sqrt(np.mean((A @ r.x - y) ** 2)) / y.mean())
        st.session_state.update({f"d_{i}": float(np.round(v, 3))
                                 for i, v in zip(ids, r.x)})
        st.success(f"Pronto. Resíduo RMS relativo = {rms*100:.1f}%. "
                   "Os sliders foram atualizados.")
        st.dataframe(pd.DataFrame({"LED": ids,
                                   "pico [nm]": [round(b.leds[i].lam_pico) for i in ids],
                                   "duty": np.round(r.x, 3)}), hide_index=True)
        st.rerun()
