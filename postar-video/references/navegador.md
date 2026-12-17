# YouTube Shorts e TikTok pelo navegador

Precisa da extensão **Claude in Chrome** (funciona no Chrome e no Edge), conectada ao Claude Code. O navegador embutido do app não serve: ele não envia arquivo.

A extensão aceita **até 10 MB por envio**, e um reel costuma ter de 30 a 80 MB. Por isso o `preparar.py` corta o vídeo em partes de 9 MB, e a página junta tudo num arquivo só.

Carregue as ferramentas de uma vez:
`ToolSearch select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp,mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__find,mcp__claude-in-chrome__file_upload,mcp__claude-in-chrome__javascript_tool,mcp__claude-in-chrome__computer,mcp__claude-in-chrome__read_page,mcp__claude-in-chrome__tabs_close_mcp`

Abra uma aba por rede. Vídeo acima de ~250 MB: uma rede por vez, sem renderizar nada ao mesmo tempo. **Nunca digite senha nem código**: sem login, peça ao usuário para entrar.

## Entregar o vídeo à página (igual nas duas)

1. Crie o campo de estágio (JavaScript na aba):

```js
window.__partes = [];
const i = document.createElement('input');
i.type = 'file'; i.id = '__estagio'; i.setAttribute('aria-label', 'estagio de partes do video');
i.style.cssText = 'position:fixed;top:0;left:0;width:10px;height:10px;opacity:0.01;z-index:2147483647';
i.addEventListener('change', () => { for (const f of i.files) window.__partes.push(f); });
document.body.appendChild(i);
```

2. `find` "estagio de partes do video" → ref. Um `file_upload` **por parte**, em chamadas separadas (dentro de um `browser_batch` elas somam e passam do limite).
3. Monte e confira (troque NOME e BYTES pelos do `preparar.py`):

```js
const ps = [...window.__partes].sort((a, b) => a.name.localeCompare(b.name));
window.__video = new File(ps, 'NOME.mp4', { type: 'video/mp4' });
document.getElementById('__estagio').remove();
({ partes: ps.length, bytes: window.__video.size, confere: window.__video.size === BYTES })
```

Se `confere` for falso, refaça. Não siga com o arquivo pela metade.

4. Entregue ao campo da rede:

```js
function entregar(input) {
  const dt = new DataTransfer(); dt.items.add(window.__video);
  input.files = dt.files;
  input.dispatchEvent(new Event('input', { bubbles: true }));
  input.dispatchEvent(new Event('change', { bubbles: true }));
}
```

## YouTube Studio

1. `https://studio.youtube.com` → **Criar** → **Enviar vídeos**.
2. `entregar(document.querySelector('ytcp-uploads-file-picker input[type=file]'))`. Assim que o arquivo entra, o YouTube cria um **rascunho privado**.
3. Título em `#title-textarea #textbox` e descrição em `#description-textarea #textbox`: `el.focus(); document.execCommand('selectAll'); document.execCommand('insertText', false, texto)`. Confira com `read_page`.
4. Público: "Não é conteúdo para crianças" (`VIDEO_MADE_FOR_KIDS_NOT_MFK`), a menos que o canal seja infantil: nesse caso, pergunte.
5. **Mostrar mais** (`#toggle-button`) → conteúdo alterado ou sintético: **Sim** (`VIDEO_HAS_ALTERED_CONTENT_YES`).
6. Avance até **Visibilidade** → **Público**. **PARE AQUI** até o ok. O botão final é `ytcp-uploads-dialog #done-button`.
7. Depois de publicar, leia o link no diálogo e grave com `registrar.py`.

Short é vertical e tem até 3 min. Com o envio ainda em "Envio em N%", não saia da página.

## TikTok Studio

1. `https://www.tiktok.com/tiktokstudio/upload?from=webapp`.
2. `entregar(document.querySelector('input[type=file][accept*="video"]'))` e espere 100%.
3. Se abrir "Ativar verificações automáticas de conteúdo?", é configuração da conta: **Cancelar**. Dicas: **Entendi**.
4. Descrição: clique no campo, `ctrl+a` e cole por evento. Não use `insertText` com várias linhas: a página cai e o envio se perde.

```js
const dt = new DataTransfer(); dt.setData('text/plain', TEXTO);
document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
```

5. **Exibir mais** → **Conteúdo gerado por IA**: ligado.
6. Quem pode ver: **Todos**. **PARE AQUI** até o ok.
7. Depois de publicar, o link está no primeiro `a[href*="/video/"]` de `tiktokstudio/content`. O post pode ficar "sob análise" por algumas horas e liberar sozinho.

Se o campo aceitar o arquivo e esvaziar em seguida, recarregue a página e mande as partes de novo. JavaScript com espera longa passa de 45 s e parece falhar, mas continua rodando: confira o estado antes de repetir.
