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


# =====================================================================
#  Estilo 2 — "claro": fundo creme, faixa preta embaixo (post da tarde)
# =====================================================================
CREME = (245, 242, 237)
PRETO = (11, 11, 11)
BRANCO = (255, 255, 255)


def sombra_dura(d, box, raio, cor_sombra, desloc=14):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 + desloc, y0 + desloc, x1 + desloc, y1 + desloc], radius=raio, fill=cor_sombra)


def texto_centro(d, y, txt, f, cor, w=W):
    d.text(((w - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=cor)


def selos(d, o, x, y, cores):
    """Pílulas LIMITED-TIME / CODE / ENDS. cores = [(fundo, texto), ...] na ordem."""
    f = fonte("Bold", 32)
    itens = []
    if o.get("oferta_relampago"):
        itens.append("LIMITED-TIME DEAL")
    if o.get("cupom"):
        itens.append(f"CODE: {o['cupom']}")
    fim = fim_curto(o.get("termina_em"))
    if fim:
        itens.append(f"ENDS {fim}")
    for i, t in enumerate(itens):
        fundo, cor = cores[min(i, len(cores) - 1)]
        if x + d.textlength(t, font=f) + 56 > W - MARGEM:
            break
        w, _ = pill(d, x, y, t, f, fundo, cor, pad_y=12)
        x += w + 14


class SlidesClaro(Slides):
    titulo = ("AFTERNOON", "STEALS")

    def _base(self):
        img = Image.new("RGB", (W, H), CREME)
        return img, ImageDraw.Draw(img)

    def _marca(self, d, y=MARGEM, cor=None):
        d.text((MARGEM, y), self.cfg["marca"]["nome"].upper(), font=fonte("Bold", 30), fill=cor or PRETO)
        d.rectangle([MARGEM, y + 46, MARGEM + 90, y + 52], fill=self.dest)

    def capa(self, ofertas, quando):
        img, d = self._base()
        self._marca(d)
        t1, t2 = self.titulo
        f = fonte_que_cabe(d, t1, "Bold", 160, W - 2 * MARGEM)
        d.text((MARGEM, 180), t1, font=f, fill=PRETO)
        f2 = fonte_que_cabe(d, t2, "Bold", 200, W - 2 * MARGEM)
        d.text((MARGEM, 340), t2, font=f2, fill=self.dest)
        d.text((MARGEM, 590), data_extenso(quando), font=fonte("Medium", 42), fill=(110, 110, 110))

        # faixa preta com as miniaturas
        d.rectangle([0, 700, W, H], fill=PRETO)
        maior = max((o["desconto"] or 0) for o in ofertas)
        if maior:
            r = 130
            cx, cy = W - MARGEM - r + 20, 700
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=self.dest)
            texto_centro(d, cy - 78, "UP TO", fonte("Bold", 36), PRETO, w=2 * cx)
            f = fonte("Bold", 76)
            d.text((cx - d.textlength(f"{maior}%", font=f) / 2, cy - 42), f"{maior}%", font=f, fill=PRETO)
            f = fonte("Bold", 36)
            d.text((cx - d.textlength("OFF", font=f) / 2, cy + 40), "OFF", font=f, fill=PRETO)
        thumbs = [o for o in ofertas if o.get("_img")][:4]
        lado, gap = 220, 22
        x, y = MARGEM, 860
        for o in thumbs:
            d.rectangle([x, y, x + lado, y + lado], fill=BRANCO)
            t = caber(o["_img"], lado - 30, lado - 30)
            img.paste(t, (x + (lado - t.width) // 2, y + (lado - t.height) // 2))
            x += lado + gap
        n = len(ofertas)
        f = fonte("Medium", 36)
        rod = f"{n} hand-picked deal{'s' if n > 1 else ''}  •  swipe"
        d.text((MARGEM, H - 140), rod, font=f, fill=BRANCO)
        seta(d, MARGEM + d.textlength(rod, font=f) + 20, H - 115, self.dest)
        return img

    def produto(self, o):
        img, d = self._base()
        topo = 520 + 140
        # área branca da foto, de ponta a ponta
        d.rectangle([0, 0, W, topo], fill=BRANCO)
        if o.get("_img") is not None:
            t = caber(o["_img"], W - 260, topo - 200)
            img.paste(t, ((W - t.width) // 2, 140 + (topo - 140 - t.height) // 2))
        self._marca(d, y=50)
        # número: aba laranja quadrada no canto
        f = fonte("Bold", 56)
        num = f"#{o['numero']}"
        tw = d.textlength(num, font=f)
        d.rectangle([W - MARGEM - tw - 48, 40, W - MARGEM, 130], fill=self.dest)
        d.text((W - MARGEM - tw - 24, 50), num, font=f, fill=PRETO)

        # faixa preta das informações
        d.rectangle([0, topo, W, H], fill=PRETO)
        if o.get("desconto"):
            f = fonte("Bold", 60)
            txt = f"-{o['desconto']}%"
            tw = d.textlength(txt, font=f)
            d.rectangle([MARGEM, topo - 50, MARGEM + tw + 56, topo + 50], fill=self.dest)
            d.text((MARGEM + 28, topo - 44), txt, font=f, fill=PRETO)
        y = topo + 80
        if o.get("loja"):
            d.text((MARGEM, y), o["loja"].upper(), font=fonte("Bold", 28), fill=self.suave)
            y += 44
        f_nome = fonte("SemiBold" if (FONTES / "Poppins-SemiBold.ttf").exists() else "Bold", 46)
        for linha in quebrar(d, o["produto"], f_nome, W - 2 * MARGEM, max_linhas=2):
            d.text((MARGEM, y), linha, font=f_nome, fill=BRANCO)
            y += 60
        y += 20
        f_por = fonte("Bold", 110)
        preco = moeda(o["preco_por"])
        d.text((MARGEM, y - 20), preco, font=f_por, fill=self.dest)
        if o.get("preco_de") and o["preco_de"] > o["preco_por"]:
            f_de = fonte("Medium", 40)
            x = MARGEM + d.textlength(preco, font=f_por) + 30
            txt = moeda(o["preco_de"])
            d.text((x, y + 40), txt, font=f_de, fill=self.suave)
            d.line([x, y + 66, x + d.textlength(txt, font=f_de), y + 66], fill=self.suave, width=4)
        y += 120
        selos(d, o, MARGEM, y, [(self.dest, PRETO), (BRANCO, PRETO), (self.suave, PRETO)])
        link = f"{self.site}/{o['numero']}"
        d.line([MARGEM, H - 140, W - MARGEM, H - 140], fill=(60, 60, 60), width=2)
        f = fonte_que_cabe(d, link, "Bold", 38, W - 2 * MARGEM - 260)
        d.text((MARGEM, H - 110), link, font=f, fill=BRANCO)
        f2 = fonte("Medium", 30)
        d.text((W - MARGEM - d.textlength("or link in bio", font=f2), H - 102), "or link in bio", font=f2, fill=self.suave)
        return img

    def final(self, ofertas):
        img, d = self._base()
        self._marca(d)
        d.text((MARGEM, 200), "Found", font=fonte("Bold", 130), fill=PRETO)
        d.text((MARGEM, 350), "a favorite?", font=fonte("Bold", 120), fill=self.dest)
        y = 580
        f = fonte("Medium", 42)
        for i, l in enumerate(["Tap the link in our bio", "Pick the deal number"], 1):
            r = 32
            d.ellipse([MARGEM, y, MARGEM + 2 * r, y + 2 * r], fill=PRETO)
            texto_centro(d, y + 6, str(i), fonte("Bold", 38), BRANCO, w=2 * MARGEM + 2 * r)
            d.text((MARGEM + 2 * r + 24, y + 6), l, font=f, fill=PRETO)
            y += 96
        url = f"{self.site}/number"
        d.rectangle([MARGEM, y + 10, W - MARGEM, y + 110], fill=PRETO)
        fu = fonte_que_cabe(d, url, "Bold", 42, W - 2 * MARGEM - 60)
        d.text((MARGEM + 30, y + 32), url, font=fu, fill=self.dest)
        self._rodape_final(d, PRETO, (110, 110, 110))
        return img

    def _rodape_final(self, d, cor, suave, cor_link=None):
        extra = self.cfg["legenda"].get("chamada_extra", "")
        if extra:
            link = self.cfg["legenda"].get("chamada_extra_link", "").replace("https://", "")
            d.text((MARGEM, H - 330), extra, font=fonte_que_cabe(d, extra, "Medium", 32, W - 2 * MARGEM), fill=cor)
            d.text((MARGEM, H - 285), link, font=fonte("Bold", 32), fill=cor_link or self.dest)
        d.text((MARGEM, H - 220), "Prices and availability may change at any time.", font=fonte("Regular", 28), fill=suave)
        d.text((MARGEM, H - 160), self.cfg["marca"]["arroba"], font=fonte("Bold", 56), fill=cor)


# =====================================================================
#  Estilo 3 — "laranja": fundo laranja, cartões com sombra preta (noite)
# =====================================================================
class SlidesLaranja(SlidesClaro):
    titulo = ("TONIGHT'S", "DEALS")

    def _base(self):
        img = Image.new("RGB", (W, H), self.dest)
        d = ImageDraw.Draw(img)
        # listras diagonais discretas no canto
        sobre = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sobre)
        for i in range(-2, 8):
            x = W - 420 + i * 70
            ds.polygon([(x, 0), (x + 28, 0), (x + 28 - 300, 300), (x - 300, 300)], fill=(0, 0, 0, 22))
        img.paste(sobre, (0, 0), sobre)
        return img, ImageDraw.Draw(img)

    def _marca(self, d, y=MARGEM, cor=None):
        d.text((MARGEM, y), self.cfg["marca"]["nome"].upper(), font=fonte("Bold", 30), fill=cor or PRETO)

    def capa(self, ofertas, quando):
        img, d = self._base()
        self._marca(d)
        t1, t2 = self.titulo
        f = fonte_que_cabe(d, t1, "Bold", 170, W - 2 * MARGEM)
        d.text((MARGEM, 170), t1, font=f, fill=PRETO)
        f2 = fonte_que_cabe(d, t2, "Bold", 230, W - 2 * MARGEM)
        d.text((MARGEM, 330), t2, font=f2, fill=BRANCO)
        d.text((MARGEM, 610), data_extenso(quando), font=fonte("Medium", 42), fill=PRETO)
        maior = max((o["desconto"] or 0) for o in ofertas)
        if maior:
            pill(d, MARGEM, 690, f"up to {maior}% OFF", fonte("Bold", 56), PRETO, BRANCO, pad_x=36, pad_y=18)
        thumbs = [o for o in ofertas if o.get("_img")][:4]
        lado, gap = 200, 34
        total = len(thumbs) * lado + max(len(thumbs) - 1, 0) * gap
        x, y = (W - total) // 2 - 7, 900
        for o in thumbs:
            sombra_dura(d, (x, y, x + lado, y + lado), 24, PRETO)
            d.rounded_rectangle([x, y, x + lado, y + lado], radius=24, fill=BRANCO, outline=PRETO, width=5)
            t = caber(o["_img"], lado - 40, lado - 40)
            img.paste(t, (x + (lado - t.width) // 2, y + (lado - t.height) // 2))
            x += lado + gap
        n = len(ofertas)
        f = fonte("Bold", 36)
        rod = f"{n} hand-picked deal{'s' if n > 1 else ''}  •  swipe"
        tw = d.textlength(rod, font=f)
        x0 = (W - tw - 60) / 2
        d.text((x0, H - 130), rod, font=f, fill=PRETO)
        seta(d, x0 + tw + 20, H - 105, BRANCO)
        return img

    def produto(self, o):
        img, d = self._base()
        self._marca(d)
        cx0, cy0, cx1, cy1 = MARGEM, 140, W - MARGEM - 14, 690
        sombra_dura(d, (cx0, cy0, cx1, cy1), 36, PRETO, desloc=16)
        d.rounded_rectangle([cx0, cy0, cx1, cy1], radius=36, fill=BRANCO, outline=PRETO, width=6)
        if o.get("_img") is not None:
            t = caber(o["_img"], cx1 - cx0 - 100, cy1 - cy0 - 100)
            img.paste(t, (cx0 + (cx1 - cx0 - t.width) // 2, cy0 + (cy1 - cy0 - t.height) // 2))
        # número em círculo preto
        r = 62
        cx, cy = cx0 + 30 + r - 40, cy0 + 30 + r - 40
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PRETO)
        f = fonte_que_cabe(d, f"#{o['numero']}", "Bold", 48, 2 * r - 20)
        texto_centro(d, cy - 34, f"#{o['numero']}", f, self.dest, w=2 * cx)
        if o.get("desconto"):
            f = fonte("Bold", 58)
            txt = f"-{o['desconto']}%"
            tw = d.textlength(txt, font=f)
            x1, y0 = cx1 + 10, cy0 - 30
            d.rounded_rectangle([x1 - tw - 60, y0, x1, y0 + 100], radius=20, fill=BRANCO, outline=PRETO, width=5)
            d.text((x1 - tw - 30, y0 + 12), txt, font=f, fill=PRETO)

        y = 735
        if o.get("loja"):
            d.text((MARGEM, y), o["loja"].upper(), font=fonte("Bold", 28), fill=BRANCO)
            y += 44
        f_nome = fonte("Bold", 48)
        for linha in quebrar(d, o["produto"], f_nome, W - 2 * MARGEM, max_linhas=2):
            d.text((MARGEM, y), linha, font=f_nome, fill=PRETO)
            y += 64
        y += 18
        # bloco preto do preço
        f_por = fonte("Bold", 100)
        preco = moeda(o["preco_por"])
        tw = d.textlength(preco, font=f_por)
        d.rounded_rectangle([MARGEM, y, MARGEM + tw + 70, y + 140], radius=26, fill=PRETO)
        d.text((MARGEM + 35, y + 4), preco, font=f_por, fill=BRANCO)
        if o.get("preco_de") and o["preco_de"] > o["preco_por"]:
            f_de = fonte("Medium", 40)
            x = MARGEM + tw + 100
            txt = moeda(o["preco_de"])
            d.text((x, y + 20), "was", font=fonte("Medium", 30), fill=PRETO)
            d.text((x, y + 56), txt, font=f_de, fill=PRETO)
            d.line([x, y + 82, x + d.textlength(txt, font=f_de), y + 82], fill=PRETO, width=4)
        y += 170
        selos(d, o, MARGEM, y, [(PRETO, BRANCO), (BRANCO, PRETO), (PRETO, self.dest)])
        link = f"{self.site}/{o['numero']}"
        d.line([MARGEM, H - 140, W - MARGEM, H - 140], fill=PRETO, width=3)
        f = fonte_que_cabe(d, link, "Bold", 38, W - 2 * MARGEM - 260)
        d.text((MARGEM, H - 110), link, font=f, fill=PRETO)
        f2 = fonte("Medium", 30)
        d.text((W - MARGEM - d.textlength("or link in bio", font=f2), H - 102), "or link in bio", font=f2, fill=BRANCO)
        return img

    def final(self, ofertas):
        img, d = self._base()
        self._marca(d)
        d.text((MARGEM, 200), "Grab yours", font=fonte("Bold", 120), fill=PRETO)
        d.text((MARGEM, 340), "tonight.", font=fonte("Bold", 120), fill=BRANCO)
        y = 580
        f = fonte("Medium", 42)
        for i, l in enumerate(["Tap the link in our bio", "Pick the deal number"], 1):
            d.text((MARGEM, y), f"{i}.", font=fonte("Bold", 42), fill=BRANCO)
            d.text((MARGEM + 60, y), l, font=f, fill=PRETO)
            y += 80
        url = f"{self.site}/number"
        box = (MARGEM, y + 20, W - MARGEM - 14, y + 120)
        sombra_dura(d, box, 20, PRETO, desloc=10)
        d.rounded_rectangle(box, radius=20, fill=BRANCO, outline=PRETO, width=5)
        fu = fonte_que_cabe(d, url, "Bold", 42, W - 2 * MARGEM - 80)
        d.text((MARGEM + 30, y + 44), url, font=fu, fill=PRETO)
        self._rodape_final(d, PRETO, (60, 30, 15), cor_link=BRANCO)
        return img


# =====================================================================
#  Estilo 4 — "colorido": fundo em degradê vivo (muda todo dia) e o
#  produto em destaque já na capa. Usado no post único do dia.
# =====================================================================
PALETAS = [  # (cor de cima, cor de baixo, destaque)
    ((255, 94, 58), (255, 42, 104), (255, 230, 80)),    # laranja → rosa
    ((0, 176, 255), (122, 66, 255), (255, 230, 80)),    # azul → roxo
    ((0, 200, 150), (0, 120, 220), (255, 236, 100)),    # verde-água → azul
    ((255, 70, 150), (140, 60, 255), (255, 236, 100)),  # pink → roxo
    ((255, 150, 0), (255, 60, 60), (255, 255, 255)),    # amarelo-laranja → vermelho
    ((40, 200, 90), (0, 150, 200), (255, 236, 100)),    # verde → azul
]


def _degrade(c1, c2):
    topo = Image.new("RGB", (W, H), c1)
    base = Image.new("RGB", (W, H), c2)
    mascara = Image.linear_gradient("L").resize((W, H))
    img = Image.composite(base, topo, mascara)
    sobre = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sobre)
    ds.ellipse([W - 420, -300, W + 300, 420], fill=(255, 255, 255, 40))
    ds.ellipse([-320, H - 380, 360, H + 300], fill=(255, 255, 255, 30))
    for i in range(14):  # confetes
        x = (i * 173) % W
        y = (i * 311) % (H // 2)
        r = 8 + (i % 3) * 5
        ds.ellipse([x, y, x + r, y + r], fill=(255, 255, 255, 70))
    img.paste(sobre, (0, 0), sobre)
    return img


def _cartao(img, box, raio=44):
    """Cartão branco com sombra suave."""
    from PIL import ImageFilter
    x0, y0, x1, y1 = box
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([x0 + 6, y0 + 22, x1 + 6, y1 + 22], radius=raio, fill=(0, 0, 0, 90))
    sombra = sombra.filter(ImageFilter.GaussianBlur(22))
    img.paste(sombra, (0, 0), sombra)
    ImageDraw.Draw(img).rounded_rectangle(box, radius=raio, fill=BRANCO)


def _selo_desconto(d, cx, cy, r, txt, fundo, cor):
    import math
    pontos = []
    for i in range(32):
        a = math.pi * 2 * i / 32
        rr = r if i % 2 == 0 else r * 0.86
        pontos.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pontos, fill=fundo)
    f = fonte_que_cabe(d, txt, "Bold", 64, r * 1.5)
    tw = d.textlength(txt, font=f)
    a_, _ = f.getmetrics()
    d.text((cx - tw / 2, cy - a_ / 2 - 6), txt, font=f, fill=cor)


class SlidesColorido(SlidesClaro):
    def __init__(self, cfg: dict):
        super().__init__(cfg)
        from datetime import date
        self.c1, self.c2, self.hi = PALETAS[date.today().toordinal() % len(PALETAS)]

    def _base(self):
        img = _degrade(self.c1, self.c2)
        return img, ImageDraw.Draw(img)

    def _marca(self, d, y=MARGEM, cor=None):
        d.text((MARGEM, y), self.cfg["marca"]["nome"].upper(), font=fonte("Bold", 30), fill=cor or BRANCO)

    def capa(self, ofertas, quando):
        img, d = self._base()
        self._marca(d, y=56)
        import os
        titulo = os.environ.get("TITULO_CAPA", "").strip().upper() or "TODAY'S DEALS"
        d.text((MARGEM, 100), titulo, font=fonte_que_cabe(d, titulo, "Bold", 92, W - 2 * MARGEM), fill=BRANCO)
        d.text((MARGEM, 215), data_extenso(quando), font=fonte("Medium", 38), fill=BRANCO)

        com_foto = [o for o in ofertas if o.get("_img") is not None]
        heroi = max(com_foto or ofertas, key=lambda o: o.get("desconto") or 0)
        # produto principal grande
        box = (MARGEM, 300, W - MARGEM, 900)
        _cartao(img, box)
        d = ImageDraw.Draw(img)
        if heroi.get("_img") is not None:
            t = caber(heroi["_img"], box[2] - box[0] - 90, box[3] - box[1] - 90)
            img.paste(t, (box[0] + (box[2] - box[0] - t.width) // 2, box[1] + (box[3] - box[1] - t.height) // 2))
        if heroi.get("desconto"):
            _selo_desconto(d, box[2] - 40, box[1] + 30, 118, f"-{heroi['desconto']}%", self.hi, PRETO)
        pill(d, box[0] + 28, box[1] + 28, f"#{heroi['numero']}", fonte("Bold", 40), PRETO, BRANCO)

        # os outros produtos em miniatura
        outros = [o for o in com_foto if o is not heroi][:3]
        if outros:
            lado, gap = 236, 36
            total = len(outros) * lado + (len(outros) - 1) * gap
            x = (W - total) // 2
            y = 950
            for o in outros:
                _cartao(img, (x, y, x + lado, y + lado), raio=32)
                t = caber(o["_img"], lado - 36, lado - 36)
                img.paste(t, (x + (lado - t.width) // 2, y + (lado - t.height) // 2))
                d = ImageDraw.Draw(img)
                if o.get("desconto"):
                    pill(d, x + 10, y + 10, f"-{o['desconto']}%", fonte("Bold", 28), self.hi, PRETO, pad_x=14, pad_y=8)
                x += lado + gap
        n = len(ofertas)
        f = fonte("Bold", 36)
        rod = f"{n} hand-picked deal{'s' if n > 1 else ''}  •  swipe"
        tw = d.textlength(rod, font=f)
        x0 = (W - tw - 60) / 2
        d.text((x0, H - 100), rod, font=f, fill=BRANCO)
        seta(d, x0 + tw + 20, H - 75, self.hi)
        return img

    def produto(self, o):
        img, d = self._base()
        self._marca(d, y=56)
        box = (MARGEM, 120, W - MARGEM, 820)
        _cartao(img, box)
        d = ImageDraw.Draw(img)
        if o.get("_img") is not None:
            t = caber(o["_img"], box[2] - box[0] - 90, box[3] - box[1] - 90)
            img.paste(t, (box[0] + (box[2] - box[0] - t.width) // 2, box[1] + (box[3] - box[1] - t.height) // 2))
        else:
            f = fonte("Bold", 48)
            texto_centro(d, (box[1] + box[3]) / 2 - 30, "photo at link", f, (180, 180, 180))
        pill(d, box[0] + 28, box[1] + 28, f"#{o['numero']}", fonte("Bold", 40), PRETO, BRANCO)
        if o.get("desconto"):
            _selo_desconto(d, box[2] - 40, box[1] + 30, 108, f"-{o['desconto']}%", self.hi, PRETO)

        y = 858
        if o.get("loja"):
            d.text((MARGEM, y), o["loja"].upper(), font=fonte("Bold", 28), fill=BRANCO)
            y += 42
        f_nome = fonte("Bold", 46)
        for linha in quebrar(d, o["produto"], f_nome, W - 2 * MARGEM, max_linhas=2):
            d.text((MARGEM, y), linha, font=f_nome, fill=BRANCO)
            y += 60
        y += 16
        f_por = fonte("Bold", 92)
        preco = moeda(o["preco_por"])
        tw = d.textlength(preco, font=f_por)
        d.rounded_rectangle([MARGEM, y, MARGEM + tw + 64, y + 128], radius=28, fill=BRANCO)
        d.text((MARGEM + 32, y + 4), preco, font=f_por, fill=self.c2)
        if o.get("preco_de") and o["preco_de"] > o["preco_por"]:
            f_de = fonte("Medium", 38)
            x = MARGEM + tw + 96
            txt = moeda(o["preco_de"])
            d.text((x, y + 16), "was", font=fonte("Medium", 28), fill=BRANCO)
            d.text((x, y + 52), txt, font=f_de, fill=BRANCO)
            d.line([x, y + 76, x + d.textlength(txt, font=f_de), y + 76], fill=BRANCO, width=4)
        y += 150
        selos(d, o, MARGEM, y, [(PRETO, self.hi), (BRANCO, PRETO), (PRETO, BRANCO)])
        link = f"{self.site}/{o['numero']}"
        f = fonte_que_cabe(d, link, "Bold", 36, W - 2 * MARGEM - 260)
        d.text((MARGEM, H - 92), link, font=f, fill=BRANCO)
        f2 = fonte("Medium", 30)
        d.text((W - MARGEM - d.textlength("or link in bio", font=f2), H - 86), "or link in bio", font=f2, fill=self.hi)
        return img

    def final(self, ofertas):
        img, d = self._base()
        self._marca(d)
        d.text((MARGEM, 200), "See one", font=fonte("Bold", 116), fill=BRANCO)
        d.text((MARGEM, 336), "you like?", font=fonte("Bold", 116), fill=self.hi)
        y = 570
        f = fonte("Medium", 44)
        for i, l in enumerate(["Tap the link in our bio", "Pick the deal number"], 1):
            d.text((MARGEM, y), f"{i}.", font=fonte("Bold", 44), fill=self.hi)
            d.text((MARGEM + 60, y), l, font=f, fill=BRANCO)
            y += 80
        url = f"{self.site}/number"
        box = (MARGEM, y + 20, W - MARGEM, y + 120)
        _cartao(img, box, raio=24)
        d = ImageDraw.Draw(img)
        fu = fonte_que_cabe(d, url, "Bold", 42, W - 2 * MARGEM - 80)
        d.text((MARGEM + 30, y + 44), url, font=fu, fill=self.c2)
        self._rodape_final(d, BRANCO, BRANCO, cor_link=self.hi)
        return img


ESTILOS = {"classico": Slides, "claro": SlidesClaro, "laranja": SlidesLaranja, "colorido": SlidesColorido}


def estilo_do_horario(cfg: dict) -> str:
    """Escolhe o design pelo horário de Brasília (config: estilos_por_horario)."""
    import os
    from datetime import datetime
    from zoneinfo import ZoneInfo
    if os.environ.get("ESTILO") in ESTILOS:
        return os.environ["ESTILO"]
    hora = datetime.now(ZoneInfo("America/Sao_Paulo")).hour
    escolha = "classico"
    for h, nome in sorted((cfg.get("estilos_por_horario") or {}).items(), key=lambda x: int(x[0])):
        if hora >= int(h):
            escolha = nome
    return escolha if escolha in ESTILOS else "classico"


def gerar_carrossel(cfg: dict, ofertas: list[dict], pasta: Path, quando) -> list[Path]:
    pasta.mkdir(parents=True, exist_ok=True)
    for o in ofertas:
        if o.get("_img") is None:
            o["_img"] = carregar_imagem_produto(o.get("imagem", ""))
    estilo = estilo_do_horario(cfg)
    print(f"Design do post: {estilo}")
    s = ESTILOS[estilo](cfg)
    slides = [s.capa(ofertas, quando)] + [s.produto(o) for o in ofertas] + [s.final(ofertas)]
    arquivos = []
    for i, im in enumerate(slides, 1):
        p = pasta / f"{i:02d}.jpg"
        im.save(p, "JPEG", quality=92, optimize=True)
        arquivos.append(p)
    for o in ofertas:
        o.pop("_img", None)
    return arquivos
