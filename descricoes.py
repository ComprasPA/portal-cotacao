"""Troca a descrição dos itens pela descrição completa do cadastro (coluna "Descrição Longa").

Uso:  python descricoes.py caminho\\ExtracaoItensBusca_AAAAMMDD_HHMM.xlsx

A extração vem do cadastro de materiais (SysMat). Chave: Código ERP, com 10 dígitos e zeros à esquerda.
Também aceita Código ERP 2 e 3; quando o mesmo código aparece mais de uma vez, vale o cadastro APROVADO.
Atualiza a aba ITENS e a coluna Descrição das abas de resposta já recebidas. Preços não são tocados.
"""
import sys
import tomllib
from pathlib import Path

import gspread
import pandas as pd

from dados import CAB_TABELA, LINHA_TABELA, cod10

AQUI = Path(__file__).parent


def mapa_longa(xlsx):
    c = pd.read_excel(xlsx, dtype=str).fillna("")
    mapa = {}
    for col in ["Código ERP 3", "Código ERP 2", "Código ERP"]:  # o ERP principal vem por último e prevalece
        for _, r in c[c[col].str.strip() != ""].iterrows():
            k, desc = cod10(r[col]), r["Descrição Longa"].strip()
            if desc and (r["Status"].strip().upper() == "APROVADO" or k not in mapa):
                mapa[k] = desc
    return mapa


def main(xlsx):
    cfg = tomllib.load(open(AQUI / ".streamlit" / "secrets.toml", "rb"))
    sh = gspread.service_account_from_dict(dict(cfg["gcp_service_account"])).open_by_key(cfg["planilha_id"])
    mapa = mapa_longa(xlsx)

    ws = sh.worksheet("ITENS")
    v = ws.get_all_values()
    i_cod, i_desc = v[0].index("cod"), v[0].index("descricao")
    nova, faltam = [], []
    for r in v[1:]:
        k = cod10(r[i_cod])
        nova.append([mapa.get(k, r[i_desc])])
        if k not in mapa:
            faltam.append(k)
    col = chr(65 + i_desc)
    ws.update(nova, f"{col}2:{col}{len(v)}", value_input_option="RAW")
    print(f"ITENS: {len(nova) - len(faltam)} de {len(nova)} com descrição completa")
    if faltam:
        print("  sem cadastro (mantida a descrição atual):", ", ".join(faltam))

    c_cod, c_desc = CAB_TABELA.index("Código"), CAB_TABELA.index("Descrição")
    resp = sh.worksheet("RESPOSTAS").get_all_records()
    for aba in sorted({str(r["aba"]) for r in resp if str(r.get("aba", "")).strip()}):
        try:
            wa = sh.worksheet(aba)
        except gspread.WorksheetNotFound:
            continue
        linhas = wa.get_all_values()[LINHA_TABELA:]  # depois do cabeçalho da tabela
        novas = [[mapa.get(cod10(r[c_cod]), r[c_desc]) if len(r) > c_desc and str(r[c_cod]).strip()
                  else (r[c_desc] if len(r) > c_desc else "")] for r in linhas]
        if novas:
            cd = chr(65 + c_desc)
            ini = LINHA_TABELA + 1
            wa.update(novas, f"{cd}{ini}:{cd}{ini + len(novas) - 1}", value_input_option="RAW")
        print(f"aba {aba}: descrições atualizadas")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
