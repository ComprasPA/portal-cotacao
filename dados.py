"""Base do portal: planilha Google "BASE DADOS NOVOS CONTRATOS" (conta de serviço, st.secrets).

Abas fixas (cabeçalho na linha 1):
  TIPOS      codigo, tipo, titulo, periodo, status, prazo, instrucoes
  ITENS      tipo, item, cod, descricao, ref, um, qtd_periodo, media_mes, preco_medio_hist, preco_alvo, curva
  RESPOSTAS  enviado_em, tipo, aba, razao_social, cnpj, uf, regime_tributario, contato, email, telefone,
             itens_cotados, total_com_impostos, total_sem_cbs_ibs, cond_pagamento, prazo_entrega_dias,
             validade_dias, frete, obs, anexos

Cada resposta de fornecedor vira uma aba própria ("STIHL - RAZÃO SOCIAL"): cabeçalho com os dados do
fornecedor e, a partir da linha LINHA_TABELA, a tabela de itens com os preços.
"""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

TZ = ZoneInfo("America/Manaus")

COLUNAS = {
    "TIPOS": ["codigo", "tipo", "titulo", "periodo", "status", "prazo", "instrucoes"],
    "ITENS": ["tipo", "item", "cod", "descricao", "ref", "um", "qtd_periodo", "media_mes", "preco_medio_hist",
              "preco_alvo", "curva"],
    "RESPOSTAS": ["enviado_em", "tipo", "aba", "razao_social", "cnpj", "uf", "regime_tributario", "contato",
                  "email", "telefone", "itens_cotados", "total_com_impostos", "total_sem_cbs_ibs",
                  "cond_pagamento", "prazo_entrega_dias", "validade_dias", "frete", "obs", "anexos"],
    "CONVITES": ["tipo", "fornecedor", "cnpj", "email", "situacao", "rascunho_em", "enviado_em", "ultimo_pedido",
                 "valor_comprado"],
    # rodada de revisão de preços: um link (?r=token) por fornecedor
    "REVISOES": ["token", "tipo", "aba_resposta", "razao_social", "cnpj", "criado_em", "prazo", "status",
                 "respondido_em", "respondido_por", "total_proposto", "total_solicitado", "total_revisado", "obs"],
    "REVISAO_ITENS": ["token", "item", "cod", "descricao", "um", "qtd", "preco_proposto", "marca_proposta",
                      "ult_praticado", "ult_ref", "preco_solicitado", "solicitacao", "nova_com", "nova_sem",
                      "nova_marca", "nova_obs"],
}
LINHA_TABELA = 17  # cabeçalho da tabela de itens na aba do fornecedor
P_COM = "Preço unit. com impostos (R$)"
P_SEM = "Preço unit. sem CBS e IBS (R$)"
CAB_TABELA = ["Item", "Código", "Descrição", "Ref. fabricante", "UM", "Qtd prevista", P_COM, P_SEM,
              "Total com impostos (R$)", "Total sem CBS e IBS (R$)", "Marca / modelo", "Observação"]
REGIMES = ["Lucro Real", "Lucro Presumido", "Simples Nacional — puro (IBS/CBS dentro do DAS)",
           "Simples Nacional — híbrido (IBS/CBS pelo regime regular)", "MEI", "Outro"]


def cod10(v):
    """Código de produto do Totvs: sempre 10 dígitos, completado com zeros à esquerda (ex.: 0000001390)."""
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s.zfill(10) if s.isdigit() else s


def agora():
    return datetime.now(TZ).strftime("%d/%m/%Y %H:%M")


@st.cache_resource
def cliente():
    import gspread
    from google.oauth2.service_account import Credentials
    creds = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets"])
    return gspread.authorize(creds)


@st.cache_resource
def planilha():
    return cliente().open_by_key(st.secrets["planilha_id"])


def _valores(aba):
    return planilha().worksheet(aba).get_all_values(value_render_option="UNFORMATTED_VALUE")


@st.cache_data(ttl=30, show_spinner=False)
def ler(aba):
    try:
        v = _valores(aba)
    except Exception:  # aba ainda não criada (ex.: CONVITES antes do 1º convite)
        v = []
    cols = COLUNAS[aba]
    linhas = [(list(r) + [""] * len(cols))[:len(cols)] for r in v[1:] if any(str(x).strip() for x in r)]
    df = pd.DataFrame(linhas, columns=cols)
    for c in ["codigo", "tipo", "cod", "cnpj", "aba", "token"]:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()
    if "cod" in df.columns:
        df["cod"] = df["cod"].map(cod10)
    return df


def limpar_cache():
    ler.clear()
    ler_resposta.clear()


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


def _celula(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if hasattr(v, "item"):  # numpy -> python
        v = v.item()
    return v


def _col(n):  # 1 -> A
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def nome_aba(tipo, razao, cnpj, ocupadas):
    base = re.sub(r"[\[\]\*\?/\\:']", " ", f"{tipo} - {razao}".upper())
    base = re.sub(r"\s+", " ", base).strip()[:80]
    nome = base
    if nome in ocupadas:
        nome = f"{base} {cnpj[-6:]}"
    return nome


def _hiperlink(nome, url):
    return f'=HYPERLINK("{url}";"{str(nome).replace(chr(34), "")}")'


def gravar_resposta(tipo_row, forn, itens, anexos=()):
    """forn: dict com razao_social, cnpj, uf, regime_tributario, contato, email, telefone, cond_pagamento,
    prazo_entrega_dias, validade_dias, frete, obs. itens: lista de dicts com as colunas de CAB_TABELA
    (sem os totais). anexos: lista de (nome, link); vazia = mantém os anexos de um envio anterior.
    Cria ou substitui a aba do fornecedor e registra/atualiza a linha em RESPOSTAS."""
    sh = planilha()
    tipo = tipo_row["tipo"]
    resp = ler("RESPOSTAS")
    ja = resp[(resp.tipo == tipo) & (resp.cnpj == forn["cnpj"])]
    titulos = {w.title for w in sh.worksheets()}
    if len(ja) and ja.iloc[0].aba in titulos:
        aba = ja.iloc[0].aba
        ws = sh.worksheet(aba)
        ws.clear()
    else:
        aba = nome_aba(tipo, forn["razao_social"], forn["cnpj"], titulos)
        ws = sh.add_worksheet(title=aba, rows=LINHA_TABELA + len(itens) + 5, cols=len(CAB_TABELA))

    anexos = list(anexos)
    if not anexos and len(ja) and str(ja.iloc[0].anexos).strip():
        anexos = [tuple(x.split(" | ", 1)) for x in str(ja.iloc[0].anexos).split("\n") if " | " in x]
    momento = agora()
    n = len(itens)
    ini, fim = LINHA_TABELA + 1, LINHA_TABELA + n
    cotados = sum(1 for r in itens if (num(r[P_COM]) or 0) > 0)
    total_com = sum((num(r[P_COM]) or 0) * (num(r["Qtd prevista"]) or 0) for r in itens)
    total_sem = sum((num(r[P_SEM]) or 0) * (num(r["Qtd prevista"]) or 0) for r in itens)

    cab = [
        [f"Cotação {tipo_row['titulo']} — {tipo_row['periodo']}"],
        ["Fornecedor", forn["razao_social"]],
        ["CNPJ", forn["cnpj"]],
        ["UF de faturamento", forn["uf"]],
        ["Regime tributário", forn["regime_tributario"]],
        ["Contato", forn["contato"]],
        ["E-mail", forn["email"]],
        ["Telefone", forn["telefone"]],
        ["Condição de pagamento", forn["cond_pagamento"]],
        ["Prazo de entrega (dias)", forn["prazo_entrega_dias"]],
        ["Validade da proposta (dias)", forn["validade_dias"]],
        ["Frete", forn["frete"]],
        ["Observações", forn["obs"]],
        ["Enviado em", momento],
        ["Itens cotados", f"{cotados} de {n}"],
        ["Anexos", "" if anexos else "nenhum"],
    ]
    tabela = [CAB_TABELA] + [[_celula(r.get(c, "")) if not c.startswith("Total") else "" for c in CAB_TABELA]
                             for r in itens]
    # Tudo o que o fornecedor digita vai como RAW (texto não vira fórmula); só os totais são fórmulas.
    ws.update(cab, "A1", value_input_option="RAW")
    if anexos:  # um link por coluna na linha "Anexos" (B16, C16...)
        ws.update([[_hiperlink(nm, url) for nm, url in anexos]], f"B{len(cab)}", value_input_option="USER_ENTERED")
    ws.update(tabela, f"A{LINHA_TABELA}", value_input_option="RAW")
    formulas = [[f'=IF(G{i}="";"";F{i}*G{i})', f'=IF(H{i}="";"";F{i}*H{i})'] for i in range(ini, fim + 1)]
    ws.update(formulas, f"I{ini}:J{fim}", value_input_option="USER_ENTERED")
    ws.update([["TOTAL", f"=SUM(I{ini}:I{fim})", f"=SUM(J{ini}:J{fim})"]], f"H{fim + 1}",
              value_input_option="USER_ENTERED")
    ws.format("A1", {"textFormat": {"bold": True, "fontSize": 12}})
    ws.format(f"A2:A{len(cab)}", {"textFormat": {"bold": True}})
    ws.format(f"A{LINHA_TABELA}:{_col(len(CAB_TABELA))}{LINHA_TABELA}",
              {"textFormat": {"bold": True}, "backgroundColor": {"red": .85, "green": .92, "blue": .85}})
    ws.format(f"G{ini}:J{fim + 1}", {"numberFormat": {"type": "CURRENCY", "pattern": "R$ #,##0.00"}})
    ws.format(f"H{fim + 1}:J{fim + 1}", {"textFormat": {"bold": True}})
    ws.freeze(rows=LINHA_TABELA)

    linha = {"enviado_em": momento, "tipo": tipo, "aba": aba, **{k: forn[k] for k in forn},
             "itens_cotados": cotados, "total_com_impostos": round(total_com, 2),
             "total_sem_cbs_ibs": round(total_sem, 2),
             "anexos": "\n".join(f"{nm} | {url}" for nm, url in anexos)}
    valores = [_celula(linha.get(c, "")) for c in COLUNAS["RESPOSTAS"]]
    wr = sh.worksheet("RESPOSTAS")
    wr.update([COLUNAS["RESPOSTAS"]], "A1", value_input_option="RAW")  # garante a coluna "anexos" no cabeçalho
    if len(ja):
        todas = wr.get_all_values()
        n_linha = next(i for i, r in enumerate(todas[1:], start=2)
                       if len(r) > 4 and r[1] == tipo and r[4] == forn["cnpj"])
        wr.update([valores], f"A{n_linha}:{_col(len(valores))}{n_linha}", value_input_option="RAW")
    else:
        wr.append_rows([valores], value_input_option="RAW")
    limpar_cache()
    return aba, ws.id


@st.cache_data(ttl=30, show_spinner=False)
def ler_resposta(aba):
    """Tabela de itens da aba de um fornecedor: cod, preco (com impostos), liquido (sem CBS/IBS), marca."""
    v = planilha().worksheet(aba).get_all_values(value_render_option="UNFORMATTED_VALUE")
    linhas = []
    for r in v[LINHA_TABELA:]:
        r = (list(r) + [""] * 12)[:12]
        if str(r[1]).strip() and str(r[0]).strip() not in ("", "TOTAL"):
            linhas.append({"cod": cod10(r[1]), "preco": num(r[6]), "liquido": num(r[7]), "marca": str(r[10])})
    return pd.DataFrame(linhas, columns=["cod", "preco", "liquido", "marca"])


def gid_abas():
    return {w.title: w.id for w in planilha().worksheets()}


# ---------------------------------------------------------------- revisão de preços
def _aba(nome):
    """Aba fixa; cria com o cabeçalho se ainda não existir."""
    import gspread
    sh = planilha()
    try:
        return sh.worksheet(nome)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=nome, rows=200, cols=len(COLUNAS[nome]))
        ws.update([COLUNAS[nome]], "A1", value_input_option="RAW")
        ws.format("1:1", {"textFormat": {"bold": True}})
        ws.freeze(rows=1)
        return ws


def criar_revisao(resp_row, itens, prazo=""):
    """resp_row: linha de RESPOSTAS. itens: lista de dicts com as colunas de REVISAO_ITENS (sem token e nova_*).
    Devolve o token do link ?r=."""
    import secrets as _s
    token = _s.token_urlsafe(8)
    tot = lambda k: round(sum((num(i.get(k)) or 0) * (num(i["qtd"]) or 0) for i in itens), 2)
    final_sol = round(sum(min(num(i["preco_solicitado"]) or num(i["preco_proposto"]) or 0,
                              num(i["preco_proposto"]) or 0) * (num(i["qtd"]) or 0) for i in itens), 2)
    linha = {"token": token, "tipo": resp_row["tipo"], "aba_resposta": resp_row["aba"],
             "razao_social": resp_row["razao_social"], "cnpj": resp_row["cnpj"], "criado_em": agora(),
             "prazo": prazo, "status": "Aguardando", "total_proposto": tot("preco_proposto"),
             "total_solicitado": final_sol}
    _aba("REVISOES").append_rows([[_celula(linha.get(c, "")) for c in COLUNAS["REVISOES"]]], value_input_option="RAW")
    _aba("REVISAO_ITENS").append_rows([[_celula({**i, "token": token}.get(c, "")) for c in COLUNAS["REVISAO_ITENS"]]
                                        for i in itens], value_input_option="RAW")
    limpar_cache()
    return token


def gravar_revisao(token, respostas, quem, obs=""):
    """respostas: {cod: (nova_com, nova_sem, nova_marca, nova_obs)}. Grava nas linhas do token e fecha a revisão."""
    wi = _aba("REVISAO_ITENS")
    v = wi.get_all_values()
    cab = v[0]
    c_ini = cab.index("nova_com") + 1
    upd, total = [], 0.0
    for n, r in enumerate(v[1:], start=2):
        r = (r + [""] * len(cab))[:len(cab)]
        if r[0].strip() != token:
            continue
        cod = cod10(r[cab.index("cod")])
        com, sem, marca, ob = respostas.get(cod, ("", "", "", ""))
        upd.append({"range": f"{_col(c_ini)}{n}:{_col(c_ini + 3)}{n}", "values": [[_celula(com), _celula(sem), marca, ob]]})
        final = num(com) or num(r[cab.index("preco_proposto")]) or 0
        total += final * (num(r[cab.index("qtd")]) or 0)
    if upd:
        wi.batch_update(upd, value_input_option="RAW")
    wr = _aba("REVISOES")
    v = wr.get_all_values()
    cab = v[0]
    n = next(i for i, r in enumerate(v[1:], start=2) if r and r[0].strip() == token)
    for campo, valor in {"status": "Respondida", "respondido_em": agora(), "respondido_por": quem,
                         "total_revisado": round(total, 2), "obs": obs}.items():
        wr.update([[_celula(valor)]], f"{_col(cab.index(campo) + 1)}{n}", value_input_option="RAW")
    limpar_cache()
    return round(total, 2)
