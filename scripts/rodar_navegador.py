#!/usr/bin/env python3
"""Roda as suítes de navegador (Chromium) EM PARALELO e resume o resultado.

Cada suíte já usa porta livre e pasta temporária próprias, então não colidem. Tempo total ≈ o da mais lenta
(em vez da soma). Em máquina fraca, use --jobs 1 ou 2: com a CPU disputada, testes de hover/animação oscilam.

  python3 scripts/rodar_navegador.py                  # só as suítes AFETADAS pelo que mudou (git: HEAD + novos); sem mudança de interface, nenhuma
  python3 scripts/rodar_navegador.py --tudo           # TODAS, em paralelo — rode antes de publicar (sincronizar/push) ou ao mexer em algo transversal
  python3 scripts/rodar_navegador.py --jobs 2         # no máximo 2 ao mesmo tempo
  python3 scripts/rodar_navegador.py cartinhas        # só as que casam com o filtro
  python3 scripts/rodar_navegador.py --rapido         # passa --rapido às suítes que aceitam (cartinhas)
  python3 scripts/rodar_navegador.py -v               # mostra a saída completa de cada suíte

Saída: uma linha por suíte (✅/❌, tempo, nº de checagens) e, nas que falharam, só as linhas FALHOU + o fim do log.
Se uma suíte falhar, ela é rodada UMA vez de novo sozinha (falha por disputa de CPU some; falha real repete).
Código de saída 0 só se todas passarem."""
import argparse, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
SUITES = [  # (nome, arquivo, aceita --rapido)
    ("visual", "test_visual_navegador.py", False),
    ("cartinhas", "test_cartinhas_navegador.py", True),
    ("sessao10", "test_sessao10_navegador.py", False),
    ("lancamentos", "test_lancamentos_navegador.py", False),
]


# Que arquivos mexem em qual suíte. Chave = suíte; valor = regex (caminho relativo, com "/").
# Mudança em interface (assets/, templates, css/js, *.html) que não casa com nada específico roda só "visual".
# Mudança só em dados/gerados/docs/testes de Python puro não pede navegador.
AFETA = {
    "cartinhas": r"^assets/(carta|agente)\.|^scripts/test_cartinhas_navegador|^assets/(video|som)",
    "sessao10": r"^assets/(album|carta|agente)\.|^album\.html|^sw\.js|^scripts/test_sessao10_navegador",
    "lancamentos": r"^assets/validar\.|^validar\.html|^scripts/(lancar_|test_lancamentos_navegador)",
    "visual": r"^scripts/(style\.css|bootstrap\.js|templates/|generate_dashboard|test_visual_navegador|coleta/)|^assets/tema\.js|^scripts/rodar_navegador",
}
GERADOS = r"^(index|acumulado|transparencia)\.html|^(historico|partes|data)/|^docs/|^assets/(agentes_dados|simulador_pesos|como_calcula)\.js"
INTERFACE = r"^assets/|^scripts/templates/|^scripts/[^/]+\.(js|css)$|^[^/]+\.html$"


def escolher_suites(arquivos, suites):
    """Suítes a rodar para a lista de arquivos alterados (puro; testado em test_rodar_navegador.py)."""
    nomes = set()
    for f in arquivos:
        f = f.replace("\\", "/")
        achou = False
        for nome, rx in AFETA.items():
            if re.search(rx, f):
                nomes.add(nome); achou = True
        if not achou and not re.search(GERADOS, f) and re.search(INTERFACE, f):
            nomes.add("visual")
    return [s for s in suites if s[0] in nomes]


def arquivos_alterados():
    """Arquivos mudados no working tree (vs HEAD) + novos; se não houver mudança, os do último commit."""
    raiz = os.path.dirname(AQUI)
    def g(*a):
        p = subprocess.run(["git", *a], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return [l for l in p.stdout.splitlines() if l.strip()]
    mud = set(g("diff", "--name-only", "HEAD")) | set(g("ls-files", "--others", "--exclude-standard"))
    return sorted(mud or g("diff", "--name-only", "HEAD~1", "HEAD"))


def rodar(suite, rapido, timeout=900):
    nome, arq, aceita = suite
    cmd = [sys.executable, os.path.join(AQUI, arq)] + (["--rapido"] if rapido and aceita else [])
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=os.path.dirname(AQUI), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return nome, p.returncode, p.stdout + p.stderr, time.time() - t0
    except subprocess.TimeoutExpired as e:
        return nome, 124, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "") + f"\nTEMPO ESGOTADO ({timeout}s)", time.time() - t0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filtro", nargs="?", default="")
    ap.add_argument("--jobs", type=int, default=len(SUITES))
    ap.add_argument("--tudo", action="store_true", help="roda todas as suítes (padrão: só as afetadas pelas mudanças)")
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    suites = [s for s in SUITES if a.filtro in s[0]]
    if not suites:
        sys.exit(f"Nenhuma suíte casa com '{a.filtro}'. Opções: {', '.join(s[0] for s in SUITES)}")
    if not a.tudo and not a.filtro:
        suites = escolher_suites(arquivos_alterados(), SUITES)
        if not suites:
            print("✅ nenhuma suíte de navegador afetada pelas mudanças (use --tudo para rodar todas)")
            return 0
        print("Afetadas: " + ", ".join(s[0] for s in suites) + "  (--tudo roda todas)")
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        res = list(ex.map(lambda s: rodar(s, a.rapido), suites))
    ruim = 0
    for (nome, cod, saida, seg), suite in zip(res, suites):
        repetida = ""
        if cod != 0:   # uma segunda chance, sozinha: separa falha real de disputa de CPU
            nome, cod, saida, seg2 = rodar(suite, a.rapido)
            seg += seg2; repetida = " (após repetir sozinha)"
        n_ok = len(re.findall(r"^\[OK", saida, re.M)); falhas = re.findall(r"^\[FALHOU\].*$", saida, re.M)
        print(f"{'✅' if cod == 0 else '❌'} {nome:10} {seg:5.0f}s  {n_ok} checagens ok{repetida}")
        if cod != 0:
            ruim += 1
            print("\n".join("   " + f for f in falhas) if falhas else "\n".join("   " + l for l in saida.strip().splitlines()[-15:]))
        if a.verbose:
            print(saida)
    print(f"{'✅ tudo passou' if not ruim else f'❌ {ruim} suíte(s) com falha'} em {time.time() - t0:.0f}s")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main())
