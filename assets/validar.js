
const $ = id => document.getElementById(id);
let WORKER = '', pin = '', quem = '', nomes = {}, dets = [];
try { pin = sessionStorage.getItem('pinSentinela') || ''; } catch (e) {}

const TIPOS = {
  ausencia_justificada: 'Ausência justificada', folga: 'Folga', meia_folga: 'Meia folga',
  meia_ausencia_justificada: 'Meia ausência justificada', ferias: 'Férias'
};
const DICAS = {
  ausencia_justificada: 'Informe só as datas. Não digite CID nem diagnóstico. Não desconta pontos.',
  folga: 'Dia de folga: os dois turnos saem da cobrança.',
  meia_folga: 'Só o turno escolhido sai da cobrança (conta 0,5 dia esperado).',
  meia_ausencia_justificada: 'Só o turno escolhido sai da cobrança. Não informe CID nem diagnóstico.',
  ferias: 'Máximo de 30 dias corridos. O que passar disso conta como falta.'
};

/* ---------- utilidades ---------- */
function el(tag, attrs, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
  }
  for (const f of filhos.flat()) if (f != null) e.append(f.nodeType ? f : document.createTextNode(String(f)));
  return e;
}
const brData = iso => iso ? iso.split('-').reverse().join('/') : '';
const isoData = br => { const [d, m, a] = br.split('/'); return `${a}-${m}-${d}`; };
const paraDate = br => { const [d, m, a] = br.split('/').map(Number); return new Date(a, m - 1, d); };
const hoje = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const diasEntre = (ini, fim) => Math.round((paraDate(fim) - paraDate(ini)) / 86400000) + 1;
/* msg; erro=true deixa vermelho; desfazer = {dec, rotulo} mostra um botão que envia a decisão contrária por 12 s */
function toast(msg, erro, desfazer) {
  const t = $('toast'); t.textContent = msg; t.style.display = 'block'; t.style.background = erro ? 'var(--bad)' : '';
  t.style.color = erro ? '#fff' : '';
  if (desfazer) t.append(' ', el('button', { class: 'toast-btn', onclick: async () => {
    t.style.display = 'none';
    const decs = desfazer.lote || [desfazer.dec];   // lote: uma remoção por lançamento feito
    let n = 0;
    for (const d of decs) { if (!(await enviar(d, decs.length > 1 ? `Desfazendo ${n + 1} de ${decs.length}…` : (desfazer.ok || 'Desfeito ✔')))) break; n++; if (decs.length > 1) await new Promise(r => setTimeout(r, 400)); }
    if (decs.length > 1) toast(n === decs.length ? (desfazer.ok || 'Desfeito ✔') : `Desfiz ${n} de ${decs.length}.`, n !== decs.length);
    desfazer.depois && desfazer.depois();
  } }, desfazer.rotulo || 'Desfazer'));
  clearTimeout(toast.t); toast.t = setTimeout(() => { t.style.display = 'none'; }, erro ? 7000 : desfazer ? 12000 : 4500);
}
const norm = t => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/* Seletor de agente por digitação (substitui a lista longa): input + sugestões; ↑ ↓ Enter Esc; toque ≥ 44 px.
   opcoes.multi → cada escolha chama aoEscolher(id) e o campo limpa (para montar um lote). */
function seletorAgente(caixa, idInput, opcoes) {
  opcoes = opcoes || {};
  let escolhido = '', ativo = -1, itens = [];
  const entrada = el('input', { id: idInput, type: 'text', autocomplete: 'off', placeholder: 'Digite parte do nome…', role: 'combobox', 'aria-expanded': 'false', 'aria-autocomplete': 'list', 'aria-controls': idInput + 'Lista' });
  const lista = el('ul', { class: 'combo-lista', id: idInput + 'Lista', role: 'listbox', hidden: true });
  const info = el('div', { class: 'mut combo-info' });
  caixa.replaceChildren(entrada, lista, info);
  function fechar() { lista.hidden = true; entrada.setAttribute('aria-expanded', 'false'); ativo = -1; }
  function escolher(id) {
    if (opcoes.multi) { entrada.value = ''; fechar(); opcoes.aoEscolher(id); return; }
    escolhido = String(id); entrada.value = nomeDe(id); info.textContent = equipeDe(id); fechar();
    if (opcoes.aoMudar) opcoes.aoMudar(escolhido);
  }
  function abrir() {
    const q = norm(entrada.value).split(/\s+/).filter(Boolean);
    itens = Object.keys(nomes).filter(id => q.length && q.every(t => norm(nomeDe(id) + ' ' + equipeDe(id)).includes(t)))
      .sort((a, b) => nomeDe(a).localeCompare(nomeDe(b), 'pt-BR')).slice(0, 8);
    lista.replaceChildren(...itens.map((id, i) => el('li', { role: 'option', 'data-id': id, 'aria-selected': 'false', onmousedown: ev => { ev.preventDefault(); escolher(id); } },
      el('b', {}, nomeDe(id)), ' ', el('span', { class: 'mut' }, equipeDe(id)))));
    if (q.length && !itens.length) lista.append(el('li', { class: 'vazio' }, 'Nenhum agente com esse nome.'));
    lista.hidden = !q.length; entrada.setAttribute('aria-expanded', String(!!q.length)); ativo = -1;
  }
  const marcar = () => [...lista.querySelectorAll('li[role=option]')].forEach((li, i) => { li.classList.toggle('ativo', i === ativo); li.setAttribute('aria-selected', String(i === ativo)); });
  entrada.addEventListener('input', () => { const tinha = escolhido; escolhido = ''; info.textContent = ''; abrir(); if (tinha && opcoes.aoMudar) opcoes.aoMudar(''); });
  entrada.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowDown') { ev.preventDefault(); if (lista.hidden) abrir(); ativo = Math.min(itens.length - 1, ativo + 1); marcar(); }
    else if (ev.key === 'ArrowUp') { ev.preventDefault(); ativo = Math.max(0, ativo - 1); marcar(); }
    else if (ev.key === 'Enter') { if (!lista.hidden && itens.length) { ev.preventDefault(); escolher(itens[ativo >= 0 ? ativo : 0]); } }
    else if (ev.key === 'Escape') fechar();
  });
  entrada.addEventListener('blur', () => setTimeout(fechar, 120));
  return { valor: () => escolhido, limpar: () => { const tinha = escolhido; escolhido = ''; entrada.value = ''; info.textContent = ''; fechar(); if (tinha && opcoes.aoMudar) opcoes.aoMudar(''); }, foco: () => entrada.focus() };
}
const selNv = seletorAgente($('nvAg'), 'nvAgIn', { multi: true, aoEscolher: id => adicionarLote([id]) });
const selAj = seletorAgente($('ajAg'), 'ajAgIn');
const nomeDe = id => (nomes[String(id)] || {}).nome || `Agente ${id}`;
const equipeDe = id => (nomes[String(id)] || {}).equipe || '';

async function api(caminho, corpo) {
  const r = await fetch(WORKER + caminho, {
    method: corpo ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', 'X-PIN': pin },
    body: corpo ? JSON.stringify({ ...corpo, pin }) : undefined
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.erro || `Erro ${r.status}`);
  return j;
}
async function enviar(dec, okMsg, desfazer) {
  try { await api('/acao', dec); toast(okMsg || 'Registrado ✔ O painel atualiza em 2 a 5 minutos.', false, desfazer); acompanhar(); return true; }
  catch (e) { toast(e.message, true); return false; }
}

/* Faixa «enviados»: depois de lançar, mostra se o GitHub já aplicou (consulta /log a cada 10 s, até 6 min).
   Evita lançar duas vezes por achar que não funcionou. */
let desde = 0, vigia = null;
function acompanhar() {
  if (!desde) desde = Date.now() - 5000;
  clearTimeout(vigia); vigia = setTimeout(vigiar, 4000); atualizarFaixa([], true);
}
async function vigiar() {
  let log = [];
  try { log = ((await api('/log')).log || []).filter(l => l.quem === quem && new Date(l.quando).getTime() >= desde); } catch (e) {}
  const aberto = atualizarFaixa(log, false);
  if (aberto && Date.now() - desde < 360000) vigia = setTimeout(vigiar, 10000);
  else if (!aberto) desde = 0;
}
function atualizarFaixa(log, inicio) {
  const f = $('faixaEnvio');
  const ok = log.filter(l => l.status === 'ok').length, erro = log.filter(l => l.status === 'erro');
  const espera = Math.max(log.length - ok - erro.length, inicio ? 1 : 0);
  f.hidden = false; f.className = erro.length ? 'erro' : '';
  const partes = [];
  if (espera) partes.push(`⏳ ${espera} aguardando o GitHub aplicar`);
  if (ok) partes.push(`✅ ${ok} aplicado(s)`);
  if (erro.length) partes.push(`❌ ${erro.length} com erro: ${erro.map(l => l.msg || 'erro').join(' | ')}`);
  f.replaceChildren(el('span', {}, partes.join(' · ') + (espera ? ' (o painel atualiza em 2 a 5 minutos)' : '')), ' ', el('button', { class: 'fx', 'aria-label': 'Fechar aviso', onclick: () => { f.hidden = true; if (!espera) desde = 0; } }, '✕'));
  if (!espera && !erro.length) { clearTimeout(atualizarFaixa.t); atualizarFaixa.t = setTimeout(() => { f.hidden = true; }, 9000); }
  return espera > 0;
}

/* ---------- entrada ---------- */
async function iniciar() {
  try {
    const cfg = await (await fetch('data/config_worker.json?' + Date.now())).json();
    WORKER = (cfg.url || '').replace(/\/$/, '');
  } catch (e) { WORKER = ''; }
  if (!WORKER) { $('semWorker').hidden = false; return; }
  if (pin) { try { await entrar(pin, true); return; } catch (e) { pin = ''; } }
  $('entrada').hidden = false;
}
async function entrar(p, silencioso) {
  pin = p;
  const j = await api('/log');
  quem = j.quem; try { sessionStorage.setItem('pinSentinela', pin); } catch (e) {}
  $('quem').textContent = quem; $('entrada').hidden = true; $('app').hidden = false;
  await carregarBase();
  const h = (location.hash || '').slice(1); mostrarAba(document.getElementById('aba-' + h) ? h : 'ferias');
}
$('btnEntrar').onclick = async () => {
  $('erroPin').hidden = true;
  try { await entrar($('pin').value.trim()); }
  catch (e) { $('erroPin').textContent = e.message; $('erroPin').hidden = false; }
};
$('pin').addEventListener('keydown', e => { if (e.key === 'Enter') $('btnEntrar').click(); });
$('btnSair').onclick = () => { try { sessionStorage.removeItem('pinSentinela'); } catch (e) {} location.reload(); };

async function carregarBase() {
  try { nomes = await (await fetch('data/agentes_nomes.json?' + Date.now())).json(); } catch (e) { nomes = {}; }
  try { dets = await (await fetch('data/deteccoes_pendentes.json?' + Date.now())).json(); } catch (e) { dets = []; }
  $('nvIni').value = $('nvFim').value = hoje();
  $('ajData').value = hoje(); $('pdIni').value = $('pdFim').value = hoje();
  const eq = [...new Set(Object.values(nomes).map(a => a.equipe).filter(Boolean))].sort();
  $('nvEquipe').replaceChildren(el('option', { value: '' }, 'Escolha a equipe…'), ...eq.map(e => el('option', { value: e }, e)));
  $('pdAlvo').replaceChildren(el('option', { value: 'todos' }, 'Todas as equipes'), ...eq.map(e => el('option', { value: e }, e)));
  atualizarDicaNovo(); atualizarContadores(); carregarContadoresRemotos();
}

/* ---------- abas ---------- */
function mostrarAba(nome) {
  document.querySelectorAll('.abas button').forEach(b => b.setAttribute('aria-selected', b.dataset.aba === nome));
  ['ferias', 'dias', 'novo', 'cal', 'ajuste', 'parada', 'contest', 'fechar', 'hist', 'ajuda'].forEach(a => { $('aba-' + a).hidden = a !== nome; });
  if (nome === 'ferias') desenharFerias(); if (nome === 'dias') carregarDias(); if (nome === 'hist') carregarHist();
  if (nome === 'cal') desenharCal();
  if (nome === 'ajuste') carregarAjustes(); if (nome === 'parada') carregarParadas();
  if (nome === 'contest') carregarContest(); if (nome === 'fechar') carregarFechar();
}
document.querySelectorAll('.abas button').forEach(b => b.onclick = () => { mostrarAba(b.dataset.aba); try { history.replaceState(null, '', '#' + b.dataset.aba); } catch (e) {} });

/* ---------- contadores nas abas (o que está esperando decisão) ---------- */
const contagem = { ferias: 0, dias: null, contest: null };
function atualizarContadores() {
  contagem.ferias = dets.filter(e => e.tipo === 'possiveis_ferias' && e.status === 'pendente').length;
  const rot = { ferias: 'pendente(s)', dias: 'para classificar', contest: 'aberta(s)' };
  for (const [aba, n] of Object.entries(contagem)) {
    const b = document.querySelector(`.abas button[data-aba=${aba}]`), c = b && b.querySelector('.cont');
    if (!c) continue;
    c.hidden = !n; c.textContent = n || ''; b.setAttribute('aria-label', n ? `${b.firstChild.textContent}, ${n} ${rot[aba]}` : b.firstChild.textContent);
  }
  // guarda só as CONTAGENS (nunca nomes) para o cartão «Pendências de lançamento» da home, que não tem acesso ao Worker
  if (contagemRemota) { try { localStorage.setItem('pendLancSentinela', JSON.stringify({ dias: contagem.dias, contest: contagem.contest, ts: Date.now() })); } catch (e) {} }
}
let contagemRemota = false;
async function carregarContadoresRemotos() {   // em segundo plano: não segura a tela
  const [a, b] = await Promise.allSettled([api('/sugestoes'), api('/contestacoes')]);
  if (a.status === 'fulfilled') { sugestoes = a.value.itens || []; gerado = a.value.gerado_em || ''; contagem.dias = chavesDe().length; }
  if (b.status === 'fulfilled') contagem.contest = (b.value.itens || []).filter(i => i.status === 'aberta').length;
  contagemRemota = a.status === 'fulfilled' && b.status === 'fulfilled';
  atualizarContadores();
}

/* ---------- aba Férias ---------- */
$('buscaFerias').addEventListener('input', desenharFerias);
const marcadas = new Set();   // pendentes selecionadas para confirmar de uma vez (chave = id|início|fim)
const chave = e => `${e.id_agente}|${e.inicio}|${e.fim}`;
function desenharPendentes() {
  const busca = $('buscaFerias').value.trim().toLowerCase();
  const pend = dets.filter(e => e.tipo === 'possiveis_ferias' && e.status === 'pendente' && (!busca || (e.nome_agente || '').toLowerCase().includes(busca)))
    .sort((a, b) => paraDate(a.inicio) - paraDate(b.inicio));
  const sem = !dets.some(e => e.tipo === 'possiveis_ferias' && e.status === 'pendente');
  $('blocoPend').hidden = sem; $('nPend').textContent = pend.length;
  $('tituloFerias').hidden = sem;
  const lista = $('listaPend'); lista.replaceChildren();
  for (const e of pend) {
    const cx = el('input', { type: 'checkbox', 'aria-label': `Selecionar ${e.nome_agente}`, checked: marcadas.has(chave(e)), onchange: () => { cx.checked ? marcadas.add(chave(e)) : marcadas.delete(chave(e)); sincronizarSelecao(); } });
    const c = cartaoFerias(e); c.prepend(el('label', { class: 'chk' }, cx, ' Selecionar')); lista.append(c);
  }
  sincronizarSelecao();
}
function sincronizarSelecao() {
  const pend = dets.filter(e => e.tipo === 'possiveis_ferias' && e.status === 'pendente');
  const n = pend.filter(e => marcadas.has(chave(e))).length;
  $('pendConfirmar').disabled = !n; $('pendConfirmar').textContent = n ? `Confirmar ${n} selecionada(s)` : 'Confirmar selecionadas';
  $('pendTodas').checked = !!pend.length && n === pend.length;
}
$('pendTodas').onchange = () => {
  const pend = dets.filter(e => e.tipo === 'possiveis_ferias' && e.status === 'pendente');
  pend.forEach(e => $('pendTodas').checked ? marcadas.add(chave(e)) : marcadas.delete(chave(e))); desenharPendentes();
};
$('pendConfirmar').onclick = async () => {
  const alvo = dets.filter(e => e.tipo === 'possiveis_ferias' && e.status === 'pendente' && marcadas.has(chave(e)));
  if (!alvo.length) return;
  if (!confirm(`Confirmar como FÉRIAS os ${alvo.length} período(s) selecionado(s)?\n\n` + alvo.map(e => `• ${e.nome_agente}: ${e.inicio} a ${e.fim}`).join('\n'))) return;
  $('pendConfirmar').disabled = true; let feitos = 0;
  for (const e of alvo) {
    toast(`Confirmando ${feitos + 1} de ${alvo.length}…`);
    if (!(await enviar({ acao: 'ferias_confirmar', id_agente: e.id_agente, inicio: e.inicio, fim: e.fim }, `Confirmando ${feitos + 1} de ${alvo.length}…`))) break;
    e.status = 'confirmada'; e.validada_por = quem; marcadas.delete(chave(e)); feitos++;
    await new Promise(r => setTimeout(r, 400));   // respeita o limite de pedidos por minuto do Worker
  }
  toast(feitos === alvo.length ? `${feitos} período(s) de férias confirmado(s) ✔` : `Confirmei ${feitos} de ${alvo.length}; o resto ficou pendente.`, feitos !== alvo.length);
  atualizarContadores(); desenharFerias();
};
function desenharFerias() {
  desenharPendentes();
  const busca = $('buscaFerias').value.trim().toLowerCase();
  const corte = new Date(); corte.setDate(corte.getDate() - 90);
  let itens = dets.filter(e => e.tipo === 'possiveis_ferias' && (e.status === 'confirmada' || e.status === 'falta'));
  if (!busca) itens = itens.filter(e => paraDate(e.fim) >= corte);
  else itens = itens.filter(e => (e.nome_agente || '').toLowerCase().includes(busca));
  itens.sort((a, b) => paraDate(b.fim) - paraDate(a.fim));
  $('infoFerias').textContent = busca ? `${itens.length} período(s) encontrado(s).`
    : `${itens.length} período(s) dos últimos 90 dias. Use a busca para ver períodos mais antigos.`;
  const lista = $('listaFerias'); lista.replaceChildren();
  if (!itens.length) lista.append(el('p', { class: 'mut' }, 'Nada por aqui.'));
  for (const e of itens.slice(0, 60)) lista.append(cartaoFerias(e));
}
function cartaoFerias(e) {
  const falta = e.status === 'falta', pend = e.status === 'pendente';
  const badges = [];
  if (pend) badges.push(el('span', { class: 'badge warn' }, 'Aguardando decisão'));
  if (falta) badges.push(el('span', { class: 'badge bad' }, 'Conta como falta'));
  else if (pend) { /* só o selo acima */ }
  else if (e.validada_por) badges.push(el('span', { class: 'badge ok' }, `Validada por ${e.validada_por}`));
  else badges.push(el('span', { class: 'badge' }, e.ajustado_manual ? 'Ajustada pela coordenação' : 'Confirmada automaticamente'));
  if (e.revisao_classificacao_necessaria && !falta) badges.push(el('span', { class: 'badge warn' }, 'Conferir: outro agente da equipe também ausente'));
  const sub = el('div', { class: 'sub', hidden: true });
  const cartao = el('div', { class: 'card' },
    el('h2', {}, e.nome_agente || nomeDe(e.id_agente)),
    el('div', { class: 'mut' }, `${e.equipe || equipeDe(e.id_agente)} · ${e.inicio} a ${e.fim} (${diasEntre(e.inicio, e.fim)} dias corridos)`),
    el('div', {}, badges), sub);
  const acoes = el('div', { class: 'acoes' });
  const dec = extra => ({ id_agente: e.id_agente, inicio: e.inicio, fim: e.fim, ...extra });
  if (!falta) {
    acoes.append(el('button', { class: 'pri', onclick: async () => {
      if (await enviar(dec({ acao: 'ferias_confirmar' }), pend ? 'Férias confirmadas ✔' : 'Férias validadas ✔')) { e.status = 'confirmada'; e.validada_por = quem; marcadas.delete(chave(e)); atualizarContadores(); desenharFerias(); }
    } }, pend ? '✅ Confirmar férias' : '✅ Está certo'));
  }
  acoes.append(el('button', { onclick: () => abrirAjuste(sub, e, falta) }, falta ? '↩️ Era férias' : 'Ajustar datas'));
  if (!falta) acoes.append(el('button', { class: 'bad', onclick: async () => {
    if (!confirm(`Os dias de ${e.nome_agente} (${e.inicio} a ${e.fim}) deixam de ser férias e passam a contar como FALTA. Confirmar?`)) return;
    if (await enviar(dec({ acao: 'ferias_nao' }), 'Marcado como falta ✔')) { e.status = 'falta'; marcadas.delete(chave(e)); atualizarContadores(); desenharFerias(); }
  } }, '❌ Não é férias'));
  cartao.append(acoes); return cartao;
}
function abrirAjuste(sub, e, falta) {
  sub.hidden = !sub.hidden; if (sub.hidden) return;
  const ini = el('input', { type: 'date', value: isoData(e.inicio) });
  const fim = el('input', { type: 'date', value: isoData(e.fim) });
  const aviso = el('p', { class: 'mut' }, falta ? 'Informe os dias que SÃO férias (máximo 30 dias corridos).'
    : 'O período informado vira o período final das férias (máximo 30 dias corridos). Dias fora dele contam como falta se não houve trabalho.');
  const btn = el('button', { class: 'pri', onclick: async () => {
    if (!ini.value || !fim.value || fim.value < ini.value) return toast('Confira as datas.', true);
    if (diasEntre(brData(ini.value), brData(fim.value)) > 30) return toast('Férias têm no máximo 30 dias corridos.', true);
    btn.disabled = true;
    if (await enviar({ acao: 'ferias_ajustar', id_agente: e.id_agente, inicio: brData(ini.value), fim: brData(fim.value) }, 'Férias ajustadas ✔')) { sub.hidden = true; if (e.status === 'pendente') { marcadas.delete(chave(e)); e.status = 'confirmada'; e.inicio = brData(ini.value); e.fim = brData(fim.value); e.validada_por = quem; atualizarContadores(); desenharFerias(); } }
    btn.disabled = false;
  } }, 'Salvar período');
  sub.replaceChildren(aviso, el('div', { class: 'linha' }, el('div', {}, el('label', {}, 'Primeiro dia'), ini), el('div', {}, el('label', {}, 'Último dia'), fim)), el('div', { class: 'acoes' }, btn));
}

/* ---------- aba Dias sem trabalho ---------- */
let sugestoes = [], mostrar = 15;
const resolvidos = new Set();   // períodos já classificados nesta sessão (a lista oficial só atualiza na próxima rodada do site)
async function carregarDias() {
  $('infoDias').textContent = 'Carregando…';
  try {
    const j = await api('/sugestoes');
    sugestoes = j.itens || []; resolvidos.clear(); gerado = j.gerado_em || '';
    const eq = [...new Set(sugestoes.map(s => s.equipe).filter(Boolean))].sort();
    $('equipeDias').replaceChildren(el('option', { value: '' }, 'Todas'), ...eq.map(e => el('option', { value: e }, e)));
    mostrar = 15; desenharDias();
  } catch (e) { $('infoDias').textContent = ''; $('listaDias').replaceChildren(el('div', { class: 'erro' }, e.message)); }
}
let gerado = '';
['buscaDias', 'equipeDias', 'ordemDias'].forEach(id => $(id).addEventListener(id === 'buscaDias' ? 'input' : 'change', () => { mostrar = 15; desenharDias(); }));
$('maisDias').onclick = () => { mostrar += 15; desenharDias(); };

const SEM = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const diaSem = br => SEM[paraDate(br).getDay()];
/* Quebra o período sugerido em «linhas»: dias seguidos (fim de semana no meio não separa) com os mesmos turnos sem lançamento.
   Assim «dia inteiro» e «só a manhã» ficam separados e cada linha tem os botões certos (inteiro × meio). */
function linhasDe(s) {
  const dias = s.dias.slice().sort((a, b) => paraDate(a.dia) - paraDate(b.dia)), out = [];
  const fds = d => [0, 6].includes(d.getDay());
  for (const d of dias) {
    const sig = d.turnos.join('+'), u = out[out.length - 1];
    let junta = false;
    if (u && u.sig === sig) {
      const a = paraDate(u.fim), b = paraDate(d.dia); let t = new Date(a); t.setDate(t.getDate() + 1); junta = true;
      for (; t < b; t.setDate(t.getDate() + 1)) if (!fds(t)) { junta = false; break; }
    }
    if (junta) { u.fim = d.dia; u.n++; } else out.push({ s, id: s.id_agente, nome: s.nome, equipe: s.equipe, ini: d.dia, fim: d.dia, n: 1, sig, turnos: d.turnos });
  }
  return out.map(l => ({ ...l, key: `${l.id}|${l.ini}|${l.fim}`, inteiro: l.turnos.length === 2, turno: l.turnos.length === 1 ? l.turnos[0] : null }));
}
const chavesDe = () => sugestoes.flatMap(linhasDe).filter(l => !resolvidos.has(l.key));
function agruparPorAgente(linhas) {
  const m = new Map();
  for (const l of linhas) { if (!m.has(l.id)) m.set(l.id, { id: l.id, nome: l.nome, equipe: l.equipe, linhas: [], sug: l.s.sugestao }); m.get(l.id).linhas.push(l); }
  for (const g of m.values()) { g.linhas.sort((a, b) => paraDate(a.ini) - paraDate(b.ini)); g.total = g.linhas.reduce((t, l) => t + l.n, 0); }
  return [...m.values()];
}
function desenharDias() {
  const linhas = chavesDe(); contagem.dias = linhas.length; atualizarContadores();
  const busca = norm($('buscaDias').value.trim()), eq = $('equipeDias').value, ordem = $('ordemDias').value;
  let ags = agruparPorAgente(linhas).filter(g => (!busca || norm(g.nome + ' ' + g.equipe).includes(busca)) && (!eq || g.equipe === eq));
  ags.sort(ordem === 'nome' ? (a, b) => a.nome.localeCompare(b.nome, 'pt-BR') : ordem === 'antigo' ? (a, b) => paraDate(a.linhas[0].ini) - paraDate(b.linhas[0].ini) : (a, b) => b.total - a.total || a.nome.localeCompare(b.nome, 'pt-BR'));
  const totalAg = agruparPorAgente(linhas).length;
  $('infoDias').textContent = linhas.length
    ? `${totalAg} agente(s) · ${linhas.length} período(s) · ${linhas.reduce((t, l) => t + l.n, 0)} dia(s) para conferir${gerado ? ` (lista de ${gerado})` : ''}. Enquanto não classificar, o dia conta como falta.`
    : 'Nada para classificar agora. 🎉';
  const lista = $('listaDias'); lista.replaceChildren();
  if (linhas.length && !ags.length) lista.append(el('p', { class: 'mut' }, 'Nenhum agente com esse filtro.'));
  for (const g of ags.slice(0, mostrar)) lista.append(cartaoAgenteDias(g));
  $('maisDias').hidden = ags.length <= mostrar;
}
const rotuloLinha = l => l.ini === l.fim ? `${diaSem(l.ini)} ${l.ini.slice(0, 5)}` : `${diaSem(l.ini)} ${l.ini.slice(0, 5)} a ${diaSem(l.fim)} ${l.fim.slice(0, 5)}`;
/* decisão de cada botão pronto: inteiro → tipo cheio; meio turno → versão «meia» com o turno da própria linha */
const PRONTOS = [['atestado', 'Atestado', 'ausencia_justificada', 'meia_ausencia_justificada'], ['folga', 'Folga', 'folga', 'meia_folga']];
function decisaoDe(l, tipo) {   // tipo: 'atestado' | 'folga' | 'falta'
  if (tipo === 'falta') return { acao: 'falta', id_agente: l.id, inicio: l.ini, fim: l.fim };
  const [, , cheio, meio] = PRONTOS.find(p => p[0] === tipo);
  return { acao: 'lancar', tipo: l.inteiro ? cheio : meio, id_agente: l.id, inicio: l.ini, fim: l.fim, ...(l.inteiro ? {} : { turno: l.turno }) };
}
const contrario = d => d.acao === 'falta' ? { acao: 'falta_remover', id_agente: d.id_agente, inicio: d.inicio, fim: d.fim } : { ...d, acao: 'remover' };
async function classificarLinha(l, tipo) {
  const dec = decisaoDe(l, tipo);
  const rot = tipo === 'falta' ? 'Falta confirmada' : tipo === 'atestado' ? (l.inteiro ? 'Atestado registrado' : 'Meia ausência registrada') : (l.inteiro ? 'Folga registrada' : 'Meia folga registrada');
  const ok = await enviar(dec, `${rot} — ${l.nome.split(' ')[0]}, ${rotuloLinha(l)} ✔`, { dec: contrario(dec), ok: 'Desfeito ✔', depois: () => { resolvidos.delete(l.key); desenharDias(); } });
  if (ok) { resolvidos.add(l.key); desenharDias(); }
  return ok;
}
function cartaoAgenteDias(g) {
  const cartao = el('div', { class: 'card ag-dias' },
    el('div', { class: 'ag-cab' }, el('h2', {}, g.nome), el('span', { class: 'badge warn' }, `${g.total} dia(s)`)),
    el('div', { class: 'mut' }, g.equipe));
  for (const l of g.linhas) {
    const sub = el('div', { class: 'sub', hidden: true });
    const botoes = el('div', { class: 'acoes botoes-prontos' });
    PRONTOS.forEach(([k, rot]) => botoes.append(el('button', { class: 'pri-leve', title: k === 'atestado' ? 'Registra como Ausência justificada (nunca digite CID)' : '', onclick: () => classificarLinha(l, k) }, l.inteiro ? rot : 'Meia ' + rot.toLowerCase())));
    botoes.append(el('button', { class: 'bad', onclick: () => classificarLinha(l, 'falta') }, 'Falta'));
    botoes.append(el('button', { class: 'link-btn', 'aria-expanded': 'false', onclick: ev => { sub.hidden = !sub.hidden; ev.currentTarget.setAttribute('aria-expanded', String(!sub.hidden)); if (!sub.hidden && !sub.dataset.ok) { sub.dataset.ok = 1; abrirAjusteDias(sub, l); } } }, 'Ajustar dias…'));
    cartao.append(el('div', { class: 'linha-dias' },
      el('div', { class: 'ld-info' }, el('b', {}, rotuloLinha(l)), ' ', el('span', { class: 'mut' }, `${l.n} dia(s)`), ' ',
        el('span', { class: 'badge' + (l.inteiro ? '' : ' warn') }, l.inteiro ? 'dia todo' : 'só ' + l.turno.toLowerCase()),
        l.n >= 7 ? el('span', { class: 'badge bad' }, 'pode ser férias (aba Férias)') : null), botoes, sub));
  }
  if (g.linhas.length > 1) {
    const todos = el('div', { class: 'acoes todos' }, el('span', { class: 'mut' }, `Os ${g.linhas.length} períodos de ${g.nome.split(' ')[0]}:`));
    [['atestado', 'Todos Atestado'], ['folga', 'Todos Folga'], ['falta', 'Todos Falta']].forEach(([k, rot]) => todos.append(el('button', { class: k === 'falta' ? 'bad mini' : 'mini', onclick: async () => {
      if (!confirm(`${rot.replace('Todos', 'Marcar todos os ' + g.linhas.length + ' períodos de ' + g.nome + ' como')}?\n\n` + g.linhas.map(l => '• ' + rotuloLinha(l) + (l.inteiro ? '' : ' (só ' + l.turno.toLowerCase() + ')')).join('\n'))) return;
      for (const l of g.linhas) { if (!(await classificarLinha(l, k))) break; await new Promise(r => setTimeout(r, 400)); }
    } }, rot)));
    cartao.append(todos);
  }
  return cartao;
}
/* «Ajustar dias…»: para quando só parte dos dias foi o motivo, ou para escolher outro tipo (ex.: meia folga num dia inteiro) */
function abrirAjusteDias(sub, l) {
  const ini = el('input', { type: 'date', value: isoData(l.ini) }), fim = el('input', { type: 'date', value: isoData(l.fim) });
  const tipo = el('select', {}, ...['ausencia_justificada', 'folga', 'meia_folga', 'meia_ausencia_justificada'].map(t => el('option', { value: t, selected: t === (l.inteiro ? 'ausencia_justificada' : 'meia_ausencia_justificada') }, t === 'ausencia_justificada' ? 'Atestado / ausência justificada' : t === 'meia_ausencia_justificada' ? 'Meia ausência justificada' : TIPOS[t])));
  const turno = el('select', {}, el('option', { selected: l.turno !== 'Tarde' }, 'Manhã'), el('option', { selected: l.turno === 'Tarde' }, 'Tarde'));
  const boxTurno = el('div', { hidden: !tipo.value.startsWith('meia') }, el('label', {}, 'Turno'), turno);
  tipo.onchange = () => { boxTurno.hidden = !tipo.value.startsWith('meia'); };
  const btn = el('button', { class: 'pri', onclick: async () => {
    if (!ini.value || !fim.value || fim.value < ini.value) return toast('Confira as datas.', true);
    btn.disabled = true;
    const dec = { acao: 'lancar', tipo: tipo.value, id_agente: l.id, inicio: brData(ini.value), fim: brData(fim.value), ...(tipo.value.startsWith('meia') ? { turno: turno.value } : {}) };
    const ok = await enviar(dec, `${TIPOS[tipo.value]} registrada ✔`, { dec: contrario(dec), ok: 'Desfeito ✔' });
    btn.disabled = false; if (ok) { sub.hidden = true; toast(`${TIPOS[tipo.value]} registrada ✔ Os dias que sobrarem seguem na lista até a próxima atualização.`); }
  } }, 'Lançar');
  sub.replaceChildren(el('p', { class: 'mut' }, 'Escolha só os dias que foram esse motivo. Não digite CID nem diagnóstico.'),
    el('div', { class: 'linha' }, el('div', {}, el('label', {}, 'Primeiro dia'), ini), el('div', {}, el('label', {}, 'Último dia'), fim)),
    el('div', {}, el('label', {}, 'O que foi'), tipo), boxTurno, el('div', { class: 'acoes' }, btn));
}

/* ---------- aba Novo lançamento ---------- */
function atualizarDicaNovo() {
  const t = $('nvTipo').value; $('nvDica').textContent = DICAS[t]; $('nvTurnoBox').hidden = !t.startsWith('meia');
}
$('nvTipo').onchange = atualizarDicaNovo;
$('nvIni').onchange = () => { if (!$('nvFim').value || $('nvFim').value < $('nvIni').value) $('nvFim').value = $('nvIni').value; };
/* Lote: a mesma coisa para vários agentes (ou a equipe inteira) de uma vez. Máximo 30 por vez (limite de pedidos do Worker). */
const lote = new Map();   // id → nome
const MAX_LOTE = 30;
function adicionarLote(ids) {
  for (const id of ids) { if (lote.size >= MAX_LOTE) { toast(`No máximo ${MAX_LOTE} agentes por vez.`, true); break; } lote.set(String(id), nomeDe(id)); }
  desenharLote();
}
function desenharLote() {
  const c = $('nvLote'); c.hidden = !lote.size;
  c.replaceChildren(el('div', { class: 'mut' }, `${lote.size} agente(s) neste lançamento:`),
    ...[...lote].map(([id, nome]) => el('span', { class: 'chip lote-chip' }, nome, el('button', { type: 'button', class: 'fx', 'aria-label': `Tirar ${nome}`, onclick: () => { lote.delete(id); desenharLote(); } }, '✕'))),
    ...(lote.size > 1 ? [el('button', { type: 'button', class: 'link', onclick: () => { lote.clear(); desenharLote(); } }, 'Limpar lista')] : []));
  $('nvBtn').textContent = lote.size > 1 ? `Lançar para ${lote.size} agentes` : 'Lançar';
}
$('nvEquipeBtn').onclick = () => {
  const eq = $('nvEquipe').value; if (!eq) return toast('Escolha a equipe.', true);
  adicionarLote(Object.keys(nomes).filter(id => equipeDe(id) === eq));
};
$('nvBtn').onclick = async () => {
  const tipo = $('nvTipo').value, ini = $('nvIni').value, fim = $('nvFim').value;
  const pendente = selNv.valor();                       // quem foi escolhido mas ainda não entrou na lista
  if (pendente) { adicionarLote([pendente]); selNv.limpar(); }
  const ids = [...lote.keys()];
  if (!ids.length) return toast('Escolha o agente (digite parte do nome) ou a equipe.', true);
  if (!ini || !fim || fim < ini) return toast('Confira as datas.', true);
  if (tipo === 'ferias' && diasEntre(brData(ini), brData(fim)) > 30) return toast('Férias têm no máximo 30 dias corridos.', true);
  const periodo = ini === fim ? brData(ini) : `${brData(ini)} a ${brData(fim)}`;
  if (ids.length > 1 && !confirm(`Lançar ${TIPOS[tipo].toUpperCase()} em ${periodo} para ${ids.length} agentes?\n\n` + ids.map(nomeDe).join(', '))) return;
  $('nvBtn').disabled = true;
  const mk = id => ({ acao: 'lancar', tipo, id_agente: Number(id), inicio: brData(ini), fim: brData(fim), ...(tipo.startsWith('meia') ? { turno: $('nvTurno').value } : {}) });
  const feitos = [], falhas = [];
  for (const id of ids) {
    if (ids.length > 1) toast(`Lançando ${feitos.length + 1} de ${ids.length}…`);
    const dec = mk(id);
    // Desfazer individual só quando é um lançamento único (em lote há o botão «Desfazer todos»); férias não têm remoção aqui
    const unico = ids.length === 1 && tipo !== 'ferias' ? { dec: { ...dec, acao: 'remover' }, ok: 'Lançamento desfeito ✔' } : undefined;
    if (await enviar(dec, ids.length > 1 ? `Lançando ${feitos.length + 1} de ${ids.length}…` : `${TIPOS[tipo]} registrada ✔ O painel atualiza em 2 a 5 minutos.`, unico)) feitos.push(id);
    else { falhas.push(id); break; }                  // o aviso de erro já apareceu; para por aqui para não repetir o mesmo erro
    if (ids.length > 1) await new Promise(r => setTimeout(r, 400));
  }
  $('nvBtn').disabled = false;
  if (ids.length > 1) {
    if (falhas.length) toast(`Lancei ${feitos.length} de ${ids.length}. Parou em ${nomeDe(falhas[0])}; o resto não foi enviado.`, true);
    else toast(`${feitos.length} lançamento(s) registrado(s) ✔`, false, tipo === 'ferias' ? undefined : { rotulo: 'Desfazer todos', ok: 'Lote desfeito ✔', lote: feitos.map(id => ({ ...mk(id), acao: 'remover' })) });
  }
  if (feitos.length) { feitos.forEach(id => lote.delete(String(id))); desenharLote(); selNv.limpar(); }
};


/* ---------- aba Calendário: marcar dias soltos ou intervalos e lançar de uma vez ---------- */
const isoDe = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const deIso = iso => { const [a, m, d] = iso.split('-').map(Number); return new Date(a, m - 1, d); };
const MESES_PT = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'];
const SIGLA = { 'Folga': 'F', 'Meia folga': '½F', 'Ausência justificada': 'AJ', 'Meia ausência justificada': '½AJ', 'Reunião/Treinamento': 'T', 'Atestado': 'AJ' };
const cal = { mes: new Date(new Date().getFullYear(), new Date().getMonth(), 1), sel: new Set(), ancora: null, modo: 'int', existentes: new Map(), ferias: new Map() };
const selCal = seletorAgente($('calAg'), 'calAgIn', { aoMudar: id => carregarCalAgente(id) });

function diasDoPeriodo(iniBr, fimBr) {   // «dd/mm/aaaa» → lista de ISO (limite de segurança de 400 dias)
  const out = []; const d = paraDate(iniBr), f = paraDate(fimBr);
  for (let i = 0; d <= f && i < 400; i++) { out.push(isoDe(d)); d.setDate(d.getDate() + 1); }
  return out;
}
async function carregarCalAgente(id) {
  cal.existentes = new Map(); cal.ferias = new Map(); cal.sel.clear(); cal.ancora = null;
  if (id) {
    const lista = await lerPublico('data/cronograma_ausencias.json');
    for (const e of lista) if (e.alvo === 'agente' && String(e.id_agente) === String(id))
      for (const iso of diasDoPeriodo(e.inicio, e.fim)) cal.existentes.set(iso, (e.motivo || '') + (e.turno ? ` (${e.turno.toLowerCase()})` : ''));
    for (const e of dets) if (e.tipo === 'possiveis_ferias' && String(e.id_agente) === String(id) && ['pendente', 'confirmada'].includes(e.status))
      for (const iso of diasDoPeriodo(e.inicio, e.fim)) cal.ferias.set(iso, e.status);
    const pend = dets.filter(e => e.tipo === 'possiveis_ferias' && String(e.id_agente) === String(id) && e.status === 'pendente');
    $('calAviso').replaceChildren(...(pend.length ? [el('div', { class: 'aviso' }, `${nomeDe(id)} tem férias detectadas aguardando decisão (${pend.map(e => e.inicio + ' a ' + e.fim).join('; ')}). Se não eram férias, recuse na aba Férias; os dias lançados aqui valem de qualquer forma.`)] : []));
    if (cal.existentes.size) { const primeiro = [...cal.existentes.keys()].sort().pop(); /* abre no último mês com lançamento */ cal.mes = new Date(deIso(primeiro).getFullYear(), deIso(primeiro).getMonth(), 1); }
  } else $('calAviso').replaceChildren();
  desenharCal();
}
function desenharCal() {
  const a = cal.mes.getFullYear(), m = cal.mes.getMonth();
  $('calTitulo').textContent = `${MESES_PT[m]} ${a}`;
  const grade = $('calGrade'); grade.replaceChildren();
  ['D', 'S', 'T', 'Q', 'Q', 'S', 'S'].forEach((l, i) => grade.append(el('div', { class: 'cal-sem' + (i === 0 || i === 6 ? ' fds' : ''), 'aria-hidden': 'true' }, l)));
  for (let i = 0; i < new Date(a, m, 1).getDay(); i++) grade.append(el('div', { class: 'cal-vazio' }));
  const total = new Date(a, m + 1, 0).getDate(), hojeIso = hoje();
  for (let d = 1; d <= total; d++) {
    const dt = new Date(a, m, d), iso = isoDe(dt), dow = dt.getDay();
    const ex = cal.existentes.get(iso), fe = cal.ferias.get(iso), sel = cal.sel.has(iso);
    const nomeDia = `${String(d).padStart(2, '0')}/${String(m + 1).padStart(2, '0')}/${a}`;
    const b = el('button', { type: 'button', class: ['cal-dia', dow === 0 || dow === 6 ? 'fds' : '', sel ? 'sel' : '', ex ? 'ex' : '', fe ? 'fp' : '', iso === hojeIso ? 'hoje' : '', iso === cal.ancora ? 'ancora' : ''].join(' ').replace(/\s+/g, ' ').trim(),
      'aria-pressed': String(sel), 'data-iso': iso, 'aria-label': nomeDia + (ex ? ', já lançado: ' + ex : '') + (fe ? ', férias ' + (fe === 'pendente' ? 'aguardando decisão' : 'confirmadas') : '') + (sel ? ', selecionado' : ''),
      title: ex || (fe ? 'Férias ' + (fe === 'pendente' ? 'detectadas (aguardando decisão)' : 'confirmadas') : ''), onclick: ev => clicarDia(iso, ev) },
      el('span', {}, String(d)), ex ? el('i', {}, SIGLA[ex.split(' (')[0]] || '•') : (fe ? el('i', {}, 'Fé') : null));
    grade.append(b);
  }
  resumoCal();
}
function ehFds(iso) { const w = deIso(iso).getDay(); return w === 0 || w === 6; }
function clicarDia(iso, ev) {
  if (cal.modo === 'dia' && !(ev && ev.shiftKey && cal.ancora)) {
    cal.sel.has(iso) ? cal.sel.delete(iso) : cal.sel.add(iso); cal.ancora = iso;
  } else if (!cal.ancora) { cal.ancora = iso; cal.sel.add(iso); }    // 1º toque do intervalo
  else {                                                              // 2º toque (ou Shift+clique): preenche até aqui
    const [x, y] = [cal.ancora, iso].sort(), pular = $('calPular').checked;
    for (const d of diasDoPeriodo(brData(x), brData(y))) if (!(pular && ehFds(d))) cal.sel.add(d);
    if (pular && ehFds(x)) cal.sel.delete(x);
    cal.ancora = null;
  }
  desenharCal();
}
/* junta dias selecionados em períodos: dias seguidos formam um só; sábado/domingo entre dois dias úteis não separam (quando «pular fins de semana») */
function agruparDias(isos, pular) {
  const ord = [...isos].sort(), out = [];
  for (const iso of ord) {
    const ult = out[out.length - 1];
    if (ult) {
      const entre = diasDoPeriodo(brData(ult.fim), brData(iso)).slice(1, -1);
      if (entre.length === 0 || (pular && entre.every(ehFds))) { ult.fim = iso; ult.n++; continue; }
    }
    out.push({ ini: iso, fim: iso, n: 1 });
  }
  return out;
}
function resumoCal() {
  const pular = $('calPular').checked, n = cal.sel.size, grupos = agruparDias(cal.sel, pular);
  const sub = $('calResumo'); sub.hidden = !n;
  const tipo = $('calTipo').value;
  sub.replaceChildren(el('b', {}, `${n} dia(s) → ${grupos.length} lançamento(s) de ${TIPOS[tipo].toLowerCase()}`),
    el('div', {}, ...grupos.map(g => el('span', { class: 'chip' }, g.ini === g.fim ? brData(g.ini) : `${brData(g.ini)} a ${brData(g.fim)}`))),
    ...(cal.ancora ? [el('div', { class: 'mut' }, 'Toque no último dia do intervalo.')] : []));   // (replaceChildren nativo escreve «null»: nunca passar null)
  $('calBtn').disabled = !n || !selCal.valor(); $('calBtn').textContent = n ? `Lançar ${n} dia(s)` : 'Lançar';
}
$('calAnt').onclick = () => { cal.mes = new Date(cal.mes.getFullYear(), cal.mes.getMonth() - 1, 1); desenharCal(); };
$('calProx').onclick = () => { cal.mes = new Date(cal.mes.getFullYear(), cal.mes.getMonth() + 1, 1); desenharCal(); };
$('calLimpar').onclick = () => { cal.sel.clear(); cal.ancora = null; desenharCal(); };
$('calPular').onchange = resumoCal;
$('calTipo').onchange = () => { $('calTurnoBox').hidden = !$('calTipo').value.startsWith('meia'); resumoCal(); };
function modoCal(m) { cal.modo = m; cal.ancora = null; [['int', 'calModoInt'], ['dia', 'calModoDia']].forEach(([k, id]) => { $(id).classList.toggle('ativo', k === m); $(id).setAttribute('aria-pressed', String(k === m)); }); desenharCal(); }
$('calModoInt').onclick = () => modoCal('int'); $('calModoDia').onclick = () => modoCal('dia');
$('calBtn').onclick = async () => {
  const id = selCal.valor(), tipo = $('calTipo').value;
  if (!id) return toast('Escolha o agente (digite parte do nome e toque no resultado).', true);
  const grupos = agruparDias(cal.sel, $('calPular').checked);
  if (!grupos.length) return toast('Marque ao menos um dia.', true);
  if (grupos.length > 30) return toast('No máximo 30 períodos por vez. Lance em duas etapas.', true);
  const longo = grupos.find(g => diasEntre(brData(g.ini), brData(g.fim)) > 60);
  if (longo) return toast(`O período ${brData(longo.ini)} a ${brData(longo.fim)} passa de 60 dias. Divida em dois.`, true);
  const turno = tipo.startsWith('meia') ? $('calTurno').value : null;
  if (!confirm(`Lançar ${TIPOS[tipo].toUpperCase()}${turno ? ' (' + turno.toLowerCase() + ')' : ''} para ${nomeDe(id)}?\n\n` + grupos.map(g => '• ' + (g.ini === g.fim ? brData(g.ini) : brData(g.ini) + ' a ' + brData(g.fim))).join('\n') + `\n\nTotal: ${cal.sel.size} dia(s).`)) return;
  $('calBtn').disabled = true;
  const mk = g => ({ acao: 'lancar', tipo, id_agente: Number(id), inicio: brData(g.ini), fim: brData(g.fim), ...(turno ? { turno } : {}) });
  const feitos = [];
  for (const g of grupos) {
    if (grupos.length > 1) toast(`Lançando ${feitos.length + 1} de ${grupos.length}…`);
    if (!(await enviar(mk(g), grupos.length > 1 ? `Lançando ${feitos.length + 1} de ${grupos.length}…` : `${TIPOS[tipo]} registrada ✔`))) break;
    feitos.push(g); if (grupos.length > 1) await new Promise(r => setTimeout(r, 400));
  }
  for (const g of feitos) for (const d of diasDoPeriodo(brData(g.ini), brData(g.fim))) if (cal.sel.has(d)) { cal.sel.delete(d); cal.existentes.set(d, TIPOS[tipo] + (turno ? ` (${turno.toLowerCase()})` : '')); }
  if (feitos.length === grupos.length) toast(`${feitos.length} lançamento(s) registrado(s) ✔ O painel atualiza em 2 a 5 minutos.`, false,
    { rotulo: 'Desfazer', ok: 'Lançamentos desfeitos ✔', lote: feitos.map(g => ({ ...mk(g), acao: 'remover' })), depois: () => carregarCalAgente(selCal.valor()) });
  else if (feitos.length) toast(`Lancei ${feitos.length} de ${grupos.length}; o resto continua marcado.`, true);
  cal.ancora = null; desenharCal();
};

/* ---------- aba Histórico ---------- */
$('histAtualizar').onclick = carregarHist;
/* «Desfazer» no Histórico: só para o que tem decisão contrária simples (lançamento que não é férias, e falta) e já foi aplicado. */
function botaoDesfazerLog(d, l) {
  if (l.status !== 'ok' || !d.id_agente) return null;
  let dec = null;
  if (d.acao === 'lancar' && d.tipo && d.tipo !== 'ferias') dec = { ...d, acao: 'remover' };
  else if (d.acao === 'falta') dec = { acao: 'falta_remover', id_agente: d.id_agente, inicio: d.inicio, fim: d.fim };
  if (!dec) return null;
  delete dec.pin; delete dec.quem;
  return el('button', { class: 'bad mini', onclick: async ev => {
    if (!confirm(`Desfazer: ${nomeDe(d.id_agente)}, ${d.inicio === d.fim ? d.inicio : d.inicio + ' a ' + d.fim}?`)) return;
    ev.target.disabled = true;
    if (await enviar(dec, 'Desfeito ✔')) ev.target.replaceWith(el('span', { class: 'mut' }, 'desfeito')); else ev.target.disabled = false;
  } }, 'Desfazer');
}
async function carregarHist() {
  const alvo = $('listaHist'); alvo.replaceChildren(el('p', { class: 'mut' }, 'Carregando…'));
  try {
    const j = await api('/log'); const log = j.log || [];
    if (!log.length) return alvo.replaceChildren(el('p', { class: 'mut' }, 'Nenhuma decisão registrada ainda.'));
    const ACOES = { ferias_confirmar: 'Férias validadas', ferias_nao: 'Não é férias', ferias_ajustar: 'Férias ajustadas', lancar: 'Lançamento', remover: 'Lançamento removido', falta: 'Falta', falta_remover: 'Falta desfeita', ajuste: 'Ajuste de pontos', ajuste_remover: 'Ajuste desfeito', parada: 'Equipe parada', parada_remover: 'Parada removida', fechar_mes: 'Mês fechado', reabrir_mes: 'Mês reaberto', contestacao_responder: 'Contestação respondida' };
    const tb = el('table', {}, el('thead', {}, el('tr', {}, ...['Quando', 'Quem', 'O quê', 'Situação', ''].map(t => el('th', {}, t)))));
    const corpo = el('tbody');
    for (const l of log.slice(0, 100)) {
      const d = l.dados || {}; const q = new Date(l.quando);
      const oque = l.resumo && !d.id_agente ? `${ACOES[d.acao] || d.acao}: ${l.resumo.split(': ').slice(1).join(': ')}` : `${ACOES[d.acao] || d.acao}${d.tipo ? ' — ' + (TIPOS[d.tipo] || d.tipo) + (d.turno ? ' (' + d.turno.toLowerCase() + ')' : '') : ''}: ${nomeDe(d.id_agente)}, ${d.inicio}${d.fim !== d.inicio ? ' a ' + d.fim : ''}`;
      const sit = l.status === 'ok' ? '✅ Aplicado' : l.status === 'erro' ? '❌ ' + (l.msg || 'Erro') : '⏳ Aguardando';
      corpo.append(el('tr', {}, el('td', {}, q.toLocaleDateString('pt-BR') + ' ' + q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })), el('td', {}, l.quem), el('td', {}, oque), el('td', {}, sit), el('td', {}, botaoDesfazerLog(d, l))));
    }
    tb.append(corpo); alvo.replaceChildren(el('div', { class: 'card', style: 'overflow-x:auto' }, tb));
  } catch (e) { alvo.replaceChildren(el('div', { class: 'erro' }, e.message)); }
}

/* ---------- Sessão 8: ajuste de pontos ---------- */
const lerPublico = async c => { try { return await (await fetch(c + '?' + Date.now())).json(); } catch (e) { return []; } };
const fmtPts = n => (n > 0 ? '+' : '') + String(n).replace('.', ',');
$('ajBtn').onclick = async () => {
  const id = selAj.valor(), data = $('ajData').value, pts = Number($('ajPts').value.replace(',', '.')), mot = $('ajMot').value.trim();
  if (!id) return toast('Escolha o agente (digite parte do nome e toque no resultado).', true);
  if (!data) return toast('Escolha o dia.', true);
  if (!pts || Math.abs(pts) > 20) return toast('Pontos: diferente de zero e no máximo 20 (para mais ou para menos).', true);
  if (mot.length < 3) return toast('Escreva o motivo.', true);
  if (!confirm(`Confirmar?\n\n${nomeDe(id)}\nDia ${brData(data)}\n${fmtPts(pts)} ponto(s)\nMotivo: ${mot}\n\nO motivo aparecerá no Extrato.`)) return;
  $('ajBtn').disabled = true;
  const ok = await enviar({ acao: 'ajuste', id_agente: Number(id), data: brData(data), pontos: pts, motivo: mot }, 'Ajuste enviado. Atualizando o site…');
  $('ajBtn').disabled = false; if (ok) { $('ajMot').value = ''; $('ajPts').value = ''; selAj.limpar(); setTimeout(carregarAjustes, 1500); }
};
async function carregarAjustes() {
  const lista = (await lerPublico('data/ajustes_ranking.json')).slice().reverse().slice(0, 40);
  const alvo = $('listaAjustes'); alvo.replaceChildren();
  if (!lista.length) return alvo.append(el('p', { class: 'mut' }, 'Nenhum ajuste lançado.'));
  for (const a of lista) {
    const c = el('div', { class: 'card' }, el('h2', {}, nomeDe(a.id_agente)),
      el('div', { class: 'mut' }, `${a.data} · ${fmtPts(a.pontos)} ponto(s) · ${a.motivo}${a.por ? ' · por ' + a.por : ''}`),
      el('div', { class: 'acoes' }, el('button', { class: 'bad', onclick: async () => {
        if (!confirm(`Desfazer o ajuste de ${fmtPts(a.pontos)} ponto(s) de ${nomeDe(a.id_agente)} em ${a.data}?`)) return;
        if (await enviar({ acao: 'ajuste_remover', id_agente: a.id_agente, data: a.data, pontos: a.pontos, motivo: a.motivo }, 'Ajuste desfeito. Atualizando o site…')) c.remove();
      } }, 'Desfazer')));
    alvo.append(c);
  }
}

/* ---------- equipe parada ---------- */
$('pdIni').onchange = () => { if ($('pdFim').value < $('pdIni').value) $('pdFim').value = $('pdIni').value; };
$('pdBtn').onclick = async () => {
  const ini = $('pdIni').value, fim = $('pdFim').value, alvo = $('pdAlvo').value, turno = $('pdTurno').value, mot = $('pdMot').value;
  if (!ini || !fim || fim < ini) return toast('Confira as datas.', true);
  if (diasEntre(brData(ini), brData(fim)) > 30) return toast('No máximo 30 dias de uma vez.', true);
  const quem = alvo === 'todos' ? 'TODAS as equipes' : alvo;
  if (!confirm(`Confirmar?\n\n${mot}\n${quem}\n${brData(ini)}${ini !== fim ? ' a ' + brData(fim) : ''}${turno ? ' — só ' + turno.toLowerCase() : ' — dia inteiro'}\n\nNesses dias ninguém é cobrado por visitas.`)) return;
  $('pdBtn').disabled = true;
  const ok = await enviar({ acao: 'parada', alvo: alvo === 'todos' ? 'todos' : 'equipe', ...(alvo === 'todos' ? {} : { equipe: alvo }), motivo: mot,
    inicio: brData(ini), fim: brData(fim), ...(turno ? { turno } : {}) }, 'Parada enviada. Atualizando o site…');
  $('pdBtn').disabled = false; if (ok) setTimeout(carregarParadas, 1500);
};
const MOTIVOS_PARADA = ['Chuva', 'Reunião/Treinamento', 'Levantamento de Índice', 'Instalação de Ovitrampa', 'Recolha de Ovitrampa', 'Recuperação de Casas'];
async function carregarParadas() {
  const lista = (await lerPublico('data/cronograma_ausencias.json')).filter(e => e.alvo !== 'agente' && MOTIVOS_PARADA.includes(e.motivo))
    .sort((a, b) => paraDate(b.inicio) - paraDate(a.inicio)).slice(0, 30);
  const alvo = $('listaParadas'); alvo.replaceChildren();
  if (!lista.length) return alvo.append(el('p', { class: 'mut' }, 'Nenhuma parada lançada.'));
  for (const e of lista) {
    const c = el('div', { class: 'card' }, el('h2', {}, e.motivo),
      el('div', { class: 'mut' }, `${e.alvo === 'todos' ? 'Todas as equipes' : e.equipe} · ${e.inicio}${e.fim !== e.inicio ? ' a ' + e.fim : ''}${e.turno ? ' · ' + e.turno : ''}`),
      el('div', { class: 'acoes' }, el('button', { class: 'bad', onclick: async () => {
        if (!confirm('Remover esta parada? Os dias voltam a ser cobrados.')) return;
        if (await enviar({ acao: 'parada_remover', alvo: e.alvo, ...(e.equipe ? { equipe: e.equipe } : {}), motivo: e.motivo, inicio: e.inicio, fim: e.fim, ...(e.turno ? { turno: e.turno } : {}) }, 'Parada removida. Atualizando o site…')) c.remove();
      } }, 'Remover')));
    alvo.append(c);
  }
}

/* ---------- fechar mês ---------- */
let checklistMes = null;
async function carregarFechar() {
  const alvo = $('checklist'); alvo.replaceChildren(el('p', { class: 'mut' }, 'Carregando…')); $('fcBtn').disabled = true;
  const arq = await lerPublico('data/meses_arquivados.json');
  $('raMes').replaceChildren(...(Array.isArray(arq) ? arq : []).map(a => el('option', { value: a.mes }, a.mes)).reverse());
  try {
    const j = await api('/checklist'); checklistMes = j;
    if (j.vazio) return alvo.replaceChildren(el('p', { class: 'mut' }, 'A lista de conferência ainda não foi gerada. Ela aparece depois da próxima atualização do site.'));
    alvo.replaceChildren(el('p', {}, el('b', {}, j.mes), j.periodo ? ` (${j.periodo})` : ''),
      ...(j.itens || []).map(i => el('p', {}, (i.ok === true ? '✅ ' : '❌ ') + i.texto)));
    if (j.erro) alvo.append(el('div', { class: 'aviso' }, j.erro));
    $('fcBtn').disabled = !j.pronto; $('fcBtn').textContent = `Fechar ${j.mes}`;
  } catch (e) { alvo.replaceChildren(el('div', { class: 'erro' }, e.message)); }
}
$('fcBtn').onclick = async () => {
  if (!checklistMes || !checklistMes.pronto) return;
  if (!confirm(`Fechar ${checklistMes.mes}?\n\nAs notas do mês ficam congeladas e o mês seguinte passa a ser o aberto.`)) return;
  $('fcBtn').disabled = true;
  if (await enviar({ acao: 'fechar_mes', mes: checklistMes.mes }, 'Fechamento enviado. Em alguns minutos o mês aparece como fechado.')) setTimeout(carregarFechar, 2000);
};
$('raBtn').onclick = async () => {
  const mes = $('raMes').value, conf = $('raConf').value.trim();
  if (!mes) return toast('Nenhum mês fechado para reabrir.', true);
  if (conf.toLowerCase() !== mes.toLowerCase()) return toast(`Digite exatamente: ${mes}`, true);
  if (!confirm(`REABRIR ${mes}? Uma cópia de segurança será feita antes.`)) return;
  if (await enviar({ acao: 'reabrir_mes', mes, confirmacao: conf }, 'Reabertura enviada. Veja o resultado em Histórico.')) $('raConf').value = '';
};

/* ---------- contestações ---------- */
$('ctAtualizar').onclick = carregarContest;
async function carregarContest() {
  const alvo = $('listaContest'); alvo.replaceChildren(el('p', { class: 'mut' }, 'Carregando…'));
  try {
    const j = await api('/contestacoes'); const itens = j.itens || [];
    const abertas = itens.filter(i => i.status === 'aberta'); contagem.contest = abertas.length; atualizarContadores();
    alvo.replaceChildren(el('p', { class: 'mut' }, abertas.length ? `${abertas.length} pedido(s) esperando resposta.` : 'Nenhum pedido esperando resposta.'));
    for (const c of abertas) alvo.append(cartaoContest(c));
    const resp = itens.filter(i => i.status !== 'aberta').slice(0, 15);
    if (resp.length) alvo.append(el('h2', {}, 'Respondidos'), ...resp.map(c => el('div', { class: 'card' }, el('b', {}, nomeDe(c.id_agente)),
      el('div', { class: 'mut' }, `${c.criterio} · ${c.mes} · ${c.status === 'aceita' ? '✅ aceita' : '⛔ recusada'} · ${c.resposta || ''}`))));
  } catch (e) { alvo.replaceChildren(el('div', { class: 'erro' }, e.message)); }
}
function cartaoContest(c) {
  const sub = el('div', { class: 'sub', hidden: true });
  const cartao = el('div', { class: 'card' }, el('h2', {}, nomeDe(c.id_agente)),
    el('div', { class: 'mut' }, `${equipeDe(c.id_agente)} · ${c.mes} · critério: ${c.criterio} · código ${c.codigo}`),
    el('p', {}, `“${c.texto}”`), sub);
  const resp = el('input', { maxlength: 240, placeholder: 'Resposta curta para o agente' });
  const pts = el('input', { type: 'number', step: '0.5', min: '-20', max: '20', placeholder: 'Pontos (deixe vazio se não der pontos)' });
  const data = el('input', { type: 'date', value: hoje() });
  const mot = el('input', { maxlength: 80, value: 'Contestação aceita' });
  const campos = el('div', {}, el('label', {}, 'Resposta'), resp);
  const extra = el('div', { hidden: true }, el('label', {}, 'Pontos a dar'), pts, el('label', {}, 'Dia do ajuste'), data, el('label', {}, 'Motivo (aparece no Extrato)'), mot);
  async function responder(decisao) {
    if (resp.value.trim().length < 3) return toast('Escreva uma resposta curta.', true);
    const corpo = { acao: 'contestacao_responder', codigo: c.codigo, decisao, resposta: resp.value.trim() };
    if (decisao === 'aceitar' && pts.value !== '') Object.assign(corpo, { pontos: Number(pts.value.replace(',', '.')), data: brData(data.value), motivo: mot.value.trim() });
    if (await enviar(corpo, decisao === 'aceitar' ? 'Pedido aceito ✔' : 'Pedido recusado ✔')) { cartao.remove(); contagem.contest = Math.max(0, (contagem.contest || 1) - 1); atualizarContadores(); }
  }
  sub.append(campos, extra);
  cartao.append(el('div', { class: 'acoes' },
    el('button', { class: 'pri', onclick: () => { sub.hidden = false; extra.hidden = false; if (!cartao.dataset.ac) { cartao.dataset.ac = 1; sub.append(el('div', { class: 'acoes' }, el('button', { class: 'pri', onclick: () => responder('aceitar') }, 'Confirmar: aceitar'))); } } }, 'Aceitar'),
    el('button', { class: 'bad', onclick: () => { sub.hidden = false; extra.hidden = true; if (!cartao.dataset.rc) { cartao.dataset.rc = 1; sub.append(el('div', { class: 'acoes' }, el('button', { class: 'bad', onclick: () => responder('recusar') }, 'Confirmar: recusar'))); } } }, 'Recusar')));
  return cartao;
}

/* ---------- aplicativo instalável ---------- */
if ('serviceWorker' in navigator && location.protocol.startsWith('http')) navigator.serviceWorker.register('sw.js').catch(() => {});

iniciar();
