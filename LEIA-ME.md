# Portal de Cotação — Parente Andrade

O fornecedor recebe um link exclusivo (`https://SEU-APP.streamlit.app/?t=<token>`). Pelo link ele:

- preenche os preços item a item;
- informa as condições comerciais (pagamento, prazo de entrega, validade, frete);
- anexa a proposta em PDF;
- salva um rascunho ou envia a proposta.

O comprador entra pelo endereço sem `?t=`, com senha, e tem três abas:

| Aba | O que faz |
|---|---|
| **Cotações** | Cria a cotação a partir do `*_itens_contrato.json` do estudo e altera o prazo ou o status. |
| **Fornecedores e links** | Gera o link de cada fornecedor, com o texto do convite pronto para copiar. |
| **Equalização** | Mostra o resumo por fornecedor, o mapa item a item com o menor preço em verde e a comparação com o preço médio e o preço-alvo do estudo. Tem download dos PDFs e exportação para Excel. |

## Rodar no PC (modo teste)

```powershell
cd $HOME\Documents\portal-cotacao
python -m streamlit run app.py --server.port 8512
```

Em `.streamlit/secrets.toml` com `modo = "local"`, os dados ficam na pasta `dados_local`.

## Colocar no ar (modo "sheets")

Faça esta configuração uma única vez.

### 1. Cliente OAuth no Google Cloud

O cliente OAuth serve para os PDFs irem para o seu Drive.

1. Abra o console do Google Cloud no mesmo projeto da conta de serviço dos painéis.
2. Em **APIs e serviços → Biblioteca**, ative a **Google Drive API** e a **Google Sheets API**.
3. Em **Tela de consentimento OAuth**, configure o tipo *Interno* se a conta for do Workspace da empresa; se não for, use *Externo*. Depois **publique em produção**. Se ficar em "Teste", a autorização expira em 7 dias.
4. Em **Credenciais → Criar credenciais → ID do cliente OAuth**, escolha o tipo **App para computador**.
5. Baixe o JSON e salve na pasta do portal como `client_secret.json`. O `.gitignore` já ignora esse arquivo.

### 2. Autorizar e criar a planilha e a pasta

```powershell
pip install google-auth-oauthlib
```

```powershell
python autorizar_google.py client_secret.json
```

O navegador abre. Entre com a sua conta e autorize o acesso. O script então:

- cria no seu Drive a planilha **Portal de Cotação — Base** e a pasta **Portal de Cotação — PDFs**;
- compartilha a planilha com a conta de serviço;
- regrava `.streamlit/secrets.toml` em modo `sheets`.

### 3. Publicar no Streamlit Cloud

1. Suba a pasta para um repositório **privado** no GitHub. O `.gitignore` já impede o envio dos segredos e dos dados de teste.
2. Em share.streamlit.io, clique em **New app** e informe o repositório, a branch e `app.py`.
3. Em **Settings → Secrets**, cole o conteúdo de `.streamlit/secrets.toml`.
4. Troque `app_url` pela URL definitiva do app, por exemplo `https://cotacao-pa.streamlit.app`. Os links dos fornecedores são montados a partir dela.
5. Troque `admin_senha`, se quiser.

### 4. Primeira cotação (STIHL)

1. Gere os itens a partir do estudo: `python $HOME\Documents\estudos-contrato\estudo.py stihl`. O comando grava `saida\stihl_itens_contrato.json`, com os 49 itens de preço fixo.
2. Na aba **Cotações → Nova cotação**, envie esse JSON e defina o título, o prazo e as instruções.
3. Na aba **Fornecedores e links**, cadastre cada fornecedor e copie o link e o texto do convite para o e-mail.

## Estrutura da planilha

| Aba | Conteúdo |
|---|---|
| Cotacoes | Uma linha por cotação: id, linha, título, prazo, status, instruções. |
| Itens | Itens de cada cotação, com qtd 12 meses, teto, preço médio, preço-alvo e curva. |
| Fornecedores | Token do link, nome, contato e status (Convidado / Em preenchimento / Enviada). |
| Precos | Preço unitário, marca e observação, uma linha por item e fornecedor. |
| Propostas | Condições comerciais e ids dos PDFs no Drive. |

As abas são criadas automaticamente no primeiro uso. Não renomeie as colunas.

## Arquivos

| Arquivo | Função |
|---|---|
| `app.py` | Roteia para a tela do fornecedor (`?t=`) ou para a do comprador. |
| `fornecedor.py` | Tela do fornecedor. |
| `admin.py` | Telas do comprador e equalização. |
| `dados.py` | Leitura e gravação (Google Sheets ou JSON local). |
| `arquivos.py` | PDFs (Drive via OAuth ou pasta local). |
| `autorizar_google.py` | Configuração única do modo `sheets`. |
