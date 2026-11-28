/* Exportar tabelas para planilha .xlsx (Excel/LibreOffice/Google Planilhas) — sem biblioteca externa.
   .xlsx de verdade (zip gravado sem compressão + XML), sem aviso de formato: uma aba por tabela, cabeçalho em destaque, congelado e com filtro, números como número.
   Fonte única: este arquivo. O gerador (generate_dashboard.py) embute este código no bootstrap das páginas geradas,
   e resumo.html o carrega por <script>. Só exporta as linhas VISÍVEIS (respeita filtros de equipe/agente/semana). */
(function (g) {
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function texto(c) { return (c.innerText !== undefined ? c.innerText : c.textContent).replace(/\s+/g, ' ').trim(); }
  function numero(t) {   // «1.234,5» / «85,2» / «12» → número; «007», datas, horas e «85%» ficam texto
    if (/^-?(0|[1-9]\d{0,2}(\.\d{3})+|[1-9]\d*)(,\d+)?$/.test(t) || /^-?0,\d+$/.test(t)) return parseFloat(t.replace(/\./g, '').replace(',', '.'));
    return null;
  }
  function celula(t) {
    var n = numero(t);
    return n === null ? '<Cell><Data ss:Type="String">' + esc(t) + '</Data></Cell>' : '<Cell><Data ss:Type="Number">' + n + '</Data></Cell>';
  }
  function nomeAba(t, usados, i) {
    var n = (t || '').replace(/\s*\(\d+\)\s*$/, '').replace(/[\\\/?*\[\]:]/g, ' ').replace(/[^\x20-\x7EÀ-ÿ]/g, '').replace(/\s+/g, ' ').trim().slice(0, 28) || ('Tabela ' + i);
    var base = n, k = 2; while (usados[n.toLowerCase()]) n = base.slice(0, 26) + ' ' + k++;
    usados[n.toLowerCase()] = 1; return n;
  }
  function titulo(tab) {   // texto do h3/h4/caption mais próximo antes da tabela
    var cap = tab.querySelector('caption'); if (cap) return texto(cap);
    var el = tab.closest('.table-wrap') || tab;
    for (var p = el; p && p !== document.body; p = p.parentElement) {
      for (var s = p.previousElementSibling; s; s = s.previousElementSibling) {
        if (/^H[2-4]$/.test(s.tagName)) return texto(s);
        var h = s.querySelector && s.querySelector('h2,h3,h4'); if (h) return texto(h);
      }
      var hh = p.querySelector && p.querySelector(':scope > h2, :scope > h3, :scope > h4, :scope > summary'); if (hh) return texto(hh);
    }
    return '';
  }
  function linhas(tab, todas) {
    var out = [];
    tab.querySelectorAll('thead tr').forEach(function (tr) { out.push([].map.call(tr.cells, texto)); });
    if (out.length > 1) out = [out[out.length - 1]];   // cabeçalho em várias linhas: fica a última (a das colunas)
    tab.querySelectorAll('tbody tr, tfoot tr').forEach(function (tr) {
      if (!todas && (tr.style.display === 'none' || tr.hidden || tr.offsetParent === null && getComputedStyle(tr).display === 'none')) return;
      out.push([].map.call(tr.cells, texto));
    });
    return out;
  }
  /* ---- .xlsx de verdade, sem biblioteca: um .xlsx é um zip de XMLs; aqui o zip é gravado sem compressão (método 0). ---- */
  var TAB_CRC = null;
  function crc32(u8) {
    if (!TAB_CRC) { TAB_CRC = []; for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; TAB_CRC[n] = c >>> 0; } }
    var crc = 0xFFFFFFFF; for (var i = 0; i < u8.length; i++) crc = TAB_CRC[(crc ^ u8[i]) & 0xFF] ^ (crc >>> 8); return (crc ^ 0xFFFFFFFF) >>> 0;
  }
  function zip(arquivos) {   // arquivos: [[nome, texto]] → Uint8Array
    var enc = new TextEncoder(), partes = [], central = [], off = 0, d = new Date();
    var hora = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1), data = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
    arquivos.forEach(function (f) {
      var nome = enc.encode(f[0]), dados = enc.encode(f[1]), crc = crc32(dados);
      var lh = new DataView(new ArrayBuffer(30)); lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true); lh.setUint16(8, 0, true); lh.setUint16(10, hora, true); lh.setUint16(12, data, true);
      lh.setUint32(14, crc, true); lh.setUint32(18, dados.length, true); lh.setUint32(22, dados.length, true); lh.setUint16(26, nome.length, true); lh.setUint16(28, 0, true);
      var ch = new DataView(new ArrayBuffer(46)); ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true); ch.setUint16(10, 0, true); ch.setUint16(12, hora, true); ch.setUint16(14, data, true);
      ch.setUint32(16, crc, true); ch.setUint32(20, dados.length, true); ch.setUint32(24, dados.length, true); ch.setUint16(28, nome.length, true); ch.setUint32(42, off, true);
      partes.push(new Uint8Array(lh.buffer), nome, dados); central.push(new Uint8Array(ch.buffer), nome); off += 30 + nome.length + dados.length;
    });
    var tamC = central.reduce(function (t, x) { return t + x.length; }, 0), fim = new DataView(new ArrayBuffer(22));
    fim.setUint32(0, 0x06054b50, true); fim.setUint16(8, arquivos.length, true); fim.setUint16(10, arquivos.length, true); fim.setUint32(12, tamC, true); fim.setUint32(16, off, true);
    var todos = partes.concat(central, [new Uint8Array(fim.buffer)]), tot = todos.reduce(function (t, x) { return t + x.length; }, 0), out = new Uint8Array(tot), p = 0;
    todos.forEach(function (x) { out.set(x, p); p += x.length; }); return out;
  }
  function col(i) { var s = ''; for (i++; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + (i - 1) % 26) + s; return s; }
  function limpa(t) { return esc(String(t).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '')); }
  function planilhaXml(ls) {
    var larg = [];
    ls.forEach(function (r, ri) { r.forEach(function (v, ci) { var n = String(v).length; if (ri === 0) n = Math.min(n, 18); larg[ci] = Math.max(larg[ci] || 8, Math.min(n + 2, 48)); }); });
    var linhasXml = ls.map(function (r, ri) {
      return '<row r="' + (ri + 1) + '">' + r.map(function (v, ci) {
        var ref = col(ci) + (ri + 1), num = ri === 0 ? null : (typeof v === 'number' ? v : numero(String(v)));
        if (ri > 0 && typeof num === 'number' && isFinite(num)) return '<c r="' + ref + '"><v>' + num + '</v></c>';
        return '<c r="' + ref + '" t="inlineStr"' + (ri === 0 ? ' s="1"' : '') + '><is><t xml:space="preserve">' + limpa(v) + '</t></is></c>';
      }).join('') + '</row>';
    }).join('');
    var nc = ls[0].length;
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' +
      '<cols>' + larg.map(function (w, i) { return '<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + w + '" customWidth="1"/>'; }).join('') + '</cols><sheetData>' + linhasXml + '</sheetData>' +
      '<autoFilter ref="A1:' + col(nc - 1) + ls.length + '"/></worksheet>';
  }
  /** abas: [{nome, linhas:[[cabeçalho...],[linha...]]}]; arquivo: nome base do .xlsx (sem data). Números (ou texto pt-BR «1.234,5») viram número; o resto, texto. */
  g.exportarAbas = function (abasDef, arquivo) {
    var usados = {}, abas = [];
    abasDef.forEach(function (ab, i) { if (ab.linhas && ab.linhas.length) abas.push({ nome: nomeAba(ab.nome, usados, i + 1), linhas: ab.linhas }); });
    if (!abas.length) { alert('Não há linhas para exportar.'); return; }
    var ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"', rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
    var arqs = [
      ['[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
        abas.map(function (a, i) { return '<Override PartName="/xl/worksheets/sheet' + (i + 1) + '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'; }).join('') + '</Types>'],
      ['_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="' + rel + '/officeDocument" Target="xl/workbook.xml"/></Relationships>'],
      ['xl/workbook.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook ' + ns + ' xmlns:r="' + rel + '"><sheets>' + abas.map(function (a, i) { return '<sheet name="' + esc(a.nome) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>'; }).join('') + '</sheets></workbook>'],
      ['xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + abas.map(function (a, i) { return '<Relationship Id="rId' + (i + 1) + '" Type="' + rel + '/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>'; }).join('') + '<Relationship Id="rId' + (abas.length + 1) + '" Type="' + rel + '/styles" Target="styles.xml"/></Relationships>'],
      ['xl/styles.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet ' + ns + '><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F3A5F"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf></cellXfs></styleSheet>']
    ];
    abas.forEach(function (a, i) { arqs.push(['xl/worksheets/sheet' + (i + 1) + '.xml', planilhaXml(a.linhas)]); });
    var d = new Date(), pad = function (n) { return (n < 10 ? '0' : '') + n; };
    var nome = (arquivo || 'planilha').replace(/\s*\(\d+\)\s*$/, '').replace(/[^\w\-À-ÿ ]+/g, '').trim().replace(/\s+/g, '_') + '_' + d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + '.xlsx';
    var blob = new Blob([zip(arqs)], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
    var el = document.createElement('a'); el.href = URL.createObjectURL(blob); el.download = nome; document.body.appendChild(el); el.click();
    setTimeout(function () { URL.revokeObjectURL(el.href); el.remove(); }, 1500);
  };
  /** tabelas: lista de <table>; arquivo: nome base do .xlsx; titulos: opcional, nomes das abas; todas: true ignora filtros (relatório completo) */
  g.exportarPlanilha = function (tabelas, arquivo, titulos, todas) {
    var defs = [];
    [].forEach.call(tabelas, function (tab, i) { defs.push({ nome: (titulos && titulos[i]) || titulo(tab), linhas: linhas(tab, todas) }); });
    g.exportarAbas(defs, arquivo);
  };
})(window);
