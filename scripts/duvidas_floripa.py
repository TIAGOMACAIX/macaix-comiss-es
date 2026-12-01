"""Pontos em aberto na conta de Florianópolis: quando entrou no grupo, valor esperado, valor recebido, o que falta,
quem responde e quanto a resposta muda o saldo do acerto com o Fred.
Regra do Tiago (26/11/2026): conta só o que tem pagamento no Mercado Pago ou está lançado por escrito no modelo do grupo;
áudio só explica. As decisões que fecharam os pontos estão no Notion › Decisões.
Sobram dois tipos: venda lançada no grupo e marcada em dúvida em dados/tabelas/grupo_floripa.json (lista "duvida"), que
fica fora da comissão até chegar o pagamento; e o que entrou no Mercado Pago sem aparecer no grupo.
Efeito no saldo: negativo = o Fred passa a dever menos.
Entrada: saida/grupo_floripa.json e saida/mp_fora_grupo.json. Saída: saida/duvidas_floripa.json."""
import json
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
grupo = json.load(open(RAIZ / "saida/grupo_floripa.json"))["rows"]
mp = json.load(open(RAIZ / "saida/mp_fora_grupo.json"))["rows"]
B2C = 0.20
dm = lambda iso: iso[8:10] + "/" + iso[5:7]
out = []
for g in [x for x in grupo if x["status"] == "Em dúvida"]:
    out.append({"n": len(out) + 1, "item": g["cliente"] + ", " + g["produtos"], "no_grupo": "lançada em " + dm(g["informado_em"]),
                "esperado_min": g["valor"], "esperado_max": g["valor"], "recebido": g["mp_valor"], "recebido_onde": "venda de " + g["data"],
                "falta": "Lançada no grupo sem comprovante de pagamento. Entra na comissão quando o pagamento chegar no Mercado Pago", "quem": "Fred",
                "efeito_min": round(-(g["valor"] or 0) * B2C, 2), "efeito_max": 0, "efeito_txt": "", "obs": g["duvida"]})
for m in [x for x in mp if x["destino"] == "Em dúvida"]:
    out.append({"n": len(out) + 1, "item": m["comprador"], "no_grupo": "não lançada no formato", "esperado_min": None, "esperado_max": None,
                "recebido": m["recebido"], "recebido_onde": "MP " + dm(m["data"]), "falta": "Pix no Mercado Pago sem venda lançada no grupo. Se for venda do Fred, lançar no formato", "quem": "Fred",
                "efeito_min": round(-m["bruto"] * B2C, 2), "efeito_max": 0, "efeito_txt": "", "obs": m["observacao"]})
codigo = open(__file__, encoding="utf-8").read()
json.dump({"rows": out, "meta": [{"label": "duvidas_floripa.py", "value": codigo, "type": "code", "lang": "python"},
  {"label": "Leitura", "value": "efeito_min e efeito_max: quanto o saldo do acerto pode mudar (negativo, o Fred passa a dever menos)"}]},
  open(RAIZ / "saida/duvidas_floripa.json", "w", encoding="utf-8"), ensure_ascii=False)
for o in out: print(o["n"], o["item"], o["recebido"], o["efeito_min"])
