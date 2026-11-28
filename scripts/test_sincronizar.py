# -*- coding: utf-8 -*-
"""Testa scripts/sincronizar.py com repositórios de verdade (remoto bare + 2 clones em pasta temporária):
conflito só em arquivo gerado é resolvido sozinho; conflito em arquivo escrito à mão para; árvore suja é recusada."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sincronizar as S

falhas = []
def checar(nome, ok, extra=""):
    print(("[OK  ] " if ok else "[FALHA] ") + nome + ("" if ok else f"  -> {extra}"))
    if not ok: falhas.append(nome)

def g(d, *a):
    p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, (a, p.stdout, p.stderr)
    return p.stdout

def escrever(d, rel, txt):
    os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
    open(os.path.join(d, rel), "w", encoding="utf-8").write(txt)

checar("e_gerado reconhece os gerados", all(S.e_gerado(x) for x in ["index.html", "historico/semanas_327-330.html", "partes/a/b.html", "data/historico/x.xlsx", "assets/agentes_dados.js"]))
checar("e_gerado NÃO pega arquivo escrito à mão", not any(S.e_gerado(x) for x in ["scripts/bootstrap.js", "docs/DECISOES.md", "data/pesos_pontuacao.json", "assets/xls.js"]))

with tempfile.TemporaryDirectory() as t:
    bare, a, b = (os.path.join(t, n) for n in ("bare.git", "a", "b"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True)
    subprocess.run(["git", "clone", "-q", bare, a], check=True, capture_output=True)
    escrever(a, "index.html", "base\n"); escrever(a, "docs/nota.md", "base\n")
    g(a, "add", "-A"); g(a, "commit", "-qm", "base"); g(a, "branch", "-M", "main"); g(a, "push", "-q", "-u", "origin", "main")
    subprocess.run(["git", "clone", "-q", bare, b], check=True, capture_output=True)
    # o «robô» (clone b) muda o gerado e já publica
    escrever(b, "index.html", "do robô\n"); g(b, "commit", "-qam", "robô"); g(b, "push", "-q")
    # eu (clone a) mudo o mesmo gerado + um arquivo meu
    escrever(a, "index.html", "meu\n"); escrever(a, "scripts/x.py", "1\n"); g(a, "add", "-A"); g(a, "commit", "-qm", "meu")
    S.RAIZ = a
    try:
        rc = S.main(["--sem-push"])
    except SystemExit as e:
        rc = e.code
    checar("conflito só em gerado: termina bem e fica a versão do GitHub", rc == 0 and open(os.path.join(a, "index.html"), encoding="utf-8").read() == "do robô\n", str(rc))
    checar("o arquivo meu continua lá e o rebase acabou", os.path.exists(os.path.join(a, "scripts", "x.py")) and not os.path.exists(os.path.join(a, ".git", "rebase-merge")))
    g(a, "push", "-q")
    # conflito em arquivo escrito à mão: para sem destruir
    g(b, "pull", "-q", "--rebase"); escrever(b, "docs/nota.md", "robô\n"); g(b, "commit", "-qam", "r2"); g(b, "push", "-q")
    escrever(a, "docs/nota.md", "eu\n"); g(a, "commit", "-qam", "e2")
    try:
        S.main(["--sem-push"]); rc = 0
    except SystemExit as e:
        rc = e.code
    checar("conflito em arquivo à mão: para e avisa", isinstance(rc, str) and "escrito à mão" in rc and "docs/nota.md" in rc, str(rc))
    g(a, "rebase", "--abort")
    escrever(a, "docs/nota.md", "sujo\n")
    try:
        S.main(["--sem-push"]); rc = 0
    except SystemExit as e:
        rc = e.code
    checar("árvore suja é recusada", isinstance(rc, str) and "não commitadas" in rc, str(rc))

print("\n" + ("❌ " + str(len(falhas)) + " falha(s)" if falhas else "Todos os testes de sincronizar passaram."))
sys.exit(1 if falhas else 0)
