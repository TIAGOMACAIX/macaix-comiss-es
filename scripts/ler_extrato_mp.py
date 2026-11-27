"""Lê os extratos do Mercado Pago (PDF) e grava os movimentos de cada um.
Entrada: dados/brutos/mp/extrato_<início>_a_<fim>.pdf (extrato baixado no app do Mercado Pago). Usa o pdftotext -layout.
Saída: saida/mp_<início>_a_<fim>.json, uma linha por movimento: data, descrição, ID da operação, valor e saldo."""
import json, re, subprocess
from pathlib import Path
RAIZ = Path(__file__).resolve().parents[1]
num = lambda v: float(v.replace(".", "").replace(",", "."))
(RAIZ / "saida").mkdir(exist_ok=True)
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
