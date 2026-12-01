---
name: comissoes-representantes
description: Fechamento mensal das comissões dos representantes (Fred, Florianópolis; Trigo, POA). Use no dia 1 de cada mês, quando o Tiago pedir o fechamento, um acerto de comissão ou a atualização do painel de comissões.
---

# Fechamento das comissões dos representantes

No dia 1 de cada mês fecha o mês anterior inteiro, até o último dia (Tiago, 30/11/2026).
Nada vai para o Fred, o Trigo ou qualquer outra pessoa sem o "vai" do Tiago na conversa.

## Onde mora cada coisa
- Código: este repositório (`scripts/`, `painel/`). Entrada e saída de cada script estão no topo dele.
- Dados brutos e tabelas com nomes de clientes: Drive › "Comissões – dados brutos" (pasta `15GXTfazfWqiIpKfrWZ6RPi9COtTlj2po`), copiados para `dados/`, que fica fora do git.
- Extrato do BTG: Drive › "Planilha extrato" (`1Y6v-sszgZAcTpuOUjO2Gjxg1IpaqMYS8iEz3iYTvQCs`), atualizada sozinha; começa em 28/07/2026.
- % de comissão B2B: planilha MACAIX_Precos_Cenarios, célula C4 da aba de cada praça. % B2C e início do contrato: Notion › Parceiros.
- Decisões do Tiago: Notion › Decisões. Acerto de cada representante: Notion › Contas a pagar. Pagamento a representante: Notion › Movimentos financeiros, tipo Comissão.
- Painel: https://claude.ai/artifact/XMP1y32ySjLQmSiE15WQUt. Como testar e publicar: `painel/README.md`.

## 1. Pedir ao Tiago
1. Extrato do Mercado Pago do mês, PDF baixado no app. Gravar em `dados/brutos/mp/extrato_<AAAA-MM-DD>_a_<AAAA-MM-DD>.pdf` e subir no Drive, pasta `mp/`.
2. Export do grupo "Estoque Floripa Maçaix" só com as mensagens. Com áudio só se for preciso esclarecer uma linha (Tiago, 30/11/2026). O Tiago manda na conversa e eu subo no Drive, pasta `whatsapp/`; o conector não sobe arquivo acima de uns 3 MB.
3. Depois da conciliação: as respostas à lista de dúvidas (passo 4).

## 2. Preparar
1. Baixar do Drive para `dados/`: `mp/` e `shopify/` em `dados/brutos/`, `tabelas/` em `dados/tabelas/`.
2. Shopify: puxar pelo conector os pedidos do mês com a consulta do topo de `scripts/shopify_pedidos.py` e juntar em `dados/brutos/shopify/pedidos_<AAAA>.json`. Subir no Drive, pasta `shopify/`.
3. BTG: ler na "Planilha extrato" os débitos para o Fred e para o Trigo e os créditos de clientes B2B do mês.

## 3. Rodar, nesta ordem (da raiz do repositório)
1. `python3 scripts/ler_extrato_mp.py`: junta todos os extratos em `saida/mp_movimentos.json`, sem repetir movimento.
2. Ler as mensagens novas do grupo e acrescentar as linhas em `dados/tabelas/grupo_floripa.json`, cada uma com a fonte (data da mensagem). Conta só o que tem pagamento no Mercado Pago ou está escrito no formato do grupo; áudio só explica uma linha (Tiago, 26/11/2026). Pedido do Shopify entregue em SC entra aqui como venda B2C do Fred, com o número do pedido na fonte e o valor dos produtos sem frete, como no Shopify do Trigo; no primeiro caso, confirmar essa base com o Tiago. Depois `python3 scripts/grupo_floripa.py`.
3. `python3 scripts/shopify_pedidos.py`
4. `B2B_FIM=<último dia do mês, DD/MM/AAAA> python3 scripts/extrair_b2b.py` (precisa de OMIE_APP_KEY, OMIE_APP_SECRET e NOTION_TOKEN).
5. `python3 scripts/conciliar_mp.py`: casa sozinho os pedidos do Shopify e os recebimentos de NF; o que sobra vai para a lista do passo 4.
6. Gravar as respostas do Tiago: venda B2C de POA em `dados/tabelas/b2c_poa_mp.json` (pagador que ele deixou em dúvida vai na lista `duvida` dessa tabela); venda do Fred como linha nova em `dados/tabelas/grupo_floripa.json` (e voltar ao item 2); outro destino (pedido do Shopify por link, não é venda, NF) em `dados/tabelas/mp_fora_grupo.json`, com canal, bruto e comprador do e-mail do Mercado Pago. Depois `python3 scripts/b2c_poa_mp.py`.
7. `python3 scripts/mp_fora_grupo.py`: toda entrada desde o contrato do Fred que não é venda do grupo, com o destino; a que ninguém explicou fica "Em dúvida".
8. `python3 scripts/duvidas_floripa.py`

## 4. O que decide o Tiago
Montar uma lista curta, com data, valor, pagador e a pista de cada item, e esperar a resposta:
- Pix direto sem pedido no Shopify. Em 27/11/2026 o Tiago aprovou como venda B2C do Matheus os que tinham pista (cliente do Shopify em POA, cadastro no Shopify, valor igual a total de carrinho) e deixou fora os sem pista, salvo os que aprovou um a um.
- Dias de evento (4 ou mais entradas de até R$ 90 no mesmo dia).
- Entrada do Mercado Pago sem venda no grupo de Florianópolis.
- Qualquer regra nova, qualquer mudança de estrutura no Notion e qualquer envio ou pagamento.

Regras já decididas, que eu aplico sem perguntar: o pedido do Shopify vai pela praça da entrega: entregue no RS ou sem endereço é de POA (Tiago, 27/11/2026); entregue em SC é do Fred (Tiago, 30/11/2026); a comissão é sobre o faturado, mesmo com parcela a vencer (Tiago, 26/11/2026).

## 5. Atualizar
1. Painel: trocar a data de corte (`window.b2bCorte` em `painel/index.html`), testar e publicar como diz `painel/README.md`.
2. Notion › Contas a pagar: uma conta por representante e por fechamento ("<nome> · comissão · <período>"), com Fornecedor = o representante, Valor = comissões do período, Pago, Situação e, nas Notas, a data de corte e as pendências. Quando o saldo é a favor da Maçaix (o Fred fica com dinheiro de vendas B2C), a conta registra a comissão compensada e o saldo vai nas Notas até ele pagar; o pagamento entra como Recebimento em Movimentos financeiros (Tiago, 30/11/2026).
3. Notion › Decisões: cada decisão nova do Tiago numa linha, com data, quem decidiu, representante, conta a pagar, efeito no acerto e fonte.
4. Drive: subir as tabelas de `dados/tabelas/` que mudaram. O conector não substitui arquivo: renomear a anterior com `_ate_<AAAA-MM-DD>` e subir a nova com o mesmo nome.
5. Commit do código que mudou; dados e saídas não entram no git.
6. PNG ou PDF para um representante: só a aba dele e só com o "vai" do Tiago. O PDF de POA sai sem os termos do Fred (`node painel/teste/painel.js pdf operacao-poa`).
