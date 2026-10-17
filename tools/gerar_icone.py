"""Gera o icone do app (assets/icone.ico) — microfone azul em varios tamanhos."""
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parents[1]
AZUL = (100, 180, 255, 255)
AZUL_ESCURO = (46, 110, 170, 255)


def desenhar(cor, tam: int = 256, fundo: bool = False) -> Image.Image:
    B = 1024
    img = Image.new("RGBA", (B, B), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if fundo:
        d.ellipse([0, 0, B, B], fill=(28, 32, 38, 255))
    d.rounded_rectangle([B * 0.32, B * 0.10, B * 0.68, B * 0.58], radius=B * 0.18, fill=cor)
    d.rounded_rectangle([B * 0.44, B * 0.54, B * 0.56, B * 0.76], radius=B * 0.04, fill=cor)
    d.rounded_rectangle([B * 0.28, B * 0.74, B * 0.72, B * 0.82], radius=B * 0.04, fill=cor)
    return img.resize((tam, tam), Image.LANCZOS)


def salvar(img: Image.Image, nome: str) -> None:
    destino = RAIZ / "assets" / nome
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.suffix == ".ico":
        img.save(destino, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    else:
        img.save(destino)
    print("gravado:", destino)


if __name__ == "__main__":
    salvar(desenhar(AZUL), "icone.ico")
    salvar(desenhar(AZUL), "icone.png")
    salvar(desenhar((255, 120, 120, 255)), "gravando.png")   # vermelho: gravando
    salvar(desenhar((150, 200, 255, 255)), "processando.png")
