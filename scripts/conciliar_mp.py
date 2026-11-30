"""Concilia cada entrada dos extratos do Mercado Pago (todos os de dados/brutos/mp, juntos).
Ordem: (A) o que já está classificado: vendas do grupo de Florianópolis e a classificação manual de
dados/tabelas/mp_fora_grupo.json; (B) internos (transferências da própria
empresa; valor retido em reclamação e devolvido); (C) pedidos do Shopify, casados um a um: pedido pago pelo Mercado Pago
casa com entrada de cartão (líquido = total × 0,9502) ou de Pix do checkout (total × 0,9901), tolerância 0,06 ponto
percentual, entre 1 dia antes e 3 dias depois da data local do pedido; pedido pago por Pix manual casa com Pix recebido do
mesmo valor, ou de valor até 3% diferente quando o nome do pagador bate; nome igual tem prioridade; numa segunda passada,
pedido do Mercado Pago e entrada de cartão que sobraram no mesmo dia, líquido entre 94% e 100%; (D) recebimento de NF no
OMIE (mesmo valor, até 3 dias); (E) o resto vira candidato: dia com 4 ou mais entradas de até R$ 90 é evento; o resto é
Pix direto, Pix por QR ou cartão sem pedido.
Entrada: saida/mp_movimentos.json, saida/grupo_floripa.json, dados/tabelas/mp_fora_grupo.json,
dados/brutos/shopify/pedidos_*.json, saida/titulos.json.
Saída: saida/conciliacao.json (cada entrada com o grupo, o detalhe e, se casou com o Shopify, o pedido; e os pedidos do
Shopify pagos sem entrada no extrato)."""
import json, re, unicodedata
from collections import Counter
from pathlib import Path
from datetime import date, datetime, timedelta
RAIZ = Path(__file__).resolve().parents[1]
todos = json.load(open(RAIZ / "saida/mp_movimentos.json"))
mov = [m for m in todos if m["valor"] > 0]
d = lambda s: date.fromisoformat(s)
STOP = {"pix", "recebido", "recebida", "transferencia", "pagamento", "com", "codigo", "de", "da", "do", "dos", "das", "ltda", "liberacao", "dinheiro"}
def tok(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return {t for t in re.findall(r"[a-z]{3,}", s) if t not in STOP}
cls = {}
for r in json.load(open(RAIZ / "saida/grupo_floripa.json"))["rows"]:
    if r["mp_id"]: cls[r["mp_id"]] = ("Florianópolis: venda do grupo", r["cliente"])
pedido_ja = {}
for mp_id, r in json.load(open(RAIZ / "dados/tabelas/mp_fora_grupo.json", encoding="utf-8")).items():
    dest = {"Shopify": "Shopify", "Venda de POA": "POA: Pix confirmado", "Já está no B2B": "B2B com NF", "Não é venda": "Interno"}.get(r["destino"])
    if not dest: continue   # "Em dúvida" na tabela: segue para a conciliação automática
    cls[mp_id] = (dest, r["comprador"])
    for n in re.findall(r"#\d{4}", r["observacao"]): pedido_ja[n] = mp_id
retido = {m["id"] for m in todos if m["valor"] < 0 and "retido" in m["descricao"].lower()}
for m in mov:
    if m["id"] in cls: continue
    if "ACAI FOODTECH" in m["descricao"].upper(): cls[m["id"]] = ("Interno", "transferência da própria empresa")
    elif m["descricao"].startswith("Reembolso") and m["id"] in retido: cls[m["id"] + "@" + m["data"]] = ("Interno", "valor retido em reclamação e devolvido; não é venda nova")
ped = []
brutos = {n["name"]: n for f in sorted((RAIZ / "dados/brutos/shopify").glob("pedidos_*.json")) for n in json.load(open(f))["data"]["orders"]["nodes"]}
for p in sorted(brutos.values(), key=lambda n: n["createdAt"]):
    loc = (datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")) - timedelta(hours=3)).date().isoformat()
    ped.append({"pedido": p["name"], "data": loc, "pagamento": " + ".join(p["paymentGatewayNames"]), "cliente": (p["customer"] or {}).get("displayName") or "",
                "uf": (p["shippingAddress"] or {}).get("provinceCode") or "", "total": float(p["totalPriceSet"]["shopMoney"]["amount"]),
                "situacao": "CANCELLED" if p["cancelledAt"] and p["displayFinancialStatus"] == "PAID" else p["displayFinancialStatus"]})
ped = [p for p in ped if p["situacao"] in ("PAID", "REFUNDED", "PARTIALLY_REFUNDED") and p["data"] >= "2025-11-20"]
chave = lambda m: m["id"] + "@" + m["data"]
casou = {}   # entrada do extrato → pedido do Shopify
livre = lambda m: chave(m) not in cls and m["id"] not in cls
pares = []
for p in ped:
    if p["pedido"] in pedido_ja: p["mp"] = pedido_ja[p["pedido"]]; casou[p["mp"]] = p; continue
    for m in mov:
        if not livre(m): continue
        dd = (d(m["data"]) - d(p["data"])).days
        nome = bool(tok(p["cliente"]) & tok(m["descricao"]))
        if "Mercado Pago" in p["pagamento"]:
            if not (-1 <= dd <= 3) or "Transferência" in m["descricao"]: continue
            err = min(abs(m["valor"] / p["total"] - t) for t in (0.9502, 0.9901))
            if err > 0.0006: continue
        elif p["pagamento"] == "Pix":
            if not (-2 <= dd <= 3) or "Pix" not in m["descricao"] and not m["descricao"].isupper(): continue
            err = abs(m["valor"] - p["total"]) / p["total"]
            if not (err < 0.0001 or (nome and err <= 0.03)): continue
        else: continue
        pares.append((0 if nome else 1, round(err, 4), abs(dd), p["pedido"], chave(m), p, m))
usado_p, usado_m = set(pedido_ja), set()
for nome, err, dd, num, k, p, m in sorted(pares, key=lambda x: x[:3]):
    if num in usado_p or k in usado_m: continue
    usado_p.add(num); usado_m.add(k); p["mp"] = m["id"]; casou[k] = p
    dif = "" if err < 0.0001 or "Mercado Pago" in p["pagamento"] else f"; pago {m['valor']:.2f}, pedido {p['total']:.2f}"
    cls[k] = ("Shopify" + (" (reembolsado depois)" if p["situacao"] != "PAID" else ""), f'{p["pedido"]} · {p["cliente"]} · {p["uf"] or "sem endereço"} · {p["pagamento"].replace("Mercado Pago ", "MP ")}{dif}')
# segunda passada: pedido do Mercado Pago que sobrou e entrada de cartão que sobrou no mesmo dia, líquido entre 94% e 100%
for p in ped:
    if p.get("mp") or "Mercado Pago" not in p["pagamento"]: continue
    c = [m for m in mov if livre(m) and chave(m) not in usado_m and "Liberação" in m["descricao"] and abs((d(m["data"]) - d(p["data"])).days) <= 1 and 0.94 <= m["valor"] / p["total"] < 1]
    if len(c) == 1:
        m = c[0]; usado_m.add(chave(m)); p["mp"] = m["id"]; casou[chave(m)] = p
        cls[chave(m)] = ("Shopify", f'{p["pedido"]} · {p["cliente"]} · {p["uf"] or "sem endereço"} · tarifa {100 * (1 - m["valor"] / p["total"]):.2f}%, fora do padrão')
for t in json.load(open(RAIZ / "saida/titulos.json"))["rows"]:
    if not t.get("pagamento"): continue
    for m in mov:
        if livre(m) and abs(m["valor"] - float(t["valor_pago"])) < 0.01 and abs((d(m["data"]) - d(t["pagamento"])).days) <= 3:
            cls[chave(m)] = ("B2B com NF", f'NF {t["nf"]} parcela {t["parcela"]}'); break
out = []
for m in mov:
    g, det = cls.get(chave(m)) or cls.get(m["id"]) or (None, "")
    p = casou.get(chave(m)) or casou.get(m["id"]) or {}
    out.append({"data": m["data"], "id": m["id"], "valor": m["valor"], "descricao": m["descricao"], "grupo": g, "detalhe": det,
                "pedido": p.get("pedido", ""), "cliente_pedido": p.get("cliente", ""), "total_pedido": p.get("total"), "pagamento_pedido": p.get("pagamento", "")})
dia = Counter(o["data"] for o in out if o["grupo"] is None and o["valor"] <= 90)
for o in out:
    if o["grupo"]: continue
    if dia[o["data"]] >= 4: o["grupo"] = "Evento (muitas vendas pequenas no dia)"
    elif "Liberação" in o["descricao"]: o["grupo"] = "Cartão sem pedido"
    elif o["descricao"].startswith("Pagamento com Código QR"): o["grupo"] = "Pix por QR sem pedido"
    else: o["grupo"] = "Pix direto sem pedido"
sem = [p for p in ped if not p.get("mp") and p["data"] >= "2025-11-26"]
json.dump({"entradas": out, "shopify_sem_entrada": sem}, open(RAIZ / "saida/conciliacao.json", "w"), ensure_ascii=False, indent=1)
tot, n = Counter(), Counter()
for o in out: tot[o["grupo"]] += o["valor"]; n[o["grupo"]] += 1
for g in sorted(tot, key=lambda g: -tot[g]): print(f"{g:42s} {n[g]:4d} {tot[g]:10.2f}")
print("total", len(out), round(sum(tot.values()), 2))
print("pedidos do Shopify sem entrada no MP:"); [print("  ", p["pedido"], p["data"], p["pagamento"], p["cliente"], p["total"], p["situacao"]) for p in sem]
