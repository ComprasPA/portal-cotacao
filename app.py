import streamlit as st

st.set_page_config(page_title="Portal de Cotação · Parente Andrade", page_icon="📋", layout="wide")

import admin  # noqa: E402
import fornecedor  # noqa: E402
from comum import estilos  # noqa: E402

estilos()
token = st.query_params.get("t")
if token:
    fornecedor.tela(token)
else:
    admin.tela()
