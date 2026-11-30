#!/usr/bin/env python3
"""
Aplica a identidade visual do perfil GTA Agora a um vídeo de gameplay.

Layout (1080x1920), igual aos vídeos do perfil:
  - fundo: a própria gameplay desfocada e escurecida;
  - topo: barra de progresso, selo "GTA AGORA · siga pra mais",
    "PASSO N" em degradê e o título do passo em branco;
  - meio: janela com a gameplay, borda ciano em cima e rosa embaixo;
  - base: etiqueta de local (ciano) e card com a dica do passo.

Os textos de cada trecho ficam num arquivo JSON (veja identidade/exemplo_furacoes.json).

Uso:
    python identidade.py gameplay.mp4 identidade/exemplo_furacoes.json -o final.mp4 \
        --audio narrado.mp4
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).resolve().parent / "identidade"
ANTON = str(AQUI / "fontes" / "Anton-Regular.ttf")
MONTSERRAT = str(AQUI / "fontes" / "Montserrat-VF.ttf")
SELO = AQUI / "selo_gta_agora.png"

L, A = 1080, 1920
JANELA_Y, JANELA_H = 562, 783            # área da gameplay
CIANO = (34, 211, 238)
ROSA = (255, 45, 140)
LARANJA = (255, 170, 60)
FUNDO_CARD = (16, 8, 40, 235)
ICONES = {  # símbolo -> cor do círculo
    "!": ROSA, "+": CIANO, "✓": CIANO, "$": LARANJA, "★": ROSA,
}


def fonte_montserrat(tamanho: int, peso: str = "Bold") -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(MONTSERRAT, tamanho)
    try:
        f.set_variation_by_name(peso)
    except Exception:
        pass
    return f


def texto_degrade(img: Image.Image, xy_centro: tuple[int, int], texto: str,
                  tamanho: int) -> None:
    """Título em degradê laranja→rosa com sombra ciano deslocada (estilo do perfil)."""
    f = ImageFont.truetype(ANTON, tamanho)
    x0, y0, x1, y1 = f.getbbox(texto)
    w, h = x1 - x0, y1 - y0
    x = xy_centro[0] - w // 2 - x0
    y = xy_centro[1] - h // 2 - y0
    # sombra ciano
    ImageDraw.Draw(img).text((x + 6, y + 6), texto, font=f, fill=CIANO + (255,))
    # máscara do texto + degradê vertical
    mascara = Image.new("L", img.size, 0)
    ImageDraw.Draw(mascara).text((x, y), texto, font=f, fill=255)
    grad = Image.new("RGBA", img.size)
    gd = ImageDraw.Draw(grad)
    topo, base = y + y0, y + y1
    for yy in range(max(0, topo), min(img.size[1], base + 1)):
        k = (yy - topo) / max(1, base - topo)
        cor = tuple(int(LARANJA[i] * (1 - k) + ROSA[i] * k) for i in range(3))
        gd.line([(0, yy), (img.size[0], yy)], fill=cor + (255,))
    img.paste(grad, (0, 0), mascara)


def texto_branco(img: Image.Image, xy_centro: tuple[int, int], texto: str,
                 tamanho: int, largura_max: int = 1000) -> None:
    f = ImageFont.truetype(ANTON, tamanho)
    while f.getlength(texto) > largura_max and tamanho > 40:
        tamanho -= 4
        f = ImageFont.truetype(ANTON, tamanho)
    x0, y0, x1, y1 = f.getbbox(texto)
    x = xy_centro[0] - (x1 - x0) // 2 - x0
    y = xy_centro[1] - (y1 - y0) // 2 - y0
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).text((x + 4, y + 6), texto, font=f, fill=(20, 0, 40, 230))
    img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(3)))
    ImageDraw.Draw(img).text((x, y), texto, font=f, fill=(255, 255, 255, 255),
                             stroke_width=3, stroke_fill=(20, 0, 40, 255))


def etiqueta(img: Image.Image, y: int, texto: str) -> int:
    """Etiqueta de local com ícone de pino. Devolve a altura usada."""
    f = fonte_montserrat(40, "Bold")
    w = int(f.getlength(texto)) + 150
    w = min(w, 1000)
    x = (L - w) // 2
    h = 78
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=FUNDO_CARD,
                        outline=CIANO + (255,), width=4)
    # pino
    cx, cy = x + 46, y + h // 2 - 4
    d.ellipse((cx - 15, cy - 17, cx + 15, cy + 13), fill=CIANO + (255,))
    d.polygon([(cx - 13, cy + 2), (cx + 13, cy + 2), (cx, cy + 26)], fill=CIANO + (255,))
    d.ellipse((cx - 6, cy - 8, cx + 6, cy + 4), fill=FUNDO_CARD)
    d.text((x + 88, y + h // 2), texto, font=f, fill=CIANO + (255,), anchor="lm")
    return h


def card(img: Image.Image, y: int, texto: str, icone: str = "+") -> int:
    f = fonte_montserrat(44, "SemiBold")
    linhas = textwrap.wrap(texto, 34)
    alt_linha = 56
    h = max(130, 44 + alt_linha * len(linhas))
    x0, x1 = 62, L - 62
    d = ImageDraw.Draw(img)
    cor = ICONES.get(icone, CIANO)
    d.rounded_rectangle((x0, y, x1, y + h), radius=34, fill=FUNDO_CARD,
                        outline=cor + (255,), width=4)
    cx, cy, r = x0 + 70, y + h // 2, 42
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=cor + (255,))
    if icone == "★":  # a fonte não tem a estrela: desenha um polígono
        import math
        pts = []
        for k in range(10):
            rr = 24 if k % 2 == 0 else 10
            ang = -math.pi / 2 + k * math.pi / 5
            pts.append((cx + rr * math.cos(ang), cy + 2 + rr * math.sin(ang)))
        d.polygon(pts, fill=(16, 8, 40, 255))
    else:
        d.text((cx, cy + 2), icone, font=fonte_montserrat(52, "ExtraBold"),
               fill=(16, 8, 40, 255), anchor="mm")
    ty = y + (h - alt_linha * len(linhas)) // 2
    for i, linha in enumerate(linhas):
        d.text((x0 + 140, ty + i * alt_linha), linha, font=f, fill=(255, 255, 255, 255))
    return h


def botao(img: Image.Image, y: int, texto: str) -> None:
    f = ImageFont.truetype(ANTON, 54)
    w = int(f.getlength(texto)) + 120
    x = (L - w) // 2
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x, y, x + w, y + 92), radius=46, fill=ROSA + (255,))
    d.text((L // 2, y + 46), texto, font=f, fill=(255, 255, 255, 255), anchor="mm")


def camada(trecho: dict) -> Image.Image:
    """Desenha topo + base de um trecho numa imagem transparente 1080x1920."""
    img = Image.new("RGBA", (L, A), (0, 0, 0, 0))
    if trecho.get("chamada"):          # abertura: chamada pequena + título degradê
        ImageDraw.Draw(img).text((L // 2, 345), trecho["chamada"],
                                 font=fonte_montserrat(44, "ExtraBold"),
                                 fill=CIANO + (255,), anchor="mm")
        texto_degrade(img, (L // 2, 455), trecho["titulo"], 120)
    else:                               # passo: "PASSO N" degradê + título branco
        if trecho.get("passo"):
            texto_degrade(img, (L // 2, 350), trecho["passo"], 80)
        texto_branco(img, (L // 2, 455), trecho["titulo"], 104)
    y = JANELA_Y + JANELA_H + 24
    if trecho.get("local"):
        y += etiqueta(img, y, trecho["local"]) + 22
    if trecho.get("dica"):
        y += card(img, y, trecho["dica"], trecho.get("icone", "+")) + 24
    if trecho.get("botao"):
        botao(img, y + 10, trecho["botao"])
    return img


def duracao(arq: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(arq)], capture_output=True, text=True,
                         check=True)
    return float(out.stdout.strip())


def main() -> None:
    ap = argparse.ArgumentParser(description="Aplica a identidade visual do GTA Agora.")
    ap.add_argument("video", type=Path, help="gameplay vertical (1080x1920)")
    ap.add_argument("roteiro", type=Path, help="JSON com os trechos (início, título, dica...)")
    ap.add_argument("-o", "--saida", type=Path, required=True)
    ap.add_argument("--audio", type=Path, help="pega o áudio deste arquivo (ex.: o vídeo narrado)")
    ap.add_argument("--recorte-y", type=int, default=None,
                    help="de que altura da gameplay começa a janela (padrão: centro)")
    args = ap.parse_args()

    cfg = json.loads(args.roteiro.read_text(encoding="utf-8"))
    trechos = cfg["trechos"]
    total = duracao(args.audio or args.video)
    recorte_y = args.recorte_y if args.recorte_y is not None else cfg.get("recorte_y")
    # sem valor: centraliza a janela na altura real do vídeo (aceita qualquer formato)
    recorte = str(recorte_y) if recorte_y is not None else f"(ih-{JANELA_H})/2"

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        entradas = ["-i", str(args.video)]
        if args.audio:
            entradas += ["-i", str(args.audio)]
        n_base = len(entradas) // 2
        entradas += ["-loop", "1", "-i", str(SELO)]
        pngs = []
        for i, t in enumerate(trechos):
            p = tmp / f"camada{i:02d}.png"
            camada(t).save(p)
            pngs.append(p)
            entradas += ["-loop", "1", "-i", str(p)]

        selo = n_base
        f = [
            # largura 1080 mantendo a proporção (vídeo 9:16 ou mais baixo)
            f"[0:v]scale=1080:-2,setsar=1,scale=1080:'max(ih,{JANELA_H})',split=2[a][b]",
            "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            "scale=270:480,boxblur=12:2,scale=1080:1920,eq=brightness=-0.32:saturation=0.8[fundo]",
            f"[b]crop=1080:{JANELA_H}:0:{recorte}[janela]",
            f"[fundo][janela]overlay=0:{JANELA_Y}[v0]",
            f"[v0]drawbox=x=0:y={JANELA_Y - 4}:w=1080:h=5:color=0x22D3EE:t=fill,"
            f"drawbox=x=0:y={JANELA_Y + JANELA_H}:w=1080:h=5:color=0xFF2D8C:t=fill,"
            "null[v1a]",
            # barra de progresso: trilho branco com o preenchimento ciano deslizando
            f"color=c=white:s=960x12:r=30:d={total:.3f}[trilho]",
            f"color=c=0x22D3EE:s=960x12:r=30:d={total:.3f}[cheio]",
            f"[trilho][cheio]overlay=x='-960+960*t/{total:.3f}':y=0[barra]",
            "[v1a][barra]overlay=60:150[v1]",
            f"[v1][{selo}:v]overlay=50:184:shortest=1[v2]",
        ]
        atual = "v2"
        for i, t in enumerate(trechos):
            ini = t["inicio"]
            fim = trechos[i + 1]["inicio"] if i + 1 < len(trechos) else total + 1
            f.append(f"[{atual}][{selo + 1 + i}:v]overlay=0:0:shortest=1:"
                     f"enable='between(t,{ini},{fim - 0.001})'[c{i}]")
            atual = f"c{i}"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *entradas,
               "-filter_complex", ";".join(f), "-map", f"[{atual}]",
               "-map", "1:a" if args.audio else "0:a?",
               "-t", f"{total:.3f}", "-r", "30",
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(args.saida)]
        subprocess.run(cmd, check=True)
    print(f"✅ Pronto: {args.saida}")


if __name__ == "__main__":
    main()
