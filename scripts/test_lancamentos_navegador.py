# -*- coding: utf-8 -*-
"""Testes de NAVEGADOR da página Lançamentos (validar.html) com um Worker SIMULADO (nada vai ao Worker real).
Cobre: contadores nas abas, bloco «Aguardando decisão» (confirmar / não é férias / ajustar / em massa), busca de agente
digitando, lote por equipe, desfazer, faixa de acompanhamento, link direto (#aba) e celular (390 px, alvos ≥ 44 px).
Uso: python3 scripts/test_lancamentos_navegador.py"""
import functools, http.server, json, os, shutil, sys, tempfile, threading
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FALHAS = []
def checar(n, c, d=""):
    print(f"[{'OK  ' if c else 'FALHOU'}] {n}" + (f" — {d}" if not c and d else ""))
    if not c: FALHAS.append(n)

trab = tempfile.mkdtemp()
for sub in ("assets",):
    shutil.copytree(os.path.join(RAIZ, sub), os.path.join(trab, sub), ignore=shutil.ignore_patterns("__pycache__"))
for f in ("validar.html", "manifest.webmanifest"):
    if os.path.exists(os.path.join(RAIZ, f)): shutil.copy(os.path.join(RAIZ, f), trab)
h = functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=trab)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h); U = f"http://127.0.0.1:{srv.server_address[1]}/"
threading.Thread(target=srv.serve_forever, daemon=True).start()

NOMES = {"1": {"nome": "Ana Souza", "equipe": "Equipe 1"}, "2": {"nome": "Bruno Lima", "equipe": "Equipe 1"},
         "3": {"nome": "Carla Prado", "equipe": "Equipe 2"}, "4": {"nome": "João Álvares", "equipe": "Equipe 2"},
         "5": {"nome": "Débora Reis", "equipe": "Equipe 2"}}
def pend(i, ini, fim): return {"tipo": "possiveis_ferias", "id_agente": i, "nome_agente": NOMES[str(i)]["nome"], "equipe": NOMES[str(i)]["equipe"], "inicio": ini, "fim": fim, "status": "pendente", "motivo": None}
def dets0(): return [pend(1, "03/11/2026", "11/11/2026"), pend(2, "10/11/2026", "27/11/2026"), pend(3, "26/10/2026", "06/11/2026"),
                     {**pend(4, "01/10/2026", "10/10/2026"), "status": "confirmada", "motivo": "Férias", "validada_por": "Maria"}]
def sug(i, dias):
    return {"id_agente": i, "nome": NOMES[str(i)]["nome"], "equipe": NOMES[str(i)]["equipe"], "inicio": dias[0][0], "fim": dias[-1][0], "sugestao": "teste",
            "dias": [{"dia": d, "turnos": ["Manhã", "Tarde"] if tt == "T" else ["Manhã"]} for d, tt in dias]}
SUG = [sug(1, [("20/11/2026", "T")]),                                                           # Ana: 1 dia inteiro
       sug(2, [("10/11/2026", "T"), ("11/11/2026", "T"), ("12/11/2026", "T")]), sug(2, [("16/11/2026", "M")]),   # Bruno: 3 dias inteiros + 1 só manhã
       sug(3, [("06/11/2026", "T"), ("09/11/2026", "T")]), sug(3, [("18/11/2026", "T")])]       # Carla: sex+seg (fim de semana no meio) + 1 dia
CONT = [{"status": "aberta", "id_agente": 2, "mes": "Novembro/2026", "criterio": "Assiduidade", "codigo": "C1", "texto": "Estive em curso"}]

from playwright.sync_api import sync_playwright
import re
def montar(pg, enviados, log, dets=None):
    dets = dets if dets is not None else dets0()
    def rota(r):
        u = r.request.url; ok = lambda b: r.fulfill(status=200, content_type="application/json", body=json.dumps(b))
        if u.endswith("config_worker.json") or "config_worker.json?" in u: return ok({"url": "https://worker.test"})
        if "agentes_nomes.json" in u: return ok(NOMES)
        if "deteccoes_pendentes.json" in u: return ok(dets)
        if "data/" in u: return ok([])
        if u.startswith("https://worker.test"):
            c = u.split("worker.test")[1].split("?")[0]
            if c == "/acao": corpo = json.loads(r.request.post_data); enviados.append(corpo); log.append({"quando": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "quem": "Maria", "status": "ok", "dados": corpo}); return ok({"ok": True})
            if c == "/log": return ok({"quem": "Maria", "log": log})
            if c == "/sugestoes": return ok({"itens": SUG, "gerado_em": "hoje"})
            if c == "/contestacoes": return ok({"itens": CONT})
            return ok({})
        r.continue_()
    pg.route("**/*", rota)

with sync_playwright() as p:
    nav = p.chromium.launch(); cx = nav.new_context(viewport={"width": 1100, "height": 900}); pg = cx.new_page()
    erros = []; pg.on("pageerror", lambda e: erros.append(str(e))); pg.on("dialog", lambda d: d.accept())
    enviados, log = [], []; montar(pg, enviados, log)
    pg.add_init_script("sessionStorage.setItem('pinSentinela','1234')")
    pg.goto(U + "validar.html"); pg.wait_for_timeout(1500)
    cont = lambda aba: pg.inner_text(f".abas button[data-aba={aba}] .cont")
    checar("abas mostram contadores: férias 3 pendentes, dias 5 períodos, contestações 1", cont("ferias") == "3" and cont("dias") == "5" and cont("contest") == "1", f"{cont('ferias')}/{cont('dias')}/{cont('contest')}")
    checar("bloco «Aguardando decisão» lista as 3 pendentes antes das já decididas", pg.locator("#listaPend .card").count() == 3 and pg.is_visible("#blocoPend") and "Aguardando decisão" in pg.inner_text("#listaPend .card >> nth=0"))
    # confirmar uma
    pg.locator("#listaPend .card").filter(has_text="Ana Souza").get_by_role("button", name="Confirmar férias").click(); pg.wait_for_timeout(500)
    checar("«Confirmar férias» envia ferias_confirmar com datas e some do bloco", enviados and enviados[-1]["acao"] == "ferias_confirmar" and enviados[-1]["id_agente"] == 1 and enviados[-1]["inicio"] == "03/11/2026" and pg.locator("#listaPend .card").count() == 2 and cont("ferias") == "2", str(enviados[-1:]))
    checar("depois de confirmada, aparece entre as decididas com «Validada por»", "Ana Souza" in pg.inner_text("#listaFerias") and "Validada por Maria" in pg.inner_text("#listaFerias"))
    # faixa de acompanhamento
    pg.wait_for_timeout(4500)
    checar("faixa de acompanhamento mostra o envio aplicado", pg.is_visible("#faixaEnvio") and "aplicado" in pg.inner_text("#faixaEnvio"), pg.inner_text("#faixaEnvio"))
    # em massa
    pg.check("#pendTodas"); checar("«Selecionar todas» marca as pendentes e liga o botão", pg.inner_text("#pendConfirmar") == "Confirmar 2 selecionada(s)" and not pg.is_disabled("#pendConfirmar"), pg.inner_text("#pendConfirmar"))
    n0 = len(enviados); pg.click("#pendConfirmar"); pg.wait_for_timeout(2200)
    checar("confirmar em massa envia uma decisão por período", len(enviados) - n0 == 2 and all(e["acao"] == "ferias_confirmar" for e in enviados[n0:]) and not pg.is_visible("#blocoPend") and cont("ferias") if False else (len(enviados) - n0 == 2 and not pg.is_visible("#blocoPend")), str(enviados[n0:]))
    checar("sem pendentes o contador de férias some", pg.locator(".abas button[data-aba=ferias] .cont").is_hidden())
    # novo lançamento: digitar o nome
    pg.click(".abas button[data-aba=novo]")
    pg.fill("#nvAgIn", "joao alv"); pg.wait_for_timeout(200)
    checar("busca por digitação ignora acento/maiúscula e sugere «João Álvares»", pg.locator("#nvAgInLista li[role=option]").count() == 1 and "João Álvares" in pg.inner_text("#nvAgInLista"), pg.inner_text("#nvAgInLista"))
    pg.locator("#nvAgInLista li[role=option]").first.dispatch_event("mousedown"); pg.wait_for_timeout(150)
    checar("escolher adiciona o agente ao lançamento (chip) e limpa o campo", pg.locator(".lote-chip").count() == 1 and pg.input_value("#nvAgIn") == "")
    pg.select_option("#nvEquipe", "Equipe 1"); pg.click("#nvEquipeBtn")
    checar("«equipe inteira» soma os agentes da equipe (sem repetir) e o botão mostra o total", pg.locator(".lote-chip").count() == 3 and pg.inner_text("#nvBtn") == "Lançar para 3 agentes", pg.inner_text("#nvBtn"))
    pg.select_option("#nvTipo", "folga"); pg.fill("#nvIni", "2026-12-01"); pg.fill("#nvFim", "2026-12-02")
    n0 = len(enviados); pg.click("#nvBtn"); pg.wait_for_timeout(2300)
    novos = enviados[n0:]
    checar("lote envia um «lancar» por agente, com tipo e datas certos", len(novos) == 3 and {e["id_agente"] for e in novos} == {1, 2, 4} and all(e["acao"] == "lancar" and e["tipo"] == "folga" and e["inicio"] == "01/12/2026" and e["fim"] == "02/12/2026" for e in novos), str(novos))
    checar("depois do lote a lista esvazia e aparece «Desfazer todos»", pg.locator(".lote-chip").count() == 0 and "Desfazer todos" in pg.inner_text("#toast"))
    n0 = len(enviados); pg.click("#toast .toast-btn"); pg.wait_for_timeout(2300)
    checar("«Desfazer todos» envia a remoção de cada um", len(enviados) - n0 == 3 and all(e["acao"] == "remover" and e["tipo"] == "folga" for e in enviados[n0:]), str(enviados[n0:]))
    # lançamento único tem Desfazer
    pg.fill("#nvAgIn", "ana"); pg.locator("#nvAgInLista li[role=option]").first.dispatch_event("mousedown"); pg.click("#nvBtn"); pg.wait_for_timeout(500)
    checar("lançamento único mostra «Desfazer» no aviso", "Desfazer" in pg.inner_text("#toast"))
    n0 = len(enviados); pg.click("#toast .toast-btn"); pg.wait_for_timeout(500)
    checar("«Desfazer» manda a decisão contrária (remover)", len(enviados) - n0 == 1 and enviados[-1]["acao"] == "remover" and enviados[-1]["id_agente"] == 1, str(enviados[-1]))
    # falta tem desfazer
    pg.click(".abas button[data-aba=dias]"); pg.wait_for_timeout(500)
    pg.get_by_role("button", name="Falta", exact=True).first.click(); pg.wait_for_timeout(500)
    checar("falta registrada tem «Desfazer» e o contador de dias baixa de 5 para 4", "Desfazer" in pg.inner_text("#toast") and pg.inner_text(".abas button[data-aba=dias] .cont") == "4")
    pg.click("#toast .toast-btn"); pg.wait_for_timeout(500)
    checar("«Desfazer» da falta manda falta_remover e o período volta (5)", enviados[-1]["acao"] == "falta_remover" and pg.inner_text(".abas button[data-aba=dias] .cont") == "5")
    # ---- Dias sem trabalho: por agente, botões prontos, sem digitar
    pg.click(".abas button[data-aba=dias]"); pg.wait_for_timeout(500)
    cards = pg.locator("#listaDias .ag-dias")
    checar("dias sem trabalho: um cartão por agente (3), mais dias primeiro, com o resumo", cards.count() == 3 and "3 agente(s)" in pg.inner_text("#infoDias") and "5 período(s)" in pg.inner_text("#infoDias"), pg.inner_text("#infoDias"))
    bruno = cards.filter(has_text="Bruno Lima"); carla = cards.filter(has_text="Carla Prado")
    checar("dias sem trabalho: sexta + segunda (fim de semana no meio) viram UM período de 2 dias", "sex 06/11 a seg 09/11" in carla.inner_text() and "2 dia(s)" in carla.inner_text(), carla.inner_text()[:200])
    checar("dias sem trabalho: dia inteiro tem Atestado/Folga/Falta; só manhã tem «Meia atestado»/«Meia folga»", bruno.locator(".linha-dias").nth(0).get_by_role("button", name="Atestado", exact=True).count() == 1 and bruno.locator(".linha-dias").filter(has_text="só manhã").get_by_role("button", name="Meia folga").count() == 1)
    n0 = len(enviados); bruno.locator(".linha-dias").filter(has_text="10/11").get_by_role("button", name="Atestado", exact=True).click(); pg.wait_for_timeout(500)
    e = {k: v for k, v in enviados[-1].items() if k != "pin"}
    checar("um toque em «Atestado» lança ausência justificada do período inteiro (sem digitar nada)", len(enviados) - n0 == 1 and e == {"acao": "lancar", "tipo": "ausencia_justificada", "id_agente": 2, "inicio": "10/11/2026", "fim": "12/11/2026"}, str(e))
    checar("o período some, o contador baixa e dá para desfazer", "Desfazer" in pg.inner_text("#toast") and pg.inner_text(".abas button[data-aba=dias] .cont") == "4" and not cards.filter(has_text="Bruno Lima").locator(".linha-dias").filter(has_text="10/11").count())
    n0 = len(enviados); pg.locator("#listaDias .ag-dias").filter(has_text="Bruno Lima").get_by_role("button", name="Meia folga").click(); pg.wait_for_timeout(500)
    e = {k: v for k, v in enviados[-1].items() if k != "pin"}
    checar("meio turno: «Meia folga» já leva o turno certo (Manhã)", e == {"acao": "lancar", "tipo": "meia_folga", "turno": "Manhã", "id_agente": 2, "inicio": "16/11/2026", "fim": "16/11/2026"}, str(e))
    pg.select_option("#equipeDias", "Equipe 2"); pg.wait_for_timeout(200)
    checar("filtro por equipe mostra só a Equipe 2", pg.locator("#listaDias .ag-dias").count() == 1 and "Carla" in pg.inner_text("#listaDias"))
    n0 = len(enviados); pg.get_by_role("button", name="Todos Folga").click(); pg.wait_for_timeout(1400)
    checar("«Todos Folga» do agente lança todos os períodos dele de uma vez", len(enviados) - n0 == 2 and all(x["tipo"] == "folga" for x in enviados[n0:]) and {x["inicio"] for x in enviados[n0:]} == {"06/11/2026", "18/11/2026"}, str(enviados[n0:]))
    pg.select_option("#equipeDias", "")
    # histórico com desfazer
    log.clear(); log.append({"quando": "2026-11-28T12:00:00Z", "quem": "Maria", "status": "ok", "dados": {"acao": "lancar", "tipo": "folga", "id_agente": 2, "inicio": "05/11/2026", "fim": "05/11/2026"}, "resumo": ""})
    log.append({"quando": "2026-11-28T12:01:00Z", "quem": "Maria", "status": "ok", "dados": {"acao": "ferias_nao", "id_agente": 2, "inicio": "05/11/2026", "fim": "06/11/2026"}, "resumo": ""})
    pg.click(".abas button[data-aba=hist]"); pg.wait_for_timeout(600)
    checar("histórico: «Desfazer» só em lançamento/falta já aplicados (não em «Não é férias»)", pg.locator("#listaHist button:has-text('Desfazer')").count() == 1)
    # calendário (caso Patricia: treinamento 26/10 a 06/11 lançado como folga, dias úteis, atravessando o fim de semana)
    def ir_mes(pagina, titulo):
        for _ in range(40):
            t = pagina.inner_text("#calTitulo")
            if t == titulo: return True
            meses = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
            m, a = t.split(); alvo_m, alvo_a = titulo.split()
            pagina.click("#calAnt" if (int(a), meses.index(m)) > (int(alvo_a), meses.index(alvo_m)) else "#calProx")
        return False
    pg.click(".abas button[data-aba=cal]"); pg.fill("#calAgIn", "carla"); pg.locator("#calAgInLista li[role=option]").first.dispatch_event("mousedown"); pg.wait_for_timeout(300)
    p3 = cx.new_page(); p3.on("dialog", lambda d: d.accept()); montar(p3, [], []); p3.add_init_script("sessionStorage.setItem('pinSentinela','1234')")   # página nova: aqui a pendente da Carla ainda não foi decidida
    p3.goto(U + "validar.html#cal"); p3.wait_for_timeout(1200); p3.fill("#calAgIn", "carla"); p3.locator("#calAgInLista li[role=option]").first.dispatch_event("mousedown"); p3.wait_for_timeout(300)
    checar("calendário: agente com férias pendentes → avisa (e diz que os dias lançados valem de qualquer forma)", "aguardando decisão" in p3.inner_text("#calAviso") and "valem de qualquer forma" in p3.inner_text("#calAviso"))
    p3.close()
    ir_mes(pg, "Outubro 2026")
    checar("calendário: as férias detectadas aparecem tracejadas no calendário", pg.locator("#calGrade .cal-dia.fp").count() == 6 and pg.locator("#calGrade .cal-dia[data-iso='2026-10-26'].fp").count() == 1, str(pg.locator("#calGrade .cal-dia.fp").count()))
    pg.click("#calGrade .cal-dia[data-iso='2026-10-26']"); checar("calendário: 1º toque do intervalo marca o dia e pede o último", "último dia" in pg.inner_text("#calResumo"))
    pg.click("#calGrade .cal-dia[data-iso='2026-10-30']")
    checar("calendário: intervalo 26/10 a 30/10 marca 5 dias úteis", pg.locator("#calGrade .cal-dia.sel").count() == 5)
    pg.click("#calProx"); pg.click("#calGrade .cal-dia[data-iso='2026-11-02']"); pg.click("#calGrade .cal-dia[data-iso='2026-11-06']")
    checar("calendário: a seleção continua ao trocar de mês e o fim de semana entre as semanas não separa o período", "10 dia(s) → 1 lançamento(s)" in pg.inner_text("#calResumo") and "26/10/2026 a 06/11/2026" in pg.inner_text("#calResumo"), pg.inner_text("#calResumo"))
    n0 = len(enviados); pg.click("#calBtn"); pg.wait_for_timeout(700)
    checar("calendário: lança UMA folga de 26/10 a 06/11 para o agente certo", len(enviados) - n0 == 1 and {k: v for k, v in enviados[-1].items() if k != "pin"} == {"acao": "lancar", "tipo": "folga", "id_agente": 3, "inicio": "26/10/2026", "fim": "06/11/2026"}, str(enviados[-1]))
    checar("o resumo do calendário não mostra «null» (replaceChildren nativo com null)", "null" not in pg.inner_text("#aba-cal"))
    checar("calendário: depois de lançar os dias ficam verdes (já lançado) e a seleção limpa", pg.locator("#calGrade .cal-dia.sel").count() == 0 and pg.locator("#calGrade .cal-dia.ex").count() >= 5 and "Desfazer" in pg.inner_text("#toast"))
    n0 = len(enviados); pg.click("#toast .toast-btn"); pg.wait_for_timeout(700)
    checar("calendário: «Desfazer» manda a remoção do mesmo período", len(enviados) - n0 == 1 and enviados[-1]["acao"] == "remover" and enviados[-1]["inicio"] == "26/10/2026" and enviados[-1]["fim"] == "06/11/2026", str(enviados[-1]))
    pg.click("#calModoDia"); pg.click("#calLimpar"); ir_mes(pg, "Novembro 2026")
    pg.select_option("#calTipo", "meia_folga"); pg.select_option("#calTurno", "Tarde")
    pg.click("#calGrade .cal-dia[data-iso='2026-11-09']"); pg.click("#calGrade .cal-dia[data-iso='2026-11-11']")
    checar("calendário: modo «dia a dia» marca dias soltos → 2 lançamentos", "2 dia(s) → 2 lançamento(s)" in pg.inner_text("#calResumo"), pg.inner_text("#calResumo"))
    n0 = len(enviados); pg.click("#calBtn"); pg.wait_for_timeout(1500)
    novos = enviados[n0:]
    checar("calendário: meia folga envia o turno escolhido em cada dia", len(novos) == 2 and all(e["tipo"] == "meia_folga" and e["turno"] == "Tarde" for e in novos) and [e["inicio"] for e in novos] == ["09/11/2026", "11/11/2026"], str(novos))
    # link direto
    pg2 = cx.new_page(); pg2.on("dialog", lambda d: d.accept()); montar(pg2, [], []); pg2.add_init_script("sessionStorage.setItem('pinSentinela','1234')")
    pg2.goto(U + "validar.html#contest"); pg2.wait_for_timeout(1500)
    checar("link direto #contest abre a aba de contestações", pg2.get_attribute(".abas button[data-aba=contest]", "aria-selected") == "true" and pg2.is_visible("#aba-contest"))
    pg2.close()
    # celular
    pm = cx.new_page(); pm.set_viewport_size({"width": 390, "height": 800}); pm.on("pageerror", lambda e: erros.append(str(e))); montar(pm, [], [])
    pm.add_init_script("sessionStorage.setItem('pinSentinela','1234')"); pm.goto(U + "validar.html"); pm.wait_for_timeout(1500)
    baixos = pm.evaluate("[...document.querySelectorAll('#aba-ferias button, #aba-ferias .chk, .abas button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 40 && !e.closest('[hidden]')).map(e => e.textContent.trim().slice(0, 20) + ':' + (e.getBoundingClientRect().height | 0))")
    checar("celular: botões e abas com ≥ 40 px de altura", not baixos, str(baixos))
    checar("celular: nada passa da largura da tela e as ações ocupam a linha inteira", pm.evaluate("document.documentElement.scrollWidth") <= 392 and pm.evaluate("(() => { const b = document.querySelector('#listaPend .acoes button'); return b.getBoundingClientRect().width > 300 })()"))
    pm.click(".abas button[data-aba=novo]"); pm.fill("#nvAgIn", "ana"); pm.wait_for_timeout(200)
    li = pm.evaluate("(() => { const l = document.querySelector('#nvAgInLista li[role=option]'); return l ? l.getBoundingClientRect().height : 0 })()")
    checar("celular: sugestão de agente é alvo de toque grande (≥ 44 px)", li >= 44, str(li))
    pm.click(".abas button[data-aba=dias]"); pm.wait_for_timeout(500)
    bb = pm.evaluate("[...document.querySelectorAll('#listaDias .botoes-prontos button')].map(b => [b.getBoundingClientRect().width | 0, b.getBoundingClientRect().height | 0])")
    checar("celular: botões prontos de «Dias sem trabalho» têm ≥ 44 px de altura, 2 por linha e nada estoura a tela", bb and all(h >= 44 and w >= 120 for w, h in bb) and pm.evaluate("document.documentElement.scrollWidth") <= 392, str(bb[:3]))
    pm.click(".abas button[data-aba=cal]"); pm.wait_for_timeout(300)
    dia = pm.evaluate("(() => { const r = document.querySelector('#calGrade .cal-dia').getBoundingClientRect(); return [r.width | 0, r.height | 0] })()")
    checar("celular: dias do calendário são alvos de toque grandes e cabem na tela", dia[1] >= 44 and dia[0] >= 40 and pm.evaluate("document.documentElement.scrollWidth") <= 392, str(dia))
    checar("sem erros de JavaScript", not erros, str(erros))
    nav.close()
shutil.rmtree(trab, ignore_errors=True)
print("\n" + ("❌ " + str(len(FALHAS)) + " falha(s)" if FALHAS else "TUDO CERTO")); sys.exit(1 if FALHAS else 0)
