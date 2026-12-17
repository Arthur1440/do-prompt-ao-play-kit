"""Grava o link de uma postagem em <pasta>/POSTADO.json (o Instagram já grava sozinho).

Uso:
  python registrar.py <pasta> youtube <link> [titulo="..."] [id=...]
  python registrar.py <pasta> tiktok <link>
  python registrar.py <pasta> --limpar-partes   (apaga as partes de 9 MB do tema)
"""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

if len(sys.argv) < 3:
    sys.exit(__doc__)
pasta = Path(sys.argv[1])
if sys.argv[2] == "--limpar-partes":
    alvo = Path.home() / ".claude" / "postar-video" / "partes" / pasta.name
    if alvo.is_dir():
        shutil.rmtree(alvo)
    print(f"partes apagadas: {alvo}")
    sys.exit(0)
if len(sys.argv) < 4:
    sys.exit(__doc__)
rede, link = sys.argv[2], sys.argv[3]
extra = dict(a.split("=", 1) for a in sys.argv[4:] if "=" in a)
arq = pasta / "POSTADO.json"
d = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
d[rede] = {"link": link, **extra, "postado_em": datetime.now().astimezone().isoformat(timespec="minutes")}
arq.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(d, ensure_ascii=False, indent=2))
