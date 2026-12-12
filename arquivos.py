"""Anexos das propostas (catálogo, ficha técnica, proposta em PDF etc.).

- modo "drive": pasta do Google Drive do comprador, via OAuth (st.secrets["google_oauth"] + "pasta_anexos_id").
  A conta de serviço não pode guardar arquivos (cota 0 no Drive), por isso o login do usuário.
  Configuração única: python autorizar_google.py client_secret.json
- modo "local": pasta ./dados_local/anexos, só para teste no PC (variável PORTAL_ANEXOS_LOCAL=1).
- sem nenhum dos dois o campo de anexos não aparece.
"""
import json
import mimetypes
import os
import re
from pathlib import Path

import streamlit as st

PASTA_LOCAL = Path(__file__).parent / "dados_local" / "anexos"
ESCOPO = ["https://www.googleapis.com/auth/drive.file"]
TIPOS = ["pdf", "xlsx", "xls", "csv", "docx", "doc", "jpg", "jpeg", "png"]
MAX_ARQUIVOS = 5
MAX_MB = 10


def modo():
    try:
        if "google_oauth" in st.secrets and "pasta_anexos_id" in st.secrets:
            return "drive"
    except Exception:
        pass
    return "local" if os.environ.get("PORTAL_ANEXOS_LOCAL") == "1" else None


def _sessao():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials
    o = st.secrets["google_oauth"]
    creds = Credentials(None, refresh_token=o["refresh_token"], token_uri="https://oauth2.googleapis.com/token",
                        client_id=o["client_id"], client_secret=o["client_secret"], scopes=ESCOPO)
    return AuthorizedSession(creds)


def nome_seguro(s):
    s = re.sub(r"[^\w.\- ]+", "_", str(s), flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()[:120]


def enviar(nome, conteudo):
    """Guarda o arquivo e devolve o link para abrir."""
    nome = nome_seguro(nome)
    if modo() == "drive":
        b = "portalcotacao"
        tipo = mimetypes.guess_type(nome)[0] or "application/octet-stream"
        meta = {"name": nome, "parents": [st.secrets["pasta_anexos_id"]]}
        corpo = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                 f"--{b}\r\nContent-Type: {tipo}\r\n\r\n").encode() + conteudo + f"\r\n--{b}--".encode()
        r = _sessao().post("https://www.googleapis.com/upload/drive/v3/files"
                           "?uploadType=multipart&fields=id,webViewLink",
                           data=corpo, headers={"Content-Type": f"multipart/related; boundary={b}"})
        r.raise_for_status()
        return r.json()["webViewLink"]
    PASTA_LOCAL.mkdir(parents=True, exist_ok=True)
    arq = PASTA_LOCAL / nome
    arq.write_bytes(conteudo)
    return arq.as_uri()
