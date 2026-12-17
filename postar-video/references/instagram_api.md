# Instagram pela API oficial

A API de publicação da Meta é gratuita e publica na própria conta de quem criou o app. Ela precisa de uma configuração, feita uma vez.

## Configurar (quem faz é o USUÁRIO)

O Claude explica um passo por vez e espera. **O token e a chave secreta nunca passam pela conversa**: são digitados no terminal, com a entrada escondida.

1. No app do Instagram, a conta precisa ser **profissional** (criador ou empresa) e estar **ligada a uma Página do Facebook**: Editar perfil > Página > Criar ou Conectar.
2. Em https://developers.facebook.com/apps, **Criar app** com o caso de uso de gerenciar mensagens e conteúdo no Instagram. Na configuração, escolha a API **com login do Facebook**. O app pode ficar em modo de desenvolvimento: quem é administrador dele publica na própria conta sem revisão da Meta.
3. Em **Configurações do app > Básico** ficam o ID do app e a chave secreta.
4. Em https://developers.facebook.com/tools/explorer, escolha o app e gere um **token de acesso do usuário** com `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement` e `business_management`. Na janela de autorização, **marque a Página e a conta do Instagram**; sem isso a lista de Páginas volta vazia.
5. No terminal do próprio usuário (não pelo Claude):
   - Windows: `py -X utf8 $HOME\.claude\skills\postar-video\scripts\instagram.py configurar`
   - Mac: `python3 ~/.claude/skills/postar-video/scripts/instagram.py configurar`

   O script só aceita a conta que está em `perfil` no `perfil-criador.md`.
6. Confira com `instagram.py verificar`: ele mostra a conta e o limite de posts.

O arquivo `~/.claude/postar-video/config.env` guarda o token. Não o abra, não o mostre e não o coloque em pasta compartilhada. A Meta pede para renovar o acesso aos dados a cada 90 dias: se der `TOKEN_INVALIDO`, gere o token de novo e rode `configurar`.

## Vídeo longo (acima de ~60 s)

Nos testes, o envio direto do arquivo passou com até 60 s e falhou com 85 s ou mais (`ProcessingFailedError`). O que funciona é a Meta baixar o vídeo de um link público:

1. Com o ok do usuário, ele sobe o mp4 no Google Drive dele e compartilha como "Qualquer pessoa com o link", Leitor.
2. Link direto: `https://drive.usercontent.google.com/download?id=<ID>&export=download&confirm=t`. Confira com `curl -sIL`: precisa dar `200` e `Content-Type: video/mp4`.
3. `instagram.py preparar <pasta> <video> <legenda> --url "<link direto>"`.
4. Depois de publicar, lembre o usuário de voltar o arquivo para Restrito ou apagar.

Alternativa mais simples: postar esse reel pelo celular.

## Opções do `preparar`

- `--capa-ms 1500`: usa como capa o quadro desse milissegundo.
- `--capa-url <link público de um JPG>`: capa própria.
- `--teste`: reel de teste. `--graduacao SS_PERFORMANCE` mostra aos seguidores sozinho se for bem; `MANUAL` fica só como teste. Nem toda conta tem o recurso.

O que foi preparado vale por 24 h.

## Erros

- `SEM_CONFIG`: falta configurar.
- `SEM_PAGINA`: a conta do perfil não está ligada a uma Página que o token alcança.
- `TOKEN_INVALIDO`: senha trocada, permissão retirada ou acesso vencido. Rodar `configurar` de novo.
- `LIMITE`: a Meta limita os posts pela API em 24 h. Esperar.
- `status_code=ERROR`: quase sempre o formato. Precisa ser H.264 ou HEVC 4:2:0, AAC até 48 kHz, 23 a 60 fps, até 300 MB. Para corrigir:
  - só o áudio e o contêiner: `ffmpeg -i in.mp4 -c:v copy -c:a aac -ar 48000 -movflags +faststart out.mp4`
  - o vídeo também: troque `-c:v copy` por `-c:v libx264 -pix_fmt yuv420p -crf 18`
  - acima de 300 MB: `-c:v libx264 -crf 21 -maxrate 12M -bufsize 24M -c:a copy -movflags +faststart`
