# -*- coding: utf-8 -*-
"""Mapa de visitas de um agente a partir da planilha do relatório NOVO do e-Visita (botão «Exportar», um .xls que na verdade é HTML).

USO PRIVADO: o mapa tem a coordenada exata dos imóveis, o horário e o endereço. O repositório e o site são PÚBLICOS, então a saída
vai para `mapas_privados/` (ignorada pelo Git) e o script RECUSA gravar em qualquer outro lugar dentro do repositório.

    python3 scripts/mapa_visitas.py lista-de-visitas.xls [outra.xls ...] [-o mapas_privados/agente.html] [--titulo "Agente X — Nov/2026"]

O arquivo gerado é um HTML único (Leaflet embutido); só os azulejos do mapa vêm da internet (OpenStreetMap) ao abrir."""
import argparse, json, math, os, re, sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("EVISITA_CPF", "0"); os.environ.setdefault("EVISITA_SENHA", "0")   # o módulo de sessão exige as variáveis só para importar
from bs4 import BeautifulSoup
from coleta.sessao import extrair_visitas_novo

RAIZ = Path(__file__).resolve().parent.parent
PASTA_PRIVADA = RAIZ / "mapas_privados"
VENDOR = Path(__file__).resolve().parent / "vendor" / "leaflet"


def distancia_m(a_lat, a_lon, b_lat, b_lon):
    """Distância aproximada (m) entre dois pontos próximos; None se faltar coordenada."""
    if None in (a_lat, a_lon, b_lat, b_lon):
        return None
    p = math.radians
    x = p(b_lon - a_lon) * math.cos(p((a_lat + b_lat) / 2)); y = p(b_lat - a_lat)
    return 6371000 * math.hypot(x, y)


def ler_visitas(caminho):
    texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    return extrair_visitas_novo(BeautifulSoup(texto, "html.parser"))


def pontos(visitas):
    """Cada visita vira um ponto: no local REAL da visita (coord. da visita); sem ela (lançamento WEB) usa o imóvel, marcado como tal."""
    out = []
    for v in visitas:
        lat, lon, aprox = v["lat_visita"], v["lon_visita"], False
        if lat is None or lon is None:
            lat, lon, aprox = v["lat_imovel"], v["lon_imovel"], True
        if lat is None or lon is None:
            continue
        d = distancia_m(v["lat_imovel"], v["lon_imovel"], v["lat_visita"], v["lon_visita"])
        m = re.match(r"(\d\d/\d\d/\d{4}) (\d\d:\d\d(?::\d\d)?)", v["data_chegada"] or "")
        out.append({"lat": lat, "lon": lon, "aprox": aprox, "ilat": v["lat_imovel"], "ilon": v["lon_imovel"],
                    "dia": m.group(1) if m else "", "hora": m.group(2) if m else "", "saida": (v["data_saida"] or "")[11:],
                    "origem": v["origem"], "pend": v["pendencia"], "ativ": v["atividade"], "tipo": v["tipo_visita"],
                    "area": v["area"], "quad": v["quarteirao"], "log": v["logradouro"], "imovel": v["imovel"],
                    "dist": None if d is None else round(d)})
    out.sort(key=lambda p: (p["dia"][6:] + p["dia"][3:5] + p["dia"][:2], p["hora"]))
    return out


MODELO = """<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>%(titulo)s</title><style>%(css)s
html,body{height:100%%;margin:0;font:14px system-ui,sans-serif}#mapa{position:absolute;inset:0 0 0 300px}
#painel{position:absolute;inset:0 auto 0 0;width:300px;box-sizing:border-box;padding:12px;overflow:auto;background:#f6f8fb;border-right:1px solid #c9d3e3}
h1{font-size:16px;margin:0 0 4px}.aviso{background:#fff3cd;border:1px solid #e6c96a;padding:6px;border-radius:6px;font-size:12px;margin:8px 0}
label{display:block;margin:4px 0}select{width:100%%;padding:4px}.sw{display:inline-block;width:11px;height:11px;border-radius:50%%;margin-right:6px;vertical-align:-1px}
.num{color:#555;font-size:12px}@media(max-width:700px){#mapa{inset:240px 0 0 0}#painel{inset:0 0 auto 0;width:auto;height:240px;border:0}}</style></head><body>
<div id="painel"><h1>%(titulo)s</h1><div class="num" id="resumo"></div>
<div class="aviso">Uso privado: coordenadas, horários e endereços exatos. Não publique nem envie este arquivo.</div>
<label>Dia <select id="dia"></select></label>
<label><input type="checkbox" id="cAberto" checked><span class="sw" style="background:#1f77b4"></span>Aberto (APP)</label>
<label><input type="checkbox" id="cFechado" checked><span class="sw" style="background:#d62728"></span>Fechado</label>
<label><input type="checkbox" id="cWeb" checked><span class="sw" style="background:#9467bd"></span>Lançamento WEB (posição do imóvel)</label>
<label><input type="checkbox" id="cLinha"> Ligar os pontos na ordem do dia (sem os WEB)</label>
<label><input type="checkbox" id="cDesvio"> Mostrar desvio imóvel → local da visita</label></div><div id="mapa"></div>
<script>%(js)s</script><script>
var P=%(dados)s;
var mapa=L.map('mapa').setView([P.length?P[0].lat:-22.54,P.length?P[0].lon:-55.72],15);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(mapa);
var cam=L.layerGroup().addTo(mapa),esc=function(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
var dias=[];P.forEach(function(p){if(p.dia&&dias.indexOf(p.dia)<0)dias.push(p.dia)});
var sel=document.getElementById('dia');sel.innerHTML='<option value="">Todos os dias ('+dias.length+')</option>'+dias.map(function(d){return '<option>'+d+'</option>'}).join('');
function cor(p){return p.origem==='WEB'?'#9467bd':(p.pend==='Fechado'?'#d62728':'#1f77b4')}
function desenhar(first){cam.clearLayers();var d=sel.value,v=[],n={a:0,f:0,w:0};
 P.forEach(function(p){if(d&&p.dia!==d)return;var w=p.origem==='WEB',f=!w&&p.pend==='Fechado';
  if(w&&!cWeb.checked||f&&!cFechado.checked||!w&&!f&&!cAberto.checked)return;if(w)n.w++;else if(f)n.f++;else n.a++;v.push(p);
  var m=L.circleMarker([p.lat,p.lon],{radius:6,color:'#fff',weight:1.5,fillColor:cor(p),fillOpacity:p.aprox&&!w?.35:.9}).addTo(cam);
  m.bindPopup('<b>'+esc(p.log)+', '+esc(p.imovel)+'</b><br>'+esc(p.area)+' · '+esc(p.quad)+'<br>'+esc(p.dia)+' '+esc(p.hora)+(p.saida?' → '+esc(p.saida):'')+'<br>'+esc(p.ativ)+' · '+esc(p.tipo)+' · <b>'+esc(p.pend)+'</b> · '+esc(p.origem)+(p.dist!=null?'<br>Distância imóvel × visita: '+p.dist+' m':(w?'<br>Lançamento WEB: sem coordenada da visita':'')));
  if(cDesvio.checked&&p.ilat!=null&&!p.aprox)L.polyline([[p.ilat,p.ilon],[p.lat,p.lon]],{color:'#888',weight:1,dashArray:'3 3'}).addTo(cam)});
 if(cLinha.checked){var g={};v.forEach(function(p){if(p.origem!=='WEB')(g[p.dia]=g[p.dia]||[]).push([p.lat,p.lon])});Object.keys(g).forEach(function(k){L.polyline(g[k],{color:'#2a6',weight:2,opacity:.7}).addTo(cam)})}
 document.getElementById('resumo').textContent=v.length+' visitas: '+n.a+' abertas, '+n.f+' fechadas, '+n.w+' WEB';
 if(first&&v.length)mapa.fitBounds(L.latLngBounds(v.map(function(p){return [p.lat,p.lon]})).pad(.1))}
['dia','cAberto','cFechado','cWeb','cLinha','cDesvio'].forEach(function(i){document.getElementById(i).addEventListener('change',function(){desenhar(i==='dia')})});desenhar(true);
</script></body></html>"""


def montar_html(visitas, titulo):
    dados = json.dumps(pontos(visitas), ensure_ascii=False).replace("</", "<\\/")
    return MODELO % {"titulo": re.sub(r"[<>&\"]", "", titulo), "dados": dados,
                     "css": (VENDOR / "leaflet.css").read_text(encoding="utf-8"), "js": (VENDOR / "leaflet.js").read_text(encoding="utf-8")}


def saida_permitida(destino):
    """Só grava dentro de mapas_privados/ (ignorada pelo Git) ou FORA do repositório; nunca em pasta publicada."""
    destino = Path(destino).resolve()
    try:
        destino.relative_to(RAIZ)
    except ValueError:
        return True   # fora do repositório
    try:
        destino.relative_to(PASTA_PRIVADA.resolve())
        return True
    except ValueError:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xls", nargs="+"); ap.add_argument("-o", "--saida"); ap.add_argument("--titulo", default="Mapa de visitas")
    a = ap.parse_args(argv)
    visitas = [v for f in a.xls for v in ler_visitas(f)]
    if not visitas:
        sys.exit("Nenhuma visita encontrada nos arquivos (o formato do relatório pode ter mudado).")
    destino = Path(a.saida) if a.saida else PASTA_PRIVADA / "mapa_visitas.html"
    if not saida_permitida(destino):
        sys.exit(f"Recusado: {destino} fica dentro do repositório público. Use mapas_privados/ ou uma pasta fora dele.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(montar_html(visitas, a.titulo), encoding="utf-8")
    print(f"OK: {destino} ({len(visitas)} visitas)")


if __name__ == "__main__":
    main()
