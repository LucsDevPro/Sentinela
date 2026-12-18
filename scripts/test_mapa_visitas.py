# -*- coding: utf-8 -*-
"""Mapa privado de visitas: sai só em mapas_privados/ (ou fora do repositório), WEB usa o imóvel, distância correta."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapa_visitas as M
CAB = ["Município", "Região", "Área", "Quarteirão", "Logradouro", "Imóvel", "Atividade", "Tipo Visita", "Pendência", "Origem", "Data Chegada", "Data Saída", "Coord. Imóvel", "Coord. Visita"]
def pagina():
    L = [["Ponta Porã", "URBANA", "404 - BAIRRO X", "Q002", "Rua A", "470 - C", "Tratamento", "Normal", "Fechado", "APP", "05/11/2026 07:46:49", "05/11/2026 07:46:52", "-22.566608 , -55.690300", "-22.566543 , -55.690314"],
         ["Ponta Porã", "URBANA", "404 - BAIRRO X", "Q002", "Rua A", "470 - 1", "Tratamento", "Normal", "Não", "WEB", "05/11/2026 07:47:00", "05/11/2026 07:52:00", "-22.5665 , -55.6901", ""]]
    return "<table class='table'><thead><tr>" + "".join(f"<th>{c}</th>" for c in CAB) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in L) + "</tbody></table>"
falhas = []
def checar(nome, ok, extra=""):
    print(("[OK  ] " if ok else "[FALHA] ") + nome + ("" if ok else f"  -> {extra}"))
    if not ok: falhas.append(nome)

with tempfile.TemporaryDirectory() as t:
    arq = os.path.join(t, "v.xls"); open(arq, "w", encoding="utf-8").write(pagina())
    v = M.ler_visitas(arq); p = M.pontos(v)
    checar("lê as visitas do relatório exportado", len(v) == 2 and len(p) == 2, str(len(v)))
    web = [x for x in p if x["origem"] == "WEB"]
    checar("lançamento WEB sem coordenada da visita usa a do imóvel", len(web) == 1 and web[0]["aprox"] and web[0]["lat"] == web[0]["ilat"])
    d = M.distancia_m(-22.0, -55.0, -22.0, -55.001)
    checar("distância ~103 m para 0,001° de longitude", 100 < d < 106, str(d))
    checar("sem coordenada a distância é None", M.distancia_m(None, 1, 2, 3) is None)
    html = M.montar_html(v, "T <x>")
    checar("HTML tem Leaflet embutido, noindex e título sem tags", "L.map" in html and "noindex" in html and "<x>" not in html)
    checar("saída em mapas_privados/ é permitida", M.saida_permitida(M.PASTA_PRIVADA / "a.html"))
    checar("saída fora do repositório é permitida", M.saida_permitida(os.path.join(t, "a.html")))
    for pasta in ("", "assets", "partes", "historico"):
        checar(f"saída em «{pasta or 'raiz do repositório'}» é recusada", not M.saida_permitida(M.RAIZ / pasta / "mapa.html"))
    r = subprocess.run(["git", "check-ignore", "-q", "mapas_privados/x.html"], cwd=str(M.RAIZ))
    checar("mapas_privados/ está no .gitignore", r.returncode == 0)
sys.exit(1 if falhas else 0)
