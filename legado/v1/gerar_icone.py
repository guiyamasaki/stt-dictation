"""Gera o icone do STT Dictation (icone.ico) — microfone azul em varios tamanhos."""
from PIL import Image, ImageDraw
from pathlib import Path

AQUI = Path(__file__).parent
AZUL = (100, 180, 255, 255)

def desenhar(tam):
    # desenha em 256x256 e reduz (fica mais suave)
    B = 1024
    i = Image.new("RGBA", (B, B), (0, 0, 0, 0))
    d = ImageDraw.Draw(i)
    d.rounded_rectangle([B*0.32, B*0.10, B*0.68, B*0.58], radius=B*0.18, fill=AZUL)
    d.rounded_rectangle([B*0.44, B*0.54, B*0.56, B*0.76], radius=B*0.04, fill=AZUL)
    d.rounded_rectangle([B*0.28, B*0.74, B*0.72, B*0.82], radius=B*0.04, fill=AZUL)
    return i.resize((tam, tam), Image.LANCZOS)

img = desenhar(256)
img.save(AQUI / "icone.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
img.save(AQUI / "icone.png")
print("OK:", AQUI / "icone.ico")
