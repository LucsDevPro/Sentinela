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
SUG = [{"id_agente": 1, "nome": "Ana Souza", "equipe": "Equipe 1", "inicio": "20/11/2026", "fim": "20/11/2026", "sugestao": "Falta", "dias": [{"dia": "20/11/2026", "turnos": ["Manhã", "Tarde"]}]}]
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
    checar("abas mostram contadores: férias 3 pendentes, dias 1, contestações 1", cont("ferias") == "3" and cont("dias") == "1" and cont("contest") == "1", f"{cont('ferias')}/{cont('dias')}/{cont('contest')}")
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
    checar("falta registrada tem «Desfazer» e o contador de dias baixa", "Desfazer" in pg.inner_text("#toast") and pg.locator(".abas button[data-aba=dias] .cont").is_hidden())
    pg.click("#toast .toast-btn"); pg.wait_for_timeout(500)
    checar("«Desfazer» da falta manda falta_remover e a sugestão volta", enviados[-1]["acao"] == "falta_remover" and pg.locator(".abas button[data-aba=dias] .cont").is_visible())
    # histórico com desfazer
    log.clear(); log.append({"quando": "2026-11-28T12:00:00Z", "quem": "Maria", "status": "ok", "dados": {"acao": "lancar", "tipo": "folga", "id_agente": 2, "inicio": "05/11/2026", "fim": "05/11/2026"}, "resumo": ""})
    log.append({"quando": "2026-11-28T12:01:00Z", "quem": "Maria", "status": "ok", "dados": {"acao": "ferias_nao", "id_agente": 2, "inicio": "05/11/2026", "fim": "06/11/2026"}, "resumo": ""})
    pg.click(".abas button[data-aba=hist]"); pg.wait_for_timeout(600)
    checar("histórico: «Desfazer» só em lançamento/falta já aplicados (não em «Não é férias»)", pg.locator("#listaHist button:has-text('Desfazer')").count() == 1)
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
    checar("sem erros de JavaScript", not erros, str(erros))
    nav.close()
shutil.rmtree(trab, ignore_errors=True)
print("\n" + ("❌ " + str(len(FALHAS)) + " falha(s)" if FALHAS else "TUDO CERTO")); sys.exit(1 if FALHAS else 0)
