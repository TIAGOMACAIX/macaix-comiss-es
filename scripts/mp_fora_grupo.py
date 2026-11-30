"""Entradas do Mercado Pago da Açaí Foodtech, desde o início do contrato do Fred, que não são vendas do grupo de
Florianópolis: para onde foi cada uma. Não entram na conta do Fred; a que ninguém explicou fica "Em dúvida" e aparece
na lista de dúvidas de Florianópolis.
Destino, nesta ordem: (1) a classificação manual de dados/tabelas/mp_fora_grupo.json (canal, valor bruto e comprador dos
e-mails do Mercado Pago no Gmail do Tiago; tem nomes e CPF parcial, por isso fica fora do git); (2) o grupo dado pela
conciliação: pedido do Shopify, transferência interna ou recebimento de NF; (3) venda B2C de POA aprovada pelo Tiago
(saida/b2c_poa_mp.json, Pix direto ou dia de evento); (4) o resto: "Em dúvida".
Decisões do Tiago: 27/11/2026, o Shopify vai pela praça da entrega; os Pix de POA foram confirmados pelo Matheus ou pelo
Tiago. 30/11/2026: o contrato do Fred vale desde julho (Notion › Parceiros, Início do contrato: 01/07/2026).
Entrada: saida/mp_movimentos.json, saida/grupo_floripa.json, dados/tabelas/mp_fora_grupo.json, saida/conciliacao.json,
saida/b2c_poa_mp.json.
Saída: saida/mp_fora_grupo.json."""
import json, re
from collections import Counter
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
INICIO = "2026-07-01"   # início do contrato do Fred
mov = json.load(open(RAIZ / "saida/mp_movimentos.json"))
usados = {r["mp_id"] for r in json.load(open(RAIZ / "saida/grupo_floripa.json"))["rows"] if r["mp_id"]}
NOTA = json.load(open(RAIZ / "dados/tabelas/mp_fora_grupo.json", encoding="utf-8"))
conc = {(e["id"], e["data"]): e for e in json.load(open(RAIZ / "saida/conciliacao.json"))["entradas"]}
poa = json.load(open(RAIZ / "saida/b2c_poa_mp.json"))["rows"]
poa_id = {r["mp_id"]: r for r in poa if r["tipo"] == "Pix"}
poa_dia = {r["data"]: r for r in poa if r["tipo"] == "Evento"}
SHOP, DUV, NAO, B2B, POA = "Shopify", "Em dúvida", "Não é venda", "Já está no B2B", "Venda de POA"
ordem = [DUV, POA, SHOP, B2B, NAO]
pagador = lambda s: re.sub(r"^(Transferência Pix recebida|Pix recebido|Pagamento com Código QR Pix)\s*", "", s).strip()
rows = []
for m in mov:
    if m["valor"] <= 0 or m["data"] < INICIO or m["id"] in usados: continue
    if m["id"] in NOTA:
        n = NOTA[m["id"]]; dest, bruto, canal, quem, obs = n["destino"], n["bruto"], n["canal"], n["comprador"], n["observacao"]
    else:
        e = conc[(m["id"], m["data"])]; g = e["grupo"]; bruto, canal, quem = m["valor"], m["descricao"], pagador(m["descricao"])
        if g.startswith("Shopify"):
            dest, bruto, quem = SHOP, e["total_pedido"], e["cliente_pedido"]
            canal = e["pagamento_pedido"].replace("Mercado Pago ", "")
            obs = "Shopify " + e["pedido"] + ("; reembolsado depois" if "reembolsado" in g else "")
        elif g == "Interno": dest, obs = NAO, e["detalhe"]
        elif g == "B2B com NF": dest, obs = B2B, e["detalhe"]
        elif m["id"] in poa_id: dest, obs = POA, "venda de POA: " + poa_id[m["id"]]["pista"]
        elif m["data"] in poa_dia:
            dest, obs = POA, poa_dia[m["data"]]["cliente"] + ", venda de POA (Tiago, 27/11/2026)"
            if m["descricao"].startswith("Liberação"): quem = "cartão"
        else: dest, obs = DUV, "sem venda no grupo e sem pedido no Shopify"
    rows.append({"data": m["data"], "mp_id": m["id"], "destino": dest, "ordem": ordem.index(dest) + 1, "recebido": m["valor"],
                 "bruto": bruto, "taxa": round(bruto - m["valor"], 2), "canal": canal, "comprador": quem, "observacao": obs})
rows.sort(key=lambda r: (r["ordem"], r["data"]))
codigo = open(__file__, encoding="utf-8").read()
json.dump({"rows": rows, "meta": [
    {"label": "mp_fora_grupo.py", "value": codigo, "type": "code", "lang": "python"},
    {"label": "Fonte", "value": "Extratos do Mercado Pago da Açaí Foodtech desde " + INICIO[8:] + "/" + INICIO[5:7] + "/" + INICIO[:4] + ", conciliação com o Shopify e o OMIE, e e-mails do Mercado Pago no Gmail do Tiago"}]},
    open(RAIZ / "saida/mp_fora_grupo.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(rows), Counter(r["destino"] for r in rows))
