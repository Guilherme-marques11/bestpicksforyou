"""Configuração, estado e utilidades compartilhadas."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
ESTADO = RAIZ / "estado"
FONTES = RAIZ / "fonts"

FUSO = ZoneInfo("America/New_York")  # público nos EUA

MESES = ["January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"]


def agora() -> datetime:
    return datetime.now(FUSO)


def data_extenso(d: datetime) -> str:
    return f"{MESES[d.month - 1]} {d.day}"


def carregar_config() -> dict:
    cfg = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    site = os.environ.get("SITE_URL") or cfg.get("site_url", "")
    cfg["site_url"] = site.rstrip("/")
    return cfg


def site_curto(cfg: dict) -> str:
    """Endereço do site sem https://, para mostrar nas imagens e legendas."""
    return re.sub(r"^https?://", "", cfg["site_url"])


def _sem_https(u: str) -> str:
    return re.sub(r"^https?://", "", u).rstrip("/")


def base_oferta(cfg: dict) -> str:
    """Base do link curto de cada oferta, sem https:// (ex.: bestpicksforyou.com/d).
    Se links_publicos.oferta estiver vazio, usa o site do GitHub."""
    return _sem_https((cfg.get("links_publicos") or {}).get("oferta") or cfg["site_url"])


def link_vitrine(cfg: dict) -> str:
    """Página com todas as ofertas (a que vai na bio)."""
    return ((cfg.get("links_publicos") or {}).get("vitrine") or cfg["site_url"]).rstrip("/")


# ---------- preços ----------

def ler_preco(valor) -> float | None:
    """Aceita 199.99, $1,299.99, 1299, 199,99 etc."""
    if valor is None:
        return None
    s = re.sub(r"[^\d.,]", "", str(valor))
    if not s:
        return None
    if "," in s and "." in s:
        # o último separador é o decimal
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        # 199,99 -> decimal | 1,299 -> milhar
        s = s.replace(",", ".") if re.search(r",\d{2}$", s) else s.replace(",", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def moeda(v: float) -> str:
    return f"${v:,.2f}"


def desconto_pct(de: float | None, por: float | None) -> int | None:
    if de and por and de > por:
        return round((1 - por / de) * 100)
    return None


# ---------- estado (fica commitado no repositório) ----------

def ler_json(caminho: Path, padrao):
    if caminho.exists():
        return json.loads(caminho.read_text(encoding="utf-8"))
    return padrao


def salvar_json(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


ARQ_OFERTAS = ESTADO / "ofertas.json"     # todas as ofertas já numeradas
ARQ_PENDENTE = ESTADO / "pendente.json"   # post preparado, esperando publicação
