"""Tela do fornecedor: aberta pelo link exclusivo (?t=<token>)."""
from datetime import datetime

import pandas as pd
import streamlit as st

import arquivos
import dados
from comum import brl, cabecalho, esc, rodape

LIMITE_MB = 10


def _prazo_vencido(prazo):
    try:
        fim = datetime.strptime(str(prazo)[:10], "%Y-%m-%d").replace(hour=23, minute=59, tzinfo=dados.TZ)
        return datetime.now(dados.TZ) > fim
    except ValueError:
        return False


def _data_br(s):
    s = str(s)
    return f"{s[8:10]}/{s[5:7]}/{s[:4]}" if len(s) >= 10 else s


def tela(token):
    forn = dados.ler("Fornecedores")
    f = forn[forn.token == token]
    if f.empty:
        cabecalho("Link inválido", "Confira o endereço recebido por e-mail ou fale com o comprador.")
        rodape()
        return
    f = f.iloc[0]
    cot = dados.ler("Cotacoes")
    c = cot[cot.id == f.cotacao_id].iloc[0]
    fechada = c.status != "Aberta" or _prazo_vencido(c.prazo)

    cabecalho(esc(c.titulo), f"Fornecedor: <b>{esc(f.fornecedor)}</b> · Prazo para resposta: "
                             f"<b>{_data_br(c.prazo)}</b>", eyebrow="Parente Andrade · Cotação para contrato")
    msg = st.session_state.pop("pc_msg", None)
    if msg:
        st.success(msg)
    if fechada:
        st.warning("Esta cotação está encerrada. Você pode consultar o que enviou, mas não pode mais alterar.")
    elif f.enviado_em:
        st.success(f"Proposta enviada em {f.enviado_em}. Até o prazo você pode corrigir e enviar de novo.")
    if c.instrucoes:
        st.markdown(f'<div class="pc-caixa">{esc(c.instrucoes)}</div>', unsafe_allow_html=True)

    itens = dados.ler("Itens")
    itens = itens[itens.cotacao_id == c.id].copy()
    itens["item_n"] = itens["item"].map(lambda v: int(dados.num(v) or 0))
    itens = itens.sort_values("item_n")
    precos = dados.ler("Precos")
    precos = precos[(precos.cotacao_id == c.id) & (precos.token == token)].set_index("cod")
    prop = dados.ler("Propostas")
    prop = prop[(prop.cotacao_id == c.id) & (prop.token == token)]
    p = prop.iloc[0].to_dict() if len(prop) else {}

    # ---------------- preços
    st.subheader("1. Preços")
    st.caption("Informe o preço unitário de cada item na unidade indicada, com impostos e frete conforme as "
               "condições abaixo. Deixe em branco o item que você não fornece. A quantidade é uma estimativa "
               "de consumo em 12 meses, sem compromisso de compra mínima.")
    base = pd.DataFrame({
        "Item": itens.item_n.values,
        "Código": itens.cod.values,
        "Descrição": itens.descricao.values,
        "Ref. fabricante": itens.ref.values,
        "UM": itens.um.values,
        "Qtd estimada 12 meses": [dados.num(v) for v in itens.qtd],
        "Preço unitário (R$)": [dados.num(precos.preco_unit.get(cod, "")) if cod in precos.index else None
                                for cod in itens.cod],
        "Marca / modelo": [str(precos.marca.get(cod, "")) if cod in precos.index else "" for cod in itens.cod],
        "Observação": [str(precos.obs.get(cod, "")) if cod in precos.index else "" for cod in itens.cod],
    })
    ed = st.data_editor(
        base, hide_index=True, use_container_width=True, disabled=fechada, key="grade_precos",
        height=min(38 * (len(base) + 1) + 4, 620),
        column_config={
            "Item": st.column_config.NumberColumn(width="small", disabled=True),
            "Código": st.column_config.TextColumn(width="small", disabled=True),
            "Descrição": st.column_config.TextColumn(width="large", disabled=True),
            "Ref. fabricante": st.column_config.TextColumn(disabled=True),
            "UM": st.column_config.TextColumn(width="small", disabled=True),
            "Qtd estimada 12 meses": st.column_config.NumberColumn(format="%d", disabled=True),
            "Preço unitário (R$)": st.column_config.NumberColumn(min_value=0.0, step=0.01, format="%.2f"),
            "Marca / modelo": st.column_config.TextColumn(max_chars=60),
            "Observação": st.column_config.TextColumn(max_chars=200),
        })
    cotados = ed["Preço unitário (R$)"].notna() & (ed["Preço unitário (R$)"] > 0)
    total = float((ed["Preço unitário (R$)"].fillna(0) * ed["Qtd estimada 12 meses"].fillna(0)).sum())
    c1, c2 = st.columns(2)
    c1.metric("Itens cotados", f"{int(cotados.sum())} de {len(ed)}")
    c2.metric("Valor estimado em 12 meses", brl(total))

    # ---------------- condições
    st.subheader("2. Condições comerciais")
    frete_ops = ["CIF (frete incluso)", "FOB (frete por conta do comprador)"]
    a, b, cc, d = st.columns(4)
    cond = a.text_input("Condição de pagamento", value=str(p.get("cond_pagamento", "")),
                        placeholder="ex.: 30 dias", disabled=fechada)
    prazo_ent = b.number_input("Prazo de entrega (dias corridos)", min_value=0, step=1,
                               value=int(dados.num(p.get("prazo_entrega_dias")) or 0), disabled=fechada)
    validade = cc.number_input("Validade da proposta (dias)", min_value=0, step=1,
                               value=int(dados.num(p.get("validade_dias")) or 30), disabled=fechada)
    frete_atual = p.get("frete") if p.get("frete") in frete_ops else frete_ops[0]
    frete = d.selectbox("Frete", frete_ops, index=frete_ops.index(frete_atual), disabled=fechada)
    obs = st.text_area("Observações gerais", value=str(p.get("obs", "")), disabled=fechada,
                       placeholder="Reajuste, pedido mínimo, garantia, prazo de contrato etc.")

    # ---------------- PDF
    st.subheader("3. Proposta em PDF")
    pdfs = [x for x in str(p.get("pdfs", "")).split("|") if x]
    if pdfs:
        st.caption(f"{len(pdfs)} arquivo(s) já anexado(s). Um novo envio soma aos anteriores.")
    novos = None
    if not fechada and arquivos.disponivel():
        novos = st.file_uploader("Anexe a proposta assinada (PDF, até 10 MB cada)", type=["pdf"],
                                 accept_multiple_files=True)
    elif not arquivos.disponivel():
        st.info("O envio de PDF ainda não está liberado. Mande a proposta por e-mail ao comprador.")

    if fechada:
        rodape()
        return

    st.divider()
    s1, s2, _ = st.columns([1, 1, 2])
    salvar = s1.button("Salvar rascunho", use_container_width=True)
    enviar = s2.button("Enviar proposta", type="primary", use_container_width=True)
    if not (salvar or enviar):
        rodape()
        return

    if enviar and not cotados.any():
        st.error("Informe o preço de pelo menos um item antes de enviar.")
        rodape()
        return
    if enviar and not cond.strip():
        st.error("Informe a condição de pagamento antes de enviar.")
        rodape()
        return
    grandes = [x.name for x in (novos or []) if x.size > LIMITE_MB * 1024 * 1024]
    if grandes:
        st.error("Arquivo acima de 10 MB: " + ", ".join(grandes))
        rodape()
        return

    with st.spinner("Gravando..."):
        momento = dados.agora()
        for arq in novos or []:
            nome = arquivos.nome_seguro(f"COT{c.id}_{f.fornecedor}_{momento[:10]}_{arq.name}")
            pdfs.append(arquivos.enviar(nome, arq.getvalue()))
        regs = [{"cod": r["Código"],
                 "preco_unit": float(r["Preço unitário (R$)"]) if pd.notna(r["Preço unitário (R$)"]) else "",
                 "marca": r["Marca / modelo"] or "", "obs": r["Observação"] or "", "atualizado_em": momento}
                for _, r in ed.iterrows()]
        dados.salvar("Precos", {"cotacao_id": c.id, "token": token}, regs, chave_linha="cod")
        dados.salvar("Propostas", {"cotacao_id": c.id, "token": token}, [{
            "cond_pagamento": cond.strip(), "prazo_entrega_dias": int(prazo_ent), "validade_dias": int(validade),
            "frete": frete, "obs": obs.strip(), "pdfs": "|".join(pdfs),
            "enviado_em": momento if enviar else p.get("enviado_em", ""), "atualizado_em": momento}])
        if enviar:
            dados.salvar("Fornecedores", {"cotacao_id": c.id, "token": token},
                         [{**f.to_dict(), "status": "Enviada", "enviado_em": momento}])
        elif f.status == "Convidado":
            dados.salvar("Fornecedores", {"cotacao_id": c.id, "token": token},
                         [{**f.to_dict(), "status": "Em preenchimento"}])
    st.session_state["pc_msg"] = ("Proposta enviada. Obrigado!" if enviar
                                  else "Rascunho salvo. Você pode voltar pelo mesmo link até o prazo.")
    st.rerun()
