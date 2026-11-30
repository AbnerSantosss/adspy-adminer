# -*- coding: utf-8 -*-
"""Converte as artes geradas na Avello (PNG) nos formatos do assistente Inno Setup.

Uso: python gerar_arte.py   (precisa de Pillow; roda uma vez, os arquivos gerados vão para o git)
Entra: minerus-instalador-painel.png (1024x1536) e minerus-instalador-icone.png (quadrado, fundo branco).
Sai:   painel-<escala>.bmp (lateral do assistente, 5 escalas de tela), cabecalho-<escala>.bmp (canto do
       cabeçalho) e minerus-instalador.ico (ícone do instalador, 16 a 256 px, fundo transparente).
"""
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
PAINEL = [(164, 314), (205, 393), (246, 471), (328, 628), (410, 785)]   # 100, 125, 150, 200, 250 %
CABECALHO = [55, 69, 83, 110, 138]
FUNDO = (4, 14, 18)  # mesmo tom escuro da arte


def icone_transparente() -> Image.Image:
    img = Image.open(AQUI / "minerus-instalador-icone.png").convert("RGBA")
    # Tira o branco de fora do quadrado arredondado, a partir dos quatro cantos.
    w, h = img.size
    for canto in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        ImageDraw.floodfill(img, canto, (255, 255, 255, 0), thresh=60)
    # Suaviza o halo claro que sobra na borda: pixel quase branco vira transparente proporcional.
    px = img.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a and min(r, g, b) > 200:
                px[x, y] = (r, g, b, int(a * (255 - min(r, g, b)) / 55))
    caixa = img.getbbox()
    img = img.crop(caixa)
    lado = max(img.size)
    quadro = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    quadro.paste(img, ((lado - img.width) // 2, (lado - img.height) // 2))
    return quadro


def main() -> None:
    painel = Image.open(AQUI / "minerus-instalador-painel.png").convert("RGB")
    W, H = painel.size
    largura = round(H * 164 / 314)
    esq = (W - largura) // 2
    painel = painel.crop((esq, 0, esq + largura, H))
    for i, tam in enumerate(PAINEL):
        painel.resize(tam, Image.LANCZOS).save(AQUI / f"painel-{i}.bmp")

    ic = icone_transparente()
    ic.save(AQUI / "minerus-instalador.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    ic.resize((512, 512), Image.LANCZOS).save(AQUI / "minerus-instalador.png")
    for i, s in enumerate(CABECALHO):
        base = Image.new("RGBA", (s, s), FUNDO + (255,))
        base.alpha_composite(ic.resize((s, s), Image.LANCZOS))
        base.convert("RGB").save(AQUI / f"cabecalho-{i}.bmp")
    print("OK:", sorted(p.name for p in AQUI.glob("*.bmp")), "e minerus-instalador.ico")


if __name__ == "__main__":
    main()
