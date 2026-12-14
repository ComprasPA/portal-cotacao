"""Página do fornecedor: aberta pelo link do tipo de material (?c=<codigo>)."""
import re
from datetime import datetime

import pandas as pd
import streamlit as st

import arquivos
import dados
from comum import brl, cabecalho, esc, rodape
from dados import P_COM, P_SEM, REGIMES

UFS = ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR",
       "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
ALTURA_LINHA = 84  # px por linha na tabela de preços (cabe a descrição completa em até 4 linhas)
FRETES = ["CIF (frete incluso)", "FOB (frete por conta do comprador)"]

# dados de faturamento do comprador, mostrados ao fornecedor para calcular impostos e frete
COMPRADOR = [
    ("Razão social", "PARENTE ANDRADE LTDA"),
    ("CNPJ", "05.057.914/0001-02"),
    ("Endereço", "Rua Nebraska, 202 – Betânia"),
    ("CEP / Cidade", "69.073-310 – Manaus/AM"),
    ("Inscrição estadual", "04.139.660-0"),
    ("Inscrição municipal", "99826-01"),
    ("Inscrição Suframa", "200128396"),
]


def dados_comprador():
    campos = "".join(f'<div><div class="pc-rot">{r}</div><div class="pc-val">{v}</div></div>' for r, v in COMPRADOR)
    st.markdown(f'<div class="pc-caixa"><div class="pc-rot" style="margin-bottom:8px">'
                f'Dados para faturamento (comprador)</div><div class="pc-grade">{campos}</div></div>',
                unsafe_allow_html=True)


def cnpj_valido(c):
    c = re.sub(r"\D", "", c or "")
    if len(c) != 14 or c == c[0] * 14:
        return None
    for n in (12, 13):
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if n == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        d = 11 - sum(int(x) * p for x, p in zip(c[:n], pesos)) % 11
        if int(c[n]) != (0 if d >= 10 else d):
            return None
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def _encerrada(t):
    if str(t.status).strip().lower() not in ("", "aberta"):
        return True
    try:
        fim = datetime.strptime(str(t.prazo).strip()[:10], "%d/%m/%Y").replace(hour=23, minute=59, tzinfo=dados.TZ)
        return datetime.now(dados.TZ) > fim
    except ValueError:
        return False


def tela(codigo):
    tipos = dados.ler("TIPOS")
    t = tipos[tipos.codigo == codigo]
    if t.empty:
        cabecalho("Link inválido", "Confira o endereço recebido ou fale com o comprador.")
        rodape()
        return
    t = t.iloc[0]
    prazo = f" · Prazo para resposta: <b>{esc(t.prazo)}</b>" if str(t.prazo).strip() else ""
    cabecalho(f"Cotação — {esc(t.titulo)}", f"Período de fornecimento: <b>{esc(t.periodo)}</b>{prazo}",
              eyebrow="Parente Andrade · Cotação para contrato")

    ok = st.session_state.pop("pc_ok", None)
    if ok:
        st.success(ok)
    if _encerrada(t):
        st.warning("Esta cotação está encerrada.")
        rodape()
        return
    dados_comprador()
    if str(t.instrucoes).strip():
        st.markdown(f'<div class="pc-caixa">{esc(t.instrucoes)}</div>', unsafe_allow_html=True)

    itens = dados.ler("ITENS")
    itens = itens[itens.tipo == t.tipo].copy()
    itens["item_n"] = itens["item"].map(lambda v: int(dados.num(v) or 0))
    itens = itens.sort_values("item_n")

    # ---------------- empresa
    st.subheader("1. Dados da empresa")
    a, b, c = st.columns([3, 2, 1])
    razao = a.text_input("Razão social *")
    cnpj = b.text_input("CNPJ *", placeholder="00.000.000/0000-00")
    uf = c.selectbox("UF de faturamento *", UFS, index=None, placeholder="UF")
    regime = st.selectbox("Regime tributário *", REGIMES, index=None, placeholder="Selecione o regime",
                          help="Simples puro: IBS/CBS recolhidos dentro do DAS. Simples híbrido: a empresa do "
                               "Simples optou por recolher IBS/CBS pelo regime regular, com destaque na nota.")
    a, b, c = st.columns(3)
    contato = a.text_input("Nome do contato *")
    email = b.text_input("E-mail *")
    telefone = c.text_input("Telefone / WhatsApp *")

    # ---------------- preços
    st.subheader("2. Preços")
    st.caption(f"Quantidades = consumo previsto para {t.periodo}, estimativa sem compromisso de compra mínima. "
               "Para cada item que você fornece, informe dois valores unitários: **com impostos** (valor que sai "
               "na nota) e **sem CBS e IBS** (o mesmo preço com a redução do valor desses dois tributos, já "
               "considerando alíquota reduzida ou zero, se houver). Deixe em branco o item que você não fornece.")
    base = pd.DataFrame({
        "Item": itens.item_n.values,
        "Código": itens.cod.values,
        "Descrição": itens.descricao.values,
        "Ref. fabricante": itens.ref.values,
        "UM": itens.um.values,
        "Média / mês": [dados.num(v) for v in itens.media_mes],
        "Qtd prevista": [dados.num(v) for v in itens.qtd_periodo],
        P_COM: pd.Series([None] * len(itens), dtype="float64"),
        P_SEM: pd.Series([None] * len(itens), dtype="float64"),
        "Marca / modelo": [""] * len(itens),
        "Observação": [""] * len(itens),
    })
    ro = {"disabled": True}
    ed = st.data_editor(
        base, hide_index=True, width="stretch", key=f"grade_{t.codigo}",
        placeholder=" ",  # célula vazia fica em branco (sem "None")
        row_height=ALTURA_LINHA,  # linha alta: a descrição longa quebra em até 4 linhas dentro da célula
        height=min(ALTURA_LINHA * len(base) + 40, 680),
        column_config={
            "Item": st.column_config.NumberColumn(width="small", **ro),
            "Código": st.column_config.TextColumn(width=105, **ro),
            "Descrição": st.column_config.TextColumn(width=440, **ro),
            "Ref. fabricante": st.column_config.TextColumn(**ro),
            "UM": st.column_config.TextColumn(width="small", **ro),
            "Média / mês": st.column_config.NumberColumn(format="%.1f", **ro),
            "Qtd prevista": st.column_config.NumberColumn(f"Qtd {t.periodo}", format="%d", **ro),
            P_COM: st.column_config.NumberColumn(min_value=0.0, step=0.01, format="%.2f"),
            P_SEM: st.column_config.NumberColumn(min_value=0.0, step=0.01, format="%.2f"),
            "Marca / modelo": st.column_config.TextColumn(max_chars=60),
            "Observação": st.column_config.TextColumn(max_chars=200),
        })
    with st.expander("Ver a descrição completa de cada item"):
        linhas = "".join(f"<tr><td>{int(i)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(u)}</td></tr>"
                         for i, c, d, u in zip(itens.item_n, itens.cod, itens.descricao, itens.um))
        st.markdown(f'<table class="pc-desc"><thead><tr><th>Item</th><th>Código</th><th>Descrição completa</th>'
                    f'<th>UM</th></tr></thead><tbody>{linhas}</tbody></table>', unsafe_allow_html=True)
    com = ed[P_COM].fillna(0)
    sem = ed[P_SEM].fillna(0)
    qtd = ed["Qtd prevista"].fillna(0)
    m1, m2, m3 = st.columns(3)
    m1.metric("Itens cotados", f"{int((com > 0).sum())} de {len(ed)}")
    m2.metric("Total com impostos", brl(float((com * qtd).sum())))
    m3.metric("Total sem CBS e IBS", brl(float((sem * qtd).sum())))

    # ---------------- condições
    st.subheader("3. Condições comerciais")
    a, b, c, d = st.columns(4)
    cond = a.text_input("Condição de pagamento *", placeholder="ex.: 30 dias")
    prazo_ent = b.number_input("Prazo de entrega (dias) *", min_value=0, step=1, value=None)
    validade = c.number_input("Validade da proposta (dias)", min_value=0, step=1, value=30)
    frete = d.selectbox("Frete *", FRETES)
    obs = st.text_area("Observações gerais", placeholder="Reajuste, pedido mínimo, garantia etc.")

    # ---------------- anexos (só aparece com o Drive configurado)
    anexos = []
    if arquivos.modo():
        st.subheader("4. Anexos (opcional)")
        anexos = st.file_uploader(
            f"Proposta em PDF, catálogo, ficha técnica etc. Até {arquivos.MAX_ARQUIVOS} arquivos de "
            f"{arquivos.MAX_MB} MB.", type=arquivos.TIPOS, accept_multiple_files=True) or []

    st.divider()
    st.caption("Se a mesma empresa (mesmo CNPJ) enviar de novo, a nova proposta substitui a anterior.")
    if not st.button("Enviar proposta", type="primary"):
        rodape()
        return

    erros = []
    cnpj_fmt = cnpj_valido(cnpj)
    obrig = {"Razão social": razao, "UF de faturamento": uf, "Regime tributário": regime, "Nome do contato": contato,
             "E-mail": email, "Telefone": telefone, "Condição de pagamento": cond}
    faltam = [k for k, v in obrig.items() if not str(v or "").strip()]
    if faltam:
        erros.append("Preencha: " + ", ".join(faltam) + ".")
    if not cnpj_fmt:
        erros.append("CNPJ inválido.")
    if email.strip() and not re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()):
        erros.append("E-mail inválido.")
    if prazo_ent is None:
        erros.append("Informe o prazo de entrega.")
    if not (com > 0).any():
        erros.append("Informe o preço de pelo menos um item.")
    falta_sem = ed[(com > 0) & ~(sem > 0)]
    if len(falta_sem):
        erros.append("Informe o preço sem CBS e IBS nos itens " + ", ".join(map(str, falta_sem.Item)) + ".")
    falta_com = ed[~(com > 0) & (sem > 0)]
    if len(falta_com):
        erros.append("Informe o preço com impostos nos itens " + ", ".join(map(str, falta_com.Item)) + ".")
    maior = ed[(com > 0) & (sem > com)]
    if len(maior):
        erros.append("O preço sem CBS e IBS não pode ser maior que o preço com impostos (itens "
                     + ", ".join(map(str, maior.Item)) + ").")
    if len(anexos) > arquivos.MAX_ARQUIVOS:
        erros.append(f"Envie no máximo {arquivos.MAX_ARQUIVOS} anexos.")
    grandes = [a.name for a in anexos if a.size > arquivos.MAX_MB * 1024 * 1024]
    if grandes:
        erros.append(f"Anexo acima de {arquivos.MAX_MB} MB: " + ", ".join(grandes) + ".")
    if erros:
        for e in erros:
            st.error(e)
        rodape()
        return

    forn = {"razao_social": razao.strip().upper(), "cnpj": cnpj_fmt, "uf": uf, "regime_tributario": regime,
            "contato": contato.strip(), "email": email.strip().lower(), "telefone": telefone.strip(),
            "cond_pagamento": cond.strip(), "prazo_entrega_dias": int(prazo_ent), "validade_dias": int(validade),
            "frete": frete, "obs": obs.strip()}
    linhas = []
    for _, r in ed.iterrows():
        d = {k: r[k] for k in ["Item", "Código", "Descrição", "Ref. fabricante", "UM", "Qtd prevista"]}
        d[P_COM] = float(r[P_COM]) if pd.notna(r[P_COM]) and r[P_COM] > 0 else ""
        d[P_SEM] = float(r[P_SEM]) if pd.notna(r[P_SEM]) and r[P_SEM] > 0 else ""
        d["Marca / modelo"] = r["Marca / modelo"] or ""
        d["Observação"] = r["Observação"] or ""
        linhas.append(d)
    with st.spinner("Enviando..."):
        links = []
        try:
            for a in anexos:
                nome = f"{forn['razao_social']} - {t.tipo} - {a.name}"  # razão social primeiro: pasta ordenada por fornecedor
                links.append((a.name, arquivos.enviar(nome, a.getvalue())))
        except Exception:
            st.error("Não foi possível enviar os anexos. Tente de novo em instantes; se persistir, envie sem anexos "
                     "e mande os arquivos por e-mail ao comprador.")
            rodape()
            return
        dados.gravar_resposta(t, forn, linhas, links)
    st.session_state["pc_ok"] = f"Proposta de {forn['razao_social']} recebida em {dados.agora()}. Obrigado!"
    st.rerun()
