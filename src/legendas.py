"""Legendas do Instagram e do Facebook.

Os preços, números e links são sempre escritos pelo código (nunca pela IA),
para não sair informação errada. O Claude só escreve a frase de abertura.
"""
from __future__ import annotations

import os

import requests

from .comum import base_oferta, link_vitrine, moeda

GANCHOS_PADRAO = [
    "Today's best deals, hand-picked so you don't overpay 👇",
    "Deals worth grabbing today 🔥",
    "Before you buy, check if it's on sale here 👀",
    "Our top picks for today, already filtered for you ✅",
    "Your wallet will thank you: today's best finds 💸",
]


def gancho(cfg: dict, ofertas: list[dict], dia_do_ano: int) -> str:
    if os.environ.get("ABERTURA_LEGENDA", "").strip():  # frase de abertura escolhida no disparo manual
        return os.environ["ABERTURA_LEGENDA"].strip()
    chave = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if cfg["legenda"].get("usar_claude") and chave:
        try:
            produtos = "; ".join(o["produto"] for o in ofertas)
            prompt = (
                f"You write Instagram captions for {cfg['marca']['arroba']}, a US deals page.\n"
                f"Products in today's post: {produtos}.\n"
                "Write ONE opening line in American English, max 110 characters and max 2 emojis, "
                "that makes people want to swipe through the carousel. "
                "Do not mention prices, percentages or deadlines, and make no claims you can't guarantee. "
                "Reply with the line only."
            )
            r = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": chave,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": cfg["legenda"]["modelo"],
                    "max_tokens": 120,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=40,
            )
            r.raise_for_status()
            texto = r.json()["content"][0]["text"].strip().strip('"')
            if 10 < len(texto) <= 160:
                return texto
        except Exception as e:
            print(f"[aviso] Claude indisponível, usando frase padrão: {e}")
    return GANCHOS_PADRAO[dia_do_ano % len(GANCHOS_PADRAO)]


def _chamada(cfg: dict, curto: bool) -> list[str]:
    texto = cfg["legenda"].get("chamada_extra", "")
    link = cfg["legenda"].get("chamada_extra_link", "")
    if not texto:
        return []
    if curto:  # no Instagram o link não é clicável: endereço curto, fácil de digitar
        link = link.replace("https://", "").replace("http://", "")
    return [f"💡 {texto} 👉 {link}", ""]


def _linha_preco(o: dict) -> str:
    if o.get("preco_de") and o["preco_de"] > o["preco_por"]:
        txt = f"was {moeda(o['preco_de'])}, now {moeda(o['preco_por'])}"
        if o.get("desconto"):
            txt += f" (-{o['desconto']}%)"
    else:
        txt = f"now {moeda(o['preco_por'])}"
    if o.get("cupom"):
        txt += f" | code {o['cupom']}"
    return txt


def legenda_instagram(cfg: dict, ofertas: list[dict], abertura: str) -> str:
    site = base_oferta(cfg)
    partes = [abertura, ""]
    for o in ofertas:
        partes.append(f"#{o['numero']} {o['produto']}")
        partes.append(f"💰 {_linha_preco(o)}")
        loja = f" ({o['loja']} link)" if o.get("loja") else ""
        partes.append(f"🔗 {site}/{o['numero']}{loja}")
        partes.append("")
    partes += [
        "👉 All links are in our bio: tap it and pick the deal number.",
        "📌 Save this post and share it with someone who needs it!",
        "",
        *_chamada(cfg, curto=True),
        "Prices and availability may change at any time.",
        cfg["legenda"]["aviso_publi"],
        "",
        " ".join(cfg["legenda"]["hashtags"]),
    ]
    return "\n".join(partes)[:2200]


def legenda_facebook(cfg: dict, ofertas: list[dict], abertura: str) -> str:
    partes = [abertura, ""]
    for o in ofertas:
        partes.append(f"#{o['numero']} {o['produto']}")
        partes.append(f"💰 {_linha_preco(o)}")
        partes.append(f"🛒 {o['link']}")
        partes.append("")
    partes += [
        f"All deals: {link_vitrine(cfg)}",
        *_chamada(cfg, curto=False),
        "Prices and availability may change at any time.",
        cfg["legenda"]["aviso_publi"],
    ]
    return "\n".join(partes)
