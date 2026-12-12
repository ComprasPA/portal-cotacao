"""Anexos das propostas (catálogo, ficha técnica, proposta em PDF etc.).

- modo "script": Apps Script publicado como app da web (apps_script/anexos.gs) que salva na pasta
  "Portal de Cotação — Anexos" do Drive do dono do script. Secrets: anexos_url + anexos_token.
  (A conta de serviço não pode guardar arquivos no Drive: cota 0.)
- modo "local": pasta ./dados_local/anexos, só para teste no PC (variável PORTAL_ANEXOS_LOCAL=1).
- sem nenhum dos dois o campo de anexos não aparece.
"""
import base64
import mimetypes
import os
import re
from pathlib import Path

import streamlit as st

PASTA_LOCAL = Path(__file__).parent / "dados_local" / "anexos"
TIPOS = ["pdf", "xlsx", "xls", "csv", "docx", "doc", "jpg", "jpeg", "png"]
MAX_ARQUIVOS = 5
MAX_MB = 10
# pasta privada do dono do script (só ele abre); pode ser trocada por anexos_pasta_url nos Secrets
PASTA_URL = "https://drive.google.com/drive/folders/1FPLKRnhBFworym8n1mI1WLodXUsarAGO"


def pasta_url():
    try:
        return st.secrets.get("anexos_pasta_url", PASTA_URL)
    except Exception:
        return PASTA_URL


def modo():
    try:
        if "anexos_url" in st.secrets and "anexos_token" in st.secrets:
            return "script"
    except Exception:
        pass
    return "local" if os.environ.get("PORTAL_ANEXOS_LOCAL") == "1" else None


def nome_seguro(s):
    s = re.sub(r"[^\w.\- ()]+", "_", str(s), flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()[:150]


def enviar(nome, conteudo):
    """Guarda o arquivo e devolve o link para abrir."""
    nome = nome_seguro(nome)
    if modo() == "script":
        import requests
        r = requests.post(st.secrets["anexos_url"], timeout=180, json={
            "token": st.secrets["anexos_token"], "nome": nome,
            "tipo": mimetypes.guess_type(nome)[0] or "application/octet-stream",
            "conteudo": base64.b64encode(conteudo).decode()})
        r.raise_for_status()
        d = r.json()
        if "url" not in d:
            raise RuntimeError(f"Falha ao salvar o anexo: {d.get('erro', d)}")
        return d["url"]
    PASTA_LOCAL.mkdir(parents=True, exist_ok=True)
    arq = PASTA_LOCAL / nome
    arq.write_bytes(conteudo)
    return arq.as_uri()
