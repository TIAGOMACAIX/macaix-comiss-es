"""Entradas do extrato do Mercado Pago da Açaí Foodtech (01/08 a 25/11/2026) que não batem com nada informado
no grupo de Florianópolis. Não entram na conta do Fred.
Decisões do Tiago: 26/11/2026, o que passou pelo checkout é do Shopify; 27/11/2026, o Shopify vai pela praça da entrega e os
Pix de POA foram confirmados pelo Matheus ou pelo Tiago. Canal, valor bruto e comprador vêm dos e-mails do Mercado Pago no
Gmail do Tiago. A classificação de cada entrada está em dados/tabelas/mp_fora_grupo.json (tem nomes e CPF parcial; fora do git).
Entrada: saida/mp_2026-08-01_a_2026-11-25.json, saida/grupo_floripa.json, dados/tabelas/mp_fora_grupo.json.
Saída: saida/mp_fora_grupo.json."""
import json
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
mov = json.load(open(RAIZ / "saida/mp_2026-08-01_a_2026-11-25.json"))
usados = {r["mp_id"] for r in json.load(open(RAIZ / "saida/grupo_floripa.json"))["rows"] if r["mp_id"]}
SHOP, DUV, NAO, B2B, POA = "Shopify", "Em dúvida", "Não é venda", "Já está no B2B", "Venda de POA"
NOTA = {k: (v["destino"], v["bruto"], v["canal"], v["comprador"], v["observacao"])
        for k, v in json.load(open(RAIZ / "dados/tabelas/mp_fora_grupo.json", encoding="utf-8")).items()}
ordem = [DUV, POA, SHOP, B2B, NAO]
rows, faltam = [], []
for m in mov:
    if m["valor"] <= 0 or m["id"] in usados: continue
    if m["descricao"].startswith("Liberação de dinheiro cancelada"): continue
    if m["id"] not in NOTA: faltam.append(m); continue
    dest, bruto, canal, quem, obs = NOTA[m["id"]]
    rows.append({"data": m["data"], "mp_id": m["id"], "destino": dest, "ordem": ordem.index(dest) + 1, "recebido": m["valor"],
                 "bruto": bruto, "taxa": round(bruto - m["valor"], 2), "canal": canal, "comprador": quem, "observacao": obs})
if faltam: raise SystemExit(f"entradas sem classificação: {faltam}")
rows.sort(key=lambda r: (r["ordem"], r["data"]))
codigo = open(__file__, encoding="utf-8").read()
json.dump({"rows": rows, "meta": [
    {"label": "mp_fora_grupo.py", "value": codigo, "type": "code", "lang": "python"},
    {"label": "Fonte", "value": "Extrato do Mercado Pago da Açaí Foodtech de 01/08 a 25/11/2026 e e-mails do Mercado Pago no Gmail do Tiago"},
    {"label": "Regra", "value": "Tiago, 26/11/2026: o que passou pelo checkout é do Shopify e vai para POA"}]},
    open(RAIZ / "saida/mp_fora_grupo.json", "w", encoding="utf-8"), ensure_ascii=False)
from collections import Counter
print(len(rows), Counter(r["destino"] for r in rows))
