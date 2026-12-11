import streamlit as st

st.set_page_config(page_title="Cotação · Parente Andrade", page_icon="📋", layout="wide")

import admin  # noqa: E402
import fornecedor  # noqa: E402
from comum import estilos  # noqa: E402

estilos()
codigo = st.query_params.get("c")
if codigo:
    fornecedor.tela(codigo)
else:
    admin.tela()
