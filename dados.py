"""Armazenamento do portal de cotação.

Dois modos, escolhidos por st.secrets["modo"]:
- "sheets": planilha Google (conta de serviço) — produção;
- "local":  arquivos JSON em ./dados_local — testes na máquina.

Abas / tabelas (uma linha de cabeçalho cada):
  Cotacoes     id, linha, titulo, prazo, status, criada_em, instrucoes
  Itens        cotacao_id, item, cod, descricao, ref, um, qtd, teto, preco_medio, preco_alvo, curva
  Fornecedores cotacao_id, token, fornecedor, contato, email, status, convidado_em, enviado_em
  Precos       cotacao_id, token, cod, preco_unit, marca, obs, atualizado_em
  Propostas    cotacao_id, token, cond_pagamento, prazo_entrega_dias, validade_dias, frete, obs, pdfs,
               enviado_em, atualizado_em
"""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

TZ = ZoneInfo("America/Manaus")

COLUNAS = {
    "Cotacoes": ["id", "linha", "titulo", "prazo", "status", "criada_em", "instrucoes"],
    "Itens": ["cotacao_id", "item", "cod", "descricao", "ref", "um", "qtd", "teto", "preco_medio", "preco_alvo", "curva"],
    "Fornecedores": ["cotacao_id", "token", "fornecedor", "contato", "email", "status", "convidado_em", "enviado_em"],
    "Precos": ["cotacao_id", "token", "cod", "preco_unit", "marca", "obs", "atualizado_em"],
    "Propostas": ["cotacao_id", "token", "cond_pagamento", "prazo_entrega_dias", "validade_dias", "frete", "obs",
                  "pdfs", "enviado_em", "atualizado_em"],
}


def agora():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M")


def _modo():
    return st.secrets.get("modo", "local")


# ---------------------------------------------------------------- backend local
PASTA_LOCAL = Path(__file__).parent / "dados_local"


def _arq(aba):
    PASTA_LOCAL.mkdir(exist_ok=True)
    return PASTA_LOCAL / f"{aba}.json"


def _local_ler(aba):
    p = _arq(aba)
    linhas = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    return pd.DataFrame(linhas, columns=COLUNAS[aba])


def _local_gravar(aba, df):
    _arq(aba).write_text(json.dumps(df.to_dict("records"), ensure_ascii=False, indent=1, default=str),
                         encoding="utf-8")


# ---------------------------------------------------------------- backend sheets
@st.cache_resource
def _planilha():
    import gspread
    from google.oauth2.service_account import Credentials
    creds = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"])
    sh = gspread.authorize(creds).open_by_key(st.secrets["planilha_id"])
    existentes = {w.title for w in sh.worksheets()}
    for aba, cols in COLUNAS.items():
        if aba not in existentes:
            ws = sh.add_worksheet(title=aba, rows=200, cols=len(cols))
            ws.update([cols], "A1", value_input_option="RAW")
    return sh


def _ws(aba):
    return _planilha().worksheet(aba)


def _sheets_valores(aba):
    return _ws(aba).get_all_values(value_render_option="UNFORMATTED_VALUE")


def _sheets_ler(aba):
    v = _sheets_valores(aba)
    cols = COLUNAS[aba]
    linhas = [(list(r) + [""] * len(cols))[:len(cols)] for r in v[1:]] if v else []
    return pd.DataFrame(linhas, columns=cols)


def _celula(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if hasattr(v, "item"):  # numpy -> python
        v = v.item()
    return v


# ---------------------------------------------------------------- API
@st.cache_data(ttl=20, show_spinner=False)
def ler(aba):
    df = _sheets_ler(aba) if _modo() == "sheets" else _local_ler(aba)
    for c in df.columns:
        df[c] = df[c].map(lambda v: "" if v is None else v)
    for c in ["id", "cotacao_id", "cod", "token"]:
        if c in df.columns:
            df[c] = df[c].astype(str)
    return df


def limpar_cache():
    ler.clear()


def anexar(aba, registros):
    """Acrescenta linhas no fim da aba."""
    if not registros:
        return
    cols = COLUNAS[aba]
    if _modo() == "sheets":
        _ws(aba).append_rows([[_celula(r.get(c, "")) for c in cols] for r in registros],
                             value_input_option="RAW")
    else:
        df = _local_ler(aba)
        df = pd.concat([df, pd.DataFrame(registros, columns=cols)], ignore_index=True)
        _local_gravar(aba, df)
    limpar_cache()


def salvar(aba, chaves, registros, chave_linha=None):
    """Atualiza no lugar as linhas que batem com `chaves` (e com `chave_linha`, se dada);
    acrescenta as que não existem. Só toca nas linhas do próprio fornecedor/cotação."""
    cols = COLUNAS[aba]
    if _modo() == "sheets":
        v = _sheets_valores(aba)
        idx = {}
        for n, linha in enumerate(v[1:], start=2):
            linha = (list(linha) + [""] * len(cols))[:len(cols)]
            d = dict(zip(cols, [str(x) for x in linha]))
            if all(d[k] == str(val) for k, val in chaves.items()):
                idx[d[chave_linha] if chave_linha else "_"] = n
        updates, novos = [], []
        for r in registros:
            r = {**chaves, **r}
            k = str(r[chave_linha]) if chave_linha else "_"
            linha = [_celula(r.get(c, "")) for c in cols]
            if k in idx:
                fim = chr(ord("A") + len(cols) - 1)
                updates.append({"range": f"A{idx[k]}:{fim}{idx[k]}", "values": [linha]})
            else:
                novos.append(linha)
        ws = _ws(aba)
        if updates:
            ws.batch_update(updates, value_input_option="RAW")
        if novos:
            ws.append_rows(novos, value_input_option="RAW")
    else:
        df = _local_ler(aba)
        for r in registros:
            r = {**chaves, **r}
            m = pd.Series(True, index=df.index)
            for k, val in chaves.items():
                m &= df[k].astype(str) == str(val)
            if chave_linha:
                m &= df[chave_linha].astype(str) == str(r[chave_linha])
            if m.any():
                for c in cols:
                    if c in r:
                        df.loc[m, c] = r[c]
            else:
                df = pd.concat([df, pd.DataFrame([r], columns=cols)], ignore_index=True)
        _local_gravar(aba, df)
    limpar_cache()


def num(v):
    """Número vindo da planilha (float, int, '' ou texto com vírgula)."""
    if v in ("", None):
        return None
    if isinstance(v, (int, float)):
        return None if pd.isna(v) else float(v)
    s = str(v).replace("R$", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None
