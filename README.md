# BestPicksForYou: robô de posts automáticos para Instagram e Facebook

Automação em Python que encontra ofertas da Amazon, monta um carrossel com imagens e legendas
e publica **3 vezes por dia** no Instagram e no Facebook, sem trabalho manual. Cada post também
atualiza a página de ofertas do site [bestpicksforyou.com/deals](https://bestpicksforyou.com/deals).

Projeto pessoal em produção, desenvolvido com apoio de IA (Claude Code e Lovable).

![Exemplo de carrossel gerado pelo robô](assets/carrossel-exemplo.jpg)

## O que ele faz

- **Busca ofertas** na API REST do [AmazonOfferCode](https://amazonoffercode.com/api): só ofertas ativas,
  com preço conferido, foto que abre de verdade e desconto mínimo; no máximo 2 por categoria e sem repetir produto por 30 dias.
- **Gera o carrossel** (1080×1350) com Pillow: capa, um slide por produto (preço de/por, % de desconto,
  cupom, data de término) e slide final, com um design diferente em cada horário do dia
  (fundo preto de manhã, creme à tarde e laranja à noite), sempre nas cores da marca.
- **Escreve as legendas** do Instagram e do Facebook, com divulgação de afiliado (Amazon Associates / FTC)
  e links com a tag de afiliado garantida.
- **Publica** no Instagram (carrossel) e na Página do Facebook por meio de um webhook da Make.
- **Blog automático:** cada post vira parte de uma página permanente do dia
  (`/blog/amazon-deals-december-21-2026`) e, em datas como Natal ou Black Friday, de uma página da
  ocasião (`/blog/christmas-deals-2026`). O calendário de ocasiões fica no `config.yaml`.
- **Atualiza o site:** gera um feed `ofertas.json` (GitHub Pages) que o site lê para mostrar a página
  `/deals` e os links curtos `bestpicksforyou.com/d/23`.
- **Evita erros:** modo teste que não publica nada, janela de horário (sem post de madrugada se um disparo
  atrasar), proteção contra post duplicado e log de uso da API.

## Arquitetura

```mermaid
flowchart LR
    C[cron-job.org<br/>10:07 · 14:07 · 19:07] -->|API do GitHub| A[GitHub Actions]
    A --> P[Python: escolhe ofertas,<br/>gera imagens e legendas]
    O[(API AmazonOfferCode)] --> P
    P --> G[GitHub Pages<br/>imagens + ofertas.json]
    P -->|webhook| M[Make]
    M --> I[Instagram<br/>carrossel]
    M --> F[Facebook<br/>post com fotos]
    G --> S[bestpicksforyou.com<br/>/deals e /d/N]
```

## Tecnologias

| Parte | Ferramentas |
|---|---|
| Robô | Python 3.12, Pillow, requests, PyYAML |
| Agendamento | cron-job.org → GitHub Actions (`workflow_dispatch`) |
| Publicação | Make (Instagram for Business e Facebook Pages) |
| Dados | API REST do AmazonOfferCode (JSON) |
| Site | GitHub Pages (imagens e feed) + site em React/TanStack feito no Lovable |
| Estado | `estado/ofertas.json` versionado no próprio repositório |

## Estrutura

```
config.yaml              horários, cores da marca, filtros, textos e links
src/aoc.py               busca de ofertas na API do AmazonOfferCode
src/ofertas.py           escolha das ofertas, numeração fixa (#23) e controle do que já foi postado
src/imagens.py           geração dos slides do carrossel
src/legendas.py          legendas do Instagram e do Facebook
src/blog.py              blog automático: páginas por dia e por ocasião (docs/blog/*.json)
src/site.py              feed ofertas.json, página da bio e links curtos (GitHub Pages)
src/meta.py              envio para a Make (e publicação direta pela Graph API, opcional)
src/main.py              orquestração: preparar → publicar
.github/workflows/       workflow do GitHub Actions
extras/site-deals/       páginas /deals e /d/N adicionadas ao site bestpicksforyou.com
docs/                    o que o GitHub Pages publica (gerado automaticamente)
estado/                  memória do robô
```

## Como rodar

Teste local (gera as imagens em `docs/posts/` sem publicar nada):

```bash
pip install -r requirements.txt
AOC_API_KEY=sua_chave MODO_TESTE=1 python -m src.main preparar
```

No GitHub, a aba **Actions → Postar ofertas do dia → Run workflow** roda com "Só gerar" marcado por padrão.

### Configuração usada em produção

- **Secrets do repositório:** `AOC_API_KEY` (API de ofertas) e `MAKE_WEBHOOK_URL` (cenário da Make).
  Opcionais: `ANTHROPIC_API_KEY` (frase de abertura das legendas) e `META_PAGE_TOKEN`, `IG_USER_ID`,
  `FB_PAGE_ID` (publicação direta pela Graph API, sem a Make).
- **GitHub Pages:** source = GitHub Actions; Actions com permissão de escrita.
- **cron-job.org:** POST em `https://api.github.com/repos/<usuário>/<repo>/actions/workflows/postar.yml/dispatches`
  com corpo `{"ref":"main","inputs":{"modo_teste":"false"}}`, cabeçalhos `Accept: application/vnd.github+json`
  e `Authorization: Bearer <token>` (token fine-grained só com *Actions: read and write* neste repositório).
- **Make:** Custom webhook → Instagram for Business "Create a carousel post" (`ig_files`, `legenda_instagram`)
  → Facebook Pages "Create a post with photos" (`fb_photos`, `legenda_facebook`).
  `scripts/ensinar_make.py` envia um exemplo para a Make reconhecer os campos.

Os ajustes do dia a dia (horários, desconto mínimo, ofertas por post, hashtags, cores, por quantos dias a
oferta fica no site) ficam no `config.yaml`.

## Aprendizados

- O agendamento nativo do GitHub Actions atrasava horas e pulava horários; trocar por um disparo externo
  (cron-job.org) deixou os posts pontuais.
- A verificação de desenvolvedor da Meta travou no SMS; usar a Make como ponte para publicar resolveu sem
  depender de um app próprio na Meta.
- Link na legenda do Instagram não é clicável, então cada oferta ganhou um número e um link curto no site.
