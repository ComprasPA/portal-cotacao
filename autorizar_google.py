"""Configuração única dos anexos: autoriza o portal a gravar numa pasta do SEU Google Drive.

O que faz:
1. Abre o navegador para você entrar com a sua conta Google e autorizar (escopo drive.file: o portal só
   enxerga os arquivos que ele mesmo criar, nada mais do seu Drive).
2. Cria no seu Drive a pasta "Portal de Cotação — Anexos".
3. Acrescenta em .streamlit/secrets.toml a chave pasta_anexos_id e o bloco [google_oauth]
   (o resto do arquivo não é mexido) e copia o arquivo inteiro para a área de transferência,
   pronto para colar em Settings → Secrets do app no Streamlit Cloud.

Uso:  python autorizar_google.py client_secret.json
"""
import subprocess
import sys
import tomllib
from pathlib import Path

from google.auth.transport.requests import AuthorizedSession
from google_auth_oauthlib.flow import InstalledAppFlow

SECRETS = Path(__file__).parent / ".streamlit" / "secrets.toml"
ESCOPO = ["https://www.googleapis.com/auth/drive.file"]


def main(client_secret):
    texto = SECRETS.read_text(encoding="utf-8")
    atual = tomllib.loads(texto)
    if "google_oauth" in atual:
        print("Os anexos já estão configurados neste secrets.toml. Nada foi alterado.")
        return

    flow = InstalledAppFlow.from_client_secrets_file(client_secret, scopes=ESCOPO)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    pasta = AuthorizedSession(creds).post(
        "https://www.googleapis.com/drive/v3/files",
        json={"name": "Portal de Cotação — Anexos", "mimeType": "application/vnd.google-apps.folder"}).json()

    # chave solta precisa vir antes de qualquer [tabela] no TOML
    novo = (f'pasta_anexos_id = "{pasta["id"]}"\n' + texto.rstrip() + "\n\n[google_oauth]\n"
            f'client_id = "{creds.client_id}"\nclient_secret = "{creds.client_secret}"\n'
            f'refresh_token = "{creds.refresh_token}"\n')
    tomllib.loads(novo)  # confere que continua válido
    SECRETS.write_text(novo, encoding="utf-8")
    subprocess.run("clip", input=("\ufeff" + novo).encode("utf-16-le"), check=True)

    print("Pronto.")
    print(f"Pasta dos anexos: https://drive.google.com/drive/folders/{pasta['id']}")
    print("O secrets.toml completo foi copiado. No Streamlit Cloud: app → Settings → Secrets → apague tudo,")
    print("cole (Ctrl+V) e salve.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
