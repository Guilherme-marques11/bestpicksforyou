"""Leitura da planilha de ofertas, numeração e escolha das ofertas do dia."""
from __future__ import annotations

import csv
import io
import os
from datetime import datetime, timedelta

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests

from .comum import ARQ_OFERTAS, RAIZ, agora, desconto_pct, ler_json, ler_preco, salvar_json

SIM = {"sim", "s", "x", "yes", "y", "1", "true", "ok"}
NAO = {"nao", "não", "n", "no", "0", "false"}


def _texto_csv(cfg: dict) -> str:
    url = os.environ.get("OFERTAS_CSV_URL", "").strip()
    if url:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        r.encoding = "utf-8"
        return r.text
    return (RAIZ / cfg["ofertas"]["arquivo_csv"]).read_text(encoding="utf-8-sig")


def com_tag_amazon(link: str, tag: str) -> str:
    """Garante que links amazon.com tenham a sua tag de Associado.
    Links amzn.to já são gerados com a tag pela própria Amazon e ficam como estão."""
    if not tag:
        return link
    u = urlparse(link)
    if "amazon." not in u.netloc.lower():
        return link
    params = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if k != "tag"]
    params.append(("tag", tag))
    return urlunparse(u._replace(query=urlencode(params)))


def ler_planilha(cfg: dict) -> list[dict]:
    linhas = []
    leitor = csv.DictReader(io.StringIO(_texto_csv(cfg)))
    for bruta in leitor:
        l = {(k or "").strip().lower(): (v or "").strip() for k, v in bruta.items()}
        if not l.get("produto") or not l.get("link"):
            continue
        if l["produto"].upper().startswith("EXEMPLO") and os.environ.get("MODO_TESTE") != "1":
            continue  # linhas de exemplo nunca vão para as redes
        aprovado = l.get("aprovado", "").lower()
        if aprovado in NAO:
            continue
        if cfg["ofertas"].get("exigir_aprovacao") and aprovado not in SIM:
            continue
        de, por = ler_preco(l.get("preco_de")), ler_preco(l.get("preco_por"))
        if por is None:
            print(f"[aviso] sem preço válido, ignorando: {l['produto']}")
            continue
        linhas.append({
            "produto": l["produto"],
            "preco_de": de,
            "preco_por": por,
            "desconto": desconto_pct(de, por),
            "link": com_tag_amazon(l["link"], cfg["ofertas"].get("amazon_tag", "")),
            "imagem": l.get("imagem", ""),
            "loja": l.get("loja", ""),
            "cupom": l.get("cupom", ""),
        })
    return linhas


def carregar_estado() -> dict:
    return ler_json(ARQ_OFERTAS, {"proximo_numero": 1, "ofertas": {}})


def salvar_estado(estado: dict) -> None:
    salvar_json(ARQ_OFERTAS, estado)


def chave(o: dict) -> str:
    """Identidade da oferta: o ASIN quando vem da Amazon, senão o link."""
    return o.get("asin") or o["link"]


def _usadas_recentemente(cfg: dict, estado: dict) -> set[str]:
    repetir = timedelta(days=int(cfg["ofertas"]["repetir_apos_dias"]))
    hoje = agora()
    return {k for k, r in estado["ofertas"].items()
            if r.get("postado_em") and hoje - datetime.fromisoformat(r["postado_em"]) < repetir}


def candidatas(cfg: dict, estado: dict) -> list[dict]:
    especiais = [x.strip() for x in os.environ.get("ASINS_ESPECIAIS", "").split(",") if x.strip()]
    if especiais:  # post especial (disparo manual com ASINs escolhidos)
        from . import amazon
        return amazon.buscar_por_asins(cfg, especiais)
    fonte = cfg["ofertas"].get("fonte", "planilha")
    usadas = _usadas_recentemente(cfg, estado)
    lista: list[dict] = []
    if fonte in ("planilha", "ambos"):
        try:
            lista += ler_planilha(cfg)
        except Exception as e:
            if fonte == "planilha":
                raise
            print(f"[aviso] não consegui ler a planilha: {e}")
    if fonte == "amazonoffercode":
        from . import aoc
        if aoc.disponivel():
            try:
                lista += ler_planilha(cfg)  # suas escolhas manuais entram primeiro
            except Exception as e:
                print(f"[aviso] não consegui ler a planilha: {e}")
            lista += aoc.buscar_ofertas(cfg, usadas)
        else:
            print("[aviso] fonte amazonoffercode ligada, mas falta o secret AOC_API_KEY")
    if fonte in ("amazon", "ambos"):
        from . import amazon
        if amazon.disponivel():
            lista += amazon.buscar_ofertas(cfg, agora().timetuple().tm_yday, usadas)
        else:
            print("[aviso] fonte Amazon ligada, mas faltam AMAZON_CLIENT_ID / AMAZON_CLIENT_SECRET")
    return [o for o in lista if chave(o) not in usadas]


def escolher_ofertas(cfg: dict, estado: dict) -> list[dict]:
    """Escolhe as ofertas do post e dá um número fixo a cada uma
    (o mesmo produto sempre mantém o mesmo número)."""
    limite = max(1, min(8, int(cfg["ofertas"]["por_post"])))
    hoje = agora()
    escolhidas = []
    for o in candidatas(cfg, estado):
        k = chave(o)
        if any(chave(e) == k for e in escolhidas):
            continue
        # só entra no post se a foto do produto abrir de verdade
        from .imagens import carregar_imagem_produto
        img = carregar_imagem_produto(o.get("imagem", ""))
        if img is None:
            print(f"[aviso] pulando oferta sem foto: {o['produto']}")
            continue
        reg = estado["ofertas"].get(k)
        if reg:
            numero = reg["numero"]
        else:
            numero = estado["proximo_numero"]
            estado["proximo_numero"] += 1
        o["numero"] = numero
        estado["ofertas"][k] = {**(reg or {}), **o, "preparado_em": hoje.isoformat()}
        o["_img"] = img  # reaproveitada no carrossel (não vai para o estado)
        escolhidas.append(o)
        if len(escolhidas) >= limite:
            break
    return escolhidas


def marcar_postadas(estado: dict, chaves: list[str]) -> None:
    quando = agora().isoformat()
    for k in chaves:
        if k in estado["ofertas"]:
            estado["ofertas"][k]["postado_em"] = quando
