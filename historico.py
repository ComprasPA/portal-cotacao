"""Histórico de compras do SGC: aba Pedidos da planilha FOLLOW UP - COMPRAS (mesma base do Portal de Compras).

Lido com a mesma conta de serviço do portal. Por código de produto: último preço pago, preço médio
ponderado, menor e maior preço pago e número de pedidos. Pedidos excluídos, rejeitados ou com erro ficam fora.
"""
import pandas as pd
import streamlit as st

import dados

PLANILHA_FOLLOW = "1e7pQ512ge5XMnXxsRODEO7V48KgWo6FpKeITFqBSg1o"
URL_FOLLOW = f"https://docs.google.com/spreadsheets/d/{PLANILHA_FOLLOW}"
EXCLUIR_STATUS = ["FORNECEDOR DECLINOU", "EXCLUÍDO DO TOTVS", "REJEITADO", "ERRO"]


_cod = dados.cod10  # PRODUTO do SGC e cod do portal no mesmo formato: 10 dígitos com zeros à esquerda


@st.cache_data(ttl=3600, show_spinner="Lendo o histórico de compras do SGC...")
def pedidos():
    ws = dados.cliente().open_by_key(PLANILHA_FOLLOW).worksheet("Pedidos")
    v = ws.get_all_values()
    cab = [c.strip() for c in v[0]]
    df = pd.DataFrame([(r + [""] * len(cab))[:len(cab)] for r in v[1:]], columns=cab)
    df = df[~df.STATUS.str.strip().isin(EXCLUIR_STATUS)].copy()
    df["cod"] = df.PRODUTO.map(_cod)
    df["data"] = pd.to_datetime(df["DATA PEDIDO"], format="%d/%m/%Y", errors="coerce")
    df["q"] = df.QTD.map(dados.num)
    df["p"] = df["PREÇO UNITÁRIO"].map(dados.num)
    df = df[df["data"].notna() & (df.p > 0) & (df.q > 0)].copy()
    df["v"] = df.q * df.p
    return df[["cod", "data", "PEDIDO", "FORNECEDOR", "UM", "q", "p", "v", "STATUS"]]


def resumo(cods):
    """Uma linha por código: Último pago, Data últ., Fornecedor últ., Médio pago, Menor pago, Maior pago,
    Pedidos, Qtd comprada, Período."""
    df = pedidos()
    df = df[df.cod.isin({_cod(c) for c in cods})]
    linhas = []
    for cod, g in df.groupby("cod"):
        g = g.sort_values(["data", "PEDIDO"])
        u = g.iloc[-1]
        linhas.append({"cod": cod, "Último pago": u.p, "Data últ.": u["data"].strftime("%d/%m/%Y"),
                       "Fornecedor últ.": u.FORNECEDOR.strip(), "Médio pago": g.v.sum() / g.q.sum(),
                       "Menor pago": g.p.min(), "Maior pago": g.p.max(), "Pedidos": g.PEDIDO.nunique(),
                       "Qtd comprada": g.q.sum(),
                       "Período": f"{g["data"].min():%d/%m/%Y} a {g["data"].max():%d/%m/%Y}"})
    cols = ["cod", "Último pago", "Data últ.", "Fornecedor últ.", "Médio pago", "Menor pago", "Maior pago",
            "Pedidos", "Qtd comprada", "Período"]
    return pd.DataFrame(linhas, columns=cols).set_index("cod")


def _nome(s):
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s).upper()).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]", "", s)


def ultimos_do_fornecedor(razao_social, cods):
    """Último preço que o próprio fornecedor cobrou da Parente Andrade, por código: {cod: (preço, 'pedido N, dd/mm/aaaa')}.
    O SGC não tem CNPJ na aba Pedidos, então o fornecedor é achado pelo nome (razão social sem pontuação)."""
    df = pedidos()
    alvo = _nome(razao_social)
    if not alvo:
        return {}
    nomes = df.FORNECEDOR.map(_nome)
    chave = alvo[:18]
    df = df[(nomes == alvo) | nomes.str.startswith(chave)]
    df = df[df.cod.isin({_cod(c) for c in cods})].sort_values("data")
    return {c: (float(g.p.iloc[-1]), f"pedido {g.PEDIDO.iloc[-1]}, {g.data.iloc[-1]:%d/%m/%Y}")
            for c, g in df.groupby("cod")}
