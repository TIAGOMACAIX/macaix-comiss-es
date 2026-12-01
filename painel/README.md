# Painel de comissões

Artefato: https://claude.ai/artifact/XMP1y32ySjLQmSiE15WQUt. A página é `painel/index.html`; os números vêm das bases, uma por arquivo de `saida/`.

| Base no artefato | Arquivo | Script |
|---|---|---|
| nfs, itens, titulos, taxas, notion_fin, motor | `saida/<base>.json` | `extrair_b2b.py` |
| nfs_2025, itens_2025, titulos_2025 | `saida/<base>.json` | `extrair_b2b.py` com `B2B_INICIO=01/07/2025 B2B_FIM=31/12/2025 B2B_SUFIXO=_2025 B2B_OPERACOES=POA` |
| b2c_floripa | `saida/grupo_floripa.json` | `grupo_floripa.py` |
| mp_fora_grupo | `saida/mp_fora_grupo.json` | `mp_fora_grupo.py` |
| duvidas_floripa | `saida/duvidas_floripa.json` | `duvidas_floripa.py` |
| shopify_pedidos, shopify_itens | `saida/<base>.json` | `shopify_pedidos.py` |
| b2c_poa_mp | `saida/b2c_poa_mp.json` | `b2c_poa_mp.py` |

## A cada fechamento
1. Em `painel/index.html`, trocar `window.b2bCorte`: `corte` é o último dia do mês fechado; `mp_ini` e `mp_fim`, o primeiro e o último dia dos extratos do Mercado Pago. As datas da página saem daí.
2. Testar, da raiz do repositório (na primeira vez, `cd painel/teste && npm install`; o Playwright já vem no ambiente):
   - `node painel/teste/painel.js png operacao-poa` (e `floripa`, `geral`) grava o PNG em `saida/painel/`. `ERR []` quer dizer que nenhuma conta nem desenho falhou.
   - `CALCS=trigo_acerto,b2c_resumo` na frente imprime o acerto do Trigo e o do Fred.
   - Um período no fim (`u3`, `2026-11`) testa o seletor.
3. Publicar, com as ferramentas Artifact e ArtifactData do Claude:
   1. Cada base que mudou: subir o arquivo de `saida/` como asset do artefato (`Artifact`, `asset: true`) e trocar o `source.url` do documento `datasets/<base>` pelo endereço devolvido (`ArtifactData` `update`, com o `if_version` lido).
   2. A página: gravar `{"text": <conteúdo de painel/index.html>}` num JSON e fazer `set` em `files/index.html` com o `if_version` lido.
   3. Base nova: `set` em `datasets/<base>` sem `if_version`, com `title`, `description` e `source` (`format: json`, `kind: file`, `name`, `url`).

O artefato entrega campo aninhado (lista ou objeto) como texto: toda saída de `dash.calc` tem de ser plana. O teste faz o mesmo, então o que passa no teste passa no artefato.

## PDF para um representante
`node painel/teste/painel.js pdf operacao-poa 2026-11` (ou `floripa`) grava `saida/painel/operacao-poa-2026-11.pdf`: só a aba, com o resumo do mês pedido, sem a barra de abas, sem as dicas de clique e, no de POA, sem os termos do Fred. O acerto sai sempre até a data de corte. Tabela mais larga que a página encolhe até caber. Vai para o representante só com o "vai" do Tiago.
