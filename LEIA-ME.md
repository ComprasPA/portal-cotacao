# Portal de Cotação — Parente Andrade

Há um link por tipo de material: STIHL, Limpeza e EPI. Você manda o mesmo link para todos os fornecedores daquele tipo.

**Na página, o fornecedor:**
- informa os dados da empresa, todos obrigatórios: razão social, CNPJ (o dígito verificador é conferido), UF de faturamento, **regime tributário**, contato, e-mail e telefone;
- informa, para cada item que fornece, o **preço com impostos** (valor da nota) e o **preço sem CBS e IBS**. Os dois são obrigatórios no item cotado, e o preço sem CBS/IBS não pode ser maior que o preço com impostos;
- informa as condições comerciais: pagamento, prazo de entrega, validade e frete.

Cada envio vira **uma aba na planilha**, com nome como `STIHL - RAZÃO SOCIAL`, e uma linha no índice **RESPOSTAS**. Se o mesmo CNPJ enviar de novo para o mesmo tipo, a aba dele é substituída e nenhuma aba nova é criada.

A área do comprador é o endereço sem `?c=`, com senha. Tem três abas:
- **Links:** os links por tipo e o texto do convite.
- **Respostas:** quem respondeu, com link para a aba de cada um.
- **Equalização:** compara por preço sem CBS/IBS ou com impostos e exporta para Excel.
- **Cotado x Comprado:** compara o menor preço cotado de cada item, com impostos, com o histórico de pedidos do SGC (aba Pedidos do FOLLOW UP). Mostra o último preço pago e o preço médio, o menor e o maior pago, a variação e a diferença no período. Exporta para Excel. O histórico fica em cache por 1 hora.

## Planilha base

A planilha **BASE DADOS NOVOS CONTRATOS** tem o id `1bbhnKoqaUUVQJyWxsU3YQuK-vR3DCokk-vyD3CcqVKw` e está compartilhada como Editor com a conta de serviço `portal-suprimentos@storied-key-318421.iam.gserviceaccount.com`.

| Aba | Conteúdo | Pode editar à mão? |
|---|---|---|
| TIPOS | Código do link, tipo, título, período, **status** (Aberta/Encerrada), **prazo** (dd/mm/aaaa) e **instruções** | Sim: status, prazo e instruções |
| ITENS | Itens de cada tipo: quantidade jan–jun, média/mês, preço médio histórico, preço-alvo e curva | Sim, com cuidado: não renomeie colunas |
| RESPOSTAS | Uma linha por fornecedor e tipo, preenchida pelo portal | Não |
| `TIPO - FORNECEDOR` | Proposta do fornecedor: cabeçalho até a linha 15 e itens a partir da linha 17 | Não |

Para recarregar os itens a partir do estudo, use os comandos abaixo. O código dos links e o status, prazo e instruções de cada tipo são mantidos.

```powershell
python $HOME\Documents\estudos-contrato\estudo.py stihl limpeza epi
```

```powershell
python carregar_base.py
```

## Rodar no PC

```powershell
python -m streamlit run app.py --server.port 8512
```

## Publicar no Streamlit Cloud

1. Em share.streamlit.io, clique em **New app** e informe o repositório `ComprasPA/portal-cotacao`, a branch `main` e o arquivo `app.py`.
2. Em **Settings → Secrets**, cole o conteúdo de `.streamlit/secrets.toml` (admin_senha, app_url, planilha_id e [gcp_service_account]).
3. Troque `app_url` pelo endereço definitivo do app. Os links mostrados na aba Links são montados a partir dele.

## Anexos dos fornecedores (Google Drive via Apps Script)

Os anexos passam por um Apps Script da sua conta Google, o **Portal de Cotação — Anexos** (o código está em `apps_script/anexos.gs`). O script salva cada arquivo na pasta **Portal de Cotação — Anexos** do seu Drive e roda em seu nome, sem autorização que vença.

O campo "4. Anexos" só aparece na página quando os Secrets têm `anexos_url` (a URL do app da web) e `anexos_token` (o token que `configurar()` mostra no registro de execução).

Para refazer a configuração:

1. Em script.google.com, abra o projeto e rode `configurar` uma vez. Isso gera o token e a pasta.
2. Vá em **Implantar → Nova implantação → App da Web**, com "Executar como: eu" e acesso "Qualquer pessoa".
3. Coloque a URL e o token nos Secrets.

Se trocar o código do script, faça **Implantar → Gerenciar implantações → editar → Nova versão**. Assim a URL continua a mesma.

Como os anexos ficam guardados:

- Os arquivos vão com o nome `RAZÃO SOCIAL - TIPO - arquivo original`.
- O link de cada anexo fica na linha 16 da aba do fornecedor e na coluna `anexos` de RESPOSTAS.
- Se o fornecedor reenviar a proposta sem anexar nada, os anexos anteriores continuam valendo.
- Limites: até 5 arquivos de 10 MB cada (PDF, Excel, CSV, Word, JPG ou PNG).

## Convites aos fornecedores

Os convites rodam no PC, pelo Outlook clássico, que precisa estar aberto.

```powershell
python convites.py listar
```

Mostra quem seria convidado em cada família. Não grava nada.

```powershell
python convites.py rascunhos
```

Grava a aba CONVITES e cria um rascunho por família, com os fornecedores em Cco. Nada é enviado.

```powershell
python convites.py sincronizar
```

Rode depois de enviar os e-mails. Confere em Itens Enviados e marca quem recebeu.

- **Quem é convidado:** fornecedores que já atenderam a família em pedidos desde out/2025.
- **E-mail usado:** o da aba CadastroFornecedores. Um e-mail que voltou com erro no levantamento de regime fica de fora.
- **Exclusão fixa:** a Casa das Correias (LJ GUERRA E CIA LTDA) nunca é convidada.
- **Na área do comprador:** a aba **Convidados** mostra, por família, quem foi convidado, quem recebeu o e-mail e quem respondeu. A resposta é identificada pela raiz do CNPJ, então inclui filiais.
