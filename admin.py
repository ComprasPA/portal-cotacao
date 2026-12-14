"""Área do comprador (sem ?c=): links por tipo, convidados, respostas e equalização."""
import io
import re

import pandas as pd
import streamlit as st
from openpyxl.utils import get_column_letter

import arquivos
import dados
import historico
from comum import brl, cabecalho, rodape


def _login():
    if st.session_state.get("pc_admin"):
        return True
    cabecalho("Portal de Cotação", "Área do comprador")
    with st.form("login"):
        s = st.text_input("Senha", type="password")
        if st.form_submit_button("Entrar", type="primary"):
            if s == st.secrets.get("admin_senha"):
                st.session_state["pc_admin"] = True
                st.rerun()
            st.error("Senha incorreta.")
    rodape()
    return False


def _url_aba(gid):
    return f"https://docs.google.com/spreadsheets/d/{st.secrets['planilha_id']}/edit#gid={gid}"


def aba_links(tipos, itens, resp):
    st.caption("Mande o link do tipo de material a todos os fornecedores daquele tipo. Cada envio vira uma aba "
               "na planilha. Status, prazo e instruções se alteram direto na aba TIPOS da planilha.")
    base = st.secrets.get("app_url", "").rstrip("/")
    linhas = []
    for _, t in tipos.iterrows():
        linhas.append({"Tipo": t.tipo, "Título": t.titulo, "Período": t.periodo, "Status": t.status or "Aberta",
                       "Prazo": t.prazo, "Itens": int((itens.tipo == t.tipo).sum()),
                       "Respostas": int((resp.tipo == t.tipo).sum()), "Link": f"{base}/?c={t.codigo}"})
    st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch",
                 column_config={"Link": st.column_config.LinkColumn(width="large")})
    st.markdown(f"[Abrir a planilha]({_url_aba(0).split('#')[0]})")

    st.subheader("Texto do convite")
    t = st.selectbox("Tipo", tipos.tipo, key="conv_tipo")
    r = tipos[tipos.tipo == t].iloc[0]
    prazo = f" até {r.prazo}" if str(r.prazo).strip() else ""
    st.code(
        f"Prezados,\n\nA Parente Andrade está cotando o fornecimento de {r.titulo} para {r.periodo}, com preço "
        f"fixo no período.\n\nPedimos que acessem o link abaixo e informem{prazo} os preços dos itens que "
        f"fornecem, com impostos e sem CBS e IBS, além do regime tributário da empresa:\n{base}/?c={r.codigo}\n\n"
        "As quantidades são estimativas de consumo, sem compromisso de compra mínima.\n\nAtenciosamente,\n"
        "Coordenação de Suprimentos — Parente Andrade", language=None, wrap_lines=True)


def aba_respostas(resp):
    if resp.empty:
        st.info("Nenhuma resposta ainda.")
        return
    gids = dados.gid_abas()
    v = resp.copy()
    v["Aba"] = v.aba.map(lambda a: _url_aba(gids[a]) if a in gids else "")
    v["total_com_impostos"] = v.total_com_impostos.map(dados.num)
    v["total_sem_cbs_ibs"] = v.total_sem_cbs_ibs.map(dados.num)
    v["n_anexos"] = v.anexos.map(lambda x: len([l for l in str(x).split("\n") if l.strip()]))
    cols = {"enviado_em": "Enviado em", "tipo": "Tipo", "razao_social": "Fornecedor", "cnpj": "CNPJ", "uf": "UF",
            "regime_tributario": "Regime tributário", "itens_cotados": "Itens", "total_com_impostos":
            "Total com impostos", "total_sem_cbs_ibs": "Total sem CBS/IBS", "cond_pagamento": "Pagamento",
            "prazo_entrega_dias": "Entrega (dias)", "frete": "Frete", "contato": "Contato", "email": "E-mail",
            "telefone": "Telefone", "n_anexos": "Anexos"}
    st.caption(f"Os anexos (quando houver) ficam com link na linha 16 da aba de cada fornecedor e todos juntos na "
               f"[pasta de anexos do Drive]({arquivos.pasta_url()}).")
    st.dataframe(v[list(cols) + ["Aba"]].rename(columns=cols), hide_index=True, width="stretch",
                 column_config={"Aba": st.column_config.LinkColumn(display_text="abrir"),
                                "Total com impostos": st.column_config.NumberColumn(format="R$ %.2f"),
                                "Total sem CBS/IBS": st.column_config.NumberColumn(format="R$ %.2f")})


def _raiz(cnpj):
    d = re.sub(r"\D", "", str(cnpj))
    return d[:8] if len(d) == 14 else d


CONVIDADO = ["Rascunho criado", "Enviado"]


def aba_convidados(tipos, resp):
    conv = dados.ler("CONVITES")
    if conv.empty:
        st.info("Nenhum convite registrado. Os convites são criados no PC com `python convites.py rascunhos`.")
        return
    st.caption("Convidados = fornecedores que já atenderam a família. 'Recebeu' só fica marcado depois que o e-mail "
               "sai de fato (conferido em Itens Enviados com `python convites.py sincronizar`). A resposta é "
               "identificada pelo CNPJ (mesma raiz, inclui filiais).")
    tipo = st.radio("Tipo", list(tipos.tipo), horizontal=True, key="conv_tipo_lista")
    c = conv[conv.tipo == tipo].copy()
    r = resp[resp.tipo == tipo]
    raiz_resp = {_raiz(x): x for x in r.cnpj}
    data_resp = dict(zip(r.cnpj, r.enviado_em))
    c["Recebeu"] = c.enviado_em.map(lambda v: "Sim" if str(v).strip() else "Não")
    c["Respondeu"] = c.cnpj.map(lambda x: "Sim" if _raiz(x) and _raiz(x) in raiz_resp else "Não")
    c["Respondido em"] = c.cnpj.map(lambda x: data_resp.get(raiz_resp.get(_raiz(x), ""), "") if _raiz(x) else "")
    conv_raiz = {_raiz(x) for x in c.cnpj if _raiz(x)}
    fora = r[~r.cnpj.map(_raiz).isin(conv_raiz)]

    convidados = c[c.situacao.isin(CONVIDADO)]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Convidados", len(convidados))
    m2.metric("Receberam o e-mail", int((convidados.Recebeu == "Sim").sum()))
    m3.metric("Responderam", int((convidados.Respondeu == "Sim").sum()))
    m4.metric("Respostas de não convidados", len(fora))
    so = st.segmented_control("Mostrar", ["Todos", "Responderam", "Não responderam", "Não convidados"],
                              default="Todos", key="conv_filtro")
    v = c
    if so == "Responderam":
        v = c[c.Respondeu == "Sim"]
    elif so == "Não responderam":
        v = convidados[convidados.Respondeu == "Não"]
    elif so == "Não convidados":
        v = c[~c.situacao.isin(CONVIDADO)]
    cols = {"fornecedor": "Fornecedor", "cnpj": "CNPJ", "email": "E-mail", "situacao": "Situação",
            "enviado_em": "E-mail enviado em", "Recebeu": "Recebeu", "Respondeu": "Respondeu",
            "Respondido em": "Respondido em", "ultimo_pedido": "Último pedido"}
    st.dataframe(v[list(cols)].rename(columns=cols), hide_index=True, width="stretch")
    if len(fora):
        st.caption("Responderam sem estar na lista de convidados: " + ", ".join(fora.razao_social))


LARG_FORN = 180  # px das colunas de preço de cada fornecedor no mapa de equalização


def aba_equalizacao(tipos, itens, resp):
    tipo = st.selectbox("Tipo de material", tipos.tipo, key="eq_tipo")
    r = resp[resp.tipo == tipo]
    if r.empty:
        st.info("Ainda não há respostas para este tipo.")
        return
    base = "liquido" if st.radio("Comparar por", ["Preço sem CBS e IBS", "Preço com impostos"],
                                 horizontal=True) == "Preço sem CBS e IBS" else "preco"
    it = itens[itens.tipo == tipo].copy()
    it["Item"] = it["item"].map(lambda v: int(dados.num(v) or 0))
    it["Qtd"] = it.qtd_periodo.map(dados.num)
    it["Preço médio hist."] = it.preco_medio_hist.map(dados.num)
    it = it.sort_values("Item").set_index("cod")[["Item", "descricao", "um", "Qtd", "Preço médio hist."]]

    fs, marcas = [], {}
    for _, x in r.iterrows():
        p = dados.ler_resposta(x.aba)
        if p.empty:
            continue
        nome = x.razao_social
        it[nome] = p.set_index("cod")[base].reindex(it.index)
        marcas[nome] = p.set_index("cod")["marca"].reindex(it.index)
        fs.append(nome)
    if not fs:
        st.info("As abas das respostas estão vazias.")
        return
    it[fs] = it[fs].apply(pd.to_numeric, errors="coerce")
    it["Menor preço"] = it[fs].min(axis=1)
    it["Melhor fornecedor"] = [next((f for f in fs if row[f] == m), "") if pd.notna(m) else ""
                               for (_, row), m in zip(it[fs].iterrows(), it["Menor preço"])]
    it["Valor no período (menor)"] = it["Menor preço"] * it.Qtd

    m1, m2, m3 = st.columns(3)
    m1.metric("Respostas", len(fs))
    m2.metric("Itens com preço", f"{int(it['Menor preço'].notna().sum())} de {len(it)}")
    m3.metric("Melhor preço por item no período", brl(float(it["Valor no período (menor)"].sum())))

    st.subheader("Resumo por fornecedor")
    comum = it[fs].notna().all(axis=1)
    res = []
    for f in fs:
        x = r[r.razao_social == f].iloc[0]
        res.append({"Fornecedor": f, "UF": x.uf, "Regime tributário": x.regime_tributario,
                    "Itens cotados": int(it[f].notna().sum()), "Menor preço em": int((it["Melhor fornecedor"] == f).sum()),
                    "Total itens cotados": float((it[f] * it.Qtd).sum()),
                    "Total cesto comum": float((it[f] * it.Qtd)[comum].sum()) if comum.any() else None,
                    "Pagamento": x.cond_pagamento, "Entrega (dias)": x.prazo_entrega_dias, "Frete": x.frete})
    st.dataframe(pd.DataFrame(res), hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="R$ %.2f")
                                for c in ["Total itens cotados", "Total cesto comum"]})
    if comum.any():
        st.caption(f"Cesto comum = {int(comum.sum())} itens cotados por todos; é a base justa para comparar totais.")

    st.subheader("Mapa item a item")
    mapa = it.reset_index().rename(columns={"cod": "Código", "descricao": "Descrição", "um": "UM"})
    mapa = mapa[["Item", "Código", "Descrição", "UM", "Qtd", "Preço médio hist.", *fs, "Menor preço",
                 "Melhor fornecedor", "Valor no período (menor)"]]
    moeda = {c: st.column_config.NumberColumn(format="R$ %.2f")
             for c in ["Preço médio hist.", *fs, "Menor preço", "Valor no período (menor)"]}
    moeda.update({f: st.column_config.NumberColumn(format="R$ %.2f", width=LARG_FORN, help=f) for f in fs})
    moeda["Qtd"] = st.column_config.NumberColumn(format="%d")
    st.dataframe(mapa.style.highlight_min(subset=fs, axis=1, props="background-color: rgba(46,160,67,.28);"),
                 hide_index=True, width="stretch", column_config=moeda,
                 height=min(36 * (len(mapa) + 1) + 4, 640))

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        mapa.to_excel(w, sheet_name="Equalização", index=False)
        ws = w.sheets["Equalização"]
        for i, c in enumerate(mapa.columns, 1):  # colunas de preço dos fornecedores com largura 18
            if c in fs:
                ws.column_dimensions[get_column_letter(i)].width = 18
        pd.DataFrame(res).to_excel(w, sheet_name="Resumo", index=False)
        pd.DataFrame(marcas).assign(Código=it.index).to_excel(w, sheet_name="Marcas", index=False)
    st.download_button("Baixar equalização (Excel)", buf.getvalue(), f"equalizacao_{tipo}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _pct(a, b):
    return (a / b - 1) if pd.notna(a) and pd.notna(b) and b else None


def aba_cotado_comprado(tipos, itens, resp):
    st.caption("Menor preço cotado no portal × o que já pagamos, pelo histórico de pedidos do SGC "
               f"([aba Pedidos do FOLLOW UP]({historico.URL_FOLLOW}); pedidos excluídos, rejeitados ou com erro "
               "ficam fora). A comparação usa o preço **com impostos**, que é o valor da nota, igual ao histórico; "
               "o preço sem CBS e IBS aparece ao lado só como referência.")
    tipo = st.selectbox("Tipo de material", tipos.tipo, key="cc_tipo")
    it = itens[itens.tipo == tipo].copy()
    it["Item"] = it["item"].map(lambda v: int(dados.num(v) or 0))
    it["Qtd prevista"] = it.qtd_periodo.map(dados.num)
    it = it.sort_values("Item").set_index("cod")

    # menor preço cotado (com impostos) e o preço sem CBS/IBS do mesmo fornecedor
    r = resp[resp.tipo == tipo]
    com, sem = {}, {}
    for _, x in r.iterrows():
        p = dados.ler_resposta(x.aba)
        if not p.empty:
            p = p.set_index("cod")
            com[x.razao_social], sem[x.razao_social] = p.preco, p.liquido
    tab = it[["Item", "descricao", "um", "Qtd prevista"]].rename(columns={"descricao": "Descrição", "um": "UM"})
    tab["Menor cotado"], tab["Fornecedor cotação"], tab["Cotado sem CBS/IBS"] = None, "", None
    if com:
        pc = pd.DataFrame(com).reindex(tab.index).apply(pd.to_numeric, errors="coerce")
        ps = pd.DataFrame(sem).reindex(tab.index).apply(pd.to_numeric, errors="coerce")
        tab["Menor cotado"] = pc.min(axis=1)
        tab["Fornecedor cotação"] = [row.idxmin() if row.notna().any() else "" for _, row in pc.iterrows()]
        tab["Cotado sem CBS/IBS"] = [ps.at[c, f] if f else None for c, f in zip(tab.index, tab["Fornecedor cotação"])]

    try:
        h = historico.resumo(tab.index)
    except Exception as e:
        st.error(f"Não consegui ler o histórico do SGC: {e}")
        return
    tab = tab.join(h)
    tab["Var. vs último"] = [_pct(a, b) for a, b in zip(tab["Menor cotado"], tab["Último pago"])]
    tab["Var. vs médio"] = [_pct(a, b) for a, b in zip(tab["Menor cotado"], tab["Médio pago"])]
    tab["Diferença no período"] = (tab["Menor cotado"] - tab["Médio pago"]) * tab["Qtd prevista"]

    ok = tab["Menor cotado"].notna() & tab["Médio pago"].notna()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Itens com cotação", f"{int(tab['Menor cotado'].notna().sum())} de {len(tab)}")
    m2.metric("Itens com histórico", f"{int(tab['Médio pago'].notna().sum())} de {len(tab)}")
    if ok.any():
        cot = float((tab["Menor cotado"] * tab["Qtd prevista"])[ok].sum())
        hist = float((tab["Médio pago"] * tab["Qtd prevista"])[ok].sum())
        m3.metric("Período pelo menor cotado", brl(cot), f"{(cot / hist - 1) * 100:+.1f}% vs médio pago",
                  delta_color="inverse")
        m4.metric("Mais baratos que o último pago", f"{int((tab['Var. vs último'] < 0).sum())} de {int(ok.sum())}")
    else:
        m3.metric("Período pelo menor cotado", "—")
        m4.metric("Mais baratos que o último pago", "—")
    if not com:
        st.info("Ainda não há respostas para este tipo: a tabela mostra só o histórico de compras por enquanto.")

    tab = tab.reset_index().rename(columns={"cod": "Código"})
    cols = ["Item", "Código", "Descrição", "UM", "Qtd prevista", "Menor cotado", "Fornecedor cotação",
            "Cotado sem CBS/IBS", "Último pago", "Data últ.", "Fornecedor últ.", "Médio pago", "Menor pago",
            "Maior pago", "Var. vs último", "Var. vs médio", "Diferença no período", "Pedidos", "Período"]
    tab = tab[cols]
    cfg = {c: st.column_config.NumberColumn(format="R$ %.2f") for c in
           ["Menor cotado", "Cotado sem CBS/IBS", "Último pago", "Médio pago", "Menor pago", "Maior pago",
            "Diferença no período"]}
    cfg.update({c: st.column_config.NumberColumn(format="%.1f%%") for c in ["Var. vs último", "Var. vs médio"]})
    cfg["Qtd prevista"] = st.column_config.NumberColumn(format="%d")
    vis = tab.copy()
    vis[["Var. vs último", "Var. vs médio"]] = vis[["Var. vs último", "Var. vs médio"]].astype(float) * 100

    def cor(v):
        if pd.isna(v):
            return ""
        return "color: #2EA043; font-weight: 600" if v < 0 else ("color: #E5534B; font-weight: 600" if v > 0 else "")
    st.dataframe(vis.style.map(cor, subset=["Var. vs último", "Var. vs médio", "Diferença no período"]),
                 hide_index=True, width="stretch", column_config=cfg, height=min(36 * (len(vis) + 1) + 4, 640))
    st.caption("Verde = cotação abaixo do que pagamos; vermelho = acima. Diferença no período = (menor cotado − "
               "médio pago) × qtd prevista; negativo é economia. Item sem histórico não teve pedido no SGC.")

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        tab.to_excel(w, sheet_name="Cotado x Comprado", index=False)
    st.download_button("Baixar comparação (Excel)", buf.getvalue(), f"cotado_x_comprado_{tipo}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def tela():
    if not _login():
        return
    cabecalho("Portal de Cotação", "Links por tipo de material, respostas e equalização")
    a, b, c, _ = st.columns([1, 1.3, 1.2, 3])
    if a.button("Atualizar dados", width="stretch"):
        dados.limpar_cache()
    b.link_button("Pasta de anexos (Drive)", arquivos.pasta_url(), width="stretch")
    c.link_button("Planilha base", f"https://docs.google.com/spreadsheets/d/{st.secrets['planilha_id']}",
                  width="stretch")
    tipos, itens, resp = dados.ler("TIPOS"), dados.ler("ITENS"), dados.ler("RESPOSTAS")
    t1, t2, t3, t4, t5 = st.tabs(["Links", "Convidados", "Respostas", "Equalização", "Cotado x Comprado"])
    with t1:
        aba_links(tipos, itens, resp)
    with t2:
        aba_convidados(tipos, resp)
    with t3:
        aba_respostas(resp)
    with t4:
        aba_equalizacao(tipos, itens, resp)
    with t5:
        aba_cotado_comprado(tipos, itens, resp)
    rodape()
