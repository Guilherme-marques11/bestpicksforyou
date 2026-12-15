"""Publicação no Instagram (carrossel) e na Página do Facebook (post com fotos).

Usa a Graph API com um token de PÁGINA (META_PAGE_TOKEN). Um token de página
gerado a partir de um token de usuário de longa duração não expira, então não
precisa de renovação periódica (ele só cai se você trocar a senha, remover o
app ou perder acesso à página).
"""
from __future__ import annotations

import json
import os
import time

import requests


class ErroMeta(RuntimeError):
    pass


class Meta:
    def __init__(self, versao: str):
        self.token = os.environ["META_PAGE_TOKEN"]
        self.base = f"https://graph.facebook.com/{versao}"

    def _req(self, metodo: str, caminho: str, **params):
        params["access_token"] = self.token
        r = requests.request(metodo, f"{self.base}/{caminho}",
                             params=params if metodo == "GET" else None,
                             data=params if metodo != "GET" else None, timeout=60)
        try:
            dados = r.json()
        except ValueError:
            dados = {"erro_bruto": r.text[:500]}
        if r.status_code >= 400 or "error" in dados:
            erro = dados.get("error", dados)
            raise ErroMeta(f"{metodo} {caminho} -> {r.status_code}: {json.dumps(erro, ensure_ascii=False)}")
        return dados

    # ---------------- Instagram ----------------
    def _esperar_container(self, cid: str, limite_s: int = 180):
        inicio = time.time()
        while time.time() - inicio < limite_s:
            st = self._req("GET", cid, fields="status_code,status").get("status_code")
            if st == "FINISHED":
                return
            if st in ("ERROR", "EXPIRED"):
                raise ErroMeta(f"container {cid} com status {st}")
            time.sleep(4)
        raise ErroMeta(f"container {cid} não ficou pronto em {limite_s}s")

    def instagram_carrossel(self, ig_user_id: str, urls: list[str], legenda: str) -> str:
        if not 2 <= len(urls) <= 10:
            raise ErroMeta("o carrossel precisa ter de 2 a 10 imagens")
        filhos = []
        for u in urls:
            c = self._req("POST", f"{ig_user_id}/media", image_url=u, is_carousel_item="true")
            filhos.append(c["id"])
        for c in filhos:
            self._esperar_container(c)
        pai = self._req("POST", f"{ig_user_id}/media", media_type="CAROUSEL",
                        children=",".join(filhos), caption=legenda)["id"]
        self._esperar_container(pai)
        pub = self._req("POST", f"{ig_user_id}/media_publish", creation_id=pai)
        return pub["id"]

    # ---------------- Facebook ----------------
    def facebook_fotos(self, page_id: str, urls: list[str], legenda: str) -> str:
        ids = []
        for u in urls:
            f = self._req("POST", f"{page_id}/photos", url=u, published="false")
            ids.append(f["id"])
        anexos = {f"attached_media[{i}]": json.dumps({"media_fbid": fid}) for i, fid in enumerate(ids)}
        post = self._req("POST", f"{page_id}/feed", message=legenda, **anexos)
        return post["id"]


def esperar_urls_publicas(urls: list[str], limite_s: int = 600) -> None:
    """O GitHub Pages leva alguns segundos/minutos para publicar as imagens novas."""
    inicio = time.time()
    faltando = list(urls)
    while faltando and time.time() - inicio < limite_s:
        restantes = []
        for u in faltando:
            try:
                r = requests.head(u, timeout=20, allow_redirects=True)
                if r.status_code != 200:
                    restantes.append(u)
            except requests.RequestException:
                restantes.append(u)
        faltando = restantes
        if faltando:
            time.sleep(10)
    if faltando:
        raise ErroMeta(f"imagens ainda não estão públicas: {faltando[:2]}…")


def enviar_para_make(webhook: str, pendente: dict) -> None:
    """Plano B sem conta de desenvolvedor: manda o post pronto para um cenário
    da Make.com, que publica no Instagram e no Facebook com o app dela."""
    corpo = {
        "imagens": pendente["imagens"],
        # formato pronto para o módulo "Create a carousel post" do Instagram
        "ig_files": [{"media_type": "IMAGE", "image_url": u} for u in pendente["imagens"]],
        # formato pronto para o módulo "Create a post with photos" do Facebook
        "fb_photos": [{"type": "url", "url": u} for u in pendente["imagens"]],
        "legenda_instagram": pendente["legenda_instagram"],
        "legenda_facebook": pendente["legenda_facebook"],
        "numeros": pendente["numeros"],
        "criado_em": pendente["criado_em"],
    }
    r = requests.post(webhook, json=corpo, timeout=60)
    if r.status_code >= 400:
        raise ErroMeta(f"Make recusou o envio ({r.status_code}): {r.text[:300]}")
