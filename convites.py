"""Convites da cotação por e-mail (Outlook clássico, roda no PC) e controle de quem recebeu.

Uso:
  python convites.py listar              mostra quem seria convidado em cada família (não grava nada)
  python convites.py rascunhos           grava a aba CONVITES e cria 1 RASCUNHO por família (fornecedores em Cco)
  python convites.py sincronizar         confere em Itens Enviados e marca "enviado_em" de quem recebeu

Convidados = fornecedores que já atenderam a família (pedidos do estudo, out/2025 em diante, sem status
FORNECEDOR DECLINOU / EXCLUÍDO DO TOTVS / REJEITADO / ERRO). E-mail e CNPJ vêm da aba CadastroFornecedores
da planilha FOLLOW UP; e-mail que voltou com erro no levantamento de regime não é usado.
A Casa das Correias (LJ GUERRA E CIA LTDA) nunca é convidada.
Nada é enviado por aqui: os rascunhos ficam no Outlook para revisão e envio manual.
"""
import base64
import re
import sys
import tempfile
import tomllib
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import gspread
import pandas as pd

AQUI = Path(__file__).parent
ESTUDO = Path.home() / "Documents" / "estudos-contrato"
SECRETS_PAINEL = Path.home() / "Documents" / "consulta-parente-andrade" / ".streamlit" / "secrets.toml"
PLANILHA_FOLLOW = "1e7pQ512ge5XMnXxsRODEO7V48KgWo6FpKeITFqBSg1o"
PASTA_ASSINATURAS = Path.home() / "AppData" / "Roaming" / "Microsoft" / "Signatures"
NOME_ASSINATURA = "Silvio"
TZ = ZoneInfo("America/Manaus")
LINHA_PARA_TIPO = {"stihl": "STIHL", "limpeza": "LIMPEZA", "epi": "EPI"}
EXCLUIR_NOME = ["CASA DAS CORREIAS", "LJ GUERRA"]
EXCLUIR_DOMINIO = ["casadascorreias.com"]
COLUNAS = ["tipo", "fornecedor", "cnpj", "email", "situacao", "rascunho_em", "enviado_em", "ultimo_pedido",
           "valor_comprado"]
TAG = "Cotação para contrato"

sys.path.insert(0, str(ESTUDO))
sys.path.insert(0, str(AQUI))


def agora():
    return datetime.now(TZ).strftime("%d/%m/%Y %H:%M")


def norm(s):
    return re.sub(r"\s+", " ", str(s).upper().strip())


def so_digitos(s):
    return re.sub(r"\D", "", str(s))


def emails(texto):
    return list(dict.fromkeys(e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", str(texto))))


def excluido(nome, mails):
    return any(x in norm(nome) for x in EXCLUIR_NOME) or any(d in m for m in mails for d in EXCLUIR_DOMINIO)


def base_portal():
    cfg = tomllib.load(open(AQUI / ".streamlit" / "secrets.toml", "rb"))
    gc = gspread.service_account_from_dict(dict(cfg["gcp_service_account"]))
    return gc, gc.open_by_key(cfg["planilha_id"]), cfg


def montar_lista():
    import estudo
    gc, _, _ = base_portal()
    follow = gc.open_by_key(PLANILHA_FOLLOW)
    cad = pd.DataFrame(follow.worksheet("CadastroFornecedores").get_all_records()).astype(str)
    lev = pd.DataFrame(follow.worksheet("LevantamentoRegime").get_all_records()).astype(str)
    cad["k"] = cad.FORNECEDOR.map(norm)
    erro = set()
    for _, r in lev[lev.STATUS.str.lower() == "erro"].iterrows():
        erro.update(emails(r.EMAILS))

    df = pd.read_pickle(estudo.CACHE)
    df["dt"] = pd.to_datetime(df["DATA PEDIDO"], format="%d/%m/%Y", errors="coerce")
    linhas = []
    for linha, tipo in LINHA_PARA_TIPO.items():
        s = df[estudo.LINHAS[linha]["filtro"](df)]
        s = s[~s.STATUS.isin(estudo.EXCLUIR_STATUS)].copy()
        s["v"] = s["VALOR TOTAL"].map(estudo.num)
        s["k"] = s.FORNECEDOR.map(norm)
        vistos = set()
        g = s.groupby("k").agg(valor=("v", "sum"), ultimo=("dt", "max")).sort_values("valor", ascending=False)
        for k, x in g.iterrows():
            c = cad[cad.k == k]
            cnpj = c.CNPJ.iloc[0] if len(c) else ""
            mails = emails(c.EMAIL.iloc[0]) if len(c) else []
            if excluido(k, mails):
                continue
            bons = [m for m in mails if m not in erro]
            novos = [m for m in bons if m not in vistos]
            if not mails:
                sit = "Sem e-mail no cadastro"
            elif not bons:
                sit = "E-mail com erro (devolvido)"
            elif not novos:
                sit = "Mesmo e-mail de outro fornecedor da lista"
            else:
                sit = "Convidar"
            vistos.update(bons)
            linhas.append({"tipo": tipo, "fornecedor": k, "cnpj": cnpj, "email": "; ".join(novos or mails),
                           "situacao": sit, "rascunho_em": "", "enviado_em": "",
                           "ultimo_pedido": x.ultimo.strftime("%d/%m/%Y") if pd.notna(x.ultimo) else "",
                           "valor_comprado": round(float(x.valor), 2)})
    return pd.DataFrame(linhas, columns=COLUNAS)


# ---------------------------------------------------------------- e-mail
def assinatura():
    arqs = sorted(PASTA_ASSINATURAS.glob(f"{NOME_ASSINATURA} (*).htm")) or \
        sorted(PASTA_ASSINATURAS.glob(f"{NOME_ASSINATURA}.htm"))
    if not arqs:
        raise SystemExit(f"Assinatura '{NOME_ASSINATURA}' não encontrada em {PASTA_ASSINATURAS}")
    dados = arqs[0].read_bytes()
    for cod in ("utf-8", "cp1252"):
        try:
            return dados.decode(cod), arqs[0]
        except UnicodeDecodeError:
            pass
    return dados.decode("utf-8", errors="replace"), arqs[0]


P = 'style="margin:0 0 10px 0;font-family:Calibri,Arial,sans-serif;font-size:11pt"'


def corpo(t, link):
    prazo = (f" até <b>{t['prazo']}</b>" if str(t["prazo"]).strip() else "")
    return (
        f'<p {P}>Prezados,</p>'
        f'<p {P}>A Parente Andrade está cotando o fornecimento de <b>{t["titulo"]}</b> para o período de '
        f'<b>janeiro a junho de 2027</b>, com preço fixo no período. Como sua empresa já nos forneceu itens '
        f'desta linha, gostaríamos de contar com a sua proposta.</p>'
        f'<p {P}>Pedimos que acessem o link abaixo e preencham{prazo} os dados da empresa e os preços dos '
        f'itens que fornecem:<br><a href="{link}" style="font-size:12pt;font-weight:bold">{link}</a></p>'
        f'<p {P}>Na proposta é <b>obrigatório</b> informar:</p>'
        f'<ul style="margin:0 0 10px 0;font-family:Calibri,Arial,sans-serif;font-size:11pt">'
        f'<li>o <b>regime tributário</b> da empresa (no Simples Nacional, indicar se é puro ou híbrido);</li>'
        f'<li>para cada item cotado, o <b>preço com impostos</b> e o <b>preço sem CBS e IBS</b>.</li></ul>'
        f'<p {P}>As quantidades exibidas são estimativas de consumo para o período, sem compromisso de compra '
        f'mínima. Os itens que não fornecem podem ficar em branco. Em caso de dúvida, basta responder este '
        f'e-mail.</p>')


def criar_rascunho(app, t, link, bcc):
    html, arq = assinatura()
    mail = app.CreateItem(0)
    mail.BCC = "; ".join(bcc)
    mail.Subject = f"{TAG} — {t['titulo']} (jan–jun/2027) — Parente Andrade"
    m = re.search(r"<body[^>]*>", html, re.I)
    html = html[:m.end()] + corpo(t, link) + html[m.end():] if m else f"<html><body>{corpo(t, link)}{html}</body></html>"
    pasta = Path(tempfile.mkdtemp(prefix="assinatura_"))

    def cid(mt):  # imagem local da assinatura -> anexo embutido (cid), como o Outlook faz
        src = mt.group(1)
        if src.startswith(("http://", "https://", "cid:")):
            return mt.group(0)
        if src.startswith("data:"):
            tipo, dados = re.match(r"data:image/([\w.+-]+);base64,(.+)", src).groups()
            img = pasta / f"{uuid.uuid4().hex[:10]}.{tipo.replace('jpeg', 'jpg')}"
            img.write_bytes(base64.b64decode(dados))
        else:
            from urllib.parse import unquote
            img = arq.parent / unquote(src)
            if not img.is_file():
                return mt.group(0)
        c = f"assinatura_{uuid.uuid4().hex[:10]}"
        anexo = mail.Attachments.Add(str(img), 1, 0)
        anexo.PropertyAccessor.SetProperty("http://schemas.microsoft.com/mapi/proptag/0x3712001F", c)
        return f'src="cid:{c}"'

    mail.HTMLBody = re.sub(r'src="([^"]+)"', cid, html)
    mail.Save()
    return mail.Subject


def gravar_convites(sh, lista):
    try:
        ws = sh.worksheet("CONVITES")
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title="CONVITES", rows=300, cols=len(COLUNAS))
    ws.clear()
    ws.update([COLUNAS] + lista.fillna("").values.tolist(), "A1", value_input_option="RAW")
    ws.format("1:1", {"textFormat": {"bold": True}})
    ws.freeze(rows=1)


def cmd_listar():
    lista = montar_lista()
    for tipo, g in lista.groupby("tipo", sort=False):
        print(f"\n== {tipo}: {int((g.situacao == 'Convidar').sum())} a convidar de {len(g)}")
        for _, r in g.iterrows():
            print(f"  [{r.situacao[:22]:22}] {r.fornecedor[:50]:50} {r.email}")
    return lista


def cmd_rascunhos():
    import win32com.client
    lista = cmd_listar()
    _, sh, cfg = base_portal()
    tipos = pd.DataFrame(sh.worksheet("TIPOS").get_all_records()).astype(str)
    app = win32com.client.Dispatch("Outlook.Application")
    base = cfg["app_url"].rstrip("/")
    momento = agora()
    for _, t in tipos.iterrows():
        alvo = lista[(lista.tipo == t["tipo"]) & (lista.situacao == "Convidar")]
        if alvo.empty:
            continue
        bcc = [m for e in alvo.email for m in e.split("; ")]
        assunto = criar_rascunho(app, t, f"{base}/?c={t['codigo']}", bcc)
        lista.loc[alvo.index, "situacao"] = "Rascunho criado"
        lista.loc[alvo.index, "rascunho_em"] = momento
        print(f"Rascunho: {assunto} — {len(bcc)} e-mails em Cco")
    gravar_convites(sh, lista)
    print("Aba CONVITES gravada.")


def cmd_sincronizar():
    """Marca enviado_em a partir dos e-mails realmente enviados (Itens Enviados)."""
    import win32com.client
    _, sh, _ = base_portal()
    ws = sh.worksheet("CONVITES")
    conv = pd.DataFrame(ws.get_all_records()).astype(str)
    tipos = pd.DataFrame(sh.worksheet("TIPOS").get_all_records()).astype(str)
    ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    # Itens Enviados com a TAG no assunto (o travessão no filtro do Outlook não casa: filtra o título em Python)
    enviados = list(ns.GetDefaultFolder(5).Items.Restrict(
        f"@SQL=\"urn:schemas:httpmail:subject\" LIKE '%{TAG}%'"))
    mudou = 0
    for _, t in tipos.iterrows():
        for it in enviados:
            if f"— {t['titulo']} (" not in str(it.Subject):
                continue
            quando = it.SentOn.astimezone(TZ).strftime("%d/%m/%Y %H:%M")
            # rcp.Address vem vazio para destinatário SMTP em Cco: os endereços saem do texto de Para/Cc/Cco
            destinos = set(emails(f"{it.To}; {it.CC}; {it.BCC}"))
            for rcp in it.Recipients:
                destinos.update(emails(f"{rcp.Name} {rcp.Address}"))
            for i, r in conv[(conv.tipo == t["tipo"]) & conv.situacao.isin(["Rascunho criado", "Enviado"])].iterrows():
                if not r.enviado_em and any(m in destinos for m in r.email.split("; ")):
                    conv.at[i, "enviado_em"] = quando
                    conv.at[i, "situacao"] = "Enviado"
                    mudou += 1
    if mudou:
        ws.update([COLUNAS] + conv[COLUNAS].values.tolist(), "A1", value_input_option="RAW")
    print(f"{mudou} convite(s) marcados como enviados.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = (sys.argv[1:] or ["listar"])[0]
    {"listar": cmd_listar, "rascunhos": cmd_rascunhos, "sincronizar": cmd_sincronizar}[cmd]()
