"""Configuração única para produção (modo "sheets").

O que faz:
1. Abre o navegador para você autorizar o app no seu login Google (escopo drive.file: o app só
   enxerga os arquivos que ele mesmo criar).
2. Cria no seu Drive a planilha "Portal de Cotação — Base" e a pasta "Portal de Cotação — PDFs".
3. Compartilha a planilha com a conta de serviço dos painéis (que grava os preços).
4. Grava .streamlit/secrets.toml em modo "sheets" (mantendo a senha e a URL já configuradas).

Uso:  python autorizar_google.py caminho\\do\\client_secret.json
"""
import sys
import tomllib
from pathlib import Path

from google.auth.transport.requests import AuthorizedSession
from google_auth_oauthlib.flow import InstalledAppFlow

AQUI = Path(__file__).parent
SECRETS = AQUI / ".streamlit" / "secrets.toml"
SECRETS_SA = Path.home() / "Documents" / "consulta-parente-andrade" / ".streamlit" / "secrets.toml"
ESCOPO = ["https://www.googleapis.com/auth/drive.file"]


def toml_valor(v):
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    return str(v)


def main(client_secret):
    atual = tomllib.load(open(SECRETS, "rb")) if SECRETS.exists() else {}
    sa = tomllib.load(open(SECRETS_SA, "rb"))["gcp_service_account"]

    flow = InstalledAppFlow.from_client_secrets_file(client_secret, scopes=ESCOPO)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    s = AuthorizedSession(creds)

    pasta = s.post("https://www.googleapis.com/drive/v3/files",
                   json={"name": "Portal de Cotação — PDFs", "mimeType": "application/vnd.google-apps.folder"}).json()
    planilha = s.post("https://www.googleapis.com/drive/v3/files",
                      json={"name": "Portal de Cotação — Base",
                            "mimeType": "application/vnd.google-apps.spreadsheet"}).json()
    r = s.post(f"https://www.googleapis.com/drive/v3/files/{planilha['id']}/permissions",
               params={"sendNotificationEmail": "false"},
               json={"type": "user", "role": "writer", "emailAddress": sa["client_email"]})
    r.raise_for_status()

    linhas = [
        'modo = "sheets"',
        f'admin_senha = {toml_valor(atual.get("admin_senha", "troque-esta-senha"))}',
        f'app_url = {toml_valor(atual.get("app_url", "https://SEU-APP.streamlit.app"))}',
        f'planilha_id = "{planilha["id"]}"',
        f'pasta_pdf_id = "{pasta["id"]}"',
        "",
        "[google_oauth]",
        f'client_id = "{creds.client_id}"',
        f'client_secret = "{creds.client_secret}"',
        f'refresh_token = "{creds.refresh_token}"',
        "",
        "[gcp_service_account]",
        *[f"{k} = {toml_valor(v)}" for k, v in sa.items()],
    ]
    SECRETS.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("Pronto.")
    print(f"Planilha: https://docs.google.com/spreadsheets/d/{planilha['id']}")
    print(f"Pasta dos PDFs: https://drive.google.com/drive/folders/{pasta['id']}")
    print(f"Segredos gravados em {SECRETS}. Copie o conteúdo para os Secrets do app no Streamlit Cloud.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
