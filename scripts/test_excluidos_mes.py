# -*- coding: utf-8 -*-
"""Agente excluído do mês (data/excluidos_mes.json): some só daquele mês."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("EVISITA_CPF", "0"); os.environ.setdefault("EVISITA_SENHA", "0")
import coletar_evisita  # noqa: F401  (monta o pacote coleta)
from coleta import consolidacao as K

falhas = []
def checar(nome, ok, extra=""):
    print(("[OK  ] " if ok else "[FALHA] ") + nome + ("" if ok else f"  -> {extra}"))
    if not ok: falhas.append(nome)

with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, "ex.json")
    json.dump([{"id_agente": 161, "mes": "Dezembro/2026", "motivo": "x"},
               {"id_agente": 7, "mes": "Mês Inexistente/2026", "motivo": "x"}], open(p, "w"))
    r = K._excluidos_por_semana(p)
    checar("semanas 335 a 339 excluem o 161", all(r.get(h) == {"161"} for h in range(335, 340)), str(r))
    checar("semanas de outros meses não excluem", 334 not in r and 340 not in r)
    checar("mês desconhecido é ignorado", not any("7" in v for v in r.values()))
    checar("sem arquivo nada é excluído", K._excluidos_por_semana(os.path.join(t, "nao.json")) == {})
    import pandas as pd
    df = pd.DataFrame({"id_agente": [161, 5], "x": [1, 2]})
    orig = K._carregar_df_semana
    K._carregar_df_semana = lambda caminho: df
    try:
        f = K._carregar_df_semana_filtrado(335, r)
        g = K._carregar_df_semana_filtrado(334, r)
    finally:
        K._carregar_df_semana = orig
    checar("filtra o agente na semana do mês", list(f["id_agente"]) == [5])
    checar("mantém o agente em outro mês", list(g["id_agente"]) == [161, 5])
print("\n" + ("✅ tudo ok" if not falhas else f"❌ {len(falhas)} falha(s)"))
sys.exit(1 if falhas else 0)
