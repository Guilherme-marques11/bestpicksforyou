# Robô de posts da bestpicksforyou

Todo dia, no horário marcado, o GitHub Actions:

1. lê a planilha de ofertas;
2. pega as próximas ofertas ainda não postadas e dá um **número fixo** para cada uma (#1, #2…);
3. gera um **carrossel** (capa + 1 slide por produto + slide final);
4. escreve as legendas (a frase de abertura pode vir do Claude, mas preços e links são sempre do código);
5. atualiza o **site da bio** (`seusite/`) e os **links curtos** (`seusite/23` abre a oferta #23);
6. publica no **Instagram** (carrossel, com o link curto na legenda) e na **Página do Facebook** (fotos + link de afiliado direto e clicável).

```
ofertas.csv / Google Sheets ─► src/main.py preparar ─► docs/ (GitHub Pages)
                                                    └► src/main.py publicar ─► Instagram + Facebook
```

---

## Ofertas do AmazonOfferCode (padrão)

Com `fonte: "amazonoffercode"`, o robô faz 1 chamada por dia na API do amazonoffercode.com
(ordenada por maior desconto, só ofertas ativas e com preço conferido), escolhe as melhores,
no máximo 2 por categoria, e mostra cupom e data de término quando houver.
Secret necessário: `AOC_API_KEY`.

> No plano grátis da API, o link (`amazon_link`) vem com o ID de Associado do AmazonOfferCode.
> Nos planos pagos, vem com o ID salvo na sua chave (cadastre `downsview03-20`).

## Ofertas automáticas da Amazon (Creators API)

Com `fonte: "ambos"` no `config.yaml` (padrão), o robô busca sozinho na Amazon as ofertas com
maior desconto (mínimo 25%, nota 4+), alternando entre as categorias da lista `amazon.buscas`.
Preço, foto e link vêm direto da Amazon, já com a tag `downsview03-20`.

Configure uma vez, no GitHub: **Settings > Secrets and variables > Actions > New repository secret**
- `AMAZON_CLIENT_ID`: o *Credential ID* (Associates Central > Tools > Creators API)
- `AMAZON_CLIENT_SECRET`: o *Secret*

Se a versão da credencial não for 3.1, crie em **Variables** a variável `AMAZON_CREDENTIAL_VERSION` (ex.: `3.2`).

> A Amazon só libera a busca pela API para contas com pelo menos 10 vendas qualificadas nos últimos 30 dias.
> Se cair abaixo disso, o robô avisa no log e você pode usar a planilha enquanto isso.

## Publicar pela Make.com (sem conta de desenvolvedor da Meta)

Se a verificação de desenvolvedor da Meta não funcionar, o robô manda o post pronto para um
cenário da Make.com, que publica com o app dela. Basta criar o secret `MAKE_WEBHOOK_URL`
com o endereço do webhook do cenário (os secrets da Meta ficam sem preencher).

Cenário na Make: **Webhooks > Custom webhook** → **Router** com duas saídas:
- **Instagram for Business > Create a carousel post**: Files = `ig_files`, Caption = `legenda_instagram`
- **Facebook Pages > Create a post with photos**: Photos = `fb_photos`, Message = `legenda_facebook`

Para a Make aprender os campos: clique em *Redetermine data structure* no webhook e rode
`python scripts/ensinar_make.py URL_DO_WEBHOOK`.

## Sem a Meta configurada (modo manual)

Enquanto os secrets da Meta não existirem, o robô prepara tudo e deixa o post do dia em
**go.bestpicksforyou.com/hoje**: as imagens na ordem, mais as legendas com botão de copiar.

## Planilha (opcional)

Se quiser escolher uma oferta específica, coloque na planilha: ela entra **antes** das ofertas automáticas. Uma linha por oferta:

| coluna | exemplo | obrigatório |
|---|---|---|
| produto | JBL Tune 520BT Wireless Headphones | sim |
| preco_de | 49.95 | não (sem ele, não mostra desconto) |
| preco_por | 29.95 | sim |
| link | seu link de afiliado da Amazon (com a sua tag) | sim |
| imagem | endereço da foto do produto (botão direito na foto > "Copiar endereço da imagem") | recomendado |
| loja | Amazon | não |
| cupom | SAVE10 | não |
| aprovado | sim / não | só se `exigir_aprovacao: true` |

- O robô posta as ofertas **na ordem da planilha**, pulando as que já foram postadas nos últimos 30 dias.
- Para tirar uma oferta da fila, escreva `não` na coluna **aprovado**.
- Linhas que começam com `EXEMPLO` nunca são postadas de verdade.

---

## Configuração (uma vez só)

### 1. GitHub

1. Crie um repositório **público** (o GitHub Pages grátis exige isso; tokens e senhas ficam escondidos nos Secrets). Nome sugerido: `bestpicksforyou`.
2. Envie estes arquivos para ele.
3. **Settings > Pages > Build and deployment > Source: GitHub Actions**.
4. **Settings > Actions > General > Workflow permissions: Read and write permissions** e salve.

### 1b. Subdomínio go.bestpicksforyou.com

O site principal `bestpicksforyou.com` continua onde está. O robô usa só o subdomínio `go.`:

1. No painel onde o domínio está registrado, crie um registro DNS:
   **Tipo** CNAME, **Nome** `go`, **Valor** `guilherme-marques11.github.io`
2. No GitHub: **Settings > Pages > Custom domain** = `go.bestpicksforyou.com` > Save. Quando aparecer a opção, marque **Enforce HTTPS**.

O endereço `https://go.bestpicksforyou.com` é o link que vai na **bio do Instagram**. Ele já está no `config.yaml` (`site_url`).

### 2. Planilha no Google Sheets (opcional, mas mais prático)

1. Crie uma planilha com as colunas acima, na primeira linha (pode copiar do `ofertas.csv`).
2. **Arquivo > Compartilhar > Publicar na Web** > escolha a aba > formato **CSV** > Publicar > copie o link.
3. No GitHub: **Settings > Secrets and variables > Actions > New repository secret**
   - Nome: `OFERTAS_CSV_URL`, valor: o link copiado.

Sem esse secret, o robô usa o arquivo `ofertas.csv` do repositório.

### 3. Meta (Instagram + Facebook)

Antes:
- o Instagram precisa ser **conta profissional** (Criador de conteúdo ou Empresa);
- você precisa de uma **Página do Facebook**, ligada a esse Instagram (Configurações da Página > Contas vinculadas > Instagram).

Depois:

1. Entre em <https://developers.facebook.com>, clique em **Meus apps > Criar app** e escolha o tipo **Empresa / Business**.
2. Adicione os casos de uso/produtos de **Página** e de **Instagram (API com login do Facebook)**.
3. Abra o **Graph API Explorer** (menu Ferramentas), selecione o seu app e clique em **Gerar token** marcando as permissões:
   `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish`, `business_management`.
4. No seu computador, rode:
   ```bash
   pip install requests
   python scripts/gerar_token.py
   ```
   Ele pede o App ID, o App Secret (em Configurações do app > Básico) e o token do passo 3, e mostra os 3 valores.
5. Crie no GitHub os secrets **`META_PAGE_TOKEN`**, **`IG_USER_ID`** e **`FB_PAGE_ID`** com esses valores.

O token de Página gerado assim **não expira**. Ele só para de funcionar se você trocar a senha do Facebook, remover o app ou perder o acesso de admin da Página. Nesse caso, repita os passos 3 a 5.

Como você é administrador do app, ele funciona no modo de desenvolvimento, sem precisar de análise da Meta.

### 4. Claude (opcional: frase de abertura variada)

Crie uma chave em <https://console.anthropic.com> e salve como secret `ANTHROPIC_API_KEY`. Sem ela, o robô alterna entre frases prontas.

---

## Testar

1. Aba **Actions > Postar ofertas do dia > Run workflow**, com **"Só gerar"** marcado.
2. Confira as imagens em `docs/posts/...` e o site no endereço do GitHub Pages.
3. Quando estiver tudo certo, rode de novo **desmarcando** "Só gerar" para publicar de verdade.

Depois disso, ele roda sozinho todo dia às **7:07 PM de Nova York** (21:07 em Brasília). Para mudar o horário ou postar mais vezes, edite o `cron` em `.github/workflows/postar.yml` (o horário é em UTC, ou seja, Brasília + 3h).

Se algo falhar (por exemplo, o token caiu), o GitHub manda um e-mail avisando que o workflow falhou. Se uma rede falhar e a outra não, a que funcionou continua publicando.

---

## Personalizar

Tudo em `config.yaml`: nome, @, **cores da marca**, quantas ofertas por post, hashtags, frase de divulgação e se publica em cada rede.

**Regras da Amazon já atendidas:** a frase *"As an Amazon Associate I earn from qualifying purchases."* entra em todo post e no site, e o link curto mostra "Taking you to Amazon.com…" antes de abrir (a Amazon não permite encurtador que esconda que o destino é a Amazon).

Para testar no computador:

```bash
pip install -r requirements.txt
MODO_TESTE=1 python -m src.main preparar   # gera imagens em docs/posts/
```

## Estrutura

```
config.yaml              ajustes
ofertas.csv              planilha local (se não usar Google Sheets)
src/ofertas.py           leitura da planilha, numeração, fila
src/imagens.py           slides do carrossel
src/legendas.py          legendas Instagram/Facebook
src/site.py              página da bio + links curtos
src/meta.py              publicação via Graph API
scripts/gerar_token.py   ajuda a gerar o token da Meta
estado/                  memória do robô (o que já foi postado)
docs/                    site publicado no GitHub Pages (gerado automaticamente)
fonts/                   fonte Poppins (licença SIL OFL)
```
