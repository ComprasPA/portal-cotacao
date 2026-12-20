"""Página do fornecedor para a revisão de preços (?r=token).

Mostra a proposta que ele enviou, o preço que a Parente Andrade solicita e, nos itens que ele já nos
forneceu, o último preço praticado, que é o teto. O fornecedor informa a nova proposta item a item.
"""
from datetime import datetime

import pandas as pd
import streamlit as st

import dados
from comum import brl, cabecalho, esc, rodape

ALTURA_LINHA = 84
NOVA_COM = "Nova proposta com impostos (R$)"
NOVA_SEM = "Nova proposta sem CBS e IBS (R$)"


def _vencida(prazo):
    try:
        fim = datetime.strptime(str(prazo).strip()[:10], "%d/%m/%Y").replace(hour=23, minute=59, tzinfo=dados.TZ)
        return datetime.now(dados.TZ) > fim
    except ValueError:
        return False


def tela(token):
    revs = dados.ler("REVISOES")
    r = revs[revs.token == token]
    if r.empty:
        cabecalho("Link inválido", "Confira o endereço recebido ou fale com o comprador.")
        rodape()
        return
    r = r.iloc[0]
    tipos = dados.ler("TIPOS")
    t = tipos[tipos.tipo == r.tipo]
    titulo = t.iloc[0].titulo if len(t) else r.tipo
    periodo = t.iloc[0].periodo if len(t) else ""
    prazo = f" · Responder até <b>{esc(r.prazo)}</b>" if str(r.prazo).strip() else ""
    cabecalho(f"Revisão de preços — {esc(titulo)}", f"{esc(r.razao_social)} · Fornecimento {esc(periodo)}{prazo}",
              eyebrow="Parente Andrade · Cotação para contrato")

    ok = st.session_state.pop("rv_ok", None)
    if ok:
        st.success(ok)
    if str(r.status).strip().lower() == "encerrada" or _vencida(r.prazo):
        st.warning("Esta revisão está encerrada. Em caso de dúvida, fale com o comprador.")
        rodape()
        return

    st.markdown(
        '<div class="pc-caixa">Obrigado pela proposta. Para fecharmos o fornecimento, pedimos a revisão dos preços '
        'abaixo. Para cada item, informe a <b>nova proposta</b> com impostos e sem CBS e IBS. '
        '<b>Item em branco mantém o preço da proposta original.</b><br><br>'
        'Nos itens que vocês já nos forneceram, aparece o <b>último preço praticado</b>: o preço do contrato não pode '
        'ficar acima dele. A nova proposta também não pode ser maior que a proposta original. '
        'Informe a marca onde ela ainda não foi informada.</div>', unsafe_allow_html=True)
    if str(r.status).strip() == "Respondida":
        st.info(f"Recebemos uma resposta em {r.respondido_em}. Se enviar de novo, a nova resposta substitui a anterior.")

    it = dados.ler("REVISAO_ITENS")
    it = it[it.token == token].copy()
    it["item_n"] = it["item"].map(lambda v: int(dados.num(v) or 0))
    it = it.sort_values("item_n")
    num = lambda col: [dados.num(v) for v in it[col]]
    base = pd.DataFrame({
        "Item": it.item_n.values,
        "Código": it.cod.values,
        "Descrição": it.descricao.values,
        "UM": it.um.values,
        "Qtd prevista": num("qtd"),
        "Sua proposta (R$)": num("preco_proposto"),
        "Último preço praticado": [f"{brl(dados.num(p))} ({ref})" if dados.num(p) else ""
                                   for p, ref in zip(it.ult_praticado, it.ult_ref)],
        "Preço solicitado (R$)": num("preco_solicitado"),
        "Solicitação": it.solicitacao.values,
        NOVA_COM: pd.Series(num("nova_com"), dtype="float64"),
        NOVA_SEM: pd.Series(num("nova_sem"), dtype="float64"),
        "Marca": [n or m for n, m in zip(it.nova_marca, it.marca_proposta)],
        "Observação": it.nova_obs.values,
    })
    ro = {"disabled": True}
    ed = st.data_editor(
        base, hide_index=True, width="stretch", key=f"rev_{token}", placeholder=" ",
        row_height=ALTURA_LINHA, height=min(ALTURA_LINHA * len(base) + 40, 680),
        column_config={
            "Item": st.column_config.NumberColumn(width="small", **ro),
            "Código": st.column_config.TextColumn(width=105, **ro),
            "Descrição": st.column_config.TextColumn(width=380, **ro),
            "UM": st.column_config.TextColumn(width="small", **ro),
            "Qtd prevista": st.column_config.NumberColumn(format="%d", **ro),
            "Sua proposta (R$)": st.column_config.NumberColumn(format="%.2f", **ro),
            "Último preço praticado": st.column_config.TextColumn(width=170, **ro),
            "Preço solicitado (R$)": st.column_config.NumberColumn(format="%.2f", **ro),
            "Solicitação": st.column_config.TextColumn(width=150, **ro),
            NOVA_COM: st.column_config.NumberColumn(min_value=0.0, step=0.01, format="%.2f"),
            NOVA_SEM: st.column_config.NumberColumn(min_value=0.0, step=0.01, format="%.2f"),
            "Marca": st.column_config.TextColumn(max_chars=60),
            "Observação": st.column_config.TextColumn(max_chars=200),
        })
    with st.expander("Ver a descrição completa de cada item"):
        linhas = "".join(f"<tr><td>{int(i)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(u)}</td></tr>"
                         for i, c, d, u in zip(it.item_n, it.cod, it.descricao, it.um))
        st.markdown(f'<table class="pc-desc"><thead><tr><th>Item</th><th>Código</th><th>Descrição completa</th>'
                    f'<th>UM</th></tr></thead><tbody>{linhas}</tbody></table>', unsafe_allow_html=True)

    qtd = ed["Qtd prevista"].fillna(0)
    prop = ed["Sua proposta (R$)"].fillna(0)
    sol = ed["Preço solicitado (R$)"].fillna(prop)
    nova = ed[NOVA_COM].where(ed[NOVA_COM] > 0, prop)
    m1, m2, m3 = st.columns(3)
    m1.metric("Sua proposta", brl(float((prop * qtd).sum())))
    m2.metric("Solicitado pela Parente Andrade", brl(float((sol.clip(upper=prop) * qtd).sum())))
    m3.metric("Nova proposta", brl(float((nova * qtd).sum())))

    a, b = st.columns([1, 2])
    quem = a.text_input("Seu nome *")
    obs = b.text_input("Observações gerais", max_chars=300)
    if not st.button("Enviar revisão", type="primary"):
        rodape()
        return

    ult = pd.Series([dados.num(v) for v in it.ult_praticado], index=ed.index)
    com, sem = ed[NOVA_COM], ed[NOVA_SEM]
    erros = []
    if not quem.strip():
        erros.append("Informe o seu nome.")
    lista = lambda m: ", ".join(map(str, ed.Item[m]))
    m = (com > 0) & ~(sem > 0)
    if m.any():
        erros.append(f"Informe o preço sem CBS e IBS nos itens {lista(m)}.")
    m = ~(com > 0) & (sem > 0)
    if m.any():
        erros.append(f"Informe o preço com impostos nos itens {lista(m)}.")
    m = (com > 0) & (sem > com)
    if m.any():
        erros.append(f"O preço sem CBS e IBS não pode ser maior que o com impostos (itens {lista(m)}).")
    m = (com > prop) & (prop > 0)
    if m.any():
        erros.append(f"A nova proposta não pode ser maior que a proposta original (itens {lista(m)}).")
    m = ult.notna() & (nova > ult + 0.001)
    if m.any():
        erros.append(f"Preço acima do último preço praticado à Parente Andrade (itens {lista(m)}).")
    m = ed.Marca.fillna("").str.strip() == ""
    if m.any():
        erros.append(f"Informe a marca dos itens {lista(m)}.")
    if erros:
        for e in erros:
            st.error(e)
        rodape()
        return

    respostas = {}
    for _, x in ed.iterrows():
        c = float(x[NOVA_COM]) if pd.notna(x[NOVA_COM]) and x[NOVA_COM] > 0 else ""
        s = float(x[NOVA_SEM]) if pd.notna(x[NOVA_SEM]) and x[NOVA_SEM] > 0 else ""
        respostas[dados.cod10(x["Código"])] = (c, s, (x["Marca"] or "").strip(), (x["Observação"] or "").strip())
    with st.spinner("Enviando..."):
        total = dados.gravar_revisao(token, respostas, quem.strip(), obs.strip())
    st.session_state["rv_ok"] = f"Revisão recebida em {dados.agora()} (total {brl(total)}). Obrigado!"
    st.rerun()
