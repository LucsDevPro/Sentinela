#!/usr/bin/env python3
"""Sincroniza o seu clone com o GitHub quando o robô também commitou (o conflito de sempre).

  python3 scripts/sincronizar.py            # pull --rebase, resolve arquivos gerados, regera páginas, faz push
  python3 scripts/sincronizar.py --sem-push # tudo menos o push
  python3 scripts/sincronizar.py --simular  # só mostra o que faria

O que faz, em ordem:
  1. Recusa começar com alterações não commitadas (nada é perdido): commite ou guarde antes.
  2. git pull --rebase. Se der conflito SÓ em arquivos gerados (index.html, historico/, partes/, assets/agentes_dados.js,
     data/Analise_Consolidada.xlsx, data/historico/*.xlsx, ...), fica com a versão do que já está no rebase
     (`checkout --ours`: no rebase, «ours» é o GitHub) e continua. Conflito em arquivo ESCRITO À MÃO: para e avisa.
  3. Regera as páginas (regerar_paginas.py + gerar_transparencia.py) e commita só se mudou algo.
  4. git push (token só por URL temporária, nunca no remote: use GITHUB_TOKEN no ambiente se o push pedir senha).
Não roda versionar_assets.py (isso é do workflow)."""
import argparse, fnmatch, os, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Mesma lista do CLAUDE.md («Nunca edite à mão»). Padrões no estilo git (fnmatch; «*» cruza pastas).
GERADOS = ["index.html", "acumulado.html", "transparencia.html", "historico/*", "partes/*", "assets/agentes_dados.js",
           "assets/simulador_pesos.js", "assets/como_calcula.js", "data/Analise_Consolidada.xlsx", "data/historico/*.xlsx",
           "data/semanas/*", "data/csv/*", "sw.js"]
MSG = "Regera páginas após sincronizar com o GitHub"


def e_gerado(caminho):
    return any(fnmatch.fnmatch(caminho.replace("\\", "/"), p) for p in GERADOS)


def git(*args, ok=(0,), **kw):
    p = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if p.returncode not in ok:
        sys.exit(f"❌ git {' '.join(args)}\n{p.stdout}{p.stderr}")
    return p


def conflitos():
    return [l for l in git("diff", "--name-only", "--diff-filter=U").stdout.splitlines() if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sem-push", action="store_true")
    ap.add_argument("--simular", action="store_true")
    a = ap.parse_args(argv)
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        sys.exit("❌ Há alterações não commitadas. Commite (ou `git stash`) e rode de novo.")
    if a.simular:
        print("Faria: git pull --rebase → resolver conflitos em gerados → regerar páginas → commit se mudou → push")
        return 0
    p = git("pull", "--rebase", ok=(0, 1), env={**os.environ, "GIT_EDITOR": "true"})
    voltas = 0
    while p.returncode != 0 and voltas < 200:   # cada volta resolve um commit do rebase
        voltas += 1
        c = conflitos()
        if not c:
            sys.exit(f"❌ pull --rebase falhou sem conflito:\n{p.stdout}{p.stderr}")
        mao = [f for f in c if not e_gerado(f)]
        if mao:
            sys.exit("❌ Conflito em arquivo escrito à mão — resolva você (git status), depois `git rebase --continue`:\n  " + "\n  ".join(mao))
        for f in c:
            git("checkout", "--ours", "--", f); git("add", "--", f)
        print(f"  conflito só em gerados ({len(c)}): ficou a versão do GitHub")
        p = git("rebase", "--continue", ok=(0, 1), env={**os.environ, "GIT_EDITOR": "true"})
    print("✅ rebase concluído" + (f" ({voltas} conflito(s) de gerados resolvidos)" if voltas else ""))
    for cmd in (["scripts/regerar_paginas.py"], ["scripts/gerar_transparencia.py"]):
        if not os.path.exists(os.path.join(RAIZ, cmd[0])):
            continue
        r = subprocess.run([sys.executable, os.path.join(RAIZ, cmd[0])], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            sys.exit(f"❌ {cmd[0]} falhou:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        git("add", "-A"); git("commit", "-m", MSG)
        print("✅ páginas regeneradas e commitadas")
    else:
        print("✅ páginas já estavam em dia")
    if a.sem_push:
        return 0
    git("push"); print("✅ push feito")
    return 0


if __name__ == "__main__":
    sys.exit(main())
