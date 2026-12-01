"""Vendas B2C de POA recebidas no Mercado Pago fora do Shopify (Pix direto e eventos), de 26/11/2025 a 25/11/2026.
Decisões do Tiago em 27/11/2026 (registro no Notion › Decisões):
- Pix de POA confirmados (dados/tabelas/mp_fora_grupo.json) entram com o bruto do e-mail do Mercado Pago.
- Pix direto sem pedido no Shopify: entra todo pagador com pista (cliente do Shopify em POA, cadastro no Shopify, valor igual
  a total de carrinho); os sem pista são "outras coisas" e ficam fora, salvo os aprovados um a um pelo Tiago. O pagador
  que o Tiago deixou em dúvida não entra nem sai: aparece como dúvida em Florianópolis (mp_fora_grupo.py).
- Dias de evento entram inteiros, um registro por dia.
- A comissão do Trigo está em aberto desde jul/2025; este extrato cobre só de 26/11/2025 em diante.
Valor da venda: Pix = valor recebido (Pix na chave não tem tarifa). Cartão nos eventos: valor recebido; o bruto não está no
extrato nem no Gmail.
Entrada: saida/conciliacao.json, dados/tabelas/mp_fora_grupo.json e dados/tabelas/b2c_poa_mp.json (pagadores com pista, fora e
aprovados, em dúvida; dias de evento; tem nomes, por isso fica fora do git).
Saída: saida/b2c_poa_mp.json."""
import json, re
from collections import defaultdict, Counter
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
conc = json.load(open(RAIZ / "saida/conciliacao.json"))["entradas"]
fora = json.load(open(RAIZ / "dados/tabelas/mp_fora_grupo.json", encoding="utf-8"))   # ID → destino, bruto, comprador, observação
T = json.load(open(RAIZ / "dados/tabelas/b2c_poa_mp.json", encoding="utf-8"))
PISTA, FORA, APROVADO, EVENTOS = T["pista"], set(T["fora"]), T["sem_pista_aprovado"], T["eventos"]
DUVIDA = set(T.get("duvida", []))
nome = lambda s: re.sub(r"^(Transferência Pix recebida|Pix recebido)\s*", "", s).strip().upper()
MIN = {"de", "da", "do", "dos", "das"}
tit = lambda s: " ".join(w.lower() if w.lower() in MIN else w.capitalize() for w in s.split())
rows, fora_lista = [], []
for e in conc:
    if e["grupo"] == "POA: Pix confirmado":
        f = fora[e["id"]]
        quem = "Matheus" if "Matheus" in f["observacao"] else "Tiago"
        rows.append({"data": e["data"], "mp_id": e["id"], "tipo": "Pix", "cliente": f["comprador"], "chave": f["comprador"], "vendas": 1,
                     "recebido": e["valor"], "valor": f["bruto"], "pista": "confirmada pelo " + quem, "observacao": f["observacao"]})
    elif e["grupo"] == "Pix direto sem pedido":
        n = nome(e["descricao"])
        if n in FORA: fora_lista.append(n); continue
        if n in DUVIDA: continue
        if n not in PISTA: raise SystemExit("sem decisão: " + n)
        rows.append({"data": e["data"], "mp_id": e["id"], "tipo": "Pix", "cliente": tit(n), "chave": tit(n), "vendas": 1,
                     "recebido": e["valor"], "valor": e["valor"], "pista": APROVADO[n]["pista"] if n in APROVADO and e["valor"] != APROVADO[n]["excecao_valor"] else PISTA[n], "observacao": "Pix direto sem pedido no Shopify; venda de POA (Tiago, 27/11)"})
ev = defaultdict(list)
for e in conc:
    if e["grupo"].startswith("Evento"): ev[e["data"]].append(e)
if set(ev) != set(EVENTOS): raise SystemExit(f"dias de evento diferentes: {sorted(ev)}")
dm = lambda s: s[8:10] + "/" + s[5:7] + "/" + s[:4]
for dia, es in sorted(ev.items()):
    pix = [x for x in es if "Liberação" not in x["descricao"]]; car = [x for x in es if "Liberação" in x["descricao"]]
    desc = " e ".join(t for t in ((f"{len(pix)} Pix" if pix else ""), (f"{len(car)} no cartão" if car else "")) if t)
    rows.append({"data": dia, "mp_id": "evento-" + dia, "tipo": "Evento", "cliente": "Evento " + dm(dia)[:5] + " (" + desc + ")", "chave": "Eventos", "vendas": len(es),
                 "recebido": round(sum(x["valor"] for x in es), 2), "valor": round(sum(x["valor"] for x in es), 2), "pista": "evento confirmado pelo Tiago",
                 "observacao": ("cartão pelo valor recebido (sem o bruto); " if car else "") + EVENTOS[dia] + "Tiago, 27/11"})
rows.sort(key=lambda r: r["data"])
codigo = open(__file__, encoding="utf-8").read()
json.dump({"rows": rows, "meta": [{"label": "b2c_poa_mp.py", "value": codigo, "type": "code", "lang": "python"},
    {"label": "Fonte", "value": "Extrato do Mercado Pago da Açaí Foodtech de 26/11/2025 a 25/11/2026, conciliado com o Shopify, o OMIE e o grupo de Florianópolis"},
    {"label": "Fora (sem pista, outras coisas)", "value": ", ".join(sorted(set(fora_lista)))}]}, open(RAIZ / "saida/b2c_poa_mp.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(rows), Counter(r["tipo"] for r in rows), round(sum(r["valor"] for r in rows), 2))
for a in ("2025", "2026"): print(a, round(sum(r["valor"] for r in rows if r["data"][:4] == a), 2))
print("fora:", Counter(fora_lista))
