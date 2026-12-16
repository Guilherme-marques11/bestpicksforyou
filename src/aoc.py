"""Busca ofertas na API do AmazonOfferCode (amazonoffercode.com/api).

Precisa do secret AOC_API_KEY. Uma chamada por dia (o plano grátis dá 100 por mês).
Só usa ofertas com preço conferido pela Amazon nas últimas 72h (price != null).
"""
from __future__ import annotations

import os
import re

import requests

from .comum import desconto_pct, ler_preco

API = "https://fjqzknavlxawemmqmxvc.supabase.co/functions/v1/promo-api"


class ErroAOC(RuntimeError):
    pass


def disponivel() -> bool:
    return bool(os.environ.get("AOC_API_KEY"))


def titulo_curto(t: str, limite: int = 70) -> str:
    t = re.split(r"\s[-–|]\s|, (?=[A-Z0-9])|\(|\[", t)[0].strip(" ,-")
    if len(t) > limite:
        t = t[:limite].rsplit(" ", 1)[0] + "…"
    return t


def para_oferta(it: dict, tag: str = "") -> dict | None:
    por = ler_preco(it.get("price"))
    de = ler_preco(it.get("original_price"))
    link = it.get("amazon_link") or ""
    if link and tag and (it.get("marketplace") or "us") == "us":
        # o AmazonOfferCode é seu: garante a sua tag em todo link (também nos de /promocode/)
        from .ofertas import com_tag_amazon
        link = com_tag_amazon(link, tag)
    titulo = it.get("title") or ""
    if not (por and link and titulo) or not it.get("is_active", True):
        return None
    if not it.get("image_url"):
        return None  # sem foto o slide fica feio
    pct = desconto_pct(de, por)
    if pct is None:
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", it.get("discount_text") or "")
        pct = round(float(m.group(1))) if m else None
    if not pct:
        return None
    return {
        "produto": titulo_curto(titulo),
        "preco_de": de if de and de > por else None,
        "preco_por": por,
        "desconto": int(pct),
        "link": link,
        "imagem": it.get("image_url") or "",
        "loja": "Amazon",
        "cupom": it.get("coupon_code") or "",
        "asin": it.get("asin") or "",
        "categoria": it.get("category") or "",
        "termina_em": it.get("end_date"),
        "so_prime": bool(it.get("prime_only")),
    }


def buscar_ofertas(cfg: dict, ja_usados: set[str]) -> list[dict]:
    ac = cfg.get("amazonoffercode", {})
    params = {
        "token": os.environ["AOC_API_KEY"],
        "marketplace": ac.get("marketplace", "us"),
        "active": "true",
        "sort": "discount",
        "limit": 100,
    }
    if ac.get("categoria"):
        params["category"] = ac["categoria"]
    r = requests.get(API, params=params, timeout=40)
    if r.status_code == 429:
        raise ErroAOC("limite mensal da API do AmazonOfferCode atingido")
    if r.status_code >= 400:
        raise ErroAOC(f"API do AmazonOfferCode respondeu {r.status_code}: {r.text[:200]}")
    dados = r.json()
    uso = (dados.get("meta") or {}).get("usage")
    if uso:
        print(f"AmazonOfferCode: uso da API {uso.get('used')}/{uso.get('limit')} no mês")

    minimo = int(ac.get("desconto_minimo", 20))
    bloqueadas = [b.lower() for b in ac.get("excluir", [])]
    por_categoria: dict[str, int] = {}
    nomes: set[str] = set()
    saida = []
    for it in dados.get("data") or []:
        texto = " ".join(str(it.get(k) or "") for k in ("title", "description", "category", "brand")).lower()
        if any(b in texto for b in bloqueadas):
            continue
        o = para_oferta(it, cfg["ofertas"].get("amazon_tag", ""))
        if not o or o["desconto"] < minimo:
            continue
        if o["asin"] in ja_usados or o["link"] in ja_usados or o["produto"].lower() in nomes:
            continue
        cat = o["categoria"] or "outros"
        if por_categoria.get(cat, 0) >= int(ac.get("max_por_categoria", 2)):
            continue  # post variado: no máximo 2 da mesma categoria
        por_categoria[cat] = por_categoria.get(cat, 0) + 1
        print(f"  candidata: {o['produto'][:40]} | cat={it.get('category')} | marca={it.get('brand')} | "
              f"desc={(it.get('description') or '')[:50]} | features={len(it.get('features') or [])}")
        nomes.add(o["produto"].lower())
        saida.append(o)
    print(f"AmazonOfferCode: {len(dados.get('data') or [])} ofertas recebidas, {len(saida)} aproveitáveis")
    return saida
