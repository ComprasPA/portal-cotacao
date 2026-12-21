import streamlit as st

st.set_page_config(page_title="Cotação · Parente Andrade", page_icon="📋", layout="wide")

import admin  # noqa: E402
import fornecedor  # noqa: E402
import revisao  # noqa: E402
from comum import cabecalho, estilos, rodape  # noqa: E402

estilos()
codigo = st.query_params.get("c")
token = st.query_params.get("r")
if codigo:
    fornecedor.tela(codigo)
elif token:
    revisao.tela(token)
elif st.query_params.get("admin"):  # área do comprador: /?admin=1
    admin.tela()
else:
    # Endereço sem código. Acontece quando o app estava "dormindo": o Streamlit Cloud religa o app e perde o
    # ?c= / ?r= do link. Fornecedor nunca deve cair na tela de senha.
    cabecalho("Abra o link de novo", "O portal estava reiniciando e o endereço perdeu o código de acesso.",
              eyebrow="Parente Andrade · Cotação")
    st.info("Volte à mensagem ou ao e-mail que você recebeu da Parente Andrade e clique no link mais uma vez. "
            "Agora ele vai abrir direto na sua página, sem senha.")
    rodape()
