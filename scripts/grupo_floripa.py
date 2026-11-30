"""Tudo o que foi informado no grupo do WhatsApp "Estoque Floripa Maçaix" (saídas de produto e cobranças), cruzado com o
extrato do Mercado Pago da Açaí Foodtech pelo ID da operação. Vira a base "b2c_floripa" do painel.
Entrada: saida/mp_movimentos.json (ler_extrato_mp.py) e dados/tabelas/grupo_floripa.json (a leitura manual
das mensagens e fotos: uma linha por item informado, com a fonte; tem nomes de clientes, por isso fica fora do git).
Saída: saida/grupo_floripa.json."""
import json, re
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
mov = {}
for m in json.load(open(RAIZ / "saida/mp_movimentos.json")):
    if m["valor"] > 0: mov.setdefault(m["id"], m)   # o crédito da operação
TAXA_B2C = 20  # comissão B2C do Fred, sobre o valor bruto (conta do Fred em 09/11/2026, aprovada pelo Tiago); casa: Notion › Parceiros
T = json.load(open(RAIZ / "dados/tabelas/grupo_floripa.json", encoding="utf-8"))
L = [tuple(x) for x in T["linhas"]]   # (informado_em, data, tipo, cliente, produtos, valor, id no extrato, pagamento/NF, observação, fonte)
DUVIDA = {(t, c): v for t, c, v in T["duvida"]}   # linha com dúvida fica "Em dúvida" até a resposta
CURTA = T["curta"]          # observação curta para as tabelas
ESPERADO = {k: tuple(v) for k, v in T["esperado"].items()}
CHAVE = T["chave"]          # mesmo cliente com nomes diferentes nas linhas
# Regra do Tiago (26/11/2026): conta só o que tem pagamento no Mercado Pago ou está lançado por escrito no modelo do grupo;
# áudio só explica uma linha e, sozinho, não cria linha.
# Itens das vendas B2C lidos do texto de produtos ("2 × 2L e 1 × 5L"), com o SKU do OMIE, para o resumo por SKU
SKU = {"5L": ("MX01", 5), "2L": ("MX02", 2), "500ml": ("MX03", 0.5), "240ml": ("PRD00001", 0.24)}
def itens_de(prod):
    return [{"sku": SKU[t][0], "tam": t, "qtd": int(q), "litros": int(q) * SKU[t][1]} for q, t in re.findall(r"(\d+) × (5L|2L|500ml|240ml)", prod or "")]
rows = []
for i, (inf, data, tipo, cli, prod, valor, mid, pag, obs, fonte) in enumerate(L, 1):
    m = mov.get(mid) if mid else None
    if mid and not m: raise SystemExit(f"ID {mid} não está no extrato")
    if m: situacao = "A confirmar" if obs.startswith("Provável") else "Recebido no Mercado Pago"
    elif tipo == "Venda B2C" and valor is None: situacao = "Falta lançar"
    elif tipo == "Venda B2C" and pag == "Recebido pelo Fred": situacao = "Com o Fred"
    elif tipo == "Venda B2C": situacao = "Não está no Mercado Pago"
    elif tipo == "Recebido pelo Fred": situacao = "Com o Fred"
    elif tipo == "Evento cobrado": situacao = "Com o Fred"
    elif tipo == "Venda B2B com NF": situacao = "Fora do Mercado Pago (NF)"
    elif tipo in ("Venda a empresa", "Consignado"): situacao = "A receber"
    elif tipo == "Previsto": situacao = "Previsto"
    else: situacao = "Sem valor"
    base = (m["valor"] if m else valor) if tipo == "Venda B2C" else None
    duvida = DUVIDA.get((tipo, cli), "")
    if duvida: status = "Em dúvida"
    elif tipo in ("Venda B2C", "Recebido pelo Fred", "Evento cobrado", "Venda B2B com NF"): status = "Confirmado"
    elif tipo in ("Venda a empresa", "Consignado"): status = "A receber"
    elif tipo == "Previsto": status = "Previsto"
    else: status = "Sem cobrança"
    rows.append({"n": i, "informado_em": "2026-" + inf[3:5] + "-" + inf[:2], "data": data, "tipo": tipo, "cliente": cli,
                 "produtos": prod, "valor": valor, "mp_data": m["data"] if m else None, "mp_valor": m["valor"] if m else None,
                 "mp_id": mid or "", "pagador": m["descricao"] if m else "", "pagamento": pag, "situacao": situacao, "status": status, "duvida": duvida,
                 "base_comissao": base, "comissao": round(base * TAXA_B2C / 100, 2) if base is not None else None,
                 "observacao": obs, "fonte": fonte,
                 "itens": itens_de(prod) if tipo == "Venda B2C" else [], "cliente_chave": CHAVE.get(cli, re.sub(r" \(.*\)$", "", cli)),
                 "esperado_min": ESPERADO.get(cli, (valor, valor))[0], "esperado_max": ESPERADO.get(cli, (valor, valor))[1],
                 "obs_curta": ("pago ao Fred; dentro dos R$ 712" if situacao == "Com o Fred" and tipo == "Venda B2C"
                               else "caderno 08/11" + ("; nome incerto" if "difícil" in obs else "") if tipo == "Anotação em papel"
                               else CURTA.get(cli, ""))})
codigo = open(__file__, encoding="utf-8").read()
json.dump({"rows": rows, "meta": [
    {"label": "grupo_floripa.py", "value": codigo, "type": "code", "lang": "python"},
    {"label": "Fonte", "value": "Grupo do WhatsApp Estoque Floripa Maçaix (exportado em 26/11/2026; áudios transcritos da segunda exportação, de 26/11) e extrato do Mercado Pago da Açaí Foodtech de 01/08 a 25/11/2026"},
    {"label": "Regra da comissão B2C", "value": "20% sobre o valor bruto de cada venda B2C (conta do Fred em 09/11/2026, aprovada pelo Tiago); quando o cliente pagou outro valor, vale o valor pago"}]},
    open(RAIZ / "saida/grupo_floripa.json", "w", encoding="utf-8"), ensure_ascii=False)
from collections import Counter
print(len(rows), "linhas", Counter(r["tipo"] for r in rows))
b2c = [r for r in rows if r["tipo"] == "Venda B2C"]
print("B2C", len(b2c), sum(r["base_comissao"] or 0 for r in b2c), "comissão", round(sum(r["comissao"] or 0 for r in b2c), 2),
      "no MP", sum(r["mp_valor"] or 0 for r in b2c), "fora", sum(r["valor"] or 0 for r in b2c if not r["mp_valor"]))
print(Counter(r["status"] for r in rows))
print("no MP (tudo do grupo)", sum(r["mp_valor"] or 0 for r in rows))
