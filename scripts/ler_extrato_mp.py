"""Lê os extratos do Mercado Pago (PDF) e grava os movimentos de cada um.
Entrada: dados/brutos/mp/extrato_<início>_a_<fim>.pdf (extrato baixado no app do Mercado Pago). Usa o pdftotext -layout.
Saída: saida/mp_<início>_a_<fim>.json, uma linha por movimento: data, descrição, ID da operação, valor e saldo; e
saida/mp_movimentos.json, todos os extratos juntos, sem repetir o movimento que aparece em mais de um (mesma data, ID e valor).
O mesmo ID pode aparecer em datas diferentes (liberação, retenção e devolução da mesma venda)."""
import json, re, subprocess
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
num = lambda v: float(v.replace(".", "").replace(",", "."))
(RAIZ / "saida").mkdir(exist_ok=True)
todos, vistos = [], set()
for pdf in sorted((RAIZ / "dados/brutos/mp").glob("extrato_*.pdf")):
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    mov = []
    for b in re.split(r"\n\s*\n", txt):
        linhas = [l for l in b.split("\n") if l.strip()]
        if not linhas: continue
        tudo = " ".join(linhas)
        data = re.search(r"\b(\d{2})-(\d{2})-(\d{4})\b", tudo)
        ident = re.search(r"\b(\d{10,13})\b", tudo)
        valores = re.findall(r"R\$\s*(-?[\d\.]+,\d{2})", tudo)
        if not (data and ident and len(valores) >= 2) or "Saldo inicial" in tudo: continue
        desc = tudo
        for p in (data.group(0), ident.group(0)) + tuple("R$ " + v for v in valores[:2]):
            desc = desc.replace(p, " ")
        mov.append({"data": f"{data.group(3)}-{data.group(2)}-{data.group(1)}", "descricao": re.sub(r"\s+", " ", desc).strip(),
                    "id": ident.group(1), "valor": num(valores[0]), "saldo": num(valores[1])})
    saida = RAIZ / "saida" / ("mp_" + pdf.stem.removeprefix("extrato_") + ".json")
    json.dump(mov, open(saida, "w"), ensure_ascii=False, indent=0)
    print(saida.name, len(mov), "movimentos")
    for m in mov:
        k = (m["data"], m["id"], m["valor"])
        if k not in vistos: vistos.add(k); todos.append({**m, "extrato": saida.name})
todos.sort(key=lambda m: m["data"])   # ordem estável: dentro do dia, a ordem do extrato
json.dump(todos, open(RAIZ / "saida/mp_movimentos.json", "w"), ensure_ascii=False, indent=0)
print("mp_movimentos.json", len(todos), "movimentos, de", todos[0]["data"], "a", todos[-1]["data"])
