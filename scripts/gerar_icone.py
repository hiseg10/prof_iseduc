# -*- coding: utf-8 -*-
"""Gera o ícone do prof_iseduc inspirado no portal iSEDUC Escola.

Saída: assets/prof_iseduc.png (512/1024) e assets/prof_iseduc.ico multi-resolução.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
FONT_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")
FONT_SCRIPT = Path(r"C:\Windows\Fonts\segoescb.ttf")

VERDE_TOPO = (68, 178, 75)
VERDE_BASE = (38, 139, 58)
VERDE_ESCURO = (25, 96, 42)
AZUL = (24, 99, 168)
AZUL_ESCURO = (15, 70, 125)
AZUL_CLARO = (49, 131, 201)
AMARELO = (245, 184, 12)
AMARELO_ESCURO = (211, 148, 0)
BRANCO = (255, 255, 255)


def _fonte(caminho: Path, tamanho: int) -> ImageFont.FreeTypeFont:
    for opcao in (caminho, Path(r"C:\Windows\Fonts\arialbd.ttf"),
                  Path(r"C:\Windows\Fonts\segoeuib.ttf")):
        if opcao.exists():
            try:
                return ImageFont.truetype(str(opcao), tamanho)
            except Exception:
                continue
    return ImageFont.load_default()


def _estrela(cx: float, cy: float, r_ext: float, r_int: float, pontas: int = 5) -> list[tuple[float, float]]:
    pts = []
    for i in range(pontas * 2):
        ang = -math.pi / 2 + i * math.pi / pontas
        r = r_ext if i % 2 == 0 else r_int
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def _gradiente_verde(tamanho: int) -> Image.Image:
    img = Image.new("RGB", (tamanho, tamanho))
    px = img.load()
    for y in range(tamanho):
        t = y / max(1, tamanho - 1)
        cor = tuple(int(VERDE_TOPO[i] * (1 - t) + VERDE_BASE[i] * t) for i in range(3))
        for x in range(tamanho):
            # leve brilho diagonal
            b = int(10 * (1 - (x / tamanho * 0.6 + y / tamanho * 0.4)))
            px[x, y] = tuple(max(0, min(255, cor[i] + b)) for i in range(3))
    return img


def gerar(tamanho: int = 1024) -> Image.Image:
    escala = tamanho / 1024.0
    base = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))

    # Fundo verde com cantos arredondados
    grad = _gradiente_verde(tamanho).convert("RGBA")
    mascara = Image.new("L", (tamanho, tamanho), 0)
    md = ImageDraw.Draw(mascara)
    margem = int(14 * escala)
    raio = int(190 * escala)
    md.rounded_rectangle((margem, margem, tamanho - margem, tamanho - margem),
                         radius=raio, fill=255)
    base.paste(grad, (0, 0), mascara)

    d = ImageDraw.Draw(base)

    # Sombra do livro
    sombra = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sombra)
    livro_sombra = [
        (160, 290), (505, 348), (505, 585), (160, 535),
    ]
    sd.polygon([(x * escala, (y + 22) * escala) for x, y in livro_sombra], fill=(0, 0, 0, 70))
    sombra = sombra.filter(ImageFilter.GaussianBlur(int(14 * escala)))
    base.alpha_composite(sombra)
    d = ImageDraw.Draw(base)

    # Capa/contorno do livro
    capa = [
        (126, 272), (500, 336), (524, 330), (898, 264),
        (898, 518), (524, 574), (500, 580), (126, 512),
    ]
    d.polygon([(x * escala, y * escala) for x, y in capa], fill=AZUL_ESCURO)

    # Página esquerda (azul)
    esquerda = [(150, 278), (492, 334), (492, 548), (150, 492)]
    d.polygon([(x * escala, y * escala) for x, y in esquerda], fill=AZUL)
    # Faixa de brilho na página esquerda
    d.polygon([(x * escala, y * escala) for x, y in
               [(150, 278), (492, 334), (492, 372), (150, 318)]],
              fill=AZUL_CLARO)
    # Lombada
    d.polygon([(x * escala, y * escala) for x, y in
               [(492, 334), (532, 334), (532, 548), (492, 548)]],
              fill=(13, 57, 100))
    d.line([(512 * escala, 340 * escala), (512 * escala, 546 * escala)],
           fill=(9, 42, 76), width=max(2, int(8 * escala)))

    # Página direita (verde + amarelo, inspirada no logo iSEDUC)
    direita_verde = [(532, 334), (874, 274), (874, 386), (532, 438)]
    d.polygon([(x * escala, y * escala) for x, y in direita_verde], fill=(41, 148, 71))
    direita_amarela = [(532, 438), (874, 386), (874, 486), (532, 548)]
    d.polygon([(x * escala, y * escala) for x, y in direita_amarela], fill=AMARELO)
    d.line([(532 * escala, 438 * escala), (874 * escala, 386 * escala)],
           fill=AMARELO_ESCURO, width=max(2, int(6 * escala)))
    # Brilho superior da página direita
    d.polygon([(x * escala, y * escala) for x, y in
               [(532, 334), (874, 274), (874, 302), (532, 364)]],
              fill=(75, 181, 100))

    # Estrela branca na página esquerda
    pontos = _estrela(306, 414, 112, 47)
    d.polygon([(x * escala, y * escala) for x, y in pontos], fill=BRANCO)
    # sombra suave da estrela
    d.line([(x * escala, (y + 5) * escala) for x, y in pontos + [pontos[0]]],
           fill=(0, 0, 0, 45), width=max(2, int(4 * escala)))

    # Texto "Prof. iSEDUC": "Prof." em script + "iSEDUC" em negrito (estilo portal)
    tamanho_s, tamanho_b = 150, 150
    while True:
        fonte_script = _fonte(FONT_SCRIPT, int(tamanho_s * escala))
        fonte_titulo = _fonte(FONT_BOLD, int(tamanho_b * escala))
        w_script = d.textlength("Prof.", font=fonte_script)
        w_bold = d.textlength("iSEDUC", font=fonte_titulo)
        espaco = 28 * escala
        if (w_script + espaco + w_bold) <= 900 * escala or tamanho_s <= 80:
            break
        tamanho_s -= 4
        tamanho_b -= 4
    total = w_script + espaco + w_bold
    x_base = (tamanho - total) / 2
    y_base = int(805 * escala)
    partes = [
        (x_base, "Prof.", fonte_script),
        (x_base + w_script + espaco, "iSEDUC", fonte_titulo),
    ]
    # sombra
    for x, texto, fonte in partes:
        d.text((x + int(5 * escala), y_base + int(8 * escala)), texto, font=fonte,
               fill=(0, 0, 0, 80), anchor="ls")
    # texto principal
    for x, texto, fonte in partes:
        d.text((x, y_base), texto, font=fonte, fill=BRANCO,
               stroke_width=max(1, int(3 * escala)), stroke_fill=VERDE_ESCURO, anchor="ls")

    return base


def main() -> None:
    from PIL import ImageFilter  # noqa: F401 (usado em gerar via global)
    ASSETS.mkdir(parents=True, exist_ok=True)
    grande = gerar(1024)
    grande.save(ASSETS / "prof_iseduc.png")
    grande.resize((512, 512), Image.LANCZOS).save(ASSETS / "prof_iseduc_512.png")
    # ICO multi-resolução (16..256)
    grande.save(
        ASSETS / "prof_iseduc.ico",
        format="ICO",
        sizes=[(256, 256), (128, 128), (96, 96), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)],
    )
    print("Ícone gerado em:", ASSETS)


if __name__ == "__main__":
    main()
