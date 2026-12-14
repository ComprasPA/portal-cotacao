import base64
from pathlib import Path

import streamlit as st

CSS = """
<style>
[data-testid="stMainBlockContainer"], .block-container { padding-top: 4.5rem !important; max-width: 100%; padding-left: 2.5rem; padding-right: 2.5rem; }
.pc-topo { border-bottom: 2px solid var(--primary-color); padding-bottom: .6rem; margin-bottom: 1.2rem;
    display: flex; align-items: center; gap: 22px; }
.pc-marca { display: flex; align-items: center; gap: 10px; flex-shrink: 0; padding-right: 22px;
    border-right: 1px solid rgba(128,128,128,.35); }
.pc-marca img { height: 54px; width: auto; }
.pc-marca span { font-size: 19px; font-weight: 800; line-height: 1.05; letter-spacing: .02em; color: var(--text-color); }
@media (max-width: 640px) { .pc-topo { flex-direction: column; align-items: flex-start; gap: 10px; } .pc-marca { border-right: 0; padding-right: 0; } .pc-marca img { height: 42px; } }
.pc-eyebrow { font-size: 12px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; opacity: .65; }
.pc-titulo { font-size: 26px; font-weight: 800; margin: 0; }
.pc-sub { font-size: 14px; opacity: .75; margin-top: 2px; }
.pc-grade { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 10px 20px; }
.pc-rot { font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; opacity: .6; }
.pc-val { font-size: 14px; font-weight: 600; }
.pc-desc { width: 100%; border-collapse: collapse; font-size: 13px; }
.pc-desc th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; opacity: .65;
    border-bottom: 1px solid rgba(128,128,128,.35); padding: 6px 8px; }
.pc-desc td { border-bottom: 1px solid rgba(128,128,128,.18); padding: 6px 8px; vertical-align: top; }
.pc-desc td:nth-child(2) { white-space: nowrap; font-variant-numeric: tabular-nums; }
.pc-caixa { border: 1px solid rgba(128,128,128,.3); border-radius: 10px; padding: 14px 18px; margin: 8px 0 16px; }
.custom-footer-block { text-align: center; margin-top: 60px; border-top: 1px solid rgba(128,128,128,.3);
    padding: 24px 0; font-size: 13px; font-weight: 600; opacity: .7; }
.signature-fixed { position: fixed; bottom: 12px; left: 20px; font-size: 11px; font-weight: 700;
    letter-spacing: .5px; z-index: 999999; pointer-events: none; opacity: .55; color: var(--text-color); }
@media (max-width: 640px) {
    .signature-fixed { left: 8px; bottom: 6px; font-size: 10px; padding: 2px 8px; border-radius: 999px;
        background: var(--background-color); }
}
</style>
"""


def estilos():
    st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data
def _logo(nome):
    arq = Path(__file__).parent / "assets" / f"{nome}.png"
    return base64.b64encode(arq.read_bytes()).decode() if arq.exists() else ""


def cabecalho(titulo, sub="", eyebrow="Parente Andrade · Suprimentos"):
    # símbolo PA em imagem + nome em texto, que segue a cor do tema (claro/escuro) sozinho
    logo = _logo("pa")
    img = f'<img src="data:image/png;base64,{logo}" alt="">' if logo else ""
    st.markdown(f'<div class="pc-topo"><div class="pc-marca">{img}<span>PARENTE<br>ANDRADE</span></div><div><div class="pc-eyebrow">{eyebrow}</div>'
                f'<p class="pc-titulo">{titulo}</p><div class="pc-sub">{sub}</div></div></div>',
                unsafe_allow_html=True)


def rodape():
    st.markdown('<div class="custom-footer-block">Parente Andrade | Coordenação de Suprimentos</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="signature-fixed">Created by SS.</div>', unsafe_allow_html=True)


def brl(v, casas=2):
    if v is None:
        return "—"
    return "R$ " + f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))
