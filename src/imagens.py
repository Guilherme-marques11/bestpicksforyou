"""Gera os slides do carrossel (1080x1350, formato 4:5 do Instagram)."""
from __future__ import annotations

import io
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .comum import FONTES, RAIZ, base_oferta, moeda, data_extenso

W, H = 1080, 1350
MARGEM = 72


def fonte(peso: str, tamanho: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTES / f"Poppins-{peso}.ttf"), tamanho)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def quebrar(draw, texto, f, largura, max_linhas=3) -> list[str]:
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        teste = f"{atual} {p}".strip()
        if draw.textlength(teste, font=f) <= largura:
            atual = teste
        else:
            if atual:
                linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
        while linhas[-1] and draw.textlength(linhas[-1] + "…", font=f) > largura:
            linhas[-1] = linhas[-1][:-1]
        linhas[-1] = linhas[-1].rstrip() + "…"
    return linhas


def pill(draw, x, y, texto, f, fundo, cor, pad_x=28, pad_y=14, ancora_direita=False):
    tw = draw.textlength(texto, font=f)
    a, d = f.getmetrics()
    w, h = tw + pad_x * 2, a + d + pad_y * 2 - 8
    if ancora_direita:
        x = x - w
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h / 2, fill=fundo)
    draw.text((x + pad_x, y + pad_y - 4), texto, font=f, fill=cor)
    return w, h


def fonte_que_cabe(draw, texto, peso, tamanho, largura, minimo=22):
    while tamanho > minimo and draw.textlength(texto, font=fonte(peso, tamanho)) > largura:
        tamanho -= 2
    return fonte(peso, tamanho)


def fim_curto(iso) -> str | None:
    """'2026-12-31T23:59:59Z' -> 'DEC 31' (só se terminar em até 14 dias)."""
    if not iso:
        return None
    from datetime import datetime, timezone
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    faltam = (d - datetime.now(timezone.utc)).days
    if faltam < 0 or faltam > 14:
        return None
    return d.strftime("%b %d").upper()


def seta(draw, x, y, cor):
    draw.line([x, y, x + 36, y], fill=cor, width=6)
    draw.polygon([(x + 30, y - 12), (x + 46, y), (x + 30, y + 12)], fill=cor)


def carregar_imagem_produto(origem: str) -> Image.Image | None:
    if not origem:
        return None
    try:
        if origem.startswith("http"):
            ultimo = None
            for tentativa in range(3):  # o CDN da Amazon às vezes demora
                try:
                    r = requests.get(origem, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
                    r.raise_for_status()
                    break
                except requests.RequestException as e:
                    ultimo = e
            else:
                raise ultimo
            img = Image.open(io.BytesIO(r.content))
        else:
            img = Image.open(RAIZ / origem)
        img = ImageOps.exif_transpose(img).convert("RGBA")
        fundo = Image.new("RGBA", img.size, (255, 255, 255, 255))
        return Image.alpha_composite(fundo, img).convert("RGB")
    except Exception as e:  # imagem quebrada não pode derrubar o post
        print(f"[aviso] não consegui abrir a imagem {origem!r}: {e}")
        return None


def caber(img: Image.Image, w: int, h: int) -> Image.Image:
    img = img.copy()
    img.thumbnail((w, h), Image.LANCZOS)
    if img.width < w * 0.6 and img.height < h * 0.6:  # amplia imagens pequenas
        fator = min(w / img.width, h / img.height) * 0.85
        img = img.resize((int(img.width * fator), int(img.height * fator)), Image.LANCZOS)
    return img


class Slides:
    def __init__(self, cfg: dict):
        m = cfg["marca"]
        self.cfg = cfg
        self.fundo = hex_rgb(m["cor_fundo"])
        self.card = hex_rgb(m["cor_card"])
        self.dest = hex_rgb(m["cor_destaque"])
        self.texto = hex_rgb(m["cor_texto"])
        self.suave = hex_rgb(m["cor_texto_suave"])
        self.site = base_oferta(cfg)

    def _base(self):
        img = Image.new("RGB", (W, H), self.fundo)
        d = ImageDraw.Draw(img)
        # detalhe decorativo: círculos de destaque discretos
        sobre = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sobre)
        ds.ellipse([W - 360, -260, W + 260, 360], fill=(255, 255, 255, 12))
        ds.ellipse([-300, H - 300, 300, H + 300], fill=(255, 255, 255, 9))
        img.paste(sobre, (0, 0), sobre)
        return img, ImageDraw.Draw(img)

    def _marca(self, d, y=MARGEM):
        d.text((MARGEM, y), self.cfg["marca"]["nome"].upper(), font=fonte("Bold", 30), fill=self.dest)

    # ---------------- capa ----------------
    def capa(self, ofertas: list[dict], quando) -> Image.Image:
        img, d = self._base()
        self._marca(d)
        d.text((MARGEM, 190), "TODAY'S", font=fonte("Bold", 168), fill=self.texto)
        d.text((MARGEM, 370), "DEALS", font=fonte("Bold", 168), fill=self.dest)
        d.text((MARGEM, 590), data_extenso(quando), font=fonte("Medium", 44), fill=self.suave)

        maior = max((o["desconto"] or 0) for o in ofertas)
        if maior:
            pill(d, MARGEM, 680, f"up to {maior}% OFF", fonte("Bold", 56), self.dest, self.fundo, pad_x=36, pad_y=18)

        # miniaturas dos produtos
        thumbs = [o for o in ofertas if o.get("_img")][:4]
        if thumbs:
            lado, gap = 210, 24
            total = len(thumbs) * lado + (len(thumbs) - 1) * gap
            x = (W - total) // 2
            y = 880
            for o in thumbs:
                d.rounded_rectangle([x, y, x + lado, y + lado], radius=28, fill=self.card)
                t = caber(o["_img"], lado - 30, lado - 30)
                img.paste(t, (x + (lado - t.width) // 2, y + (lado - t.height) // 2))
                x += lado + gap

        n = len(ofertas)
        rodape = f"{n} hand-picked deal{'s' if n > 1 else ''}  •  swipe"
        f = fonte("Medium", 36)
        tw = d.textlength(rodape, font=f)
        x0 = (W - tw - 60) / 2
        d.text((x0, H - 130), rodape, font=f, fill=self.texto)
        seta(d, x0 + tw + 20, H - 105, self.dest)
        return img

    # ---------------- produto ----------------
    def produto(self, o: dict) -> Image.Image:
        img, d = self._base()
        self._marca(d)

        # cartão com a foto
        cx0, cy0, cx1, cy1 = MARGEM, 150, W - MARGEM, 720
        d.rounded_rectangle([cx0, cy0, cx1, cy1], radius=40, fill=self.card)
        if o.get("_img") is not None:
            t = caber(o["_img"], cx1 - cx0 - 80, cy1 - cy0 - 80)
            img.paste(t, (cx0 + (cx1 - cx0 - t.width) // 2, cy0 + (cy1 - cy0 - t.height) // 2))
        else:
            f = fonte("Bold", 48)
            msg = "photo at link"
            d.text(((W - d.textlength(msg, font=f)) / 2, (cy0 + cy1) / 2 - 30), msg, font=f, fill=(180, 180, 180))

        # número da oferta e selo de desconto sobre o cartão
        pill(d, cx0 + 24, cy0 + 24, f"#{o['numero']}", fonte("Bold", 40), self.fundo, self.dest)
        if o.get("desconto"):
            r = 92
            cx, cy = cx1 - 40, cy0 + 40
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=self.dest)
            f = fonte("Bold", 54)
            txt = f"-{o['desconto']}%"
            tw = d.textlength(txt, font=f)
            d.text((cx - tw / 2, cy - 40), txt, font=f, fill=self.fundo)

        # loja + nome
        y = 752
        if o.get("loja"):
            d.text((MARGEM, y), o["loja"].upper(), font=fonte("Bold", 28), fill=self.suave)
            y += 44
        f_nome = fonte("Bold", 50)
        for linha in quebrar(d, o["produto"], f_nome, W - 2 * MARGEM, max_linhas=2):
            d.text((MARGEM, y), linha, font=f_nome, fill=self.texto)
            y += 66

        # preços
        y += 14
        if o.get("preco_de") and o["preco_de"] > o["preco_por"]:
            f_de = fonte("Medium", 40)
            txt = f"was {moeda(o['preco_de'])}"
            d.text((MARGEM, y), txt, font=f_de, fill=self.suave)
            ini = MARGEM + d.textlength("was ", font=f_de)
            fim = MARGEM + d.textlength(txt, font=f_de)
            d.line([ini, y + 30, fim, y + 30], fill=self.suave, width=4)
            y += 58
        f_por = fonte("Bold", 104)
        f_now = fonte("Medium", 40)
        d.text((MARGEM, y - 10), "now", font=f_now, fill=self.texto)
        d.text((MARGEM + d.textlength("now ", font=f_now), y - 40), moeda(o["preco_por"]), font=f_por, fill=self.dest)
        y += 110

        x = MARGEM
        if o.get("oferta_relampago"):
            w, _ = pill(d, x, y, "LIMITED-TIME DEAL", fonte("Bold", 34), self.dest, self.fundo, pad_y=12)
            x += w + 16
        if o.get("cupom"):
            w, _ = pill(d, x, y, f"CODE: {o['cupom']}", fonte("Bold", 34), self.texto, self.fundo, pad_y=12)
            x += w + 16
        fim = fim_curto(o.get("termina_em"))
        if fim and x < W - 330:
            pill(d, x, y, f"ENDS {fim}", fonte("Bold", 34), self.suave, self.fundo, pad_y=12)

        # rodapé com link curto
        d.line([MARGEM, H - 150, W - MARGEM, H - 150], fill=(*self.suave,), width=2)
        link = f"{self.site}/{o['numero']}"
        f2 = fonte("Medium", 30)
        txt = "or link in bio"
        w_txt = d.textlength(txt, font=f2) + 30
        f = fonte_que_cabe(d, link, "Bold", 38, W - 2 * MARGEM - w_txt)
        d.text((MARGEM, H - 120), link, font=f, fill=self.texto)
        d.text((W - MARGEM - d.textlength(txt, font=f2), H - 112), txt, font=f2, fill=self.suave)
        return img

    # ---------------- fechamento ----------------
    def final(self, ofertas: list[dict]) -> Image.Image:
        img, d = self._base()
        self._marca(d)
        d.text((MARGEM, 220), "See one", font=fonte("Bold", 110), fill=self.texto)
        d.text((MARGEM, 350), "you like?", font=fonte("Bold", 110), fill=self.dest)

        f = fonte("Medium", 44)
        linhas = [
            "1. Tap the link in our bio",
            "2. Pick the deal number",
            "or type in your browser:",
        ]
        y = 560
        for l in linhas:
            d.text((MARGEM, y), l, font=f, fill=self.texto if l[0].isdigit() else self.suave)
            y += 72
        url = f"{self.site}/number"
        fu = fonte_que_cabe(d, url, "Bold", 44, W - 2 * MARGEM)
        d.text((MARGEM, y), url, font=fu, fill=self.dest)
        y += 72

        y += 40
        pill(d, MARGEM, y, "Save & share with a friend", fonte("Bold", 40), self.dest, self.fundo, pad_x=34, pad_y=18)

        extra = self.cfg["legenda"].get("chamada_extra", "")
        if extra:
            link = self.cfg["legenda"].get("chamada_extra_link", "").replace("https://", "")
            d.text((MARGEM, H - 330), extra, font=fonte_que_cabe(d, extra, "Medium", 32, W - 2 * MARGEM), fill=self.texto)
            d.text((MARGEM, H - 285), link, font=fonte("Bold", 32), fill=self.dest)
        f = fonte("Regular", 28)
        aviso = "Prices and availability may change at any time."
        d.text((MARGEM, H - 220), aviso, font=f, fill=self.suave)
        arroba = self.cfg["marca"]["arroba"]
        f = fonte("Bold", 56)
        d.text((MARGEM, H - 160), arroba, font=f, fill=self.texto)
        return img


def gerar_carrossel(cfg: dict, ofertas: list[dict], pasta: Path, quando) -> list[Path]:
    pasta.mkdir(parents=True, exist_ok=True)
    for o in ofertas:
        if o.get("_img") is None:
            o["_img"] = carregar_imagem_produto(o.get("imagem", ""))
    s = Slides(cfg)
    slides = [s.capa(ofertas, quando)] + [s.produto(o) for o in ofertas] + [s.final(ofertas)]
    arquivos = []
    for i, im in enumerate(slides, 1):
        p = pasta / f"{i:02d}.jpg"
        im.save(p, "JPEG", quality=92, optimize=True)
        arquivos.append(p)
    for o in ofertas:
        o.pop("_img", None)
    return arquivos
