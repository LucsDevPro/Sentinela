# -*- coding: utf-8 -*-
"""Quem faz o Ponto Estratégico muda por semana: 1031 até Novembro, 2101 (Marcos) a partir de Dezembro/2026 (semana 335)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("EVISITA_CPF", "0"); os.environ.setdefault("EVISITA_SENHA", "0")
from coleta import parametros as P
falhas = []
def checar(nome, ok, extra=""):
    print(("[OK  ] " if ok else "[FALHA] ") + nome + ("" if ok else f"  -> {extra}"))
    if not ok: falhas.append(nome)

checar("meses fechados continuam com o 1031", all(P.agentes_pe_para_semana(s) == [1031] for s in (313, 326, 334)))
checar("Dezembro (335 em diante) é o 2101", all(P.agentes_pe_para_semana(s) == [2101] for s in (335, 337, 339)))
checar("Janeiro/2027 mantém o último cadastrado até nova faixa", P.agentes_pe_para_semana(340) == [2101])
checar("antes da primeira faixa não há PE", P.agentes_pe_para_semana(300) == [])
checar("lista geral reúne os dois, sem repetir", P.AGENTES_PONTO_ESTRATEGICO == [1031, 2101])
checar("faixas fora de ordem funcionam", P.agentes_pe_para_semana(336, [(335, [2]), (313, [1])]) == [2])
checar("retorno é cópia (não altera a configuração)", P.agentes_pe_para_semana(335).append(9) is None and P.agentes_pe_para_semana(335) == [2101])
sys.exit(1 if falhas else 0)
