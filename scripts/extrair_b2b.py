"""Extrai do OMIE as NFs B2B nacionais (POA e Florianópolis), cruza com o Notion (canal do cliente, pedidos, recebimentos e
comissões) e grava as bases do painel: nfs, itens, títulos, taxas de comissão, recebimentos do Notion e motor de margem.
Entrada: API do OMIE (OMIE_APP_KEY, OMIE_APP_SECRET), API do Notion (NOTION_TOKEN, integração só de leitura), planilha
MACAIX_Precos_Cenarios.xlsx (variável PLANILHA; padrão: ../acaifoodtech-producao/MACAIX_Precos_Cenarios.xlsx) e
dados/tabelas/b2b_regras.json (decisões do Tiago por NF e por cliente; tem nomes de clientes, por isso fica fora do git).
Saída: saida/nfs.json, itens.json, titulos.json, taxas.json, notion_fin.json, motor.json.
Período: B2B_INICIO e B2B_FIM (padrão 01/01/2026 a 26/11/2026). Para POA de jul–dez/2025 (Tiago, 27/11/2026: a comissão do
Trigo está em aberto desde jul/2025): B2B_INICIO=01/07/2025 B2B_FIM=31/12/2025 B2B_SUFIXO=_2025 B2B_OPERACOES=POA, que grava
só saida/nfs_2025.json, itens_2025.json e titulos_2025.json, com as NFs de POA."""
import html, json, os, sys, time, datetime as dt, urllib.request, urllib.error
from collections import defaultdict
import openpyxl

INICIO, FIM = os.environ.get("B2B_INICIO", "01/01/2026"), os.environ.get("B2B_FIM", "26/11/2026")   # 2025 de POA: B2B_INICIO=01/07/2025 B2B_FIM=31/12/2025 (Tiago, 27/11/2026: comissão do Trigo em aberto desde jul/2025)
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANILHA = os.environ.get("PLANILHA", os.path.join(RAIZ, "..", "acaifoodtech-producao", "MACAIX_Precos_Cenarios.xlsx"))
SAIDA = os.path.join(RAIZ, "saida")
SUFIXO = os.environ.get("B2B_SUFIXO", "")
OPERACOES = set(filter(None, os.environ.get("B2B_OPERACOES", "").split(",")))   # vazio = todas
OPS = {"1.01.96": "POA", "1.01.03": "Florianópolis"}   # categorias OMIE (data/cenarios_fiscais.json)
VENDA = {"6.101", "6.102"}                              # CFOP de venda; 6.905 e 6.910 ficam fora
LITROS = {"MX01": 5, "MX02": 2, "MX03": 0.5, "PRD00001": 0.24, "PB02": 5}  # volume do catálogo; PB02 = "Açaí Premium Blend 5L" (SKU de 2025, nome na NF)
REG = json.load(open(os.path.join(RAIZ, "dados", "tabelas", "b2b_regras.json"), encoding="utf-8"))
EXCLUIR_NF, PAGO_PIX_TIAGO, OBS_TIAGO = REG["excluir_nf"], REG["pago_pix_tiago"], REG["obs_tiago"]   # NF → motivo (Tiago, com data)
# Comissão repartida por cliente (código no OMIE): partes (operação do representante, componente, %) sobre o valor bruto da NF,
# em qualquer categoria; piso_entrega: caixa do SKU vendida abaixo do preço conta pelo preço (acordo do frete)
REGRA_CLIENTE = {int(k): {**v, "partes": [tuple(p) for p in v["partes"]]} for k, v in REG["regra_cliente"].items()}
# Rede de cada loja: pelo nome fantasia no OMIE; exceções pelo código do cliente
REDE_POR_NOME = [tuple(p) for p in REG["rede_por_nome"]]
REDE_POR_CODIGO = {int(k): v for k, v in REG["rede_por_codigo"].items()}
def rede_de(codcli, nome):
    if codcli in REDE_POR_CODIGO: return REDE_POR_CODIGO[codcli]
    for chave, rede in REDE_POR_NOME:
        if chave in (nome or "").upper(): return rede
    return nome
NOTION_DB = {"clientes": "4ef589c4-3aa6-4409-b75f-b49b67571693", "pedidos": "f23bec81-4f73-4440-90ca-2259d3dd4a38",
             "movimentos": "670668e8-fddc-4565-9a1f-478640f8cff2", "parceiros": "982422a3-145a-4fcb-b8c4-0f6361e686d8"}
CANAL_OP = {"Porto Alegre": "POA", "Florianópolis": "Florianópolis"}
PRODUTO = {"MX01": "Açaí Intense Blend 5L", "MX02": "Açaí Intense Blend 2L",
           "MX03": "Açaí Intense Blend 500ml", "PRD00001": "Açaí Intense Blend 240ml",
           "P0240": "Pote 240ml + tampa", "P0006222": "Pote Premium 500ml",
           "PB02": "Açaí Premium Blend 5L", "PO01": "Polpa amazônica"}

def call(endpoint, method, params):
    body = {"call": method, "app_key": os.environ["OMIE_APP_KEY"],
            "app_secret": os.environ["OMIE_APP_SECRET"], "param": [params]}
    for i in range(5):
        req = urllib.request.Request("https://app.omie.com.br/api/v1/" + endpoint,
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            erro = e.read().decode(errors="replace")
            if e.code in (425, 429, 500, 502, 503) or "REDUNDANT" in erro:
                time.sleep(3 * (i + 1)); continue
            raise RuntimeError(f"{method}: {erro}")
    raise RuntimeError(f"{method}: sem resposta")

def paginas(endpoint, method, base, chave, rpp=100, pag="pagina", reg="registros_por_pagina", tot="total_de_paginas"):
    out, p = [], 1
    while True:
        r = call(endpoint, method, {**base, pag: p, reg: rpp})
        out += r.get(chave) or []
        if p >= int(r.get(tot, 1) or 1): return out
        p += 1

def notion(method, path, body=None):
    req = urllib.request.Request("https://api.notion.com/v1/" + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + os.environ["NOTION_TOKEN"], "Notion-Version": "2022-06-28",
                                          "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())

def notion_query(db):
    out, body = [], {}
    while True:
        r = notion("POST", f"databases/{db}/query", body); out += r["results"]
        if not r.get("has_more"): return out
        body = {"start_cursor": r["next_cursor"]}

def prop(p):
    t = p["type"]; v = p.get(t)
    if t in ("title", "rich_text"): return "".join(x["plain_text"] for x in v)
    if t in ("select", "status"): return v and v["name"]
    if t == "date": return v and v["start"]
    if t == "relation": return [x["id"] for x in v]
    if t == "formula": return v.get(v["type"])
    return v

iso = lambda s: dt.datetime.strptime(s, "%d/%m/%Y").date().isoformat() if s else None

nfs = paginas("produtos/nfconsultar/", "ListarNF", {"apenas_importado_api": "N", "dEmiInicial": INICIO, "dEmiFinal": FIM}, "nfCadastro")
clientes = {c["codigo_cliente_omie"]: c for c in paginas("geral/clientes/", "ListarClientes", {"apenas_importado_api": "N"}, "clientes_cadastro", rpp=50)}
for c in clientes.values():   # o OMIE devolve nomes com entidade HTML ("Sabor &amp; Saúde")
    for k in ("nome_fantasia", "razao_social"):
        if c.get(k): c[k] = html.unescape(c[k])
vendedores = {v["codigo"]: v for v in call("geral/vendedores/", "ListarVendedores", {"pagina": 1, "registros_por_pagina": 100})["cadastro"]}
cr = paginas("financas/contareceber/", "ListarContasReceber", {"apenas_importado_api": "N", "filtrar_por_emissao_de": INICIO, "filtrar_por_emissao_ate": "31/12/2026"}, "conta_receber_cadastro", rpp=200)
mov = paginas("financas/mf/", "ListarMovimentos", {"dDtEmisDe": INICIO, "dDtEmisAte": "31/12/2026"}, "movimentos", rpp=500, pag="nPagina", reg="nRegPorPagina", tot="nTotPaginas")

# NFs do escopo: saída, autorizada, categoria de POA ou Florianópolis; mais as de outra categoria com cliente no RS ou SC
escopo = []
for n in nfs:
    if n["ide"]["tpNF"] != "1" or n["ide"]["dCan"]: continue
    cat = n["compl"].get("cCodCateg"); cli = clientes.get(n["nfDestInt"]["nCodCli"], {})
    if cat in OPS or (cat and cat.startswith("1.01") and cat != "1.01.97" and cli.get("estado") in ("RS", "SC")):
        escopo.append(n)

escopo = [n for n in escopo if n["ide"]["nNF"][-4:] not in EXCLUIR_NF]
autorizada = {}
for n in escopo:   # NF autorizada na SEFAZ = o OMIE tem o XML com protocolo (procNFe)
    u = call("produtos/notafiscalutil/", "GetUrlNotaFiscal", {"nCodNF": n["compl"]["nIdNF"]})
    autorizada[n["ide"]["nNF"]] = "procNFe" in (u.get("cUrlNF") or "")
motivo_sefaz = {}   # mensagem da SEFAZ das NFs sem autorização
for n in escopo:
    if not autorizada[n["ide"]["nNF"]]:
        st = call("produtos/pedido/", "StatusPedido", {"codigo_pedido": n["compl"]["nIdPedido"]})
        msgs = [m for l in st.get("ListaNfe", []) if l.get("numero_nfe") == n["ide"]["nNF"] for m in l.get("mensagens", [])]
        motivo_sefaz[n["ide"]["nNF"]] = "; ".join(m["cCodigo"] + " " + m["cDescricao"] for m in msgs)

ncli = {r["id"]: {k: prop(v) for k, v in r["properties"].items()} for r in notion_query(NOTION_DB["clientes"])}
nped = {r["id"]: {k: prop(v) for k, v in r["properties"].items()} for r in notion_query(NOTION_DB["pedidos"])}
nmov = [{k: prop(v) for k, v in r["properties"].items()} for r in notion_query(NOTION_DB["movimentos"])]
npar = [{k: prop(v) for k, v in r["properties"].items()} for r in notion_query(NOTION_DB["parceiros"])]
canal_omie = {c["Código no OMIE"]: CANAL_OP.get(c.get("Canal")) for c in ncli.values() if c.get("Código no OMIE")}
ped_omie = {p["Nº do pedido OMIE"]: p for p in nped.values() if p.get("Nº do pedido OMIE")}
cli_canal = {cid: CANAL_OP.get(c.get("Canal")) for cid, c in ncli.items()}

pedidos = {}
for n in escopo:
    pv = call("produtos/pedido/", "ConsultarPedido", {"codigo_pedido": n["compl"]["nIdPedido"]})["pedido_venda_produto"]
    pedidos[n["ide"]["nNF"]] = {**pv.get("informacoes_adicionais", {}), "numero_pedido": pv["cabecalho"].get("numero_pedido")}

titulos_nf = defaultdict(list)
for t in cr:
    if t["status_titulo"] != "CANCELADO": titulos_nf[t.get("numero_documento_fiscal")].append(t)
pagos = defaultdict(list)
for m in mov:
    d = m["detalhes"]
    if d.get("cGrupo") == "CONTA_A_RECEBER" and m["resumo"].get("cLiquidado") == "S":
        pagos[(d.get("cNumDocFiscal"), d.get("cNumParcela"))].append((d.get("dDtPagamento"), m["resumo"]["nValPago"]))


linhas_nf, linhas_item, linhas_tit = [], [], []
for n in sorted(escopo, key=lambda n: n["ide"]["nNF"]):
    nf = n["ide"]["nNF"]; cat = n["compl"]["cCodCateg"]; codcli = n["nfDestInt"]["nCodCli"]
    canal = canal_omie.get(codcli)
    op = OPS.get(cat) or canal or "Outra categoria"   # categoria do OMIE; fora das duas, o canal do cliente no Notion
    if n["ide"]["dInut"]: situacao = "Inutilizada"
    elif not autorizada[nf]: situacao = "Sem autorização na SEFAZ"
    else: situacao = "Autorizada"
    cli = clientes.get(n["nfDestInt"]["nCodCli"], {}); ia = pedidos[nf]
    cfops = sorted({d["prod"]["CFOP"] for d in n["det"]}); venda = set(cfops) <= VENDA and situacao == "Autorizada"
    vend = vendedores.get(ia.get("codVend"), {}).get("nome", "")
    tits = titulos_nf.get(nf, [])
    recebido = sum(v for t in tits for _, v in pagos.get((nf, t["numero_parcela"]), []))
    adic = (ia.get("dados_adicionais_nf") or "").lower()
    credito = "credito antecipado" in adic
    nped_nf = ped_omie.get(int(ia["numero_pedido"])) if str(ia.get("numero_pedido", "")).isdigit() else None
    fora, fonte_fora = 0, ""
    if not tits and venda:
        if credito:
            fora, fonte_fora = n["total"]["ICMSTot"]["vNF"], "crédito antecipado do cliente (Notion › Movimentos financeiros)"
        elif nped_nf and nped_nf.get("Status") == "Recebido":
            fora, fonte_fora = n["total"]["ICMSTot"]["vNF"], "Notion › Pedidos: " + (nped_nf.get("Notas") or "Recebido")[:120]
        elif nf[-4:] in PAGO_PIX_TIAGO:
            fora, fonte_fora = n["total"]["ICMSTot"]["vNF"], PAGO_PIX_TIAGO[nf[-4:]]
    obs_tiago = OBS_TIAGO.get(nf[-4:], "")
    itens = [(d["prod"]["cProd"], d["prod"]["qCom"], d["prod"]["vUnCom"], d["prod"]["vProd"]) for d in n["det"]]
    acai = sum(v for c, q, u, v in itens if c in LITROS)
    linhas_nf.append({
        "nf": nf[-4:], "operacao": op, "categoria": cat, "emissao": iso(n["ide"]["dEmi"]),
        "cliente": cli.get("nome_fantasia") or html.unescape(n["nfDestInt"]["cRazao"]), "rede": rede_de(codcli, cli.get("nome_fantasia") or html.unescape(n["nfDestInt"]["cRazao"])),
        "cidade": cli.get("cidade"), "uf": cli.get("estado"),
        "cfop": "/".join(cfops), "venda": "Sim" if venda else "Não",
        "valor_nf": n["total"]["ICMSTot"]["vNF"], "valor_acai": round(acai, 2),
        "valor_embalagem": round(sum(v for c, q, u, v in itens if c not in LITROS), 2),
        "litros": round(sum(q * LITROS[c] for c, q, u, v in itens if c in LITROS), 2),
        "icms": n["total"]["ICMSTot"]["vICMS"], "vendedor": vend,
        "pis": n["total"]["ICMSTot"]["vPIS"], "cofins": n["total"]["ICMSTot"]["vCOFINS"],
        "situacao": situacao, "motivo_sefaz": motivo_sefaz.get(nf, ""), "cliente_omie": codcli,
        "titulo": round(sum(t["valor_documento"] for t in tits), 2), "recebido_omie": round(recebido, 2),
        "recebido_fora": round(fora, 2), "fonte_recebido_fora": fonte_fora, "recebido": round(recebido + fora, 2),
        "credito_antecipado": "Sim" if credito else "Não",
        "bonificacao_ou_remessa": "Sim" if not set(cfops) <= VENDA else "Não",
        "categoria_divergente": "Sim" if canal and OPS.get(cat) and canal != OPS[cat] or (canal and not OPS.get(cat)) else "Não",
        "comissao_repartida": "Sim" if codcli in REGRA_CLIENTE else "Não",
        "sem_representante": "Sim" if op == "Florianópolis" and venda and vend in ("", "Enviado via API") else "Não",
        "observacao_tiago": obs_tiago,
        "dados_adicionais": (ia.get("dados_adicionais_nf") or "")[:200],
    })
    for c, q, u, v in itens:
        linhas_item.append({"nf": nf[-4:], "operacao": op, "emissao": iso(n["ide"]["dEmi"]),
            "cliente": linhas_nf[-1]["cliente"], "rede": linhas_nf[-1]["rede"], "venda": linhas_nf[-1]["venda"], "situacao": situacao, "sku": c,
            "produto": PRODUTO.get(c, c), "qtd": q, "preco": u, "valor": v,
            "litros_un": LITROS.get(c, 0), "litros": round(q * LITROS.get(c, 0), 2)})
    for t in tits:
        pg = pagos.get((nf, t["numero_parcela"]), [])
        linhas_tit.append({"nf": nf[-4:], "operacao": op, "emissao": iso(n["ide"]["dEmi"]),
            "parcela": t["numero_parcela"], "vencimento": iso(t["data_vencimento"]), "valor": t["valor_documento"],
            "pagamento": iso(max(p for p, _ in pg)) if pg else None, "valor_pago": round(sum(v for _, v in pg), 2),
            "situacao": t["status_titulo"]})

# Taxas de comissão e motor de margem da planilha
wb = openpyxl.load_workbook(PLANILHA)
imp = wb["Imposto"]; g = lambda c: imp[c].value
impostos = g("C4") * g("C5") + g("C4") * g("C6") + g("C7") * g("C8") + g("C9") + g("C10") + g("C11")  # = Imposto!C20
cogs = {wb["COGS"][f"B{r}"].value: wb["COGS"][f"F{r}"].value for r in range(4, 8)}
motor, taxas = [], []
for aba, op in (("Porto Alegre", "POA"), ("Florianópolis", "Florianópolis")):
    ws = wb[aba]
    pesos = {"PRD00001": ws["C9"].value, "MX03": ws["C10"].value, "MX02": ws["C11"].value, "MX01": ws["C12"].value}
    log_int = ws["C6"].value if op == "POA" else 0   # LOG interna (% da nota) só existe na aba Porto Alegre
    for sku in ("MX01", "MX02", "MX03", "PRD00001"):
        motor.append({"operacao": op, "sku": sku, "custo_industria": cogs[sku], "peso_kg": pesos[sku],
                      "log_kg": ws["C3"].value, "comissao": ws["C4"].value, "impostos": round(impostos, 4),
                      "log_interna": log_int})
    rep = [p for p in npar if p.get("Papel") == "Representante" and any(
        "Representante " + aba in json.dumps(notion("GET", "pages/" + pid)["properties"], ensure_ascii=False) for pid in p.get("Pasta") or [])]
    taxas.append({"tipo": "Operação", "operacao": op, "categoria": [k for k, v in OPS.items() if v == op][0], "componente": "comissão",
                  "taxa_pct": ws["C4"].value * 100, "fonte": f"Planilha MACAIX_Precos_Cenarios, aba {aba}, célula C4",
                  "representante": rep[0]["Nome"] if rep else "", "base_comissao": rep[0].get("Base da comissão") if rep else "",
                  "fonte_representante": "Notion › Parceiros"})
for v in vendedores.values():
    if v.get("comissao"):
        taxas.append({"tipo": "Vendedor no OMIE", "operacao": "", "categoria": v["nome"], "componente": "comissão", "taxa_pct": v["comissao"], "fonte": "OMIE › Vendedores (cadastro)",
                      "representante": v["nome"], "base_comissao": "", "fonte_representante": "OMIE › Vendedores"})
rep_op = {t["operacao"]: t["representante"] for t in taxas if t["tipo"] == "Operação"}
for codcli, regra in REGRA_CLIENTE.items():
    nome = clientes.get(codcli, {}).get("nome_fantasia", str(codcli))
    for op_rep, comp, pct in regra["partes"]:
        taxas.append({"tipo": "Regra do cliente", "operacao": "", "categoria": nome, "cliente_omie": codcli, "rep_operacao": op_rep,
                      "componente": comp, "taxa_pct": pct, "fonte": regra["fonte"], "representante": rep_op[op_rep],
                      "base_comissao": "Faturamento bruto", "fonte_representante": "Notion › Parceiros",
                      **({"preco_base_min": regra["piso_entrega"]["preco"], "sku_preco_base": regra["piso_entrega"]["sku"],
                          "fonte_preco_base": regra["piso_entrega"]["fonte"]} if comp == "entrega" and "piso_entrega" in regra else {})})

notion_fin = []   # recebimentos e comissões no Notion de pedidos de clientes de POA e Florianópolis
for m in nmov:
    ped = [nped[p] for p in m.get("Pedido") or [] if p in nped]
    clis = [c for p in ped for c in p.get("Cliente") or []]
    ops = {cli_canal.get(c) for c in clis} - {None}
    if not ops or not (m.get("Data") or "").startswith("2026"): continue
    notion_fin.append({"data": m["Data"], "tipo": m.get("Tipo"), "valor": m.get("Valor"), "movimento": m.get("Movimento"),
                       "operacao": sorted(ops)[0], "cliente": ncli[clis[0]]["Empresa"], "pedido": ped[0].get("Pedido")})
for p in nped.values():
    if "CREDITO ANTECIPADO" in (p.get("Notas") or "").upper() and any(cli_canal.get(c) for c in p.get("Cliente") or []):
        restante = float(str(p.get("Credito restante") or "0").replace("R$", "").strip() or 0)
        notion_fin.append({"data": None, "tipo": "Saldo do crédito", "valor": restante, "movimento": "Crédito restante",
                           "operacao": cli_canal.get(p["Cliente"][0]), "cliente": ncli[p["Cliente"][0]]["Empresa"], "pedido": p.get("Pedido")})
        notion_fin.append({"data": None, "tipo": "Crédito consumido", "valor": p.get("Consumido (R$)"), "movimento": "Consumido do crédito",
                           "operacao": cli_canal.get(p["Cliente"][0]), "cliente": ncli[p["Cliente"][0]]["Empresa"], "pedido": p.get("Pedido")})

if OPERACOES:   # recorte por operação (POA de jul–dez/2025)
    linhas_nf, linhas_item, linhas_tit = ([r for r in x if r["operacao"] in OPERACOES] for x in (linhas_nf, linhas_item, linhas_tit))
codigo = open(__file__, encoding="utf-8").read()
meta = lambda extra: [{"label": "extrair_b2b.py", "value": codigo, "type": "code", "lang": "python"},
                      {"label": "Fonte", "value": extra}, {"label": "Período", "value": f"NFs emitidas de {INICIO} a {FIM}"},
                      {"label": "Gerado em", "value": dt.datetime.now().strftime("%d/%m/%Y %H:%M")}] + (
                      [{"label": "Escopo", "value": "Só operação " + ", ".join(sorted(OPERACOES)) + f", NFs de {INICIO} a {FIM}. Tiago, 27/11/2026: a comissão do Trigo está em aberto desde jul/2025."}] if OPERACOES else [])
os.makedirs(SAIDA, exist_ok=True)
for nome, rows, fonte in (("nfs", linhas_nf, "API do OMIE: ListarNF, GetUrlNotaFiscal (XML autorizado), ListarClientes, ListarVendedores, ConsultarPedido, ListarContasReceber, ListarMovimentos; Notion › Clientes e Pedidos"),
                          ("itens", linhas_item, "API do OMIE: ListarNF (itens de cada NF); litros por SKU do catálogo"),
                          ("titulos", linhas_tit, "API do OMIE: ListarContasReceber e ListarMovimentos (data de pagamento)"),
                          ("taxas", taxas, "Planilha MACAIX_Precos_Cenarios (abas Porto Alegre e Florianópolis) e OMIE › Vendedores"),
                          ("notion_fin", notion_fin, "Notion › Movimentos financeiros e Pedidos (recebimentos, comissões e saldo de crédito de clientes de POA e Florianópolis)"),
                          ("motor", motor, "Planilha MACAIX_Precos_Cenarios: COGS (custo), abas Porto Alegre e Florianópolis (peso, LOG, comissão, LOG interna), Imposto (C4..C11)")):
    if SUFIXO and nome not in ("nfs", "itens", "titulos"): continue
    json.dump({"rows": rows, "meta": meta(fonte)}, open(os.path.join(SAIDA, nome + SUFIXO + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(nome, len(rows))
