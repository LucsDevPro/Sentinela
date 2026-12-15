# -*- coding: utf-8 -*-
"""Leitor do relatório novo do e-Visita (HTML sintético com a mesma estrutura do real)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("EVISITA_CPF", "0"); os.environ.setdefault("EVISITA_SENHA", "0")
import coletar_evisita  # noqa: F401
from bs4 import BeautifulSoup
from coleta import sessao as S

falhas = []
def checar(nome, ok, extra=""):
    print(("[OK  ] " if ok else "[FALHA] ") + nome + ("" if ok else f"  -> {extra}"))
    if not ok: falhas.append(nome)

CAB = ["Município", "Região", "Área", "Quarteirão", "Logradouro", "Imóvel", "Atividade", "Tipo Visita",
       "Pendência", "Origem", "Data Chegada", "Data Saída", "Coord. Imóvel", "Coord. Visita"]
def pagina(cab=CAB, linhas=None):
    linhas = linhas if linhas is not None else [
        ["Ponta Porã", "URBANA", "404 - BAIRRO X", "Q002", "Rua A", "470 - C", "Tratamento", "Normal", "Fechado", "APP",
         "05/11/2026 07:46:49", "05/11/2026 07:46:52", "-22.566608 , -55.690300", "-22.566543 , -55.690314"],
        ["Ponta Porã", "URBANA", "404 - BAIRRO X", "Q002", "Rua A", "470 - 1 - OU", "Tratamento", "Normal", "Não", "WEB",
         "05/11/2026 07:47:12", "05/11/2026 07:52:48", "", "-22.5665 , -55.6901"],
    ]
    th = "".join(f"<th>{c}</th>" for c in cab)
    tr = "".join("<tr>" + "".join(f"<td> {c} </td>" for c in l) + "</tr>" for l in linhas)
    return BeautifulSoup(f'<table class="table"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>', "html.parser")

v = S.extrair_visitas_novo(pagina())
checar("lê as 2 linhas", len(v) == 2)
checar("segundos preservados", v[0]["data_chegada"] == "05/11/2026 07:46:49" and v[0]["data_saida"].endswith("07:46:52"))
checar("pendência e origem", (v[0]["pendencia"], v[0]["origem"], v[1]["pendencia"], v[1]["origem"]) == ("Fechado", "APP", "Não", "WEB"))
checar("coordenadas numéricas", abs(v[0]["lat_imovel"] + 22.566608) < 1e-9 and abs(v[0]["lon_visita"] + 55.690314) < 1e-9)
checar("coordenada vazia vira None", v[1]["lat_imovel"] is None and v[1]["lon_imovel"] is None)
checar("sem id_visita (o relatório não traz)", v[0]["id_visita"] is None)
checar("campos que o antigo usa existem", all(k in v[0] for k in ("regiao", "area", "quarteirao", "logradouro", "imovel", "atividade", "tipo_visita")))
# colunas reordenadas: leitura por nome
v2 = S.extrair_visitas_novo(pagina(CAB[::-1], [l[::-1] for l in [
    ["Ponta Porã", "URBANA", "404", "Q1", "Rua", "1", "Tratamento", "Normal", "Não", "APP", "05/11/2026 07:00:01", "05/11/2026 07:01:00", "", ""]]]))
checar("colunas em outra ordem continuam certas", v2[0]["imovel"] == "1" and v2[0]["pendencia"] == "Não" and v2[0]["area"] == "404")
try:
    S.extrair_visitas_novo(pagina([c for c in CAB if c != "Pendência"], [["a"] * 13]))
    checar("falta coluna essencial levanta erro", False)
except ValueError:
    checar("falta coluna essencial levanta erro", True)
checar("sem tabela devolve lista vazia", S.extrair_visitas_novo(BeautifulSoup("<p>x</p>", "html.parser")) == [])
u = S.montar_url_novo(672, 2, {"id_ano": 14, "id_ciclo": 165, "semana_inicio": 331, "semana_fim": 331})
checar("URL usa id_municipio, sem filtro de pendência", "relatorios_novo/visits" in u and "id_municipio=62" in u and "id_pendencia" not in u and "page=2" in u, u)
print("\n" + ("✅ tudo ok" if not falhas else f"❌ {len(falhas)} falha(s)"))
sys.exit(1 if falhas else 0)
