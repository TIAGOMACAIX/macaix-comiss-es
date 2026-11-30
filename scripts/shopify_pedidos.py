"""Pedidos do Shopify (loja maçaix) desde 01/07/2025: um por linha, e os itens de cada pedido.
Tiago, 27/11/2026: a comissão do Trigo está em aberto desde jul/2025.
Entrada: dados/brutos/shopify/pedidos_*.json (um por ano: pedidos_2025.json, pedidos_2026.json...), respostas da API Admin do Shopify (conector do Shopify,
consulta orders com query "created_at:>=AAAA-MM-DDT03:00:00Z created_at:<AAAA-MM-DDT03:00:00Z", 50 por página; campos: name
createdAt cancelledAt test displayFinancialStatus paymentGatewayNames customer{displayName} shippingAddress{city provinceCode}
subtotalPriceSet totalDiscountsSet totalShippingPriceSet totalPriceSet totalRefundedSet currentTotalPriceSet discountCodes
lineItems{name quantity currentQuantity originalUnitPriceSet discountedTotalSet}), gravadas como {"data":{"orders":{"nodes":[...]}}}. O mesmo pedido em dois arquivos: vale o do arquivo de nome maior.
Saída: saida/shopify_pedidos.json e saida/shopify_itens.json.
Datas no fuso da loja (-03). Situação: Pago, Reembolsado, Expirado (pagamento não concluído) ou Cancelado.
Produtos = subtotal do pedido depois dos descontos, sem frete; é a base da comissão de 10% do Trigo (Tiago, 26/11/2026).
Entrega lançada como item do pedido ("entrega", "entrega uber", dez/2025) conta como frete, não como produto.
Pedido pago com valor zero (teste) não conta. Item com "(2L)" no nome é 2L."""
import json
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
from datetime import datetime, timedelta
raw = list({n["name"]: n for f in sorted((RAIZ / "dados/brutos/shopify").glob("pedidos_*.json"))
             for n in json.load(open(f))["data"]["orders"]["nodes"]}.values())
raw.sort(key=lambda n: n["createdAt"])
m = lambda x, k: round(float(x[k]["shopMoney"]["amount"]), 2) if x.get(k) else 0.0
TAM = [("5L", 5, "MX01"), ("2L", 2, "MX02"), ("500ml", 0.5, "MX03"), ("240ml", 0.24, "PRD00001")]
pedidos, itens = [], []
for x in raw:
    if x["test"]: continue
    dt = (datetime.fromisoformat(x["createdAt"].replace("Z", "+00:00")) - timedelta(hours=3)).date().isoformat()
    st = x["displayFinancialStatus"]
    situacao = "Cancelado" if x["cancelledAt"] else {"PAID": "Pago", "PARTIALLY_REFUNDED": "Pago", "REFUNDED": "Reembolsado", "EXPIRED": "Expirado"}.get(st, st)
    end = x["shippingAddress"] or {}
    ent = [li for li in x["lineItems"]["nodes"] if li["name"].lower().startswith("entrega")]
    frete_item = round(sum(float(li["discountedTotalSet"]["shopMoney"]["amount"]) for li in ent), 2)
    produtos = round(m(x, "subtotalPriceSet") - frete_item, 2); reemb = m(x, "totalRefundedSet")
    valido = situacao == "Pago" and produtos > 0
    pedidos.append({"pedido": x["name"], "data": dt, "cliente": (x["customer"] or {}).get("displayName") or "sem nome",
        "cidade": (end.get("city") or "").strip().title() or "sem endereço", "uf": end.get("provinceCode") or "",
        "pagamento": " + ".join(x["paymentGatewayNames"]), "situacao": situacao, "cupom": ", ".join(x["discountCodes"]),
        "bruto": round(produtos + m(x, "totalDiscountsSet"), 2), "desconto": m(x, "totalDiscountsSet"), "produtos": produtos,
        "frete": round(m(x, "totalShippingPriceSet") + frete_item, 2), "frete_como_item": frete_item, "total": m(x, "totalPriceSet"), "reembolsado": reemb, "total_atual": m(x, "currentTotalPriceSet"),
        "valido": "Sim" if valido else "Não"})
    for li in x["lineItems"]["nodes"]:
        if li in ent: continue
        nome = li["name"]; t = next(((a, l, s) for a, l, s in TAM if nome.lower().endswith(a.lower()) or "(" + a.lower() + ")" in nome.lower()), (nome, 0, ""))
        qtd = li["currentQuantity"] if valido else li["quantity"]
        itens.append({"pedido": x["name"], "data": dt, "cliente": pedidos[-1]["cliente"], "situacao": situacao, "valido": pedidos[-1]["valido"],
            "produto": nome, "sku": t[2], "tam": t[0], "qtd": qtd, "litros": round(qtd * t[1], 2),
            "preco": round(float(li["originalUnitPriceSet"]["shopMoney"]["amount"]), 2), "valor": round(float(li["discountedTotalSet"]["shopMoney"]["amount"]), 2)})
# desconto do carrinho rateado entre os itens do pedido: a soma dos itens fecha com o subtotal (Produtos)
for ped in pedidos:
    its = [i for i in itens if i["pedido"] == ped["pedido"]]
    soma = sum(i["valor"] for i in its)
    for i in its: i["valor_liq"] = round(i["valor"] * ped["produtos"] / soma, 2) if soma else 0.0
codigo = open(__file__, encoding="utf-8").read()
meta = [{"label": "shopify_pedidos.py", "value": codigo, "type": "code", "lang": "python"},
        {"label": "Fonte", "value": "Shopify, loja maçaix, API Admin (pedidos criados desde 01/07/2025), lida em 27/11/2026"}]
json.dump({"rows": pedidos, "meta": meta}, open(RAIZ / "saida/shopify_pedidos.json", "w", encoding="utf-8"), ensure_ascii=False)
json.dump({"rows": itens, "meta": meta}, open(RAIZ / "saida/shopify_itens.json", "w", encoding="utf-8"), ensure_ascii=False)
from collections import Counter
v = [p for p in pedidos if p["valido"] == "Sim"]
print(len(pedidos), Counter(p["situacao"] for p in pedidos))
print("pagos", len(v), "bruto", round(sum(p["bruto"] for p in v), 2), "desc", round(sum(p["desconto"] for p in v), 2), "produtos", round(sum(p["produtos"] for p in v), 2),
      "frete", round(sum(p["frete"] for p in v), 2), "total", round(sum(p["total"] for p in v), 2), "comissão 10%", round(sum(p["produtos"] for p in v) * 0.1, 2))
print(Counter(p["uf"] for p in v), Counter(i["tam"] for i in itens if i["valido"] == "Sim"))
print("fora do pago:", [(p["pedido"], p["data"], p["situacao"], p["total"], p["reembolsado"]) for p in pedidos if p["valido"] != "Sim"])
