"""Avisa os buscadores (IndexNow: Bing, Yandex, Seznam, Naver...) sobre páginas novas ou mudadas.

    python scripts/indexnow.py recentes   # /deals, /blog e páginas do blog mudadas hoje/ontem
    python scripts/indexnow.py todas      # todas as URLs do sitemap (usar de vez em quando)
"""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import requests
import yaml

cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml").read_text(encoding="utf-8"))["seo"]
SITE, CHAVE = cfg["site"].rstrip("/"), cfg["indexnow_chave"]


def urls_do_sitemap() -> list[tuple[str, str]]:
    xml = requests.get(f"{SITE}/sitemap.xml", timeout=60).text
    itens = re.findall(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]+)</lastmod>)?</url>", xml)
    return [(u, m) for u, m in itens]


def main() -> None:
    modo = sys.argv[1] if len(sys.argv) > 1 else "recentes"
    itens = urls_do_sitemap()
    if modo == "todas":
        urls = [u for u, _ in itens]
    else:
        recente = {date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()}
        urls = [u for u, m in itens if m[:10] in recente or u.endswith(("/deals", "/blog"))]
    urls = list(dict.fromkeys(urls))[:10000]
    if not urls:
        print("IndexNow: nada para enviar.")
        return
    r = requests.post("https://api.indexnow.org/indexnow", json={
        "host": SITE.split("//", 1)[1], "key": CHAVE,
        "keyLocation": f"{SITE}/{CHAVE}.txt", "urlList": urls,
    }, timeout=60)
    print(f"IndexNow: {len(urls)} URLs enviadas, resposta {r.status_code} {r.text[:200]}")


if __name__ == "__main__":
    main()
