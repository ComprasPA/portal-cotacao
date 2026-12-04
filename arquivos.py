"""PDFs das propostas.

- modo "sheets": pasta do Google Drive do usuário, via OAuth (st.secrets["google_oauth"]).
  A conta de serviço não pode guardar arquivos (cota 0 no Drive), por isso o login do usuário.
- modo "local": pasta ./dados_local/pdfs.
"""
import json
import re
from pathlib import Path

import streamlit as st

PASTA_LOCAL = Path(__file__).parent / "dados_local" / "pdfs"
ESCOPO = ["https://www.googleapis.com/auth/drive.file"]


def _modo():
    return st.secrets.get("modo", "local")


def _sessao():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials
    o = st.secrets["google_oauth"]
    creds = Credentials(None, refresh_token=o["refresh_token"], token_uri="https://oauth2.googleapis.com/token",
                        client_id=o["client_id"], client_secret=o["client_secret"], scopes=ESCOPO)
    return AuthorizedSession(creds)


def nome_seguro(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s)[:80]


def enviar(nome, conteudo):
    """Guarda o PDF e devolve o identificador (id do Drive ou nome do arquivo local)."""
    if _modo() == "sheets":
        b = "portalcotacao"
        meta = {"name": nome, "parents": [st.secrets["pasta_pdf_id"]]}
        corpo = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                 f"--{b}\r\nContent-Type: application/pdf\r\n\r\n").encode() + conteudo + f"\r\n--{b}--".encode()
        r = _sessao().post("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id",
                           data=corpo, headers={"Content-Type": f"multipart/related; boundary={b}"})
        r.raise_for_status()
        return r.json()["id"]
    PASTA_LOCAL.mkdir(parents=True, exist_ok=True)
    (PASTA_LOCAL / nome).write_bytes(conteudo)
    return nome


def baixar(ident):
    if _modo() == "sheets":
        r = _sessao().get(f"https://www.googleapis.com/drive/v3/files/{ident}?alt=media")
        r.raise_for_status()
        return r.content
    return (PASTA_LOCAL / ident).read_bytes()


def disponivel():
    if _modo() == "sheets":
        return "google_oauth" in st.secrets and "pasta_pdf_id" in st.secrets
    return True
