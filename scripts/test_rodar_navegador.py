# -*- coding: utf-8 -*-
"""Testes da escolha de suítes afetadas em scripts/rodar_navegador.py (função pura, sem navegador)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rodar_navegador as R

falhas = []


def checar(nome, ok, extra=""):
    print(("[OK  ] " if ok else "[FALHA] ") + nome + ("" if ok else f"  -> {extra}"))
    if not ok:
        falhas.append(nome)


def nomes(arqs):
    return [s[0] for s in R.escolher_suites(arqs, R.SUITES)]


checar("validar.js roda só lancamentos", nomes(["assets/validar.js"]) == ["lancamentos"], nomes(["assets/validar.js"]))
checar("carta.js roda cartinhas e sessao10", set(nomes(["assets/carta.js"])) == {"cartinhas", "sessao10"})
checar("album.css roda só sessao10", nomes(["assets/album.css"]) == ["sessao10"])
checar("template do painel roda visual", nomes(["scripts/templates/sections/custos.html"]) == ["visual"])
checar("css/js genérico da raiz roda visual", nomes(["scripts/style.css"]) == ["visual"])
checar("só dados, gerados e docs: nenhuma", nomes(["data/Analise_Consolidada.xlsx", "index.html", "docs/DECISOES.md", "assets/agentes_dados.js"]) == [])
checar("ordem das suítes preservada", nomes(["assets/validar.js", "scripts/style.css"]) == ["visual", "lancamentos"], nomes(["assets/validar.js", "scripts/style.css"]))
checar("página nova da raiz cai em visual", nomes(["pagina_nova.html"]) == ["visual"])

print("\n" + ("✅ tudo ok" if not falhas else f"❌ {len(falhas)} falha(s)"))
sys.exit(1 if falhas else 0)
