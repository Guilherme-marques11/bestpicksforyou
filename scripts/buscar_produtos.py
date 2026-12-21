"""Procura produtos na API do AmazonOfferCode por palavra-chave (para montar páginas do site).

Uso (no GitHub Actions, com o secret AOC_API_KEY):
    python scripts/buscar_produtos.py "apple watch se 3" "galaxy watch8"
Mostra ASIN, título, marca, imagem e preço de cada resultado, sem guardar nada.
"""
import json
import os
import sys

import requests

URL = "https://fjqzknavlxawemmqmxvc.supabase.co/functions/v1/promo-api"


def buscar(termo: str) -> list[dict]:
    params = {"token": os.environ["AOC_API_KEY"], "marketplace": "us", "active": "false", "limit": 15}
    if termo.lower().startswith("asin:"):
        params["asin"] = termo[5:].strip()
    else:
        params["keyword"] = termo
    r = requests.get(URL, params=params, timeout=60)
    r.raise_for_status()
    dados = r.json()
    if isinstance(dados, dict):
        print("  [resposta]", {k: (len(v) if isinstance(v, list) else v) for k, v in dados.items() if k != "meta"},
              (dados.get("meta") or {}).get("usage"))
    return dados.get("data") or dados.get("deals") or dados.get("results") or []


for termo in sys.argv[1:]:
    print(f"\n===== {termo} =====")
    vistos = set()
    for it in buscar(termo):
        import re
        m = re.search(r"/dp/([A-Z0-9]{10})", it.get("amazon_link") or "")
        asin = it.get("asin") or it.get("product_asin") or (m.group(1) if m else None)
        if not asin or asin in vistos:
            continue
        vistos.add(asin)
        print(json.dumps({
            "asin": asin, "titulo": (it.get("product_title") or it.get("title") or "")[:140],
            "campos": sorted(it.keys())[:40],
            "marca": it.get("brand"), "imagem": it.get("image_url"),
            "preco": it.get("price") or it.get("product_price"), "rating": it.get("rating"),
            "reviews": it.get("review_count") or it.get("reviews"),
            "categoria": it.get("category"),
            **({"features": it.get("features"), "descricao": (it.get("description") or "")[:1500],
                "imagens": it.get("images"), "titulo_completo": it.get("title")}
               if termo.lower().startswith("asin:") else {}),
        }, ensure_ascii=False))
