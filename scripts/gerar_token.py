"""Gera o token de PÁGINA que não expira + descobre os IDs da Página e do Instagram.

Rode no seu computador (não precisa ser no GitHub):

    pip install requests
    python scripts/gerar_token.py

Ele vai pedir:
  - App ID e App Secret (Meta for Developers > seu app > Configurações do app > Básico)
  - um token de usuário gerado no Graph API Explorer com as permissões:
      pages_show_list, pages_read_engagement, pages_manage_posts,
      instagram_basic, instagram_content_publish, business_management

No final ele mostra os 3 valores para colar nos Secrets do GitHub.
Nada é salvo em arquivo.
"""
from getpass import getpass

import requests

VERSAO = "v24.0"
BASE = f"https://graph.facebook.com/{VERSAO}"


def get(caminho, **params):
    r = requests.get(f"{BASE}/{caminho}", params=params, timeout=30)
    dados = r.json()
    if "error" in dados:
        raise SystemExit(f"Erro da Meta: {dados['error'].get('message')}")
    return dados


def main():
    app_id = input("App ID: ").strip()
    app_secret = getpass("App Secret (não aparece enquanto digita): ").strip()
    curto = getpass("Token de usuário do Graph API Explorer: ").strip()

    longo = get("oauth/access_token", grant_type="fb_exchange_token",
                client_id=app_id, client_secret=app_secret, fb_exchange_token=curto)["access_token"]

    paginas = get("me/accounts", access_token=longo, fields="id,name,access_token").get("data", [])
    if not paginas:
        raise SystemExit("Nenhuma Página encontrada. Confira se o token tem pages_show_list e se você é admin da Página.")

    print("\nPáginas encontradas:")
    for i, p in enumerate(paginas, 1):
        print(f"  {i}. {p['name']}")
    escolha = int(input("Número da Página da bestpicksforyou: ")) - 1
    pagina = paginas[escolha]

    ig = get(pagina["id"], access_token=pagina["access_token"],
             fields="instagram_business_account{id,username}").get("instagram_business_account")
    if not ig:
        raise SystemExit("Essa Página não tem Instagram profissional ligado. Ligue em Configurações da Página > Contas vinculadas.")

    info = get("debug_token", input_token=pagina["access_token"], access_token=f"{app_id}|{app_secret}")["data"]
    expira = "nunca" if not info.get("expires_at") else info["expires_at"]

    print("\n================ COLE NOS SECRETS DO GITHUB ================")
    print(f"FB_PAGE_ID       = {pagina['id']}")
    print(f"IG_USER_ID       = {ig['id']}   (@{ig.get('username')})")
    print(f"META_PAGE_TOKEN  = {pagina['access_token']}")
    print(f"(o token expira: {expira})")
    print("=============================================================")
    print("Não compartilhe esse token com ninguém.")


if __name__ == "__main__":
    main()
