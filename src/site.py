"""Gera o site estático (GitHub Pages): página da bio + links curtos /<número>."""
from __future__ import annotations

import html
import os
import json
import shutil
from datetime import datetime, timedelta
from urllib.parse import urlparse

from .comum import DOCS, agora, moeda
from .imagens import caber, carregar_imagem_produto

# Página intermediária curta que deixa claro para onde a pessoa vai
# (a Amazon exige que link encurtado não esconda que o destino é a Amazon).
REDIRECT = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="1; url={url}">
<title>Deal #{n} on {destino} - {marca}</title>
<script>setTimeout(function(){{location.replace({url_js});}}, 800);</script>
<style>body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
background:{fundo};color:#fff;font-family:system-ui,sans-serif;text-align:center;padding:24px}}
a{{color:{dest};font-weight:700}}</style>
</head><body><div>
<p style="font-size:20px;margin:0 0 8px">Deal #{n}</p>
<p style="margin:0 0 16px">Taking you to <b>{destino}</b>…</p>
<a href="{url}" rel="sponsored nofollow">Tap here if nothing happens</a>
</div></body></html>
"""


def _destino(o: dict) -> str:
    host = urlparse(o["link"]).netloc.lower()
    if "amazon." in host or "amzn." in host:
        return "Amazon.com"
    return o.get("loja") or host.removeprefix("www.")


def _miniatura(o: dict) -> str | None:
    """Salva uma miniatura do produto em docs/produtos/<n>.jpg e devolve o caminho relativo."""
    destino = DOCS / "produtos" / f"{o['numero']}.jpg"
    if not destino.exists() or o.get("_nova"):
        img = carregar_imagem_produto(o.get("imagem", ""))
        if img is None:
            return f"produtos/{o['numero']}.jpg" if destino.exists() else None
        destino.parent.mkdir(parents=True, exist_ok=True)
        caber(img, 480, 480).save(destino, "JPEG", quality=85)
    return f"produtos/{o['numero']}.jpg"


def _card(o: dict, novas: set[int]) -> str:
    e = html.escape
    mini = _miniatura({**o, "_nova": o["numero"] in novas})
    foto = f'<img src="{mini}" alt="" loading="lazy">' if mini else '<div class="semfoto">no photo</div>'
    de = ""
    if o.get("preco_de") and o["preco_de"] > o["preco_por"]:
        de = f'<s>{e(moeda(o["preco_de"]))}</s>'
    selo = f'<span class="selo">-{o["desconto"]}%</span>' if o.get("desconto") else ""
    cupom = f'<div class="cupom">Code: <b>{e(o["cupom"])}</b></div>' if o.get("cupom") else ""
    loja = f'<div class="loja">{e(o["loja"])}</div>' if o.get("loja") else ""
    return f"""
<article class="oferta" id="o{o['numero']}" data-n="{o['numero']}">
  <div class="foto">{foto}<span class="num">#{o['numero']}</span>{selo}</div>
  <div class="info">
    {loja}<h2>{e(o['produto'])}</h2>
    <div class="precos">{de}<strong>{e(moeda(o['preco_por']))}</strong></div>
    {cupom}
    <a class="botao" href="{e(o['link'])}" target="_blank" rel="sponsored nofollow noopener">View deal</a>
  </div>
</article>"""


def gerar_site(cfg: dict, estado: dict, numeros_novos: list[int]) -> None:
    DOCS.mkdir(exist_ok=True)
    (DOCS / ".nojekyll").write_text("")
    m = cfg["marca"]

    # domínio próprio -> arquivo CNAME do GitHub Pages
    host = urlparse(cfg["site_url"]).netloc
    cname = DOCS / "CNAME"
    if host and not host.endswith("github.io"):
        cname.write_text(host + "\n")
    elif cname.exists():
        cname.unlink()

    # links curtos: um para cada oferta que já existiu
    for o in estado["ofertas"].values():
        pasta = DOCS / str(o["numero"])
        pasta.mkdir(exist_ok=True)
        (pasta / "index.html").write_text(REDIRECT.format(
            url=html.escape(o["link"]), url_js=json.dumps(o["link"]),
            n=o["numero"], marca=html.escape(m["nome"]), destino=html.escape(_destino(o)),
            fundo=m["cor_fundo"], dest=m["cor_destaque"]), encoding="utf-8")

    # vitrine: ofertas recentes, mais novas primeiro
    corte = agora() - timedelta(days=int(cfg["site"]["dias_na_vitrine"]))
    teste = os.environ.get("MODO_TESTE") == "1"
    recentes = [o for o in estado["ofertas"].values()
                if datetime.fromisoformat(o.get("postado_em") or o["preparado_em"]) >= corte
                and not (teste and not o.get("postado_em"))]  # no teste, site só com o que já foi postado
    recentes.sort(key=lambda o: o["numero"])  # dentro do mesmo post: #1, #2, #3…
    recentes.sort(key=lambda o: (o.get("postado_em") or o["preparado_em"])[:16], reverse=True)
    cards = "".join(_card(o, set(numeros_novos)) for o in recentes) or "<p>No deals right now. Check back soon!</p>"

    # feed para o site bestpicksforyou.com (Lovable) mostrar as ofertas em /deals e /d/<n>
    feed = {
        "atualizado_em": agora().isoformat(),
        "ofertas": [{
            "numero": o["numero"],
            "produto": o["produto"],
            "preco_de": o.get("preco_de"),
            "preco_por": o["preco_por"],
            "desconto": o.get("desconto"),
            "cupom": o.get("cupom") or None,
            "termina_em": o.get("termina_em"),
            "loja": o.get("loja") or "Amazon",
            "imagem": o.get("imagem") if str(o.get("imagem", "")).startswith("http") else None,
            "link": o["link"],
            "postado_em": o.get("postado_em") or o["preparado_em"],
        } for o in recentes],
        # todos os números que já existiram, para /d/<n> funcionar mesmo depois que sair da vitrine
        "links": {str(o["numero"]): o["link"] for o in estado["ofertas"].values()
                  if not (teste and not o.get("postado_em"))},
    }
    (DOCS / "ofertas.json").write_text(json.dumps(feed, ensure_ascii=False, indent=1), encoding="utf-8")

    pagina = PAGINA.format(
        nome=html.escape(m["nome"]), arroba=html.escape(m["arroba"]),
        fundo=m["cor_fundo"], dest=m["cor_destaque"], texto=m["cor_texto"], suave=m["cor_texto_suave"],
        cards=cards, atualizado=agora().strftime("%b %d, %Y at %I:%M %p ET"),
    )
    (DOCS / "index.html").write_text(pagina, encoding="utf-8")


def limpar_imagens_antigas(cfg: dict) -> None:
    pasta = DOCS / "posts"
    if not pasta.exists():
        return
    limite = (agora() - timedelta(days=int(cfg["site"]["apagar_imagens_apos_dias"]))).strftime("%Y-%m-%d")
    for p in pasta.iterdir():
        if p.is_dir() and p.name[:10] < limite:
            shutil.rmtree(p)


PAGINA = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="robots" content="noindex, follow">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{nome} - today's deals</title>
<meta name="description" content="Hand-picked deals by {arroba}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;700&display=swap" rel="stylesheet">
<style>
:root{{--fundo:{fundo};--dest:{dest};--texto:{texto};--suave:{suave}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--fundo);color:var(--texto);font-family:Poppins,system-ui,sans-serif}}
header{{padding:28px 18px 12px;max-width:640px;margin:auto}}
.marca{{color:var(--dest);font-weight:700;letter-spacing:.06em;font-size:14px}}
h1{{margin:6px 0 4px;font-size:30px;line-height:1.1}}
.sub{{color:var(--suave);font-size:14px;margin:0}}
.busca{{display:flex;gap:8px;margin-top:16px}}
.busca input{{flex:1;padding:14px 16px;border-radius:14px;border:0;font:inherit;font-size:16px}}
main{{max-width:640px;margin:auto;padding:8px 18px 40px;display:grid;gap:14px}}
.oferta{{display:flex;gap:14px;background:rgba(255,255,255,.06);border-radius:20px;padding:12px;scroll-margin-top:12px}}
.oferta.alvo{{outline:3px solid var(--dest)}}
.foto{{position:relative;flex:0 0 120px;height:120px;background:#fff;border-radius:14px;display:flex;align-items:center;justify-content:center;overflow:visible}}
.foto img{{max-width:100%;max-height:100%;border-radius:14px}}
.semfoto{{color:#999;font-size:12px}}
.num{{position:absolute;top:-8px;left:-8px;background:var(--dest);color:var(--fundo);font-weight:700;border-radius:999px;padding:2px 10px;font-size:15px}}
.selo{{position:absolute;bottom:-8px;right:-8px;background:var(--texto);color:var(--fundo);font-weight:700;border-radius:999px;padding:2px 8px;font-size:13px}}
.info{{flex:1;min-width:0;display:flex;flex-direction:column;gap:4px}}
.loja{{color:var(--suave);font-size:12px}}
h2{{font-size:15px;margin:0;font-weight:500;line-height:1.3}}
.precos s{{color:var(--suave);font-size:13px;margin-right:6px}}
.precos strong{{color:var(--dest);font-size:20px}}
.cupom{{font-size:13px}}
.botao{{margin-top:auto;align-self:flex-start;background:var(--dest);color:var(--fundo);font-weight:700;text-decoration:none;padding:9px 18px;border-radius:999px;font-size:14px}}
footer{{color:var(--suave);font-size:12px;text-align:center;padding:0 18px 32px;max-width:640px;margin:auto}}
</style></head>
<body>
<header>
  <div class="marca">{nome}</div>
  <h1>Today's deals</h1>
  <p class="sub">Saw it in a post? Type the deal number:</p>
  <form class="busca" onsubmit="ir(event)"><input id="n" type="number" inputmode="numeric" placeholder="e.g. 23" aria-label="Deal number"></form>
</header>
<main>{cards}</main>
<footer>
  Updated {atualizado}. Prices and availability may change at any time.<br>
  As an Amazon Associate I earn from qualifying purchases. {arroba}
</footer>
<script>
function ir(e){{e.preventDefault();const n=document.getElementById('n').value.trim();
 const el=document.getElementById('o'+n);
 if(el){{document.querySelectorAll('.alvo').forEach(x=>x.classList.remove('alvo'));el.classList.add('alvo');el.scrollIntoView({{behavior:'smooth'}});}}
 else if(n){{location.href=n+'/';}}}}
</script>
</body></html>
"""


def gerar_pagina_hoje(cfg: dict, pendente: dict) -> None:
    """Página privada (não listada) com o post do dia pronto para postar à mão:
    go.bestpicksforyou.com/hoje"""
    m = cfg["marca"]
    imgs = "".join(
        f'<a href="../{html.escape(a.removeprefix("docs/"))}" download><img src="../{html.escape(a.removeprefix("docs/"))}" alt="slide {i}"></a>'
        for i, a in enumerate(pendente["arquivos"], 1))
    pagina = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Post de hoje</title>
<style>body{{margin:0;background:{m['cor_fundo']};color:#fff;font-family:system-ui,sans-serif;padding:16px;max-width:640px;margin:auto}}
h1{{font-size:22px}} h2{{font-size:16px;margin:24px 0 8px;color:{m['cor_destaque']}}}
.imgs{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}} .imgs img{{width:100%;border-radius:8px}}
textarea{{width:100%;height:220px;border-radius:10px;padding:10px;font:14px system-ui;box-sizing:border-box}}
button{{background:{m['cor_destaque']};color:#000;border:0;border-radius:999px;padding:10px 18px;font-weight:700;margin-top:8px}}
p{{color:#aaa;font-size:13px}}</style></head><body>
<h1>Post de hoje ({len(pendente['arquivos'])} imagens)</h1>
<p>Toque e segure cada imagem para salvar, na ordem. Depois copie a legenda.</p>
<div class="imgs">{imgs}</div>
<h2>Legenda Instagram</h2><textarea id="ig">{html.escape(pendente['legenda_instagram'])}</textarea>
<button onclick="cp('ig',this)">Copiar legenda do Instagram</button>
<h2>Legenda Facebook</h2><textarea id="fb">{html.escape(pendente['legenda_facebook'])}</textarea>
<button onclick="cp('fb',this)">Copiar legenda do Facebook</button>
<script>function cp(id,b){{navigator.clipboard.writeText(document.getElementById(id).value).then(()=>{{b.textContent='Copiado!'}})}}</script>
</body></html>"""
    pasta = DOCS / "hoje"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "index.html").write_text(pagina, encoding="utf-8")
