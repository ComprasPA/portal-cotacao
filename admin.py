"""Área interna (compras): cotações, fornecedores/links e equalização."""
import io
import json
import secrets as pysecrets
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import arquivos
import dados
from comum import brl, cabecalho, rodape


def _login():
    if st.session_state.get("pc_admin"):
        return True
    cabecalho("Portal de Cotação", "Área interna de Suprimentos")
    with st.form("login"):
        senha = st.text_input("Senha", type="password")
        if st.form_submit_button("Entrar", type="primary"):
            if senha and senha == st.secrets.get("admin_senha"):
                st.session_state.pc_admin = True
                st.rerun()
            st.error("Senha incorreta.")
    rodape()
    return False


def _link(token):
    base = st.secrets.get("app_url", "http://localhost:8501").rstrip("/")
    return f"{base}/?t={token}"


def _cotacoes():
    cot = dados.ler("Cotacoes")
    return cot.sort_values("criada_em", ascending=False)


# ------------------------------------------------------------------ cotações
def aba_cotacoes():
    cot = _cotacoes()
    itens = dados.ler("Itens")
    forn = dados.ler("Fornecedores")
    if len(cot):
        resumo = pd.DataFrame({
            "Nº": cot.id, "Título": cot.titulo, "Prazo": cot.prazo, "Status": cot.status,
            "Itens": [int((itens.cotacao_id == i).sum()) for i in cot.id],
            "Fornecedores": [int((forn.cotacao_id == i).sum()) for i in cot.id],
            "Propostas enviadas": [int(((forn.cotacao_id == i) & (forn.status == "Enviada")).sum()) for i in cot.id],
        })
        st.dataframe(resumo, hide_index=True, use_container_width=True)

        with st.expander("Alterar prazo ou status de uma cotação"):
            sel = st.selectbox("Cotação", cot.id, format_func=lambda i: f"{i} · {cot.set_index('id').titulo[i]}",
                               key="alt_cot")
            c = cot[cot.id == sel].iloc[0]
            a, b = st.columns(2)
            try:
                prazo_atual = date.fromisoformat(str(c.prazo)[:10])
            except ValueError:
                prazo_atual = date.today()
            novo_prazo = a.date_input("Prazo", value=prazo_atual, format="DD/MM/YYYY", key="alt_prazo")
            novo_status = b.selectbox("Status", ["Aberta", "Encerrada"],
                                      index=0 if c.status == "Aberta" else 1, key="alt_status")
            if st.button("Salvar alteração"):
                dados.salvar("Cotacoes", {"id": sel}, [{**c.to_dict(), "prazo": novo_prazo.isoformat(),
                                                        "status": novo_status}])
                st.success("Cotação atualizada.")
                st.rerun()
    else:
        st.info("Nenhuma cotação criada ainda.")

    st.subheader("Nova cotação")
    st.caption("Use o arquivo `<linha>_itens_contrato.json` gerado pelo estudo (pasta estudos-contrato\\saida).")
    with st.form("nova"):
        arq = st.file_uploader("Itens da cotação (JSON do estudo)", type=["json"])
        titulo = st.text_input("Título", placeholder="Cotação para contrato — Peças STIHL 2027")
        prazo = st.date_input("Prazo para resposta", value=date.today() + timedelta(days=10), format="DD/MM/YYYY")
        instr = st.text_area("Instruções ao fornecedor", value=(
            "Cotação para contrato de fornecimento por 12 meses, com preço fixo por item. As quantidades são "
            "estimativas de consumo, sem compromisso de compra mínima. Informe preços unitários com impostos, "
            "na unidade indicada, e anexe a proposta assinada em PDF."))
        if st.form_submit_button("Criar cotação", type="primary"):
            if not arq or not titulo.strip():
                st.error("Anexe o JSON de itens e informe o título.")
            else:
                d = json.loads(arq.getvalue().decode("utf-8"))
                ids = [int(x) for x in cot.id if str(x).isdigit()]
                novo = str(max(ids, default=0) + 1)
                dados.anexar("Cotacoes", [{"id": novo, "linha": d.get("linha", ""), "titulo": titulo.strip(),
                                           "prazo": prazo.isoformat(), "status": "Aberta",
                                           "criada_em": dados.agora(), "instrucoes": instr.strip()}])
                dados.anexar("Itens", [{"cotacao_id": novo, **{k: ("" if v is None else v) for k, v in i.items()}}
                                       for i in d["itens"]])
                st.success(f"Cotação {novo} criada com {len(d['itens'])} itens.")
                st.rerun()


# ------------------------------------------------------------------ fornecedores
def _texto_convite(c, fornecedor, link):
    prazo = str(c.prazo)
    prazo = f"{prazo[8:10]}/{prazo[5:7]}/{prazo[:4]}"
    return (f"Prezados, {fornecedor},\n\n"
            f"A Parente Andrade convida sua empresa a participar da cotação \"{c.titulo}\".\n\n"
            f"Acesse o link abaixo para informar os preços, as condições comerciais e anexar a proposta em PDF:\n"
            f"{link}\n\n"
            f"O link é exclusivo da sua empresa. Prazo para resposta: {prazo}.\n"
            f"Você pode salvar um rascunho e voltar pelo mesmo link até o prazo.\n\n"
            f"Atenciosamente,\nSuprimentos — Parente Andrade")


def aba_fornecedores():
    cot = _cotacoes()
    if cot.empty:
        st.info("Crie uma cotação primeiro.")
        return
    sel = st.selectbox("Cotação", cot.id, format_func=lambda i: f"{i} · {cot.set_index('id').titulo[i]}",
                       key="forn_cot")
    c = cot[cot.id == sel].iloc[0]
    forn = dados.ler("Fornecedores")
    fc = forn[forn.cotacao_id == sel]

    with st.form("novo_forn", clear_on_submit=True):
        st.markdown("**Convidar fornecedor**")
        a, b, cc = st.columns(3)
        nome = a.text_input("Fornecedor")
        contato = b.text_input("Contato")
        email = cc.text_input("E-mail")
        if st.form_submit_button("Gerar link", type="primary"):
            if not nome.strip():
                st.error("Informe o nome do fornecedor.")
            elif nome.strip().upper() in set(fc.fornecedor.str.upper()):
                st.error("Esse fornecedor já está nesta cotação.")
            else:
                dados.anexar("Fornecedores", [{"cotacao_id": sel, "token": pysecrets.token_urlsafe(16),
                                               "fornecedor": nome.strip(), "contato": contato.strip(),
                                               "email": email.strip(), "status": "Convidado",
                                               "convidado_em": dados.agora(), "enviado_em": ""}])
                st.rerun()

    if fc.empty:
        st.info("Nenhum fornecedor convidado nesta cotação.")
        return
    tab = pd.DataFrame({"Fornecedor": fc.fornecedor, "Contato": fc.contato, "E-mail": fc.email,
                        "Status": fc.status, "Convidado em": fc.convidado_em, "Enviado em": fc.enviado_em,
                        "Link": [_link(t) for t in fc.token]})
    st.dataframe(tab, hide_index=True, use_container_width=True,
                 column_config={"Link": st.column_config.LinkColumn(display_text="abrir link")})
    st.markdown("**Texto do convite** (copie e envie por e-mail)")
    qual = st.selectbox("Fornecedor", fc.fornecedor, key="conv_forn")
    f = fc[fc.fornecedor == qual].iloc[0]
    st.code(_texto_convite(c, f.fornecedor, _link(f.token)), language=None)


# ------------------------------------------------------------------ equalização
def _equalizacao(sel, incluir_rascunho):
    itens = dados.ler("Itens")
    itens = itens[itens.cotacao_id == sel].copy()
    itens["item_n"] = itens["item"].map(lambda v: int(dados.num(v) or 0))
    itens = itens.sort_values("item_n")
    for col in ["qtd", "preco_medio", "preco_alvo"]:
        itens[col] = itens[col].map(dados.num)
    forn = dados.ler("Fornecedores")
    forn = forn[forn.cotacao_id == sel]
    if not incluir_rascunho:
        forn = forn[forn.status == "Enviada"]
    precos = dados.ler("Precos")
    precos = precos[(precos.cotacao_id == sel) & precos.token.isin(forn.token)].copy()
    precos["p"] = precos.preco_unit.map(dados.num)
    precos = precos[precos.p.notna() & (precos.p > 0)]
    nome = dict(zip(forn.token, forn.fornecedor))
    precos["F"] = precos.token.map(nome)
    piv = precos.pivot_table(index="cod", columns="F", values="p", aggfunc="first")
    marcas = precos.pivot_table(index="cod", columns="F", values="marca", aggfunc="first")
    return itens, forn, piv, marcas


def aba_equalizacao():
    cot = _cotacoes()
    if cot.empty:
        st.info("Crie uma cotação primeiro.")
        return
    a, b = st.columns([3, 1])
    sel = a.selectbox("Cotação", cot.id, format_func=lambda i: f"{i} · {cot.set_index('id').titulo[i]}",
                      key="eq_cot")
    incluir = b.toggle("Incluir rascunhos", value=False, help="Considera também quem salvou e ainda não enviou.")
    itens, forn, piv, marcas = _equalizacao(sel, incluir)
    if piv.empty:
        st.info("Ainda não há preços enviados nesta cotação.")
        return
    fs = list(piv.columns)
    t = itens.set_index("cod")[["item_n", "descricao", "um", "qtd", "preco_medio", "preco_alvo"]].join(piv, how="left")
    t[fs] = t[fs].apply(pd.to_numeric, errors="coerce")
    t["Menor preço"] = t[fs].min(axis=1)
    t["Melhor fornecedor"] = [
        next((f for f in fs if pd.notna(row[f]) and row[f] == menor), "") if pd.notna(menor) else ""
        for (_, row), menor in zip(t[fs].iterrows(), t["Menor preço"])]
    t["Cotações"] = t[fs].notna().sum(axis=1)
    t["vs. preço médio"] = t["Menor preço"] / t.preco_medio - 1
    t["vs. alvo"] = t["Menor preço"] / t.preco_alvo - 1
    t["Valor 12 meses (menor)"] = t["Menor preço"] * t.qtd

    # ---- cenários
    hist = float((t.preco_medio * t.qtd).sum())
    melhor = float(t["Valor 12 meses (menor)"].sum())
    cobertos = t["Menor preço"].notna()
    hist_cob = float((t.preco_medio * t.qtd)[cobertos].sum())
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Propostas consideradas", len(fs))
    m2.metric("Itens com preço", f"{int(cobertos.sum())} de {len(t)}")
    m3.metric("Melhor preço por item (12 meses)", brl(melhor))
    m4.metric("vs. preço médio histórico", f"{(melhor / hist_cob - 1) * 100:+.1f}%".replace(".", ",") if hist_cob else "—",
              help="Comparação só nos itens que receberam preço.")

    # ---- resumo por fornecedor
    st.subheader("Resumo por fornecedor")
    comum = t[fs].notna().all(axis=1)
    prop = dados.ler("Propostas")
    prop = prop[prop.cotacao_id == sel].set_index("token")
    linhas = []
    for f in fs:
        tok = forn[forn.fornecedor == f].token.iloc[0]
        cot_f = t[f].notna()
        total = float((t[f] * t.qtd)[cot_f].sum())
        hist_f = float((t.preco_medio * t.qtd)[cot_f].sum())
        p = prop.loc[tok] if tok in prop.index else {}
        linhas.append({
            "Fornecedor": f, "Itens cotados": f"{int(cot_f.sum())} de {len(t)}",
            "Menor preço em": int((t["Melhor fornecedor"] == f).sum()),
            "Total itens cotados (R$)": total,
            "Total cesto comum (R$)": float((t[f] * t.qtd)[comum].sum()) if comum.any() else None,
            "vs. histórico": (total / hist_f - 1) if hist_f else None,
            "Pagamento": p.get("cond_pagamento", "") if len(p) else "",
            "Entrega (dias)": p.get("prazo_entrega_dias", "") if len(p) else "",
            "Validade (dias)": p.get("validade_dias", "") if len(p) else "",
            "Frete": p.get("frete", "") if len(p) else "",
            "Enviado em": forn[forn.fornecedor == f].enviado_em.iloc[0],
        })
    res = pd.DataFrame(linhas)
    st.dataframe(res, hide_index=True, use_container_width=True, column_config={
        "Total itens cotados (R$)": st.column_config.NumberColumn(format="%.2f"),
        "Total cesto comum (R$)": st.column_config.NumberColumn(format="%.2f"),
        "vs. histórico": st.column_config.NumberColumn(format="percent")})
    if comum.any():
        st.caption(f"Cesto comum = {int(comum.sum())} itens cotados por todos os fornecedores; é a base justa "
                   "para comparar o total de um contra o outro.")

    # ---- mapa item a item
    st.subheader("Mapa de equalização")
    st.caption("Em verde, o menor preço de cada item. 'vs. alvo' compara o menor preço com o preço-alvo do estudo.")
    mapa = t.reset_index().rename(columns={"cod": "Cód.", "item_n": "Item", "descricao": "Descrição", "um": "UM",
                                           "qtd": "Qtd 12 meses", "preco_medio": "Preço médio hist.",
                                           "preco_alvo": "Preço-alvo"})
    ordem = ["Item", "Cód.", "Descrição", "UM", "Qtd 12 meses", "Preço médio hist.", "Preço-alvo", *fs,
             "Menor preço", "Melhor fornecedor", "vs. alvo", "vs. preço médio", "Valor 12 meses (menor)", "Cotações"]
    mapa = mapa[ordem]
    fmt = {c: "{:,.2f}" for c in ["Preço médio hist.", "Preço-alvo", *fs, "Menor preço", "Valor 12 meses (menor)"]}
    fmt.update({"vs. alvo": "{:+.1%}", "vs. preço médio": "{:+.1%}", "Qtd 12 meses": "{:,.0f}"})
    estilo = (mapa.style.format(fmt, na_rep="—", decimal=",", thousands=".")
              .highlight_min(subset=fs, axis=1, props="background-color: rgba(46,160,67,.28); font-weight: 700;"))
    st.dataframe(estilo, hide_index=True, use_container_width=True, height=min(36 * (len(mapa) + 1) + 4, 640))

    # ---- PDFs e observações
    st.subheader("Propostas em PDF e observações")
    for f in fs:
        tok = forn[forn.fornecedor == f].token.iloc[0]
        if tok not in prop.index:
            continue
        p = prop.loc[tok]
        with st.expander(f"{f} — {p.get('cond_pagamento', '')} · entrega {p.get('prazo_entrega_dias', '')} dias"):
            if p.get("obs"):
                st.write(p.get("obs"))
            for n, ident in enumerate([x for x in str(p.get("pdfs", "")).split("|") if x], start=1):
                try:
                    st.download_button(f"Baixar PDF {n}", arquivos.baixar(ident), file_name=f"{f}_{n}.pdf",
                                       mime="application/pdf", key=f"pdf_{tok}_{n}")
                except Exception as e:  # noqa: BLE001
                    st.warning(f"Não consegui baixar o PDF {n}: {e}")

    # ---- exportar
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        mapa.to_excel(xw, sheet_name="Equalização", index=False)
        res.to_excel(xw, sheet_name="Resumo por fornecedor", index=False)
        marcas.reset_index().rename(columns={"cod": "Cód."}).to_excel(xw, sheet_name="Marcas", index=False)
    st.download_button("Baixar equalização (Excel)", buf.getvalue(), file_name=f"equalizacao_cotacao_{sel}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")


def tela():
    if not _login():
        return
    cabecalho("Portal de Cotação", "Cotações para contrato, links dos fornecedores e equalização")
    if st.secrets.get("modo", "local") != "sheets":
        st.caption("Modo de teste: os dados ficam na pasta dados_local desta máquina.")
    t1, t2, t3 = st.tabs(["Cotações", "Fornecedores e links", "Equalização"])
    with t1:
        aba_cotacoes()
    with t2:
        aba_fornecedores()
    with t3:
        aba_equalizacao()
    rodape()
