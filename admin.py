"""Área do comprador (sem ?c=): links por tipo, convidados, respostas e equalização."""
import io
import re

import pandas as pd
import streamlit as st

import arquivos
import dados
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
    st.dataframe(pd.DataFrame(linhas), hide_index=True, use_container_width=True,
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
    st.dataframe(v[list(cols) + ["Aba"]].rename(columns=cols), hide_index=True, use_container_width=True,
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
    st.dataframe(v[list(cols)].rename(columns=cols), hide_index=True, use_container_width=True)
    if len(fora):
        st.caption("Responderam sem estar na lista de convidados: " + ", ".join(fora.razao_social))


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
    st.dataframe(pd.DataFrame(res), hide_index=True, use_container_width=True,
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
    moeda["Qtd"] = st.column_config.NumberColumn(format="%d")
    st.dataframe(mapa.style.highlight_min(subset=fs, axis=1, props="background-color: rgba(46,160,67,.28);"),
                 hide_index=True, use_container_width=True, column_config=moeda,
                 height=min(36 * (len(mapa) + 1) + 4, 640))

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        mapa.to_excel(w, sheet_name="Equalização", index=False)
        pd.DataFrame(res).to_excel(w, sheet_name="Resumo", index=False)
        pd.DataFrame(marcas).assign(Código=it.index).to_excel(w, sheet_name="Marcas", index=False)
    st.download_button("Baixar equalização (Excel)", buf.getvalue(), f"equalizacao_{tipo}.xlsx",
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
    t1, t2, t3, t4 = st.tabs(["Links", "Convidados", "Respostas", "Equalização"])
    with t1:
        aba_links(tipos, itens, resp)
    with t2:
        aba_convidados(tipos, resp)
    with t3:
        aba_respostas(resp)
    with t4:
        aba_equalizacao(tipos, itens, resp)
    rodape()
