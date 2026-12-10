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


def escolher_ofertas(cfg: dict, estado: dict) -> list[dict]:
    """Pega as primeiras ofertas da planilha que não foram postadas recentemente
    e dá um número fixo a cada uma (o mesmo link sempre mantém o mesmo número)."""
    limite = max(1, min(8, int(cfg["ofertas"]["por_post"])))
    repetir = timedelta(days=int(cfg["ofertas"]["repetir_apos_dias"]))
    hoje = agora()
    escolhidas = []
    for o in ler_planilha(cfg):
        reg = estado["ofertas"].get(o["link"])
        if reg and reg.get("postado_em"):
            if hoje - datetime.fromisoformat(reg["postado_em"]) < repetir:
                continue
        if any(e["link"] == o["link"] for e in escolhidas):
            continue
        if reg:
            numero = reg["numero"]
        else:
            numero = estado["proximo_numero"]
            estado["proximo_numero"] += 1
        o["numero"] = numero
        estado["ofertas"][o["link"]] = {**(reg or {}), **o, "preparado_em": hoje.isoformat()}
        escolhidas.append(o)
        if len(escolhidas) >= limite:
            break
    return escolhidas


def marcar_postadas(estado: dict, links: list[str]) -> None:
    quando = agora().isoformat()
    for link in links:
        if link in estado["ofertas"]:
            estado["ofertas"][link]["postado_em"] = quando
