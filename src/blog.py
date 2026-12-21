"""Blog automático: uma página por dia e uma por ocasião (Natal, Black Friday...).

As ofertas de cada post ficam guardadas para sempre em estado/blog.json (diferente
da vitrine /deals, que só mostra os últimos 15 dias). A cada post o robô regera
docs/blog/*.json, que o site bestpicksforyou.com lê para montar /blog.
"""
from __future__ import annotations

import calendar
import json
import re
from datetime import date, datetime, timedelta

from .comum import DOCS, RAIZ, agora
from .ofertas import com_tag_amazon

ARQ_BLOG = RAIZ / "estado" / "blog.json"
PASTA = DOCS / "blog"

CAMPOS = ("numero", "produto", "preco_de", "preco_por", "desconto", "cupom", "loja",
          "imagem", "link", "categoria", "termina_em")

ORDINAIS = {"1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5, "last": -1}
DIAS_SEMANA = {n.lower(): i for i, n in enumerate(calendar.day_name)}
MESES = {n.lower(): i for i, n in enumerate(calendar.month_name) if n}


# ------------------------------------------------------------------ datas
def _dia_da_regra(regra: str, ano: int) -> date:
    """'4th thursday november' / 'last monday may' -> data daquele ano."""
    ordem, dia_sem, mes = regra.lower().split()
    n, wd, m = ORDINAIS[ordem], DIAS_SEMANA[dia_sem], MESES[mes]
    dias = [d for d in calendar.Calendar().itermonthdates(ano, m) if d.month == m and d.weekday() == wd]
    return dias[n - 1] if n > 0 else dias[-1]


def janelas(oc: dict, ano: int) -> tuple[date, date] | None:
    """Início e fim da ocasião no ano dado (ou None se não cair naquele ano)."""
    if oc.get("inicio_data"):  # evento com datas exatas (ex.: Prime Day vindo do e-mail da Amazon)
        ini = date.fromisoformat(oc["inicio_data"])
        fim = date.fromisoformat(oc.get("fim_data") or oc["inicio_data"])
        return (ini, fim) if ini.year == ano else None
    if oc.get("regra"):
        base = _dia_da_regra(oc["regra"], ano) + timedelta(days=int(oc.get("desloc", 0)))
        return base - timedelta(days=int(oc.get("dias_antes", 0))), base + timedelta(days=int(oc.get("dias_depois", 0)))
    mi, di = map(int, oc["inicio"].split("-"))
    mf, df = map(int, oc["fim"].split("-"))
    return date(ano, mi, di), date(ano, mf, df)


def ocasioes_do_dia(cfg: dict, d: date) -> list[dict]:
    achadas = []
    for oc in (cfg.get("blog") or {}).get("ocasioes", []):
        j = janelas(oc, d.year)
        if j and j[0] <= d <= j[1]:
            achadas.append({**oc, "ano": d.year, "ini": j[0], "fim": j[1]})
    return achadas


def slug_ocasiao(oc: dict) -> str:
    return f"{oc['slug']}-{oc['ano']}"


def slug_dia(d: date) -> str:
    return f"amazon-deals-{calendar.month_name[d.month].lower()}-{d.day}-{d.year}"


def data_longa(d: date) -> str:
    return f"{calendar.day_name[d.weekday()]}, {calendar.month_name[d.month]} {d.day}, {d.year}"


def data_curta(d: date) -> str:
    return f"{calendar.month_name[d.month]} {d.day}, {d.year}"


# ------------------------------------------------------------------ registro
def carregar() -> dict:
    if ARQ_BLOG.exists():
        return json.loads(ARQ_BLOG.read_text(encoding="utf-8"))
    return {"dias": {}}


def registrar(ofertas: list[dict], quando: datetime) -> None:
    """Guarda as ofertas do post no dia (horário de Nova York, público nos EUA)."""
    blog = carregar()
    dia = quando.date().isoformat()
    lista = blog["dias"].setdefault(dia, [])
    ja = {o["numero"] for o in lista}
    for o in ofertas:
        if o["numero"] in ja:
            continue
        item = {k: o.get(k) for k in CAMPOS}
        item["cupom"] = item["cupom"] or None
        if not str(item.get("imagem") or "").startswith("http"):
            item["imagem"] = None
        item["postado_em"] = quando.isoformat()
        lista.append(item)
    ARQ_BLOG.write_text(json.dumps(blog, ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ textos
def _top(ofertas: list[dict]) -> dict:
    return max(ofertas, key=lambda o: (o.get("desconto") or 0, -o["numero"]))


def _categorias(ofertas: list[dict]) -> str:
    nomes = []
    for o in ofertas:
        c = (o.get("categoria") or "").replace("-", " ").replace("_", " ").strip()
        if c and c not in nomes:
            nomes.append(c)
    if not nomes:
        return ""
    if len(nomes) == 1:
        return nomes[0]
    return ", ".join(nomes[:4][:-1]) + " and " + nomes[:4][-1]


def _resumo_curto(nome: str) -> str:
    return re.sub(r"\s+", " ", nome).strip()[:70].rstrip(" ,-–") + ("…" if len(nome) > 70 else "")


def texto_dia(d: date, ofertas: list[dict], ocs: list[dict]) -> tuple[str, str, list[str]]:
    n = len(ofertas)
    top = _top(ofertas)
    titulo = f"Amazon Deals for {data_curta(d)}: {n} Hand-Picked Discounts"
    desc = (f"{n} Amazon deals we hand-picked on {data_curta(d)}"
            + (f", up to {top['desconto']}% off" if top.get("desconto") else "") + ".")
    cats = _categorias(ofertas)
    intro = [
        f"These are the {n} Amazon deals we shared on Instagram and Facebook on {data_longa(d)}"
        + (f", across {cats}" if cats else "") + ".",
    ]
    if top.get("desconto"):
        intro.append(f"The biggest discount of the day was {_resumo_curto(top['produto'])} "
                     f"at {top['desconto']}% off the list price.")
    if ocs:
        nomes = " and ".join(o["nome"] for o in ocs)
        intro.append(f"You'll also find them in our {nomes} deals roundup.")
    intro.append("Amazon prices change often. Every link opens the product on Amazon, "
                 "where you can see today's price before you buy.")
    return titulo, desc, intro


def texto_ocasiao(oc: dict, ofertas: list[dict]) -> tuple[str, str, list[str]]:
    n = len(ofertas)
    top = _top(ofertas)
    titulo = f"{oc['nome']} Amazon Deals {oc['ano']}: {n} Picks Worth a Look"
    desc = (f"Every Amazon deal we hand-picked for {oc['nome']} {oc['ano']}"
            + (f", with discounts up to {top['desconto']}%" if top.get("desconto") else "") + ".")
    intro = [p for p in [oc.get("texto", "").strip()] if p]
    intro.append(f"We collected the {n} deals we posted between {data_curta(oc['ini'])} and "
                 f"{data_curta(oc['fim'])}. This page keeps growing while the event lasts.")
    intro.append("Amazon prices change often. Every link opens the product on Amazon, "
                 "where you can see today's price before you buy.")
    return titulo, desc, intro


# ------------------------------------------------------------------ geração
def _salvar(nome: str, dados: dict) -> None:
    (PASTA / f"{nome}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def gerar(cfg: dict) -> None:
    """Regera docs/blog/index.json e uma página JSON por dia e por ocasião."""
    blog = carregar()
    PASTA.mkdir(parents=True, exist_ok=True)
    hoje = agora().date()
    dias_idx, por_ocasiao = [], {}

    tag = cfg["ofertas"].get("amazon_tag", "")
    for dia_iso in sorted(blog["dias"], reverse=True):
        # links sempre com a tag atual, mesmo em páginas antigas
        ofertas = [{**o, "link": com_tag_amazon(o["link"], tag)} for o in blog["dias"][dia_iso]]
        ofertas.sort(key=lambda o: o["numero"])
        if not ofertas:
            continue
        d = date.fromisoformat(dia_iso)
        ocs = ocasioes_do_dia(cfg, d)
        titulo, desc, intro = texto_dia(d, ofertas, ocs)
        slug = slug_dia(d)
        for oc in ocs:
            reg = por_ocasiao.setdefault(slug_ocasiao(oc), {"oc": oc, "ofertas": [], "dias": []})
            reg["ofertas"].extend(ofertas)
            reg["dias"].append(slug)
        top = _top(ofertas)
        dias_idx.append({
            "slug": slug, "tipo": "dia", "data": dia_iso, "titulo": titulo, "descricao": desc,
            "total": len(ofertas), "maior_desconto": top.get("desconto"),
            "imagem": next((o["imagem"] for o in ofertas if o.get("imagem")), None),
            "ocasioes": [slug_ocasiao(o) for o in ocs],
        })
        _salvar(slug, {"slug": slug, "tipo": "dia", "data": dia_iso, "titulo": titulo,
                       "descricao": desc, "intro": intro, "ofertas": ofertas,
                       "ocasioes": [{"slug": slug_ocasiao(o), "nome": o["nome"]} for o in ocs]})

    ocs_idx = []
    for slug, reg in por_ocasiao.items():
        oc, ofertas = reg["oc"], sorted(reg["ofertas"], key=lambda o: o["numero"], reverse=True)
        titulo, desc, intro = texto_ocasiao(oc, ofertas)
        top = _top(ofertas)
        ocs_idx.append({
            "slug": slug, "tipo": "ocasiao", "nome": oc["nome"], "inicio": oc["ini"].isoformat(),
            "fim": oc["fim"].isoformat(), "titulo": titulo, "descricao": desc, "total": len(ofertas),
            "maior_desconto": top.get("desconto"), "ativa": oc["ini"] <= hoje <= oc["fim"],
            "imagem": next((o["imagem"] for o in ofertas if o.get("imagem")), None),
        })
        _salvar(slug, {"slug": slug, "tipo": "ocasiao", "nome": oc["nome"], "inicio": oc["ini"].isoformat(),
                       "fim": oc["fim"].isoformat(), "titulo": titulo, "descricao": desc, "intro": intro,
                       "ofertas": ofertas, "dias": reg["dias"]})
    ocs_idx.sort(key=lambda o: o["inicio"], reverse=True)

    # próximas ocasiões (para o site anunciar o que vem aí)
    proximas = []
    for oc in (cfg.get("blog") or {}).get("ocasioes", []):
        for ano in (hoje.year, hoje.year + 1):
            j = janelas(oc, ano)
            if j and j[0] > hoje:
                proximas.append({"nome": oc["nome"], "inicio": j[0].isoformat(), "fim": j[1].isoformat()})
                break
    proximas.sort(key=lambda o: o["inicio"])

    _salvar("index", {"atualizado_em": agora().isoformat(), "dias": dias_idx,
                      "ocasioes": ocs_idx, "proximas": proximas[:4]})
