// Teste do painel fora do Claude: monta a página com as bases de saida/, imita o runtime do artefato (dash.calc, dash.draw,
// dash.data, e os campos aninhados viram texto, como no artefato) e grava um PNG ou um PDF de uma aba.
// Uso, da raiz do repositório:
//   node painel/teste/painel.js png operacao-poa [periodo]   → saida/painel/operacao-poa[-periodo].png
//   node painel/teste/painel.js pdf operacao-poa              → saida/painel/operacao-poa.pdf (só a aba; sem os termos do Fred)
// periodo: tudo, u1, u3, u6, u9, u12 ou AAAA-MM. Imprime os erros de cálculo e de desenho ("ERR []" = nenhum).
// CALCS=trigo_acerto,b2c_resumo imprime essas contas do painel (para conferir o acerto).
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const RAIZ = path.resolve(__dirname, '..', '..');
const MODO = process.argv[2] || 'png', PAGE = process.argv[3] || 'operacao-poa', MES = process.argv[4] || '';
const OP = PAGE === 'operacao-poa' ? 'poa' : 'floripa';
// base do painel → arquivo gerado pelos scripts
const BASES = { nfs: 'nfs', itens: 'itens', taxas: 'taxas', titulos: 'titulos', notion_fin: 'notion_fin', motor: 'motor',
  b2c_floripa: 'grupo_floripa', mp_fora_grupo: 'mp_fora_grupo', duvidas_floripa: 'duvidas_floripa',
  shopify_pedidos: 'shopify_pedidos', shopify_itens: 'shopify_itens', nfs_2025: 'nfs_2025', itens_2025: 'itens_2025',
  titulos_2025: 'titulos_2025', b2c_poa_mp: 'b2c_poa_mp' };
const ds = {};
for (const [id, f] of Object.entries(BASES)) ds[id] = JSON.parse(fs.readFileSync(path.join(RAIZ, 'saida', f + '.json'), 'utf8')).rows;
// STRINGIFY: o painel entrega campos aninhados como texto
for (const id in ds) ds[id] = ds[id].map((r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v !== null && typeof v === 'object' ? JSON.stringify(v) : v])));
const html = fs.readFileSync(path.join(RAIZ, 'painel', 'index.html'), 'utf8');
const css = `<style>
:root{--color-fg:#1f1e1d;--color-fg-muted:#6b6a68;--color-panel:#ffffff;--color-border-line:#e3e1dc;--color-ok:#2f7d4f;--color-warn:#a8620a;--color-bad:#b3261e;
--cds-gap-sm:6px;--cds-gap-md:12px;--cds-gap-lg:18px;--cds-gap-xl:22px;--cds-pad-lg:18px;--cds-radius:10px;--cds-font-size-caption:12px;--cds-font-size-body:14px;--cds-font-size-heading:21px;--cds-font-size-title:23px;
--cds-font-weight-medium:600;--font-anthropic-sans:Inter,'DejaVu Sans',sans-serif;--font-anthropic-serif:'Bitstream Charter','DejaVu Serif',serif}
body{margin:0;background:#f7f6f3;font-family:Inter,'DejaVu Sans',sans-serif}
#wrap{width:1280px;box-sizing:border-box;background:#f7f6f3} #floripa,#operacao-poa{padding:28px 32px 36px;background:#f7f6f3}
.b2b-tabs,[role=tablist]{display:none!important}
</style>`;
const stub = `<script>
window.__DS = ${JSON.stringify(ds)}; window.__errors = [];
const calcs = {}, draws = {};
window.dash = { colors: ['#257de0', '#f47230', '#00b894', '#f2a600'], setLink: () => {},
  calc: (id, def) => { calcs[id] = def; },
  draw: (id, fn) => { if (typeof fn === 'function') draws[id] = fn; else document.querySelectorAll('[data-draw="'+id+'"]').forEach((el) => { try { draws[id](el); } catch (e) { window.__errors.push(id+': '+e.message); } }); },
  data: (id) => { if (window.__DS[id]) return { status: 'ok', data: window.__DS[id] }; const c = calcs[id]; if (!c) return { status: 'error' };
    try { const out = c.fn(...c.inputs.map((i) => dash.data(i).data)); return { status: 'ok', data: out.map((r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, v !== null && typeof v === 'object' ? JSON.stringify(v) : v]))) }; } catch (e) { window.__errors.push('calc '+id+': '+e.message); return { status: 'error' }; } } };
</script>`;
(async () => {
  const saida = path.join(RAIZ, 'saida', 'painel'); fs.mkdirSync(saida, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1280, height: 1000 }, deviceScaleFactor: MODO === 'png' ? 2 : 1 });
  const d3 = fs.readFileSync(path.join(__dirname, 'node_modules', 'd3', 'dist', 'd3.min.js'), 'utf8');
  await p.setContent('<!doctype html><html><head><meta charset="utf-8"><script>' + d3 + '</script>' + css + stub + '</head><body><div id="wrap">' + html + '</div></body></html>', { waitUntil: 'load' });
  await p.evaluate((PAGE) => { document.querySelectorAll('.b2b-page').forEach((s) => s.hidden = s.id !== PAGE); new Set([...document.querySelectorAll('[data-draw]')].map((e) => e.dataset.draw)).forEach((id) => dash.draw(id)); }, PAGE);
  if (MES) await p.evaluate(([op, m]) => window.b2bSetPer(op, m), [OP, MES]);
  if (MODO === 'pdf') await p.evaluate((PAGE) => {
    // só a aba pedida: sem a barra de abas e sem as outras páginas
    document.querySelector('.b2b-tabs')?.remove();
    document.querySelectorAll('.b2b-page').forEach((s) => { if (s.id !== PAGE) s.remove(); });
    // no papel: período como texto, tabelas abertas, sem dicas de clique e de mouse
    document.querySelectorAll('#' + PAGE + ' select').forEach((sel) => { const t = document.createElement('b'); t.textContent = sel.options[sel.selectedIndex]?.text || ''; sel.replaceWith(t); });
    document.querySelectorAll('#' + PAGE + ' details').forEach((d) => d.open = true);
    document.querySelectorAll('#' + PAGE + ' .b2b-note, #' + PAGE + ' .flp-ac-link').forEach((n) => { if (/^(Clique num mês|Passe o mouse|Ver o acerto)/.test(n.textContent.trim())) n.remove(); });
    // PDF para o Trigo: sem os termos do Fred (Tiago, 27/11/2026: não compartilhar Florianópolis)
    const troca = [['; os outros 15% são do Fred', ''], ['(comissão repartida com o Fred)', '(comissão repartida)']];
    const w = document.createTreeWalker(document.getElementById(PAGE), NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) troca.forEach(([x, y]) => { if (n.nodeValue.includes(x)) n.nodeValue = n.nodeValue.split(x).join(y); });
    const st = document.createElement('style');
    st.textContent = '@page { size: A4; margin: 10mm; } html, body { -webkit-print-color-adjust: exact; print-color-adjust: exact; } .b2b-card, tr, .flp-top, .b2b-section-head, h2, h3 { break-inside: avoid; } .b2b-section-head, h2, h3 { break-after: avoid; }';
    document.head.append(st);
    // tabela mais larga que o cartão: no papel não há rolagem, então ela encolhe até caber (a largura de 1280 px é a do A4 com scale 0.56)
    const enc = [];
    document.querySelectorAll('#' + PAGE + ' .b2b-scroll').forEach((s) => {
      const t = s.firstElementChild;
      if (t && s.scrollWidth > s.clientWidth + 1) { const z = s.clientWidth / s.scrollWidth; t.style.zoom = z.toFixed(3); enc.push((t.dataset.source || t.querySelector('tbody')?.dataset.draw || '?') + ' ' + Math.round(z * 100) + '%'); }
    });
    return enc;
  }, PAGE).then((enc) => enc && enc.length && console.log('encolhidas', enc.join(', ')));
  await p.evaluate(() => document.fonts.ready);
  for (const c of (process.env.CALCS || '').split(',').filter(Boolean)) console.log(c, JSON.stringify(await p.evaluate((c) => dash.data(c).data, c)));
  console.log('ERR', JSON.stringify(await p.evaluate(() => window.__errors)));
  const nome = path.join(saida, PAGE + (MES ? '-' + MES : ''));
  if (MODO === 'pdf') {
    await p.emulateMedia({ media: 'screen' });
    await p.pdf({ path: nome + '.pdf', format: 'A4', printBackground: true, scale: 0.56, margin: { top: '10mm', bottom: '12mm', left: '10mm', right: '10mm' },
      displayHeaderFooter: true, headerTemplate: '<span></span>', footerTemplate: '<div style="font-size:7px;width:100%;text-align:right;padding-right:10mm;color:#777"><span class="pageNumber"></span>/<span class="totalPages"></span></div>' });
  } else await (await p.$('#' + PAGE)).screenshot({ path: nome + '.png' });
  console.log(nome + (MODO === 'pdf' ? '.pdf' : '.png'));
  await b.close();
})();
