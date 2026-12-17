# -*- coding: utf-8 -*-
"""Testes de NAVEGADOR do visual (Sessão 10): tema claro padrão e alternância, impressão sempre clara,
ícones, exportação do ranking, animação dos números, tela de reunião, contraste.
Precisa de playwright + chromium (roda só na máquina de desenvolvimento). Uso: python3 scripts/test_visual_navegador.py"""
import functools, http.server, os, re, shutil, subprocess, sys, tempfile, threading

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FALHAS = []
def checar(nome, cond, det=""):
    print(f"[{'OK  ' if cond else 'FALHOU'}] {nome}" + (f" — {det}" if not cond and det else ""))
    if not cond: FALHAS.append(nome)

trab = tempfile.mkdtemp()
for sub in ("data", "scripts", "assets"):
    shutil.copytree(os.path.join(RAIZ, sub), os.path.join(trab, sub), ignore=shutil.ignore_patterns("__pycache__", "csv"))
for f in ("agente.html", "contestacao.html", "validar.html", "projecao.html", "album.html", "resumo.html"):
    shutil.copy(os.path.join(RAIZ, f), trab)
os.makedirs(os.path.join(trab, "partes"))
env = dict(os.environ, EVISITA_CPF="0", EVISITA_SENHA="t")
for args in (["scripts/generate_dashboard.py", "data/historico/semanas_327-330.xlsx", "index.html"],
             ["scripts/gerar_transparencia.py"], ["scripts/gerar_agentes.py"]):
    subprocess.run([sys.executable] + args, cwd=trab, env=env, check=True, capture_output=True)

# ---- checagens estáticas
idx = open(os.path.join(trab, "index.html"), encoding="utf-8").read()
checar("página inicial não nasce com tema escuro", 'data-theme="dark"' not in idx.split("<body")[0].replace("[data-theme", ""))
checar("tema.js carregado no <head>", "tema.js" in idx.split("</head>")[0])
checar("emojis de enfeite trocados por ícones", idx.count('<svg class="ico') >= 10 and not re.search("[📅📆📈🏠🖨🚧🏆📋🤖🧾📊📖📑🔻🕐🍽🖥🚫💰📍🎯🌴]", re.sub(r"<script.*?</script>", "", idx, flags=re.S)))
checar("emojis de status continuam (🟢🔴)", "🟢" in idx or "🔴" in idx)
def lum(h):
    h = h.lstrip("#"); r, g, b = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)
def contraste(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + .05) / (lb + .05)
css = open(os.path.join(RAIZ, "scripts/style.css"), encoding="utf-8").read()
def tok(bloco, n):
    return re.search(r"--%s:\s*(#[0-9A-Fa-f]{6})" % n, bloco).group(1)
claro = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
escuro = re.search(r':root\[data-theme="dark"\]\s*\{(.*?)\}', css, re.S).group(1)
for nome, bloco in (("claro", claro), ("escuro", escuro)):
    for t in ("text", "text2", "text3", "ok-tx", "warn-tx", "bad-tx", "info-tx"):
        try:
            c = contraste(tok(bloco, t), tok(bloco, "card"))
        except AttributeError:
            continue
        checar(f"contraste {t} sobre o cartão no tema {nome} ≥ 4,5", c >= 4.5, f"{c:.2f}")

h = functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=trab)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h); porta = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{porta}/"

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    nav = p.chromium.launch()
    ctx = nav.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True); pg = ctx.new_page()
    erros = []; pg.on("pageerror", lambda e: erros.append(str(e)))
    pg.goto(U + "index.html"); pg.wait_for_timeout(1200)
    checar("abre no tema claro", pg.evaluate("document.documentElement.getAttribute('data-theme')") is None)
    bg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
    checar("fundo claro por padrão", bg in ("rgb(237, 241, 247)", "rgb(238, 242, 248)"), bg)
    pg.click("[data-tema-btn]"); pg.wait_for_timeout(400)
    checar("botão muda para escuro", pg.evaluate("document.documentElement.getAttribute('data-theme')") == "dark")
    checar("texto do botão muda", "claro" in pg.inner_text("[data-tema-btn]").lower())
    pg.reload(); pg.wait_for_timeout(900)
    checar("escolha do tema fica salva", pg.evaluate("document.documentElement.getAttribute('data-theme')") == "dark")
    checar("gráficos acompanham o tema", pg.evaluate("Chart.defaults.color") != "#46597A")
    pg.emulate_media(media="print")
    fundo = pg.evaluate("getComputedStyle(document.body).backgroundColor"); cor_h = pg.evaluate("getComputedStyle(document.querySelector('.kpi-value')).color")
    checar("impressão continua em fundo branco no tema escuro", fundo in ("rgb(255, 255, 255)", "rgba(0, 0, 0, 0)"), fundo)
    checar("impressão com texto escuro", cor_h == "rgb(26, 43, 66)", cor_h)
    pg.emulate_media(media="screen")
    pg.click("[data-tema-btn]"); pg.wait_for_timeout(300)
    checar("volta para o claro", pg.evaluate("document.documentElement.getAttribute('data-theme')") is None)

    # ---- animação dos números
    pg.click(".nav-tab[data-section='ranking']"); pg.wait_for_timeout(300)
    pg.goto(U + "index.html"); pg.wait_for_timeout(250)
    meio = pg.evaluate("document.querySelector('.kpi-value').textContent")
    pg.wait_for_timeout(1500)
    fim = pg.evaluate("Array.from(document.querySelectorAll('.kpi-value')).map(e=>e.textContent.trim())")
    esperado = re.findall(r'class="kpi-value">([^<]*)<', idx)
    checar("números terminam exatamente no valor original", [x.strip() for x in esperado] == fim, f"{esperado} x {fim}")
    pg.uncheck("#toggleAnimacoes"); pg.reload(); pg.wait_for_timeout(150)
    sem_anim = pg.evaluate("document.querySelector('.kpi-value').textContent.trim()")
    checar("com 'Animações' desligado o número aparece pronto", sem_anim == esperado[0].strip(), sem_anim)
    checar("caixa 'Animações' lembra o desligado", not pg.is_checked("#toggleAnimacoes"))
    pg.check("#toggleAnimacoes")

    # ---- exportação do ranking
    pg.click(".nav-tab[data-section='ranking']"); pg.wait_for_timeout(300)
    with pg.expect_download() as d:
        pg.click("text=Planilha (CSV")
    arq = d.value.path(); bruto = open(arq, "rb").read()
    txt = bruto.decode("utf-8")
    linhas = txt.lstrip("\ufeff").strip().split("\r\n")
    n_ranking = pg.evaluate("document.querySelectorAll('#tableRanking tbody tr').length")
    checar("CSV com BOM (acentos certos no Excel)", bruto.startswith(b"\xef\xbb\xbf"))
    checar("CSV com cabeçalho + uma linha por agente", len(linhas) == n_ranking + 1, f"{len(linhas)} x {n_ranking}")
    checar("CSV separado por ponto e vírgula, sem coluna de botões", linhas[0].count(";") >= 6 and "Extrato" not in linhas[0])
    nome1 = pg.evaluate("document.querySelector('#tableRanking tbody .agent-name').textContent.trim()")
    checar("CSV traz o nome do agente fora do modo apresentação", nome1 in txt)
    pg.check("#togglePresentationMode")
    with pg.expect_download() as d2:
        pg.click("text=Planilha (CSV")
    t2 = open(d2.value.path(), "rb").read().decode("utf-8")
    checar("modo apresentação: CSV sai sem nomes", nome1 not in t2 and "Agente 1" in t2)
    # gráficos de barras por agente (canvas: o CSS não borra) trocam os nomes por «Agente N» e voltam ao desligar
    rot = "Object.values(Chart.instances).filter(c => c.options.indexAxis === 'y').map(c => c.data.labels)"
    sumidos = pg.evaluate("() => { const o = []; document.querySelectorAll('table.data-table tbody td.agent-name').forEach(td => { if (!o.length && getComputedStyle(td).display === 'none' && !td.classList.contains('col-oculta')) o.push(td.closest('table').id || '?'); }); return o; }")
    checar("nomes dos agentes nunca ficam escondidos nas tabelas (regressão do CSS de colunas)", not sumidos, str(sumidos))
    pg.evaluate("goToSection('custos')")
    pg.reload(); pg.wait_for_timeout(500)
    checar("ao recarregar (trocar de mês/semana), a aba escolhida continua aberta e não volta à Visão Geral",
           pg.evaluate("document.querySelector('.section.active').id") == "custos")
    pg.evaluate("goToSection('ranking')")
    pg.check("#togglePresentationMode")   # o recarregamento desligou o modo apresentação: religa para os testes seguintes
    pg.evaluate("goToSection('visao-geral')")
    pg.click(".kpi-link[data-ir='alertas']"); pg.wait_for_timeout(300)
    checar("clicar em «Alertas + Ausências» da Visão Geral abre a aba de Alertas", pg.evaluate("document.querySelector('.section.active').id") == "alertas")
    pg.evaluate("goToSection('ranking')")
    antes = pg.evaluate("Object.keys(Chart.instances).length")
    pg.evaluate("window.desenharGraficosPendentes(true)")   # gráficos de abas fechadas só nascem ao abrir a aba (charts.js)
    depois = pg.evaluate("Object.keys(Chart.instances).length")
    checar("gráficos de abas fechadas são adiados e nascem ao serem pedidos (desenho sob demanda)", 0 < antes < depois, f"{antes} -> {depois}")
    ligado = pg.evaluate(rot)
    checar("modo apresentação: gráficos por agente (ex.: % de Visitas Rápidas) mostram «Agente N», sem nomes",
           len(ligado) >= 2 and all(all(str(x).startswith("Agente ") for x in l) for l in ligado), str(ligado[:1])[:120])
    pg.uncheck("#togglePresentationMode")
    desl = pg.evaluate(rot)
    checar("ao desligar o modo, os gráficos voltam a mostrar os nomes", any(not str(x).startswith("Agente ") for l in desl for x in l))

    # ---- tela de reunião
    pr = ctx.new_page(); errp = []; pr.on("pageerror", lambda e: errp.append(str(e)))
    pr.goto(U + "projecao.html"); pr.wait_for_timeout(1000)
    total = pr.evaluate("PROJECAO.total")
    checar("tela de reunião tem várias telas", total >= 3, str(total))
    pr.evaluate("PROJECAO.pausa(true)"); a0 = pr.evaluate("PROJECAO.atual()")
    pr.keyboard.press("ArrowRight"); pr.wait_for_timeout(300)
    checar("seta para a direita avança", pr.evaluate("PROJECAO.atual()") == (a0 + 1) % total)
    pr.keyboard.press("ArrowLeft"); pr.wait_for_timeout(300)
    checar("seta para a esquerda volta", pr.evaluate("PROJECAO.atual()") == a0)
    pr.select_option("#vel", "10"); pr.evaluate("PROJECAO.pausa(false)")
    pr.keyboard.press(" "); checar("barra de espaço pausa", pr.evaluate("PROJECAO.pausado()") is True)
    pr.keyboard.press(" "); checar("barra de espaço continua", pr.evaluate("PROJECAO.pausado()") is False)
    # alterna sozinha: acelera o relógio da página
    pr.evaluate("PROJECAO.ir(0)"); pr.select_option("#vel", "10")
    pr.wait_for_timeout(11500)
    checar("troca de tela sozinha depois do tempo", pr.evaluate("PROJECAO.atual()") == 1)
    pr.evaluate("PROJECAO.pausa(true); PROJECAO.ir(1)"); pr.wait_for_timeout(500)
    checar("nomes ocultos por padrão", not re.search(r"[A-Z][a-z]+ [A-Z][a-z]+ [A-Z]", pr.inner_text("#palco")) or "Agente 1" in pr.inner_text("#palco"))
    checar("há um gráfico desenhado", pr.evaluate("document.querySelectorAll('#palco canvas').length") >= 1)
    pr.click("[data-tema-btn]"); pr.wait_for_timeout(500)
    checar("tema escuro vale na tela de reunião", pr.evaluate("document.documentElement.getAttribute('data-theme')") == "dark")
    checar("tela de reunião sem erros de script", not errp, str(errp))
    # sem dados
    vazio = open(os.path.join(trab, "projecao.html"), encoding="utf-8").read()
    open(os.path.join(trab, "projecao_vazia.html"), "w", encoding="utf-8").write(vazio.replace('<script src="assets/agentes_dados.js"></script>', '<script>window.AGENTES_DADOS={agentes:{}}</script>'))
    pe = ctx.new_page(); erre = []; pe.on("pageerror", lambda e: erre.append(str(e)))
    pe.goto(U + "projecao_vazia.html"); pe.wait_for_timeout(800)
    checar("sem dados mostra aviso e não quebra", "Ainda não há notas" in pe.inner_text("#palco") and not erre, str(erre))

    # ---- álbum: baixar a cartinha, imprimir e abrir o modo reunião
    al = ctx.new_page(); ea = []; al.on("pageerror", lambda x: ea.append(str(x)))
    al.goto(U + "album.html"); al.wait_for_timeout(1500)
    al.select_option("#fMes", index=1); al.wait_for_timeout(1500)
    sl = al.locator("#album .slot").nth(1)
    checar("álbum: botões de compartilhar ficam invisíveis sem o mouse", al.evaluate("getComputedStyle(document.querySelector('#album .acoes')).opacity") == "0")
    sl.hover()
    try: al.wait_for_function("getComputedStyle(document.querySelectorAll('#album .acoes')[1]).opacity==='1'", timeout=5000); vis = True
    except Exception: vis = False
    checar("álbum: botões aparecem ao passar o mouse na cartinha", vis)
    checar("álbum: cada cartinha tem botões de baixar, WhatsApp e vídeo", sl.locator("button[data-acao]").count() == 3)
    with al.expect_download(timeout=20000) as dl:
        sl.locator("button[data-acao=baixar]").click()
    checar("álbum: botão baixa a imagem PNG da cartinha", dl.value.suggested_filename.startswith("cartinha-") and dl.value.suggested_filename.endswith(".png"), dl.value.suggested_filename)
    checar("álbum: baixar não abre a página do agente", "album.html" in al.url)
    checar("álbum: botões ficam EMBAIXO da cartinha (não cobrem)", al.evaluate("(()=>{const s=document.querySelector('#album .slot'),c=s.querySelector('.carta').getBoundingClientRect(),a=s.querySelector('.acoes').getBoundingClientRect();return a.top>=c.bottom-4})()"))
    el = al.evaluate("""()=>{const c=[...document.querySelectorAll('#album .carta, #podio .carta')];
      const cem=c.filter(x=>x.querySelector('.c-ovr b').textContent.trim()==='100'), el=cem.filter(x=>!x.classList.contains('b-100'));
      return {cem:cem.length, el:el.length, ok:el.every(x=>x.classList.contains('n100')&&!x.querySelector('.c-selo100')&&/ELITE/.test(x.querySelector('.c-rodape').textContent)),
              semSelo:c.filter(x=>!x.classList.contains('n100')).every(x=>!x.querySelector('.c-selo100'))}}""")
    checar("álbum: quem tirou 100 fora do pódio é ELITE com selo 100 (e só eles)", (el["el"] >= 1 or el["cem"] == 0) and el["ok"] and el["semSelo"], str(el))   # sem nenhum 100 no mês escolhido (depende dos dados), só valem as demais condições
    bits = al.evaluate("fetch('assets/html-to-image.js').then(r=>r.ok)")
    checar("álbum: biblioteca do PNG fiel está no site", bits)
    al.emulate_media(media="print"); al.wait_for_timeout(200)
    checar("álbum (impressão): filtros e botões somem, cartinhas ficam", al.evaluate("getComputedStyle(document.querySelector('.controles')).display") == "none" and al.locator("#album .slot").count() > 3)
    checar("álbum (impressão): botões de compartilhar escondidos", al.evaluate("getComputedStyle(document.querySelector('.acoes')).display") == "none")
    al.emulate_media(media="screen")
    al.click("#maisAcoes > summary"); al.click("#bReuniao"); al.wait_for_timeout(1500)
    checar("álbum: «Modo reunião» abre a projeção nas cartinhas", al.url.endswith("#cartinhas") and al.evaluate("PROJECAO.modo()") == "cartas", al.url)
    checar("álbum: sem erros de script", not ea, str(ea))
    # ---- projeção em modo cartinhas
    al.evaluate("PROJECAO.pausa(true)"); al.keyboard.press("ArrowRight"); al.wait_for_timeout(900)
    checar("reunião: uma cartinha por tela (intro + top 10)", al.evaluate("PROJECAO.total") == 11 and al.locator("#palco .carta").count() == 1)
    txt = al.inner_text("#palco")
    checar("reunião: nomes ocultos por padrão (nome e iniciais trocados)", "Agente 1" in txt and not al.evaluate("!!document.querySelector('#palco .c-foto img')") and re.search(r"[A-Z][a-z]+ [A-Z][a-z]+", al.inner_text("#palco .carta").title().replace("Agente 1", "")) is None, txt[:120])
    al.keyboard.press("n"); al.wait_for_timeout(700)
    checar("reunião: tecla N mostra o nome", "Agente 1" not in al.inner_text("#palco .cp-nome"))
    al.keyboard.press("ArrowRight"); al.wait_for_timeout(700)
    checar("reunião: seta avança para a próxima cartinha", "2º de" in al.inner_text("#palco"))
    al.keyboard.press("c"); al.wait_for_timeout(700)
    checar("reunião: tecla C volta aos painéis", al.evaluate("PROJECAO.modo()") == "paineis" and al.locator("#palco .carta").count() == 0)
    al.close()

    # ---- álbum: filtros na URL, contagem por equipe, «Limpar filtros» e .zip com pastas por equipe
    zp = ctx.new_page(); ez = []; zp.on("pageerror", lambda x: ez.append(str(x)))
    zp.goto(U + "album.html?eq=Equipe%203"); zp.wait_for_timeout(1800)
    checar("álbum: ?eq= na URL já filtra a equipe", zp.evaluate("document.getElementById('fEq').value") == "Equipe 3")
    checar("álbum: equipes mostram a contagem «Equipe 3 (N)»", zp.evaluate("[...document.querySelectorAll('#fEq option')].some(o=>/^Equipe 3 \\(\\d+\\)$/.test(o.textContent.trim()))"))
    checar("álbum: «Limpar filtros» aparece com filtro ativo", zp.evaluate("!document.getElementById('bLimpar').hidden"))
    nome = zp.evaluate("document.querySelector('.carta .c-nome')?.textContent.trim().split(/\\s+/)[0]||''")
    if nome:
        zp.fill("#fBusca", nome); zp.wait_for_timeout(500)
    n = zp.evaluate("(document.getElementById('bZip').textContent.match(/\\((\\d+)\\)/)||[0,0])[1]")
    checar("álbum: botão do .zip mostra a quantidade filtrada", int(n) >= 1, str(n))
    try:
        with zp.expect_download(timeout=90000) as dl: zp.click("#maisAcoes > summary"); zp.click("#bZip")
        import zipfile
        caminho = dl.value.path(); z = zipfile.ZipFile(caminho)
        nomes = z.namelist()
        checar("zip: íntegro e com uma imagem por cartinha", z.testzip() is None and len(nomes) == int(n), f"{len(nomes)} x {n}")
        checar("zip: pasta por equipe e arquivos PNG", all(x.startswith("Equipe 3/") and x.endswith(".png") for x in nomes), str(nomes[:2]))
        checar("zip: imagens são PNG de verdade", all(z.read(x)[:8] == b"\x89PNG\r\n\x1a\n" for x in nomes))
    except Exception as e:
        checar("zip: download concluído", False, str(e))
    zp.click("#bLimpar"); zp.wait_for_timeout(400)
    checar("álbum: «Limpar filtros» zera equipe e busca", zp.evaluate("document.getElementById('fEq').value===''&&document.getElementById('fBusca').value===''&&document.getElementById('bLimpar').hidden"))
    checar("álbum: zip sem erros de script", not ez, str(ez)); zp.close()

    # ---- efeitos extras: raios no pódio, cartas deslizam ao filtrar, aura por nível, pacote na reunião, tudo some com «reduzir movimento»
    fx = ctx.new_page(); efx = []; fx.on("pageerror", lambda x: efx.append(str(x)))
    fx.goto(U + "album.html"); fx.evaluate("localStorage.clear()"); fx.reload(); fx.wait_for_timeout(1500)
    checar("efeitos: raios caem no pódio na primeira vez do mês", fx.evaluate("document.querySelectorAll('#podio .c-raios .c-raio').length") >= 3)
    checar("efeitos: lendária tem aura atrás da carta", fx.evaluate("getComputedStyle(document.querySelector('.c-conj.b-100'),'::before').content") not in ("none", "normal"))
    fx.select_option("#fEq", "Equipe 3"); fx.wait_for_timeout(120)
    checar("efeitos: ao filtrar, as cartas que ficam deslizam até o novo lugar", fx.evaluate("document.getAnimations().filter(a=>a.effect.getKeyframes()[0].translate).length") > 0)
    checar("efeitos: «podio» vazio some (hidden respeitado)", fx.evaluate("getComputedStyle(document.getElementById('podio')).display") == "none")
    fx.goto(U + "projecao.html#cartinhas"); fx.wait_for_timeout(300); fx.keyboard.press("ArrowRight"); fx.wait_for_timeout(250)
    checar("efeitos: reunião mostra o pacote antes de revelar a cartinha", fx.locator("#palco .c-pacote").count() == 1)
    fx.wait_for_timeout(1500)
    checar("efeitos: pacote some e a cartinha fica visível", fx.locator("#palco .c-pacote").count() == 0 and fx.evaluate("getComputedStyle(document.querySelector('#palco .carta')).visibility") == "visible")
    checar("efeitos: sem erros de script", not efx, str(efx)); fx.close()
    ctx_r = nav.new_context(reduced_motion="reduce", viewport={"width": 1280, "height": 900}); rp = ctx_r.new_page()
    rp.goto(U + "album.html"); rp.wait_for_timeout(1200)
    checar("efeitos: com «reduzir movimento» não há raios nem pacote", rp.locator(".c-raios").count() == 0)
    rp.goto(U + "projecao.html#cartinhas"); rp.wait_for_timeout(300); rp.keyboard.press("ArrowRight"); rp.wait_for_timeout(200)
    checar("efeitos: com «reduzir movimento» a reunião mostra a carta direto", rp.locator("#palco .c-pacote").count() == 0 and rp.locator("#palco .carta").count() == 1)
    ctx_r.close()

    # ---- reunião: abrir pacote (só o top 5, revelado de trás pra frente até o 1º lugar)
    pk = ctx.new_page(); epk = []; pk.on("pageerror", lambda x: epk.append(str(x)))
    pk.goto(U + "projecao.html#pacote"); pk.wait_for_timeout(800)
    n100 = pk.locator(".pk-slot").count()
    esperado = 5
    checar("pacote: começa fechado, só com o top 5", pk.locator(".pk-pacote").count() == 1 and n100 == esperado, f"{n100} x {esperado}")
    checar("pacote: a tela não passa sozinha (modo manual)", pk.evaluate("PROJECAO.modo()") == "pacote")
    pk.keyboard.press("Enter"); pk.wait_for_function("getComputedStyle(document.querySelector('.pk-pacote')).display==='none'", timeout=15000)
    pk.keyboard.press("Enter"); pk.wait_for_function(f"document.querySelector('.pk-cont').textContent==='Revelando 1 de {n100}'", timeout=15000)
    checar("pacote: revela primeiro a ÚLTIMA colocada, sem nome (Agente N)", pk.evaluate("document.querySelector('.pk-rank').textContent") == f"{n100}º" and "Agente" in pk.evaluate("document.querySelector('.pk-nome').textContent") and pk.locator(".pk-grande .carta").count() == 1)
    checar("pacote: sem erros de script (versão com animação)", not epk, str(epk)); pk.close()
    ctr = nav.new_context(reduced_motion="reduce", viewport={"width": 1280, "height": 800}); rk = ctr.new_page(); erk = []; rk.on("pageerror", lambda x: erk.append(str(x)))
    rk.goto(U + "projecao.html#pacote"); rk.wait_for_timeout(600); ranks = []
    rk.keyboard.press("m"); rk.wait_for_timeout(200)   # patch feira: o pacote liga as animações sozinho; «M» volta ao movimento reduzido
    for i in range(n100 + 2):
        rk.keyboard.press("Enter"); rk.wait_for_timeout(120)
        r = rk.evaluate("document.querySelector('.pk-rank')?.textContent||''")
        if r and (not ranks or ranks[-1] != r): ranks.append(r)
    seq = [int(x.replace("º", "")) for x in ranks]
    checar("pacote: revelação vai do último até o 1º lugar, em ordem", seq == sorted(seq, reverse=True) and seq[-1] == 1 and seq[-3:] == [3, 2, 1], str(seq))
    checar("pacote: no fim mostra os parabéns e as cartas ficam à mostra", rk.locator(".pk-fim").count() == 1 and rk.locator(".pk-slot.aberta").count() == n100)
    fz = rk.evaluate("""()=>({pod:[...document.querySelectorAll('.pk-pcol')].map(c=>c.className),chips:document.querySelectorAll('.pk-chip').length,txt:document.querySelector('.pk-final').innerText,leg:document.querySelector('.pk-leg').textContent,btn:!!document.querySelector('.pk-f-bt .pk-video')})""")
    checar("fechamento: pódio com 2º, 1º e 3º, números do mês e botão do vídeo do top 5", len(fz["pod"]) == 3 and fz["pod"][1].endswith("r1") and fz["chips"] >= 3 and "Nota média do mês" in fz["txt"] and "Tiraram 100" in fz["txt"] and fz["btn"], str(fz)[:300])
    checar("fechamento: mostra «Também tiraram 100» (quem ficou fora do top 5)", "Também tiraram 100" in fz["txt"])
    checar("fechamento: botão «Resumo do mês» leva ao PDF do mesmo mês", rk.locator(".pk-f-bt a.pk-video").count() == 1 and "resumo.html?mes=" in rk.get_attribute(".pk-f-bt a.pk-video", "href"))
    checar("acessibilidade: a legenda em texto descreve o fechamento", fz["leg"].startswith("Fechamento de") and rk.evaluate("document.querySelector('.pk-leg').getAttribute('aria-live')") == "polite")
    checar("pacote: com «reduzir movimento» não há pacote voando nem erros", not erk, str(erk)); ctr.close()

    # ---- apresentação de cada mês: o seletor troca o mês do pacote e das cartinhas
    ms = ctx.new_page(); ems = []; ms.on("pageerror", lambda x: ems.append(str(x)))
    ms.goto(U + "projecao.html#pacote"); ms.wait_for_timeout(700)
    meses = ms.eval_on_selector_all("#mesApres option", "o=>o.map(x=>x.value)")
    checar("apresentação: seletor de mês aparece com todos os meses (mais recente primeiro)", len(meses) >= 2 and not ms.evaluate("document.getElementById('mesApres').hidden"), str(meses))
    if len(meses) >= 2:
        outro = meses[1]; ms.select_option("#mesApres", outro); ms.wait_for_timeout(600)
        checar("apresentação: ao trocar o mês o pacote é refeito para esse mês", ms.evaluate("document.querySelector('.pk-mes').textContent") == outro and f"mes={outro.replace('/', '%2F')}" in ms.url, ms.url)
        ms.evaluate("PROJECAO.trocarModo('cartas')"); ms.wait_for_timeout(300)
        checar("apresentação: as cartinhas seguem o mesmo mês", outro in ms.evaluate("document.querySelector('.slide h2').textContent"))
    checar("apresentação: sem erros de script", not ems, str(ems)); ms.close()

    # ---- cabeçalho da reunião se ajusta à resolução: sem rolagem lateral e todos os comandos à vista
    hp = ctx.new_page()
    for w, h in ((1920, 1080), (1366, 768), (1024, 700), (768, 900), (390, 800)):
        hp.set_viewport_size({"width": w, "height": h}); hp.goto(U + "projecao.html#pacote"); hp.wait_for_timeout(400)
        r = hp.evaluate("(()=>{const h=document.querySelector('header'),d=document.documentElement,b=[...h.querySelectorAll('.bt:not([hidden])')];return {ov:h.scrollWidth>h.clientWidth+1||d.scrollWidth>d.clientWidth+1,fora:b.filter(x=>{const q=x.getBoundingClientRect();return q.right>innerWidth+1||q.left<-1}).length,n:b.length}})()")
        checar(f"reunião {w}px: cabeçalho sem rolagem e com todos os comandos à vista", not r["ov"] and r["fora"] == 0 and r["n"] >= 6, str(r))
    hp.close()

    # ---- pacote: som, automático, pular até o Nº, controle remoto (PageDown) e vídeo de 5 s
    ctr2 = nav.new_context(reduced_motion="reduce", viewport={"width": 1280, "height": 800}); pz = ctr2.new_page(); epz = []; pz.on("pageerror", lambda x: epz.append(str(x)))
    pz.goto(U + "projecao.html#pacote"); pz.wait_for_timeout(600)
    pz.keyboard.press("m"); pz.wait_for_timeout(200)   # patch feira: o pacote liga as animações sozinho; «M» volta ao movimento reduzido
    checar("pacote: barra tem Som, Automático e Próxima (sem «pular», são só 5)", pz.locator(".pk-barra button[data-b=som]").count() == 1 and pz.locator(".pk-barra button[data-b=auto]").count() == 1 and pz.locator(".pk-barra select[data-b=pular]").count() == 0 and pz.locator(".pk-barra .pk-prox").count() == 1)
    checar("pacote: som começa desligado e a tecla S alterna", "desligado" in pz.inner_text(".pk-barra [data-b=som]") and (pz.keyboard.press("s") or True) and "Som ligado" in pz.inner_text(".pk-barra [data-b=som]") and (pz.keyboard.press("s") or True) and "Som baixo" in pz.inner_text(".pk-barra [data-b=som]") and (pz.keyboard.press("s") or True) and "desligado" in pz.inner_text(".pk-barra [data-b=som]") and (pz.keyboard.press("s") or True))
    pz.keyboard.press("PageDown"); pz.wait_for_timeout(150)
    checar("pacote: PageDown (controle remoto) abre o pacote", pz.locator(".pk-slot").count() == n100 and pz.evaluate("getComputedStyle(document.querySelector('.pk-pacote')).display") == "none")
    pz.click(".pk-barra .pk-prox"); pz.wait_for_timeout(200)
    checar("pacote: começa no 5º lugar e a faixa «Campeão» não existe", pz.evaluate("document.querySelector('.pk-rank').textContent") == "5º" and 'CAMPE' not in pz.evaluate("document.querySelector('.pk-palco').innerText.toUpperCase()"))
    checar("pacote: botão do vídeo de 5 s aparece na ficha", pz.locator(".pk-video").count() == 1)
    pz.click(".pk-barra [data-b=auto]"); pz.wait_for_function("document.querySelector('.pk-fim')", timeout=30000)
    checar("pacote: modo automático revela tudo sozinho até o fim", pz.locator(".pk-fim").count() == 1)
    checar("pacote: sem erros (som/automático/pular)", not epz, str(epz)); ctr2.close()
    # com animação de verdade: pula até o 5º e vai até o 1º lugar; os raios caem no pódio e nada trava
    ctx3 = nav.new_context(viewport={"width": 1280, "height": 800}); an = ctx3.new_page(); ean = []; an.on("pageerror", lambda x: ean.append(str(x)))
    an.goto(U + "projecao.html#pacote"); an.wait_for_timeout(600)
    an.keyboard.press("Enter"); an.wait_for_function("getComputedStyle(document.querySelector('.pk-pacote')).display==='none'", timeout=20000)
    visto_raio = False; rank = ""
    for _ in range(9):
        an.keyboard.press("Enter"); an.wait_for_timeout(400)
        try: an.wait_for_function("(()=>{const i=document.querySelector('.pk-info');return i&&i.style.opacity==='1'&&document.querySelector('.pk-cont').textContent.indexOf('faltam')<0})()", timeout=25000)
        except Exception: break
        rank = an.evaluate("document.querySelector('.pk-rank').textContent"); visto_raio = visto_raio or an.locator(".c-raio").count() > 0
        if rank == "1º": break
        an.wait_for_timeout(1500)   # deixa a revelação terminar de vez (o Enter durante ela é ignorado)
    checar("pacote (com animação): chega ao 1º lugar sem travar e os raios caem no pódio", rank == "1º" and visto_raio and not ean, f"{rank} raio={visto_raio} {ean}"); ctx3.close()
    # desempate: o texto explica o critério que decidiu (nota bruta → média anterior → posição oficial → alfabética)
    de = nav.new_context(viewport={"width": 1280, "height": 800}); dp = de.new_page(); edp = []; dp.on("pageerror", lambda x: edp.append(str(x)))
    dp.goto(U + "projecao.html#pacote"); dp.wait_for_timeout(700)
    cr = dp.evaluate("""()=>{const mk=(n,p,h,pos,nome)=>({a:{nome:nome},u:{pontos:p,pos:pos,_b:n},h:h});const real=Carta.bruta;Carta.bruta=u=>u._b;
      const A=mk(110.6,100,90,1,'Ana Lima'),B=mk(104,100,95,2,'Bia Souza'),C=mk(104,100,80,3,'Caio Dias'),D=mk(90,90,80,4,'Dora Reis');const L=[A,B,C,D];
      const r=[PROJECAO.criterio(L,0,false),PROJECAO.criterio(L,1,false),PROJECAO.criterio(L,2,true),PROJECAO.criterio(L,3,false)];Carta.bruta=real;return r}""")
    checar("desempate: nota bruta, média anterior, anônimo e sem empate", "nota bruta" in cr[0] and "110,6" in cr[0] and "nota bruta" in cr[1] and "média dos meses anteriores" in cr[2] and "outro agente" in cr[2] and cr[3] == "", str(cr))
    checar("desempate: sem erros de script", not edp, str(edp)); 
    # detalhamento ao passar o mouse: todos os meses, «Melhor do ano» (média mês a mês), outros agentes, dados parciais e troca de mês
    hp = nav.new_context(viewport={"width": 1400, "height": 900}).new_page(); ehp = []; hp.on("pageerror", lambda x: ehp.append(str(x)))
    def pop_de(url):
        hp.goto(U + url); hp.wait_for_selector(".carta[data-cid]", timeout=8000); hp.wait_for_timeout(400); hp.mouse.move(2, 2)
        hp.locator(".carta[data-cid]").first.hover(force=True); hp.wait_for_timeout(450)
        return hp.evaluate("(()=>{const p=document.querySelector('.c-pop');return p&&!p.hidden?{t:p.innerText,l:p.querySelectorAll('tbody tr').length,m:p.querySelectorAll('.c-mes').length}:null})()")
    hp.goto(U + "album.html"); hp.wait_for_timeout(500)
    ids = hp.evaluate("Object.keys(AGENTES_DADOS.agentes)"); ref = "465" if "465" in ids else ids[0]
    mm = hp.evaluate("AGENTES_DADOS.agentes['%s'].meses.map(m=>m.mes)" % ref); ruim = []
    for m in mm:
        r = pop_de("agente.html?id=%s&mes=%s" % (ref, m.replace("/", "%2F")))
        if not r or m not in r["t"] or r["l"] < 3: ruim.append(m)
    checar("detalhamento: abre em todos os meses do agente de referência (não só no mais recente)", not ruim, str(ruim))
    ra = pop_de("agente.html?id=%s&mes=Melhor%%20do%%20ano" % ref); n_m = len(mm)
    checar("detalhamento: «Melhor do ano» lista cada mês (nota e posição), a média e os critérios de cada mês", ra and ra["m"] == n_m and "Melhor do ano" in ra["t"] and "Média de %d meses" % n_m in ra["t"] and "Sem meses anteriores" not in ra["t"], str(ra and (ra["m"], ra["t"][:200])))
    hp.locator(".c-mes summary").nth(1).click(); hp.wait_for_timeout(200)
    checar("detalhamento: abrir um mês do ano mostra os critérios daquele mês (pontos iniciais + critérios)", hp.evaluate("(()=>{const d=document.querySelectorAll('.c-mes')[1];return d.open&&d.querySelectorAll('tbody tr').length>=2&&/Pontos iniciais/.test(d.innerText)})()"))
    ruim = []
    for k in ids[:12]:
        r = pop_de("agente.html?id=%s" % k)
        if not r or r["l"] < 2: ruim.append(k)
        r = pop_de("agente.html?id=%s&mes=Melhor%%20do%%20ano" % k)
        if r is None and hp.evaluate("!document.querySelector('.carta[data-cid]')"): continue
        if not r or not r["m"]: ruim.append(k + ":ano")
    checar("detalhamento: funciona para outros agentes (mês atual e do ano)", not ruim, str(ruim))
    sd = hp.evaluate("""()=>{const c=document.createElement('div');c.innerHTML=Carta.html({nome:'Sem Detalhe',equipe:'Equipe 9'},[{mes:'Outubro/2026',pontos:80,pos:5,total:9,trab:10,esp:12,turnos_sem:0,ev:[],cls:'x'}],'999');document.body.appendChild(c);
      const k=c.querySelector('.carta[data-cid]');k.dispatchEvent(new MouseEvent('mouseover',{bubbles:true}));const p=document.querySelector('.c-pop');return p&&!p.hidden?p.innerText:null}""")
    checar("detalhamento: cartinha sem dados detalhados mostra aviso, sem quebrar", sd is not None and "indisponível" in sd, str(sd))
    hp.goto(U + "album.html?mes=Outubro%2F2026"); hp.wait_for_selector(".slot .carta[data-cid]", timeout=8000); hp.wait_for_timeout(700)
    ab = False
    for _t in range(4):   # o cartão tem animação de entrada (3D/escala): o 1º hover pode cair antes dela assentar
        hp.mouse.move(2, 2); hp.wait_for_timeout(250); hp.locator(".slot .carta[data-cid]").nth(6).hover(force=True); hp.wait_for_timeout(500)
        ab = hp.evaluate("(()=>{const p=document.querySelector('.c-pop');return p&&!p.hidden&&p.innerText.includes('Outubro/2026')})()")
        if ab: break
    hp.select_option("#fMes", index=0); hp.wait_for_timeout(900); hp.mouse.move(3, 3); hp.wait_for_timeout(500)
    fe = hp.evaluate("(()=>{const p=document.querySelector('.c-pop');return !p||p.hidden||!p.innerText.includes('Outubro/2026')})()")
    checar("detalhamento: no álbum abre em mês antigo e, ao trocar de mês, o detalhe antigo não fica na tela", ab and fe, f"{ab} {fe}")
    checar("detalhamento: sem erros de script", not ehp, str(ehp)); hp.context.close()
    # medidas do cartão compatíveis com a nota: nenhuma a mais de 20 pontos da nota (um 100 não pode ter medida 50)
    hp = nav.new_context(viewport={"width": 1400, "height": 900}).new_page(); hp.goto(U + "agente.html?id=" + ref); hp.wait_for_function("window.Carta && window.AGENTES_DADOS", timeout=8000)
    me = hp.evaluate("""()=>{let ruim=[],n=0,maxEvo100=0,min100=99;for(const [k,a] of Object.entries(AGENTES_DADOS.agentes)){const ms=a.meses.filter(m=>m.pontos!=null);
      for(let i=0;i<ms.length;i++){const m=Carta.medidas(ms.slice(0,i+1),k),nr=Math.min(99,Math.round(ms[i].pontos));n++;
        for(const [nm,v] of m.st){if(v<0||v>99||v<nr-20||v>nr+20)ruim.push([k,ms[i].mes,nm,v,nr]);if(Math.round(ms[i].pontos)>=100){min100=Math.min(min100,v)}}}}
      const an=Carta.anual(Object.entries(AGENTES_DADOS.agentes).map(([k,x])=>({k,a:x})),2);for(const l of an){const m=Carta.medidas(l.ms,l.x.k),nr=Math.min(99,Math.round(l.u.pontos));for(const [nm,v] of m.st)if(v<nr-20||v>nr+20)ruim.push([l.x.k,'ano',nm,v,nr])}
      return {n:n,ruim:ruim.slice(0,5),qtd:ruim.length,min100:min100}}""")
    checar("medidas: em todos os agentes e meses (e no «Melhor do ano») ficam a até 20 pontos da nota", me["qtd"] == 0 and me["n"] > 50, str(me))
    checar("medidas: quem tirou 100 não tem nenhuma medida abaixo de 79", me["min100"] >= 79, str(me["min100"])); hp.context.close()
    # resumo do mês (A4): pódio, números, top 5, equipes, quem tirou 100; cabe numa folha ao imprimir
    rp = nav.new_context(viewport={"width": 1280, "height": 900}).new_page(); erp = []; rp.on("pageerror", lambda x: erp.append(str(x)))
    rp.goto(U + "resumo.html"); rp.wait_for_selector(".pcol", timeout=8000)
    rs = rp.evaluate("""()=>({pod:document.querySelectorAll('.pcol').length,top:document.querySelectorAll('.duas table')[0].querySelectorAll('tbody tr').length,chips:document.querySelectorAll('.chip').length,cem:document.querySelectorAll('.cem li').length,
      n100:parseInt(document.querySelectorAll('.chip b')[1].textContent),mes:document.querySelector('h1').textContent})""")
    checar("resumo: pódio com 3, top 5 com 5 linhas, 4 números e a lista de quem tirou 100 bate com o contador", rs["pod"] == 3 and rs["top"] == 5 and rs["chips"] == 4 and rs["cem"] == rs["n100"] and "Resumo do mês" in rs["mes"], str(rs))
    rp.emulate_media(media="print"); rp.wait_for_timeout(200)
    ov = rp.evaluate("()=>{const f=document.getElementById('folha');return [f.scrollHeight,f.clientHeight,Math.round(f.getBoundingClientRect().width)]}")
    checar("resumo: ao imprimir a folha é A4 e o conteúdo cabe sem cortar", ov[0] <= ov[1] + 1 and 780 <= ov[2] <= 800, str(ov))
    rp.emulate_media(media="screen"); rp.select_option("#fMes", index=1); rp.wait_for_timeout(300)
    checar("resumo: trocar o mês refaz a folha sem erro", "Resumo do mês" in rp.inner_text("h1") and not erp, str(erp)); rp.context.close()
    # som: renderiza cada som sem tocar e confere que tem volume, não estoura e tem «sala» (cauda de reverberação)
    sm = dp.evaluate("""async()=>{const o={};for(const n of ['bronze','prata','ouro','fanfarra','suspense','trovao']){const b=await Som.renderizar(n,2700,7);const L=b.getChannelData(0);let pk=0,fim=L.length-1;for(let i=0;i<L.length;i++)pk=Math.max(pk,Math.abs(L[i]));while(fim>0&&Math.abs(L[fim])<0.002)fim--;o[n]=[+pk.toFixed(2),+(fim/44100).toFixed(2)]}return o}""")
    checar("som: todos os sons têm volume e não estouram (pico entre 0,2 e 0,98)", all(0.2 <= v[0] <= 0.98 for v in sm.values()), str(sm))
    checar("som: o ouro e a fanfarra têm cauda de sala (mais de 3 s)", sm["ouro"][1] > 3 and sm["fanfarra"][1] > 4.5, str(sm))
    de.close()
    # layout do pacote: texto/banner/carta nunca passam por cima dos controles e cabem na cena, em várias resoluções
    # (computador do serviço costuma ter «reduzir movimento» ligado: aí as cartas perdiam a escala e ficavam gigantes)
    for (w, h) in [(1920, 1080), (1366, 768), (1024, 700), (390, 780)]:
        cl = nav.new_context(reduced_motion="reduce", viewport={"width": w, "height": h}); lp = cl.new_page(); elp = []; lp.on("pageerror", lambda x: elp.append(str(x)))
        lp.goto(U + "projecao.html#pacote"); lp.wait_for_timeout(600)
        lp.keyboard.press("m"); lp.wait_for_timeout(200)   # patch feira: pacote liga animações sozinho; «M» volta ao reduzido
        for _ in range(10):
            lp.keyboard.press("Enter"); lp.wait_for_timeout(350)
            if lp.evaluate("(document.querySelector('.pk-rank')||{}).textContent") == "1º": break
        lp.wait_for_timeout(300)
        est = lp.evaluate("""()=>{const q=s=>document.querySelector(s),r=e=>e&&e.getBoundingClientRect(),cab=r(q('.pk-cabeca')),cena=r(q('.pk-cena')),o=[];
          for(const s of ['.pk-grande','.pk-info','.pk-faixa','.pk-video']){const e=r(q(s));if(e&&(e.top<cab.bottom-1||e.bottom>cena.bottom+1||e.left<cena.left-1||e.right>cena.right+1))o.push(s)}
          const g=r(q('.pk-grande .carta')),m=r(q('.pk-slot .carta'));const e=parseFloat(getComputedStyle(q('.pk-grande')).getPropertyValue('--e')),f=parseFloat(getComputedStyle(q('.pk-fileira')).getPropertyValue('--e'));if(Math.abs(g.width-272*e)>272*e*0.08||Math.abs(m.width-272*f)>272*f*0.15)o.push('escala:'+Math.round(g.width)+'/'+Math.round(m.width));return o}""")
        checar(f"pacote: no 1º lugar nada passa por cima dos controles nem sai da cena ({w}x{h})", not est and not elp, f"{est} {elp}"); cl.close()
    # animações (patch feira): no pacote elas nascem LIGADAS mesmo com «reduzir movimento» no sistema (PCs de repartição); a tecla M desliga e a escolha fica guardada
    ca = nav.new_context(reduced_motion="reduce", viewport={"width": 1280, "height": 800}); ap = ca.new_page(); eap = []; ap.on("pageerror", lambda x: eap.append(str(x)))
    ap.goto(U + "projecao.html#pacote"); ap.wait_for_timeout(600)
    checar("animações: no pacote nascem ligadas, sem aviso, mesmo com «reduzir movimento»", not ap.locator(".pk-aviso").is_visible() and "ligadas" in ap.inner_text(".pk-barra [data-b=anim]") and ap.evaluate("document.querySelector('.pk-palco').classList.contains('mov')"))
    ap.reload(); ap.wait_for_timeout(700)
    checar("animações: depois de recarregar continuam ligadas", "ligadas" in ap.inner_text(".pk-barra [data-b=anim]") and not ap.locator(".pk-aviso").is_visible())
    ap.keyboard.press("Enter"); ap.wait_for_timeout(500)
    checar("animações: ligadas, o pacote realmente anima (não pula direto)", ap.evaluate("getComputedStyle(document.querySelector('.pk-pacote')).display") != "none" and ap.evaluate("document.getAnimations().length") > 0, str(ap.evaluate("document.getAnimations().length")))
    ap.keyboard.press("m"); ap.wait_for_timeout(200)
    checar("animações: a tecla M desliga de novo", "desligadas" in ap.inner_text(".pk-barra [data-b=anim]") and not ap.evaluate("document.querySelector('.pk-palco').classList.contains('mov')"))
    checar("animações: sem erros de script", not eap, str(eap)); ca.close()
    vd = ctx.new_page(); evd = []; vd.on("pageerror", lambda x: evd.append(str(x)))
    vd.goto(U + "album.html"); vd.wait_for_timeout(1500)
    checar("álbum: cada cartinha tem o botão «Vídeo»", vd.locator("button[data-acao=video]").count() >= 3)
    if vd.evaluate("CartaVideo.suportado()"):
        import base64, subprocess, tempfile, os
        r = vd.evaluate("""async()=>{const A=Object.values(AGENTES_DADOS.agentes)[0];const ms=A.meses.slice(-1);const bl=await CartaVideo.gerar(A,ms,{lugar:1});
          const b=new Uint8Array(await bl.arrayBuffer());let s='';for(let i=0;i<b.length;i+=32768)s+=String.fromCharCode.apply(null,b.subarray(i,i+32768));return {tipo:bl.type,tam:bl.size,b64:btoa(s)}}""")
        checar("vídeo: gerado como MP4/WebM de verdade", r["tipo"].startswith("video/") and r["tam"] > 20000, f'{r["tipo"]} {r["tam"]}')
        arq = os.path.join(tempfile.mkdtemp(), "v." + ("mp4" if "mp4" in r["tipo"] else "webm")); open(arq, "wb").write(base64.b64decode(r["b64"]))
        try:
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", arq], capture_output=True, text=True, timeout=30).stdout.strip() or 0)
            checar("vídeo: dura cerca de 5 segundos", 4.4 <= dur <= 5.8, str(dur))
            trilhas = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", arq], capture_output=True, text=True, timeout=30).stdout.split()
            checar("vídeo: tem imagem e trilha de áudio (trovão e fanfarra)", "video" in trilhas and "audio" in trilhas, str(trilhas))
        except FileNotFoundError: pass
        # vídeo do top 5 inteiro (≈15 s)
        r5 = vd.evaluate("""async()=>{const A=Object.values(AGENTES_DADOS.agentes).slice(0,5);const lista=A.map((a,i)=>({a:a,ms:a.meses.slice(-1),lugar:i+1,id:a.k}));const bl=await CartaVideo.gerarTop(lista,{});
          const b=new Uint8Array(await bl.arrayBuffer());let s='';for(let i=0;i<b.length;i+=32768)s+=String.fromCharCode.apply(null,b.subarray(i,i+32768));return {tipo:bl.type,tam:bl.size,b64:btoa(s)}}""")
        arq5 = os.path.join(tempfile.mkdtemp(), "t5." + ("mp4" if "mp4" in r5["tipo"] else "webm")); open(arq5, "wb").write(base64.b64decode(r5["b64"]))
        try:
            dur5 = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", arq5], capture_output=True, text=True, timeout=30).stdout.strip() or 0)
            tr5 = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", arq5], capture_output=True, text=True, timeout=30).stdout.split()
            checar("vídeo do top 5: dura cerca de 15 segundos, com imagem e áudio", 14 <= dur5 <= 16.5 and "video" in tr5 and "audio" in tr5, f"{dur5} {tr5}")
        except FileNotFoundError: pass
    checar("vídeo: sem erros de script", not evd, str(evd)); vd.close()

    # ---- «Melhor do ano»: o detalhe abre o MESMO ranking anual (antes caía no mês mais recente e o agente mudava de posição)
    an = ctx.new_page(); ean = []; an.on("pageerror", lambda x: ean.append(str(x)))
    an.goto(U + "album.html?mes=Melhor%20do%20ano"); an.wait_for_timeout(1800)
    lugar = an.evaluate("document.querySelector('#podio .slot.p1 .n').textContent.trim()")
    href = an.evaluate("document.querySelector('#podio .slot.p1').getAttribute('href')")
    checar("melhor do ano: o link da cartinha leva o mês «Melhor do ano»", "mes=Melhor%20do%20ano" in href, href)
    an.click("#podio .slot.p1"); an.wait_for_timeout(1800)
    pos = an.evaluate("[...document.querySelectorAll('.kpi')].map(k=>k.innerText.replace(/\\n/g,' ')).find(t=>/POSIÇÃO NO ANO/i.test(t))||''")
    checar("melhor do ano: página do agente mostra a mesma posição do álbum", pos and pos.upper().startswith("POSIÇÃO NO ANO " + lugar.upper()) if False else bool(pos) and (" " + lugar + " de ") in pos, f"{lugar} / {pos}")
    checar("melhor do ano: explica a média dos meses e lista cada mês", an.evaluate("!!document.querySelector('#detalhamento') && /média das notas/i.test(document.querySelector('#detalhamento').innerText) && document.querySelectorAll('#detalhamento tbody tr').length >= 2"))
    checar("melhor do ano: sem erros de script", not ean, str(ean)); an.close()

    # ---- agente.html: «Por que esta nota?» com a conta inteira e os turnos descontados
    ag = ctx.new_page(); eg = []; ag.on("pageerror", lambda x: eg.append(str(x)))
    ag.goto(U + "agente.html"); ag.wait_for_timeout(500)
    alvo_ag = ag.evaluate("""()=>{for(const [k,a] of Object.entries(AGENTES_DADOS.agentes)){const m=a.meses.slice().pop();if(m&&m.ev&&m.ev.sem&&m.ev.sem.length&&m.detalhe)return {k, dia:m.ev.sem[0][0], n:m.ev.sem.length}}return null}""")
    checar("dados do agente trazem os turnos descontados (ev.sem)", alvo_ag is not None, "nenhum agente com turno sem lançamento no último mês")
    ag.goto(U + "agente.html?id=" + (alvo_ag["k"] if alvo_ag else "0")); ag.wait_for_timeout(1500)
    det = ag.evaluate("""(DIA)=>{const d=document.querySelector('#detalhamento');if(!d)return null;const t=d.innerText;
      const linhas=[...d.querySelectorAll('table.porque tbody tr')].length;
      return {linhas, turnos:/Turnos descontados \\(\\d+ em \\d+ dia/.test(t), dias:t.includes(DIA), final:!!d.querySelector('tr.final'), antes:d.compareDocumentPosition(document.querySelector('#gMes'))&Node.DOCUMENT_POSITION_FOLLOWING?true:false}}""", alvo_ag["dia"] if alvo_ag else "")
    checar("agente: «Por que esta nota?» lista todos os critérios (não só 3)", det and det["linhas"] >= 6, str(det))
    checar("agente: mostra os dias e turnos descontados", det and det["turnos"] and det["dias"], str(det))
    checar("agente: detalhamento vem antes dos gráficos e tem nota final", det and det["final"] and det["antes"], str(det))
    ag.set_viewport_size({"width": 360, "height": 800}); ag.wait_for_timeout(300)
    checar("agente: sem rolagem lateral no celular com o detalhamento", not ag.evaluate("document.documentElement.scrollWidth>innerWidth"))
    checar("agente: sem erros de script", not eg, str(eg)); ag.close()

    # ---- páginas estáticas no claro e no escuro
    for f in ("agente.html?nome=Gilmar%20Bitencourt%20Luiz", "validar.html", "contestacao.html", "album.html"):
        e = []; q = ctx.new_page(); q.on("pageerror", lambda x: e.append(str(x)))
        q.evaluate("1"); q.goto(U + f); q.wait_for_timeout(700)
        q.evaluate("localStorage.removeItem('sentinelaTema')"); q.reload(); q.wait_for_timeout(500)
        # fundo pode estar no <body> ou, se ele é transparente, no <html>
        fundo_js = "(()=>{const c=getComputedStyle(document.body).backgroundColor;return c==='rgba(0, 0, 0, 0)'?getComputedStyle(document.documentElement).backgroundColor:c})()"
        b1 = q.evaluate(fundo_js)
        q.click("[data-tema-btn]"); q.wait_for_timeout(300)
        b2 = q.evaluate(fundo_js)
        q.evaluate("localStorage.removeItem('sentinelaTema')")
        if f.startswith("album.html"):   # Hall da Glória: nasce escura (data-tema-padrao) e o botão leva ao claro
            checar("album.html: escuro por padrão e claro no botão", b1 != b2 and b1 in ("rgb(18, 12, 8)", "rgb(12, 8, 6)") and b2 not in ("rgb(18, 12, 8)", "rgb(12, 8, 6)"), f"{b1} {b2}")
        else:
            checar(f"{f.split('?')[0]}: claro por padrão e escuro no botão", b1 != b2 and b1 in ("rgb(238, 242, 248)", "rgb(237, 241, 247)"), f"{b1} {b2}")
        sobra = q.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
        checar(f"{f.split('?')[0]}: sem erro de script", not e, str(e))
        q.close()
    checar("página inicial sem erros de script", not erros, str(erros))
    # ---- exportar planilha (.xlsx real): botão ao lado do Imprimir, uma aba por tabela, números como número, respeita filtro
    import zipfile, xml.etree.ElementTree as ET
    NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    def ler_xlsx(caminho):   # → [(nome_aba, [[(tipo, valor)...]...])]: valida o zip e o XML de cada parte
        z = zipfile.ZipFile(caminho); assert z.testzip() is None
        nomes = [sh.get("name") for sh in ET.fromstring(z.read("xl/workbook.xml")).iter("{%s}sheet" % NS["m"])]
        out = []
        for i, nome in enumerate(nomes):
            linhas = []
            for r in ET.fromstring(z.read(f"xl/worksheets/sheet{i+1}.xml")).iter("{%s}row" % NS["m"]):
                linhas.append([("s", "".join(t.text or "" for t in c.iter("{%s}t" % NS["m"]))) if c.get("t") == "inlineStr" else ("n", float(c.find("m:v", NS).text)) for c in r.findall("m:c", NS)])
            out.append((nome, linhas))
        return out
    cx = nav.new_context(viewport={"width": 1400, "height": 900}, accept_downloads=True); px = cx.new_page(); ex = []; px.on("pageerror", lambda e: ex.append(str(e)))
    px.goto(U + "index.html"); px.wait_for_timeout(1200)
    nx, npr = px.evaluate("[document.querySelectorAll('.xls-btn').length, document.querySelectorAll('.table-section .print-btn:not(.xls-btn)').length]")
    checar("planilha: todo Imprimir de tabela tem o seu «Exportar planilha» ao lado", nx >= 8 and nx == px.evaluate("document.querySelectorAll('.print-btn + .xls-btn').length") and nx <= npr, f"{nx} xls / {npr} imprimir")
    with px.expect_download() as dl: px.evaluate("document.querySelector('#agentes .xls-btn').click()")
    arq = os.path.join(trab, "t.xlsx"); dl.value.save_as(arq)
    abas = ler_xlsx(arq); linhas = abas[0][1]
    nlinhas_tab = px.evaluate("[...document.querySelector('#agentes .xls-btn').closest('.table-section').querySelector('table').tBodies[0].rows].filter(r => getComputedStyle(r).display !== 'none').length")
    checar("planilha: .xlsx válido (zip + XML), nome com título e data, 1 cabeçalho + 1 linha por agente", dl.value.suggested_filename.startswith("Resumo_Completo_por_Agente_") and dl.value.suggested_filename.endswith(".xlsx") and len(linhas) == nlinhas_tab + 1, f"{dl.value.suggested_filename} {len(linhas)} x {nlinhas_tab}")
    checar("planilha: números saem como número e texto como texto", {"n", "s"} <= {t for t, _ in linhas[1]} and all(t == "s" for t, _ in linhas[0]), str(linhas[1][:6]))
    sel = px.evaluate("(() => { const f = document.querySelector('#agentes .xls-btn').closest('.table-section').querySelector('.filters select'); return f ? (f.id || 'x') : '' })()")
    if sel:   # filtro de equipe da própria seção (ou o genérico): a planilha leva só o que está visível
        px.evaluate("(() => { const f = document.querySelector('#agentes .xls-btn').closest('.table-section').querySelector('.filters select'); f.selectedIndex = 1; f.dispatchEvent(new Event('change', {bubbles: true})); })()"); px.wait_for_timeout(400)
        vis = px.evaluate("[...document.querySelector('#agentes .xls-btn').closest('.table-section').querySelector('table').tBodies[0].rows].filter(r => getComputedStyle(r).display !== 'none').length")
        with px.expect_download() as d2: px.evaluate("document.querySelector('#agentes .xls-btn').click()")
        d2.value.save_as(arq); n2 = len(ler_xlsx(arq)[0][1])
        checar("planilha: com filtro aplicado, só as linhas visíveis são exportadas", n2 == vis + 1 and vis < nlinhas_tab, f"{n2} x {vis} de {nlinhas_tab}")
    # Análise por Área: planilha com resumo (quantos agentes trabalharam em cada área) + agentes por área, respeitando o filtro de área
    with px.expect_download() as da: px.evaluate("document.getElementById('areasExportar').click()")
    da.value.save_as(arq); abas = ler_xlsx(arq)
    n_areas = px.evaluate("document.querySelectorAll('#listaAreas .area-item').length"); r0 = abas[0][1]
    soma = sum(int(r[1][1]) for r in r0[1:]); n_det = len(abas[1][1]) - 1
    checar("planilha por área: aba «Resumo por Área» (1 linha por área, com «Agentes que trabalharam») + aba «Agentes por Área»", len(abas) == 2 and len(r0) == n_areas + 1 and [v for _, v in r0[0][:2]] == ["Área", "Agentes que trabalharam"] and soma == n_det, f"{len(r0)-1}/{n_areas} áreas; soma {soma} x {n_det}")
    px.evaluate("(() => { const f = document.getElementById('filterAreaArea'); f.selectedIndex = 2; f.dispatchEvent(new Event('change', {bubbles: true})); })()"); px.wait_for_timeout(300)
    with px.expect_download() as db_: px.evaluate("document.getElementById('areasExportar').click()")
    db_.value.save_as(arq); n_f = len(ler_xlsx(arq)[0][1]) - 1
    checar("planilha por área: com o filtro de área só a área escolhida sai", n_f == 1, str(n_f))
    # relatório do mês: uma planilha, uma aba por tabela, sem as linhas por semana (só a visão consolidada)
    with px.expect_download() as dm: px.evaluate("baixarRelatorioMes()")
    dm.value.save_as(arq); abas = ler_xlsx(arq); nomes = [n for n, _ in abas]
    ntab = px.evaluate("[...document.querySelectorAll('.table-section')].filter(s => !s.querySelector('#listaAreas')).reduce((t, s) => t + [...s.querySelectorAll('table')].filter(x => !x.closest('.area-item')).length, 0)")
    resumo_completo = dict(abas).get("Resumo Completo por Agente", [])
    checar("relatório do mês: UMA planilha com uma aba por tabela (+2 de áreas) e o Resumo Completo consolidado", dm.value.suggested_filename.startswith("Relatorio_do_mes_") and len(abas) >= ntab - 3 and "Resumo por Área" in nomes and "Agentes por Área" in nomes and len(resumo_completo) == nlinhas_tab + 1, f"{len(abas)} abas, {ntab} tabelas, {len(resumo_completo)} linhas")
    # linhas pesadas (ausências; agentes por semana) saem do HTML e entram sob demanda: aba, filtro de semana e exportação precisam delas
    pl = cx.new_page(); pl.goto(U + "index.html"); pl.wait_for_timeout(1000)
    n0 = pl.evaluate("document.querySelectorAll('#tableAusencias tbody tr').length")
    pl.evaluate("goToSection('ausencias')"); pl.wait_for_timeout(1200)
    n1 = pl.evaluate("document.querySelectorAll('#tableAusencias tbody tr').length")
    checar("ausências: linhas só entram ao abrir a aba (sob demanda)", n0 == 0 and n1 > 100, f"{n0} -> {n1}")
    pl.evaluate("goToSection('agentes')"); sem = pl.evaluate("(() => { const f = document.getElementById('filterSemana'); return f && f.options.length > 1 ? f.options[1].value : null })()")
    if sem:
        pl.select_option("#filterSemana", sem); pl.wait_for_timeout(1200)
        vis = pl.evaluate("[...document.querySelectorAll('#tableAgentes tbody tr')].filter(t => t.style.display !== 'none').length")
        checar("agentes: escolher uma semana carrega e mostra as linhas dela", vis > 0, str(vis))
    pl.close()
    # ---- quadro «O que pede atenção» (home) e tabelas como cartões no celular
    # (a página de teste é gerada de uma planilha de mês, não da home: o quadro só nasce na home real, então confere o index.html do repositório)
    real = open(os.path.join(RAIZ, "index.html"), encoding="utf-8").read(); qa = real.split('id="quadroAtencao"')[1].split("</details>")[0] if 'id="quadroAtencao"' in real else ""
    checar("home: quadro «O que pede atenção» com 3 colunas (quedas, áreas sem cobertura, pendentes)", qa.count('class="at-col"') == 3 and "caíram de nível" in qa and "Áreas sem cobertura" in qa and "Detecções pendentes" in qa and 'class="at-item"' in qa, qa[:120])
    checar("páginas de mês arquivado não mostram o quadro", 'id="quadroAtencao"' not in idx)
    pm = cx.new_page(); pm.set_viewport_size({"width": 390, "height": 800}); em = []; pm.on("pageerror", lambda e: em.append(str(e)))
    pm.goto(U + "index.html"); pm.wait_for_timeout(1200)
    mob = pm.evaluate("(() => { const t = document.getElementById('tableAgentes'); const td = t.tBodies[0].rows[0].cells[2]; const cs = getComputedStyle(td); return {cartao: t.classList.contains('tb-cartao'), rotulo: td.getAttribute('data-label'), disp: cs.display, thead: getComputedStyle(t.tHead).display, larg: document.documentElement.scrollWidth} })()")
    checar("celular: tabela larga vira cartão por linha (rótulo por célula, sem cabeçalho solto, sem rolagem lateral)", mob["cartao"] and mob["rotulo"] and mob["disp"] == "flex" and mob["thead"] == "none" and mob["larg"] <= 392, str(mob))
    pm.set_viewport_size({"width": 1280, "height": 800}); pm.wait_for_timeout(200)
    checar("computador: a mesma tabela continua tabela", pm.evaluate("getComputedStyle(document.getElementById('tableAgentes').tBodies[0].rows[0].cells[2]).display") == "table-cell" and not em, str(em))
    # ---- menu agrupado: lateral no computador, gaveta no celular, nenhuma aba perdida
    gr = pm.evaluate("[...document.querySelectorAll('#menuLateral .menu-grupo')].map(g => [(g.querySelector('.menu-titulo')||{}).textContent, [...g.querySelectorAll('.nav-tab')].map(b => b.dataset.section)])")
    secoes = pm.evaluate("[...document.querySelectorAll('.section')].map(x => x.id)")
    nav_ids = [i for _, l in gr for i in l]
    checar("menu: 4 grupos (+ Coordenação) e TODA seção da página tem a sua aba", [t for t, _ in gr][:4] == ["Monitoramento", "Controle", "Análises", "Especiais"] and sorted(nav_ids) == sorted(secoes), f"{gr} x {secoes}")
    links = pm.evaluate("[...document.querySelectorAll('#menuLateral .menu-link')].map(a => a.textContent.trim() + '|' + a.getAttribute('href'))")
    checar("menu: atalhos para as páginas especiais e UM só para a coordenação (Lançamentos)", len(links) == 5 and any(l.startswith("Lançamentos") and "validar.html" in l for l in links) and not any("editor" in l for l in links), str(links))
    pm.set_viewport_size({"width": 390, "height": 800}); pm.reload(); pm.wait_for_timeout(1200)   # recarrega: os gráficos (Chart.js) guardam a largura antiga e alargariam a página só nesta troca de tamanho em plena tela
    checar("celular: menu começa fechado (fora da tela e fora do Tab), botão «Menu» mostra a seção atual", not pm.is_visible("#menuLateral") and pm.is_visible("#menuToggle") and pm.inner_text("#menuAtual") == "Visão Geral")
    pm.click("#menuToggle"); pm.wait_for_timeout(350)
    checar("celular: gaveta abre, aria-expanded=true e o foco vai para a seção ativa", pm.is_visible("#menuLateral") and pm.get_attribute("#menuToggle", "aria-expanded") == "true" and pm.evaluate("document.activeElement.classList.contains('active')"))
    pm.keyboard.press("Escape"); pm.wait_for_timeout(350)
    checar("celular: Esc fecha a gaveta e devolve o foco ao botão", not pm.is_visible("#menuLateral") and pm.evaluate("document.activeElement.id") == "menuToggle")
    pm.click("#menuToggle"); pm.wait_for_timeout(350); pm.mouse.click(375, 400); pm.wait_for_timeout(350)
    checar("celular: clicar fora (fundo) fecha a gaveta", not pm.is_visible("#menuLateral"))
    ok_todas = True; ruins = []
    for sid in secoes:
        pm.click("#menuToggle"); pm.wait_for_timeout(250); pm.click(f"#menuLateral .nav-tab[data-section='{sid}']"); pm.wait_for_timeout(450)
        try: pm.wait_for_selector("#menuLateral", state="hidden", timeout=4000)   # «alertas» carrega um script grande e segura a animação
        except Exception: pass
        est = (pm.evaluate(f"document.getElementById('{sid}').classList.contains('active')"), pm.is_visible("#menuLateral"), pm.evaluate("document.documentElement.scrollWidth"))
        if not (est[0] and not est[1] and est[2] <= 392): ok_todas = False; ruins.append((sid, est))
    checar("celular: cada item abre a sua seção, fecha a gaveta e nada passa da largura da tela", ok_todas, str(ruins))
    pm.click("#menuToggle"); pm.wait_for_timeout(300)
    baixos = pm.evaluate("[...document.querySelectorAll('#menuLateral .nav-tab, #menuLateral .menu-link')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 40).length")
    checar("celular: alvos de toque do menu têm ao menos 40 px de altura", baixos == 0, str(baixos))
    pm.keyboard.press("Escape")
    pm.set_viewport_size({"width": 1366, "height": 800}); pm.wait_for_timeout(250)
    checar("computador: menu lateral sempre visível, sem botão «Menu»", pm.is_visible("#menuLateral") and not pm.is_visible("#menuToggle") and not em, str(em))
    pm.close()
    pr = cx.new_page(); pr.goto(U + "resumo.html"); pr.wait_for_timeout(1500)
    checar("resumo.html: botão «Exportar planilha» baixa um .xlsx com abas", pr.evaluate("typeof exportarPlanilha") == "function" and pr.evaluate("!!document.getElementById('bXls')"))
    checar("planilha: sem erros de script", not ex, str(ex))
    cx.close()
    nav.close()

print("\n" + ("TUDO CERTO" if not FALHAS else f"{len(FALHAS)} FALHA(S): {FALHAS}"))
sys.exit(1 if FALHAS else 0)
