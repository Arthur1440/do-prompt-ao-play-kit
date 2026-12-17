"""Reel no Instagram pela API oficial (Instagram API com Facebook Login).

O token NUNCA passa pela conversa: fica em ~/.claude/postar-video/config.env, criado pelo
próprio usuário com `configurar` (pede os dados escondidos no terminal).

Uso:
  python instagram.py configurar                 (uma vez; o USUÁRIO roda no terminal)
  python instagram.py verificar                  (token, conta e limite de posts)
  python instagram.py preparar <pasta> <video.mp4> <legenda.txt> [--graduacao MANUAL|SS_PERFORMANCE] [--capa-ms 1500] [--capa-url LINK] [--url LINK] [--teste]
  python instagram.py publicar <pasta>
  python instagram.py status <pasta>

`preparar` cria o contêiner (reel normal; com --teste, reel de teste), sobe o arquivo local pelo
rupload.facebook.com e espera o processamento: NÃO publica. `publicar` publica o contêiner
preparado (vale por 24 h) e grava o link em <pasta>/POSTADO.json.
"""
import getpass
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfil as perfil_criador  # noqa: E402

try:
    import requests
except ImportError:
    sys.exit("ERRO SEM_REQUESTS: instale com `python -m pip install requests` e rode de novo")

CFG = Path.home() / ".claude" / "postar-video" / "config.env"
ESTADO = ".postar_instagram.json"


def ler_cfg():
    if not CFG.exists():
        sys.exit("ERRO SEM_CONFIG: rode `python instagram.py configurar` no terminal "
                 "(ver references/instagram_api.md)")
    cfg = {}
    for linha in CFG.read_text(encoding="utf-8").splitlines():
        if "=" in linha and not linha.strip().startswith("#"):
            k, v = linha.split("=", 1)
            cfg[k.strip()] = v.strip()
    cfg.setdefault("IG_GRAPH_HOST", "graph.facebook.com")
    cfg.setdefault("IG_API_VERSION", "v27.0")
    cfg.setdefault("IG_GRADUACAO", "SS_PERFORMANCE")
    for k in ("IG_USER_ID", "IG_ACCESS_TOKEN"):
        if not cfg.get(k):
            sys.exit(f"ERRO SEM_CONFIG: falta {k} em {CFG}")
    return cfg


def base(cfg):
    return f"https://{cfg['IG_GRAPH_HOST']}/{cfg['IG_API_VERSION']}"


def checar(r, contexto):
    try:
        d = r.json()
    except ValueError:
        d = {"texto": r.text[:500]}
    if r.status_code >= 400 or "error" in d:
        e = d.get("error", d)
        msg = e.get("error_user_msg") or e.get("message") or str(e)
        codigo = "ERRO_API"
        if "trial" in json.dumps(e).lower():
            codigo = "TRIAL_RECUSADO"
        elif e.get("code") in (190, 102) or "expired" in msg.lower():
            codigo = "TOKEN_INVALIDO"
        elif e.get("code") in (4, 9, 17, 32, 613) or "limit" in msg.lower():
            codigo = "LIMITE"
        sys.exit(f"ERRO {codigo} em {contexto}: {msg} (code={e.get('code')}, subcode={e.get('error_subcode')})")
    return d


def perfil_usuario():
    """@ do perfil-criador.md: só essa conta pode ser configurada (o token também
    alcança Páginas de empresas, com outros Instagram ligados)."""
    conta = perfil_criador.ler()["perfil"].strip().lstrip("@")
    if not conta or conta == "seu.perfil":
        sys.exit("ERRO: preencha '- perfil: @conta' em ~/.claude/perfil-criador.md (skill perfil-criador)")
    return conta


def configurar():
    print("Configuração do Instagram (o que você digitar não aparece na tela).")
    print("Precisa: ID e chave secreta do app da Meta e um token de usuário do Graph API Explorer")
    print("com instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, business_management.\n")
    versao = input("Versão da API [v27.0]: ").strip() or "v27.0"
    app_id = input("ID do app: ").strip()
    secret = getpass.getpass("Chave secreta do app: ").strip()
    curto = getpass.getpass("Token de usuário (Graph API Explorer): ").strip()
    g = f"https://graph.facebook.com/{versao}"
    longo = checar(requests.get(f"{g}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id,
        "client_secret": secret, "fb_exchange_token": curto}, timeout=30), "troca do token")["access_token"]
    paginas = checar(requests.get(f"{g}/me/accounts", params={
        "fields": "name,access_token,instagram_business_account{id,username}",
        "access_token": longo, "limit": 100}, timeout=30), "lista de páginas").get("data", [])
    com_ig = [p for p in paginas if p.get("instagram_business_account")]
    alvo = perfil_usuario()
    certas = [p for p in com_ig
              if p["instagram_business_account"].get("username", "").lower() == alvo.lower()]
    if not certas:
        achados = ", ".join("@" + p["instagram_business_account"].get("username", "?") for p in com_ig) or "nenhum"
        sys.exit(f"ERRO SEM_PAGINA: @{alvo} não está ligado a nenhuma Página que este token alcança "
                 f"(Instagram ligados: {achados}). Ligue @{alvo} a uma Página do Facebook "
                 "(no app do Instagram: Editar perfil > Página), gere o token de novo marcando essa "
                 "Página e rode de novo. Nada foi gravado.")
    p = certas[0]
    CFG.parent.mkdir(parents=True, exist_ok=True)
    CFG.write_text(
        "# Gerado por instagram.py configurar. Não compartilhe este arquivo.\n"
        f"IG_USER_ID={p['instagram_business_account']['id']}\n"
        f"IG_USERNAME={p['instagram_business_account'].get('username', '')}\n"
        f"IG_ACCESS_TOKEN={p['access_token']}\n"
        "IG_GRAPH_HOST=graph.facebook.com\n"
        f"IG_API_VERSION={versao}\n"
        "IG_GRADUACAO=SS_PERFORMANCE\n", encoding="utf-8")
    try:
        os.chmod(CFG, 0o600)
    except OSError:
        pass
    print(f"\nOK: @{p['instagram_business_account'].get('username')} configurado em {CFG}")
    print("A Meta pede para renovar o acesso aos dados a cada 90 dias: se der TOKEN_INVALIDO, rode configurar de novo.")


def verificar():
    cfg = ler_cfg()
    t = cfg["IG_ACCESS_TOKEN"]
    conta = checar(requests.get(f"{base(cfg)}/{cfg['IG_USER_ID']}", params={
        "fields": "username,followers_count,media_count", "access_token": t}, timeout=30), "conta")
    lim = checar(requests.get(f"{base(cfg)}/{cfg['IG_USER_ID']}/content_publishing_limit", params={
        "fields": "config,quota_usage", "access_token": t}, timeout=30), "limite")
    print(json.dumps({"ok": True, "conta": conta, "limite": lim.get("data", lim),
                      "graduacao_padrao": cfg["IG_GRADUACAO"]}, ensure_ascii=False, indent=2))


def arg(nome, padrao=None):
    if nome in sys.argv:
        i = sys.argv.index(nome)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--") else True
    return padrao


def preparar(pasta, video, legenda):
    cfg = ler_cfg()
    t = cfg["IG_ACCESS_TOKEN"]
    pasta, video = Path(pasta), Path(video)
    caption = Path(legenda).read_text(encoding="utf-8").strip()
    # --url <link público direto do mp4>: o Instagram baixa o vídeo sozinho (video_url) e processa
    # sem o prazo do envio direto, que recusa reel acima de ~60 s (ProcessingFailedError).
    url = arg("--url")
    if url:
        dados = {"media_type": "REELS", "video_url": url, "caption": caption}
    else:
        dados = {"media_type": "REELS", "upload_type": "resumable", "caption": caption}
    teste = bool(arg("--teste", False))
    if teste:
        grad = arg("--graduacao", cfg["IG_GRADUACAO"])
        if grad not in ("MANUAL", "SS_PERFORMANCE"):
            sys.exit("ERRO: --graduacao deve ser MANUAL ou SS_PERFORMANCE")
        dados["trial_params"] = json.dumps({"graduation_strategy": grad})
    capa_ms = arg("--capa-ms")
    if capa_ms:
        dados["thumb_offset"] = str(int(capa_ms))
    # --capa-url <link público de um JPG>: capa própria (cover_url); ganha do --capa-ms.
    capa_url = arg("--capa-url")
    if capa_url:
        dados["cover_url"] = capa_url
        dados.pop("thumb_offset", None)
    c = checar(requests.post(f"{base(cfg)}/{cfg['IG_USER_ID']}/media",
                             data=dados, headers={"Authorization": f"Bearer {t}"}, timeout=60), "criar contêiner")
    cid, uri = c["id"], c.get("uri")
    tam = video.stat().st_size
    tentativas = 0 if url else int(arg("--tentativas", "4"))
    # O rupload às vezes responde ProcessingFailedError (400, retriable:false) para um arquivo
    # bom e aceita o mesmo arquivo na tentativa seguinte, no mesmo contêiner. Acima de ~60 s
    # ele falha sempre (ver references/instagram_api.md).
    for n in range(1, tentativas + 1):
        with open(video, "rb") as f:
            up = requests.post(uri, data=f, timeout=900, headers={
                "Authorization": f"OAuth {t}", "offset": "0", "file_size": str(tam)})
        if up.ok or "ProcessingFailedError" not in up.text or n == tentativas:
            break
        print(f"envio: tentativa {n} de {tentativas} recusada (ProcessingFailedError); tentando de novo", flush=True)
        time.sleep(20 * n)
    if tentativas:
        checar(up, "envio do arquivo")
    inicio, status = time.time(), {}
    while time.time() - inicio < 600:
        status = checar(requests.get(f"{base(cfg)}/{cid}", params={
            "fields": "status_code,status", "access_token": t}, timeout=30), "status")
        if status.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
            break
        time.sleep(15)
    estado = {"container_id": cid, "criado_em": datetime.now(timezone.utc).isoformat(),
              "video": str(video), "reel_de_teste": teste,
              "graduacao": dados.get("trial_params") and json.loads(dados["trial_params"])["graduation_strategy"],
              "status_code": status.get("status_code"), "status": status.get("status")}
    (pasta / ESTADO).write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"pronto": status.get("status_code") == "FINISHED", **estado}, ensure_ascii=False, indent=2))
    if status.get("status_code") != "FINISHED":
        sys.exit(1)


def registrar(pasta, rede, info):
    arq = Path(pasta) / "POSTADO.json"
    d = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    d[rede] = {**info, "postado_em": datetime.now().astimezone().isoformat(timespec="minutes")}
    arq.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def publicar(pasta):
    cfg = ler_cfg()
    t = cfg["IG_ACCESS_TOKEN"]
    est_arq = Path(pasta) / ESTADO
    if not est_arq.exists():
        sys.exit("ERRO: nada preparado nesta pasta (rode `preparar` antes)")
    est = json.loads(est_arq.read_text(encoding="utf-8"))
    idade_h = (datetime.now(timezone.utc) - datetime.fromisoformat(est["criado_em"])).total_seconds() / 3600
    if idade_h > 23.5:
        sys.exit("ERRO EXPIRADO: o contêiner tem mais de 24 h; rode `preparar` de novo")
    s = checar(requests.get(f"{base(cfg)}/{est['container_id']}", params={
        "fields": "status_code", "access_token": t}, timeout=30), "status")
    if s.get("status_code") == "PUBLISHED":
        sys.exit("ERRO: este contêiner já foi publicado")
    if s.get("status_code") != "FINISHED":
        sys.exit(f"ERRO: contêiner em {s.get('status_code')}, ainda não dá para publicar")
    p = checar(requests.post(f"{base(cfg)}/{cfg['IG_USER_ID']}/media_publish",
                             data={"creation_id": est["container_id"]},
                             headers={"Authorization": f"Bearer {t}"}, timeout=60), "publicar")
    mid = p["id"]
    info = checar(requests.get(f"{base(cfg)}/{mid}", params={
        "fields": "permalink,shortcode,timestamp", "access_token": t}, timeout=30), "link")
    registrar(pasta, "instagram", {"media_id": mid, "link": info.get("permalink"),
                                   "reel_de_teste": est["reel_de_teste"], "graduacao": est["graduacao"]})
    est_arq.unlink()
    print(json.dumps({"publicado": True, "media_id": mid, "link": info.get("permalink"),
                      "reel_de_teste": est["reel_de_teste"]}, ensure_ascii=False, indent=2))


def status(pasta):
    cfg = ler_cfg()
    est = json.loads((Path(pasta) / ESTADO).read_text(encoding="utf-8"))
    s = checar(requests.get(f"{base(cfg)}/{est['container_id']}", params={
        "fields": "status_code,status", "access_token": cfg["IG_ACCESS_TOKEN"]}, timeout=30), "status")
    print(json.dumps({**est, **s}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "configurar":
        configurar()
    elif cmd == "verificar":
        verificar()
    elif cmd == "preparar" and len(sys.argv) >= 5:
        preparar(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "publicar" and len(sys.argv) >= 3:
        publicar(sys.argv[2])
    elif cmd == "status" and len(sys.argv) >= 3:
        status(sys.argv[2])
    else:
        sys.exit(__doc__)
