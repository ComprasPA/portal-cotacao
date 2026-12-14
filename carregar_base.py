"""Monta as abas TIPOS, ITENS e RESPOSTAS na planilha base a partir do estudo de contratos.

Uso:  python carregar_base.py            (STIHL, Limpeza e EPI)
      python carregar_base.py stihl      (só um tipo)

Reescreve os itens dos tipos pedidos; mantém o código do link, status, prazo e instruções já existentes.
Itens = os de "Preço fixo" do estudo; quantidade = projeção de 6 meses (consumo médio × 6).
"""
import json
import secrets
import sys
import tomllib
from pathlib import Path

import gspread

AQUI = Path(__file__).parent
SAIDA = Path.home() / "Documents" / "estudos-contrato" / "saida"
sys.path.insert(0, str(AQUI))
from dados import COLUNAS  # noqa: E402

PERIODO = "jan–jun/2027"
TIPOS = {"stihl": "STIHL", "limpeza": "LIMPEZA", "epi": "EPI"}
INSTRUCOES = ("Cotação para contrato de fornecimento com preço fixo de janeiro a junho de 2027. As quantidades são "
              "estimativas de consumo para o período, sem compromisso de compra mínima. É obrigatório informar o "
              "regime tributário da empresa e, para cada item cotado, o preço com impostos e o preço sem CBS e IBS.")


def main(linhas):
    cfg = tomllib.load(open(AQUI / ".streamlit" / "secrets.toml", "rb"))
    sh = gspread.service_account_from_dict(dict(cfg["gcp_service_account"])).open_by_key(cfg["planilha_id"])
    abas = {w.title: w for w in sh.worksheets()}
    for nome, cols in COLUNAS.items():
        if nome not in abas:
            vazia = next((w for t, w in abas.items() if t.startswith(("P", "Sheet")) and t.endswith("1") and not w.get_all_values()), None)
            if vazia and nome == "TIPOS":
                vazia.update_title(nome)
                ws = vazia
            else:
                ws = sh.add_worksheet(title=nome, rows=300, cols=len(cols))
            ws.update([cols], "A1", value_input_option="RAW")
            ws.format("1:1", {"textFormat": {"bold": True}})
            ws.freeze(rows=1)
            abas[nome] = ws

    ws_t, ws_i = abas["TIPOS"], abas["ITENS"]
    tipos = {r[1]: r for r in ws_t.get_all_values()[1:] if len(r) > 1 and r[1]}
    itens = [r for r in ws_i.get_all_values()[1:] if r and r[0]]
    # descrição completa já gravada (python descricoes.py) não volta para o resumo do estudo
    desc_atual = {str(r[2]).strip().zfill(10): r[3] for r in itens if len(r) > 3 and r[3]}
    for linha in linhas:
        d = json.loads((SAIDA / f"{linha}_itens_contrato.json").read_text(encoding="utf-8"))
        tipo = TIPOS[linha]
        atual = tipos.get(tipo)
        tipos[tipo] = [atual[0] if atual else secrets.token_urlsafe(8), tipo, d["titulo"], PERIODO,
                       atual[4] if atual else "Aberta", atual[5] if atual else "",
                       atual[6] if atual and atual[6] else INSTRUCOES]
        itens = [r for r in itens if r[0] != tipo]
        for x in d["itens"]:
            cod = str(x["cod"]).zfill(10)
            itens.append([tipo, x["item"], cod, desc_atual.get(cod, x["descricao"]), x["ref"], x["um"], x["qtd6"],
                          round(x["qtd6"] / 6, 1), x["preco_medio"], x["preco_alvo"] or "", x["curva"]])
        print(f"{tipo}: {len(d['itens'])} itens")
    ws_t.batch_clear(["A2:Z"])
    ws_t.update(list(tipos.values()), "A2", value_input_option="RAW")
    ws_i.batch_clear(["A2:Z"])
    if ws_i.row_count < len(itens) + 1:
        ws_i.add_rows(len(itens) + 1 - ws_i.row_count)
    ws_i.update(itens, "A2", value_input_option="RAW")
    base = cfg.get("app_url", "").rstrip("/")
    for t in tipos.values():
        print(f"Link {t[1]}: {base}/?c={t[0]}")


if __name__ == "__main__":
    main([a.lower() for a in sys.argv[1:]] or list(TIPOS))
