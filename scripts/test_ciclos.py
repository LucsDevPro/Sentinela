# -*- coding: utf-8 -*-
"""Testes da conferência de ciclos (validar_ciclos.py) e do resumo da coleta
no GitHub Actions. Sem rede. Uso: python3 scripts/test_ciclos.py"""
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validar_ciclos as V  # noqa: E402
import coletar_evisita as C  # noqa: E402
import datetime as _dt  # noqa: E402
C.HOJE_OVERRIDE = _dt.date(2027, 1, 1)  # hoje fixo nos testes

FALHAS = []


def check(cond, msg):
    print(("[OK  ] " if cond else "[FAIL] ") + msg)
    if not cond:
        FALHAS.append(msg)


erros, avisos = V.conferir(date(2026, 10, 26))
check(not erros and not avisos, "26/10/2026: Outubro e Novembro cadastrados — sem erro e sem aviso")
erros, avisos = V.conferir(date(2026, 11, 10))
check(not erros and not avisos, "10/11/2026: Dezembro (semanas 335-339, Tratamento 165 / PE 159) cadastrado — sem erro e sem aviso")
erros, avisos = V.conferir(date(2026, 11, 30))
check(not erros and not avisos, "30/11/2026: semana 335 já começou e tem ciclo — sem erro")
check(C.ciclo_tratamento_configurado(335) == 165 and C.ciclo_tratamento_configurado(339) == 165 and C.ciclo_para_semana(335) == 159 and C.ciclo_para_semana(339) == 159,
      "Dezembro: semanas 335 e 339 → Tratamento 165, Ponto Estratégico 159 (conferido na URL do e-Visita)")
check(C._grupo_mes_oficial(335) == C._grupo_mes_oficial(339) and "Dezembro" in str(C._grupo_mes_oficial(337)), "semanas 335 a 339 entram no mês Dezembro/2026")
check(C.ciclo_tratamento_configurado(340) is None and C.ciclo_para_semana(340) is None, "a semana 340 (Janeiro/2027) ainda não tem ciclo")
erros, avisos = V.conferir(date(2026, 12, 14))
check(not erros and any("Semana 340" in a for a in avisos), "14/12/2026: avisa com antecedência que Janeiro (semana 340) ainda não tem ciclo — e não quebra por ser 2027")
erros, avisos = V.conferir(date(2027, 1, 4))
check(any("Semana 340" in e for e in erros), "04/01/2027: semana 340 já começou sem ciclo — ERRO")

# resumo da coleta no GitHub
with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as tmp:
    caminho = tmp.name
os.environ["GITHUB_STEP_SUMMARY"] = caminho
C._resumo_github([327], [{"html_id": 327, "agentes_ausentes": [(1938, "Equipe 3", "falha ao coletar página 1")],
                          "agentes_incompletos": [("Fulano", "Equipe 1", [3])], "total_agentes": 40}])
texto = open(caminho, encoding="utf-8").read()
check("1938" in texto and "Fulano" in texto and "mantidos" in texto, "resumo do GitHub lista agente ausente, páginas faltando e aviso de dados mantidos")
open(caminho, "w").close()
C._resumo_github([327], [{"html_id": 327, "agentes_ausentes": [], "agentes_incompletos": [], "total_agentes": 40}])
check("íntegra" in open(caminho, encoding="utf-8").read(), "resumo do GitHub confirma coleta íntegra")
os.unlink(caminho)

print()
if FALHAS:
    print(f"❌ {len(FALHAS)} teste(s) falharam.")
    sys.exit(1)
print("✅ Todos os testes de ciclos passaram.")
