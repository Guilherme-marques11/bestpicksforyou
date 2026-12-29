"""Robô de posts da bestpicksforyou.

Uso:
  python -m src.main preparar   # escolhe ofertas, gera imagens, legendas e site
  python -m src.main publicar   # publica o post preparado no Instagram e no Facebook

Com MODO_TESTE=1, "publicar" só mostra o que seria postado.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime

from .comum import ARQ_PENDENTE, DOCS, agora, carregar_config, ler_json, salvar_json
from .imagens import gerar_carrossel
from .legendas import gancho, legenda_facebook, legenda_instagram
from .meta import ErroMeta, Meta, enviar_para_make, esperar_urls_publicas
from .ofertas import carregar_estado, chave, escolher_ofertas, marcar_postadas, salvar_estado
from .site import gerar_pagina_hoje, gerar_site, limpar_imagens_antigas
from . import blog


def modo_teste() -> bool:
    return os.environ.get("MODO_TESTE", "").lower() in ("1", "true", "sim")


def postou_recentemente(estado: dict, horas: float) -> bool:
    datas = [o["postado_em"] for o in estado["ofertas"].values() if o.get("postado_em")]
    if not datas:
        return False
    ultimo = max(datetime.fromisoformat(d) for d in datas)
    return (agora() - ultimo).total_seconds() < horas * 3600


def dentro_da_janela(cfg: dict) -> bool:
    """Só posta até 90 min depois de um dos horários (evita post de madrugada
    quando o agendador atrasa horas)."""
    from zoneinfo import ZoneInfo
    hora = datetime.now(ZoneInfo("America/Sao_Paulo"))
    minutos = hora.hour * 60 + hora.minute
    for h in cfg.get("horarios_brasilia", []):
        hh, mm = map(int, h.split(":"))
        inicio = hh * 60 + mm
        if 0 <= minutos - inicio <= 90:
            return True
    return not cfg.get("horarios_brasilia")


def preparar() -> bool:
    cfg = carregar_config()
    estado = carregar_estado()
    # O agendamento do GitHub às vezes atrasa ou pula. Cada horário tem um disparo
    # reserva 40 min depois; se o principal já postou, o reserva não faz nada.
    # Disparos do cron-job.org chegam como workflow_dispatch com modo_teste=false; por isso
    # todo disparo real (que não seja um post especial com ASINs escolhidos) respeita os horários.
    especial = bool(os.environ.get("ASINS_ESPECIAIS", "").strip())
    agendado = (os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("DISPARO_AGENDADO") == "1"
                or (not modo_teste() and not especial))
    if agendado:
        if not dentro_da_janela(cfg):
            print("Fora dos horários de post (o agendamento chegou muito atrasado); não vai postar.")
            return False
        if postou_recentemente(estado, 1.5):
            print("Já houve post há menos de 1h30; este disparo não vai postar.")
            return False
    ofertas = escolher_ofertas(cfg, estado)
    if not ofertas:
        print("Nenhuma oferta nova encontrada. Nada para postar hoje.")
        gerar_site(cfg, estado, [])
        salvar_estado(estado)
        ARQ_PENDENTE.unlink(missing_ok=True)
        return False

    quando = agora()
    nome_pasta = quando.strftime("%Y-%m-%d-%H%M")
    pasta = DOCS / "posts" / nome_pasta
    arquivos = gerar_carrossel(cfg, ofertas, pasta, quando)
    urls = [f"{cfg['site_url']}/posts/{nome_pasta}/{a.name}" for a in arquivos]

    abertura = gancho(cfg, ofertas, quando.timetuple().tm_yday)
    pendente = {
        "criado_em": quando.isoformat(),
        "imagens": urls,
        "arquivos": [str(a.relative_to(DOCS.parent)) for a in arquivos],
        "chaves": [chave(o) for o in ofertas],
        "numeros": [o["numero"] for o in ofertas],
        "legenda_instagram": legenda_instagram(cfg, ofertas, abertura),
        "legenda_facebook": legenda_facebook(cfg, ofertas, abertura),
    }
    salvar_estado(estado)
    gerar_site(cfg, estado, pendente["numeros"])
    if not modo_teste():
        blog.registrar(ofertas, quando)  # arquivo permanente do blog (/blog no site)
    blog.gerar(cfg)
    limpar_imagens_antigas(cfg)
    salvar_json(ARQ_PENDENTE, pendente)
    gerar_pagina_hoje(cfg, pendente)

    print(f"Post preparado com {len(ofertas)} ofertas: {', '.join('#' + str(n) for n in pendente['numeros'])}")
    print(f"Imagens em docs/posts/{nome_pasta}/")
    print("\n----- LEGENDA INSTAGRAM -----\n" + pendente["legenda_instagram"])
    print("\n----- LEGENDA FACEBOOK -----\n" + pendente["legenda_facebook"])
    return True


def publicar() -> int:
    cfg = carregar_config()
    pendente = ler_json(ARQ_PENDENTE, None)
    if not pendente:
        print("Nada preparado para publicar.")
        return 0
    if modo_teste():
        print("MODO_TESTE ligado: nada foi publicado. Imagens:")
        print("\n".join(pendente["imagens"]))
        return 0

    if "SEU-USUARIO" in cfg["site_url"]:
        print("[ERRO] Configure o endereço do site (SITE_URL) antes de publicar.", file=sys.stderr)
        return 1
    webhook = os.environ.get("MAKE_WEBHOOK_URL", "").strip()
    if webhook and not os.environ.get("META_PAGE_TOKEN"):
        if "SEU-USUARIO" in cfg["site_url"]:
            print("[ERRO] Configure o endereço do site (SITE_URL) antes de publicar.", file=sys.stderr)
            return 1
        esperar_urls_publicas(pendente["imagens"])
        try:
            enviar_para_make(webhook, pendente)
        except ErroMeta as e:
            print(f"[ERRO] {e}", file=sys.stderr)
            return 1
        print("Post enviado para a Make, que publica no Instagram e no Facebook.")
        estado = carregar_estado()
        marcar_postadas(estado, pendente["chaves"])
        salvar_estado(estado)
        gerar_site(cfg, estado, [])
        ARQ_PENDENTE.unlink(missing_ok=True)
        return 0
    if not os.environ.get("META_PAGE_TOKEN"):
        # modo semiautomático: o post fica pronto em /hoje para postar à mão
        print(f"Sem token da Meta: modo manual. Post pronto em {cfg['site_url']}/hoje/")
        estado = carregar_estado()
        marcar_postadas(estado, pendente["chaves"])
        salvar_estado(estado)
        ARQ_PENDENTE.unlink(missing_ok=True)
        return 0
    esperar_urls_publicas(pendente["imagens"])
    meta = Meta(cfg["publicar"]["graph_versao"])
    falhas, sucesso = [], False

    if cfg["publicar"].get("instagram"):
        try:
            pid = meta.instagram_carrossel(os.environ["IG_USER_ID"], pendente["imagens"], pendente["legenda_instagram"])
            print(f"Instagram publicado: {pid}")
            sucesso = True
        except (ErroMeta, KeyError) as e:
            falhas.append(f"Instagram: {e}")

    if cfg["publicar"].get("facebook"):
        try:
            pid = meta.facebook_fotos(os.environ["FB_PAGE_ID"], pendente["imagens"], pendente["legenda_facebook"])
            print(f"Facebook publicado: {pid}")
            sucesso = True
        except (ErroMeta, KeyError) as e:
            falhas.append(f"Facebook: {e}")

    if sucesso:
        # se pelo menos uma rede publicou, as ofertas contam como postadas
        estado = carregar_estado()
        marcar_postadas(estado, pendente["chaves"])
        salvar_estado(estado)
        gerar_site(cfg, estado, [])
        ARQ_PENDENTE.unlink(missing_ok=True)

    for f in falhas:
        print(f"[ERRO] {f}", file=sys.stderr)
    return 1 if falhas else 0


if __name__ == "__main__":
    comando = sys.argv[1] if len(sys.argv) > 1 else ""
    if comando == "preparar":
        tem_post = preparar()
        saida = os.environ.get("GITHUB_OUTPUT")
        if saida:
            with open(saida, "a") as f:
                f.write(f"tem_post={'true' if tem_post else 'false'}\n")
    elif comando == "publicar":
        sys.exit(publicar())
    else:
        print(__doc__)
        sys.exit(2)
