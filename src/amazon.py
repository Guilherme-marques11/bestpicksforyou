"""Busca ofertas automaticamente pela Amazon Creators API.

Precisa dos secrets AMAZON_CLIENT_ID e AMAZON_CLIENT_SECRET (Associates Central >
Tools > Creators API). Funciona com credenciais da versão 3.x (NA = 3.1).
Preço, desconto, foto e link vêm da própria Amazon, e o link já sai com a sua tag.
"""
from __future__ import annotations

import os
import re
import time

import requests

from .comum import desconto_pct

API = "https://creatorsapi.amazon/catalog/v1"
TOKEN_POR_VERSAO = {
    "3.1": "https://api.amazon.com/auth/o2/token",
    "3.2": "https://api.amazon.co.uk/auth/o2/token",
    "3.3": "https://api.amazon.co.jp/auth/o2/token",
}
RECURSOS = [
    "itemInfo.title",
    "itemInfo.byLineInfo",
    "images.primary.large",
    "offersV2.listings.price",
    "offersV2.listings.availability",
    "offersV2.listings.dealDetails",
    "offersV2.listings.isBuyBoxWinner",
]


class ErroAmazon(RuntimeError):
    pass


def disponivel() -> bool:
    return bool(os.environ.get("AMAZON_CLIENT_ID") and os.environ.get("AMAZON_CLIENT_SECRET"))


class CreatorsAPI:
    def __init__(self, tag: str, marketplace: str):
        self.tag = tag
        self.marketplace = marketplace
        versao = os.environ.get("AMAZON_CREDENTIAL_VERSION", "3.1").strip()
        if versao not in TOKEN_POR_VERSAO:
            raise ErroAmazon(
                f"Credencial versão {versao} não suportada. Gere uma credencial nova "
                "(versão 3.x) em Associates Central > Tools > Creators API.")
        r = requests.post(TOKEN_POR_VERSAO[versao], timeout=30, json={
            "grant_type": "client_credentials",
            "client_id": os.environ["AMAZON_CLIENT_ID"],
            "client_secret": os.environ["AMAZON_CLIENT_SECRET"],
            "scope": "creatorsapi::default",
        })
        if r.status_code >= 400:
            raise ErroAmazon(f"login na Creators API falhou ({r.status_code}): {r.text[:300]}")
        self.token = r.json()["access_token"]
        self._ultima = 0.0

    def buscar(self, **params) -> list[dict]:
        espera = 1.1 - (time.time() - self._ultima)  # limite de 1 chamada por segundo
        if espera > 0:
            time.sleep(espera)
        corpo = {"partnerTag": self.tag, "marketplace": self.marketplace, "resources": RECURSOS, **params}
        r = requests.post(f"{API}/searchItems", json=corpo, timeout=40, headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "x-marketplace": self.marketplace,
        })
        self._ultima = time.time()
        if r.status_code >= 400:
            raise ErroAmazon(f"searchItems falhou ({r.status_code}): {r.text[:300]}")
        return (r.json().get("searchResult") or {}).get("items") or []

    def itens(self, asins: list[str]) -> list[dict]:
        """getItems: dados de ASINs escolhidos (até 10 por chamada)."""
        espera = 1.1 - (time.time() - self._ultima)
        if espera > 0:
            time.sleep(espera)
        corpo = {"partnerTag": self.tag, "marketplace": self.marketplace, "resources": RECURSOS,
                 "itemIds": asins[:10], "itemIdType": "ASIN"}
        r = requests.post(f"{API}/getItems", json=corpo, timeout=40, headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "x-marketplace": self.marketplace,
        })
        self._ultima = time.time()
        if r.status_code >= 400:
            raise ErroAmazon(f"getItems falhou ({r.status_code}): {r.text[:300]}")
        return (r.json().get("itemsResult") or {}).get("items") or []


# ---------- conversão da resposta da Amazon para o formato de oferta ----------

def _valor(money) -> float | None:
    if not isinstance(money, dict):
        return None
    for chave in ("amount", "value"):
        if isinstance(money.get(chave), (int, float)):
            return float(money[chave])
    txt = money.get("displayAmount") or ""
    m = re.search(r"[\d,]+\.?\d*", txt)
    return float(m.group().replace(",", "")) if m else None


def titulo_curto(t: str, limite: int = 70) -> str:
    """Títulos da Amazon são enormes; fica só a parte principal."""
    t = re.split(r"\s[-–|]\s|, (?=[A-Z0-9])|\(|\[", t)[0].strip(" ,-")
    if len(t) > limite:
        t = t[:limite].rsplit(" ", 1)[0] + "…"
    return t


def para_oferta(item: dict, exigir_desconto: bool = True) -> dict | None:
    listagens = (item.get("offersV2") or {}).get("listings") or []
    if not listagens:
        return None
    lst = next((l for l in listagens if l.get("isBuyBoxWinner")), listagens[0])
    if lst.get("violatesMAP"):
        return None
    preco = lst.get("price") or {}
    por = _valor(preco.get("money"))
    de = _valor(preco.get("savingBasis"))
    if de is None and isinstance(preco.get("savingBasis"), dict):
        de = _valor(preco["savingBasis"].get("money"))
    if not por:
        return None
    pct = (preco.get("savings") or {}).get("percentage") or desconto_pct(de, por)
    if not pct and exigir_desconto:
        return None
    titulo = ((item.get("itemInfo") or {}).get("title") or {}).get("displayValue") or ""
    imagem = (((item.get("images") or {}).get("primary") or {}).get("large") or {}).get("url", "")
    link = item.get("detailPageURL") or ""
    if not (titulo and link):
        return None
    oferta = {
        "produto": titulo_curto(titulo),
        "preco_de": de if de and de > por else None,
        "preco_por": por,
        "desconto": int(pct or 0),
        "link": link,
        "imagem": imagem,
        "loja": "Amazon",
        "cupom": "",
        "asin": item.get("asin", ""),
    }
    if (lst.get("dealDetails") or {}).get("accessType"):
        oferta["oferta_relampago"] = True
    return oferta


def buscar_ofertas(cfg: dict, dia_do_ano: int, ja_usados: set[str]) -> list[dict]:
    """Roda algumas buscas do config (alternando a cada dia) e devolve as
    ofertas com maior desconto, sem repetir o que já foi postado."""
    ac = cfg["amazon"]
    buscas = ac["buscas"]
    n = min(int(ac.get("buscas_por_dia", 4)), len(buscas))
    inicio = (dia_do_ano * n) % len(buscas)
    hoje = [buscas[(inicio + i) % len(buscas)] for i in range(n)]

    api = CreatorsAPI(cfg["ofertas"]["amazon_tag"], ac.get("marketplace", "www.amazon.com"))
    achadas: dict[str, dict] = {}
    for b in hoje:
        params = {
            "keywords": b["palavras"],
            "searchIndex": b.get("categoria", "All"),
            "minSavingPercent": int(ac.get("desconto_minimo", 25)),
            "minReviewsRating": int(ac.get("nota_minima", 4)),
            "itemCount": 10,
        }
        if ac.get("so_prime"):
            params["deliveryFlags"] = ["Prime"]
        try:
            itens = api.buscar(**params)
        except ErroAmazon as e:
            print(f"[aviso] busca '{b['palavras']}' falhou: {e}")
            continue
        melhores = []
        for it in itens:
            o = para_oferta(it)
            if o and o["link"] not in ja_usados and o["asin"] not in ja_usados and o["asin"] not in achadas:
                melhores.append(o)
        # no máximo 2 por busca, para o post ficar variado
        nomes = {x["produto"].lower() for x in achadas.values()}
        escolhidas = 0
        for o in sorted(melhores, key=lambda x: x["desconto"], reverse=True):
            if escolhidas >= 2 or o["produto"].lower() in nomes:  # evita variações do mesmo produto
                continue
            achadas[o["asin"]] = o
            nomes.add(o["produto"].lower())
            escolhidas += 1
        print(f"Amazon: '{b['palavras']}' -> {len(itens)} itens, {len(melhores)} aproveitáveis")
    return sorted(achadas.values(), key=lambda x: x["desconto"], reverse=True)


def buscar_por_asins(cfg: dict, asins: list[str]) -> list[dict]:
    """Post especial: os ASINs escolhidos, na ordem dada, com preço da própria Amazon."""
    api = CreatorsAPI(cfg["ofertas"]["amazon_tag"], cfg["amazon"].get("marketplace", "www.amazon.com"))
    por_asin = {}
    for it in api.itens(asins):
        o = para_oferta(it, exigir_desconto=False)
        if o:
            por_asin[o["asin"]] = o
        else:
            print(f"[aviso] ASIN {it.get('asin')} sem preço/oferta disponível agora; ficou de fora")
    return [por_asin[a] for a in asins if a in por_asin]
