"""Confere o vídeo pronto de um reel e prepara a postagem.

Uso:
  python preparar.py <tema>            (procura em <pasta_reels>/todo e /done)
  python preparar.py <caminho/da/pasta>

Faz:
  - acha o mp4 final (o maior .mp4 de saida/ fora de projeto/ e trabalho/, ou da raiz),
    a LEGENDA_post.txt e a capa;
  - mede com ffprobe (duração, tamanho, 9:16, codec, áudio) e avisa o que cada rede recusa;
  - divide o mp4 em partes de 9 MB em ~/.claude/postar-video/partes/<tema>/ (o envio de
    arquivo da extensão do Claude aceita até 10 MB por vez);
  - lê POSTADO.json da pasta para não postar duas vezes;
  - imprime um JSON com tudo.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfil as perfil_criador  # noqa: E402

PARTE = 9_000_000
CASA = Path.home() / ".claude"


def pasta_reels():
    return Path(perfil_criador.pasta_reels())


def achar_pasta(arg):
    p = Path(arg)
    if p.is_dir():
        return p.resolve()
    base = pasta_reels()
    for sub in ("todo", "done"):
        if (base / sub / arg).is_dir():
            return (base / sub / arg).resolve()
    sys.exit(f"ERRO: não achei a pasta do reel '{arg}' em {base}/todo nem {base}/done")


def fora_de_trabalho(f):
    partes = {x.lower() for x in f.parts}
    return not (partes & {"projeto", "trabalho", "node_modules", "originais", "referencias", "assets", "public"})


def achar_video(pasta):
    cands = [f for f in (pasta / "saida").rglob("*.mp4") if fora_de_trabalho(f.relative_to(pasta))] \
        if (pasta / "saida").is_dir() else []
    cands += list(pasta.glob("*.mp4"))
    cands = [f for f in cands if not re.search(r"(previa|prévia|_dir[abc]\b|_guia|_sem_efeitos|_so_voz|teste)", f.stem, re.I)]
    if not cands:
        return None, []
    cands.sort(key=lambda f: f.stat().st_size, reverse=True)
    return cands[0], cands[1:]


def achar(pasta, padroes):
    for base in (pasta / "saida", pasta):
        for pad in padroes:
            achados = sorted(base.glob(pad)) if base.is_dir() else []
            if achados:
                return achados[0]
    return None


def medir(video):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video)],
        capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        return {"erro": out.stderr.strip()}
    d = json.loads(out.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), {})
    fr = v.get("avg_frame_rate", "0/1").split("/")
    fps = round(int(fr[0]) / int(fr[1]), 2) if len(fr) == 2 and int(fr[1]) else 0
    return {
        "duracao_s": round(float(d["format"].get("duration", 0)), 2),
        "bytes": int(d["format"].get("size", 0)),
        "largura": v.get("width"), "altura": v.get("height"),
        "codec_video": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"), "fps": fps,
        "codec_audio": a.get("codec_name"), "audio_hz": int(a.get("sample_rate", 0) or 0),
    }


def avisos(m):
    av, bloqueia = [], []
    if "erro" in m:
        return [], [f"ffprobe falhou: {m['erro']}"]
    d, w, h = m["duracao_s"], m["largura"] or 0, m["altura"] or 1
    if d < 3:
        bloqueia.append("menos de 3 s: o Instagram recusa")
    if d > 180:
        bloqueia.append(f"{d:.0f} s: passa de 3 min, o YouTube não trata como Short")
    if d > 60:
        av.append(f"{d:.0f} s: acima de 60 s o envio direto ao Instagram costuma falhar (ver references/instagram_api.md)")
    if d < 60:
        av.append(f"{d:.0f} s: o programa de recompensas do TikTok só conta vídeo de 1 minuto ou mais")
    if abs(w / h - 9 / 16) > 0.02:
        av.append(f"proporção {w}x{h} não é 9:16: as redes cortam ou põem tarja")
    if w > 1920:
        bloqueia.append(f"largura {w}: o Instagram aceita até 1920")
    if m["codec_video"] not in ("h264", "hevc"):
        bloqueia.append(f"codec {m['codec_video']}: o Instagram só aceita H.264/HEVC")
    if m["pix_fmt"] not in (None, "yuv420p", "yuvj420p"):
        av.append(f"pix_fmt {m['pix_fmt']}: o Instagram pede 4:2:0 (yuv420p)")
    if not m["codec_audio"]:
        av.append("vídeo sem áudio")
    elif m["codec_audio"] != "aac":
        bloqueia.append(f"áudio {m['codec_audio']}: o Instagram pede AAC")
    elif m["audio_hz"] > 48000:
        bloqueia.append(f"áudio a {m['audio_hz']} Hz: o Instagram aceita até 48 kHz")
    if not (23 <= m["fps"] <= 60):
        bloqueia.append(f"{m['fps']} fps: o Instagram aceita de 23 a 60")
    if m["bytes"] > 300 * 1024 * 1024:
        bloqueia.append("mais de 300 MB: o Instagram recusa")
    return av, bloqueia


def dividir(video, tema):
    destino = CASA / "postar-video" / "partes" / tema
    destino.mkdir(parents=True, exist_ok=True)
    for velho in destino.glob("parte_*.bin"):
        velho.unlink()
    partes = []
    with open(video, "rb") as f:
        i = 0
        while True:
            bloco = f.read(PARTE)
            if not bloco:
                break
            p = destino / f"parte_{i:02d}.bin"
            p.write_bytes(bloco)
            partes.append(str(p))
            i += 1
    return partes


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pasta = achar_pasta(sys.argv[1])
    tema = pasta.name
    video, outros = achar_video(pasta)
    if not video:
        sys.exit(f"ERRO: nenhum mp4 final em {pasta}/saida nem na raiz")
    legenda = achar(pasta, ["LEGENDA_post.txt", "LEGENDA*.txt", "legenda*.txt"])
    capa = achar(pasta, ["capa*.jpg", "capa*.jpeg", "capa*.png"])
    m = medir(video)
    av, bloqueia = avisos(m)
    postado = {}
    if (pasta / "POSTADO.json").exists():
        postado = json.loads((pasta / "POSTADO.json").read_text(encoding="utf-8"))
    texto = legenda.read_text(encoding="utf-8") if legenda else ""
    if not legenda:
        av.append("sem LEGENDA_post.txt: escrever a legenda antes (prompt 'Legenda do post' da aula 10)")
    elif len(texto) > 2200:
        bloqueia.append(f"legenda com {len(texto)} caracteres: o Instagram aceita até 2200")
    if len(re.findall(r"#\w+", texto)) > 30:
        bloqueia.append("mais de 30 hashtags: o Instagram recusa")
    partes = dividir(video, tema) if not bloqueia else []
    print(json.dumps({
        "tema": tema, "pasta": str(pasta), "video": str(video),
        "outros_mp4": [str(o) for o in outros[:5]],
        "legenda": str(legenda) if legenda else None, "capa": str(capa) if capa else None,
        "medidas": m, "avisos": av, "bloqueia": bloqueia,
        "ja_postado": postado, "partes": partes,
    }, ensure_ascii=False, indent=2))


main()
