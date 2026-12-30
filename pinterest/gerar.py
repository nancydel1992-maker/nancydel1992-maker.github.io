"""Publica as proximas ofertas da fila: uma pagina por produto e um feed RSS por pasta."""
import json, os, re, sys, unicodedata
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from html import escape as e
from pathlib import Path
from urllib.parse import quote

SITE = "https://nancydel1992-maker.github.io"
PASTAS = {"Casa e Decoração": "casa", "Ferramentas e Utilidades": "ferramentas", "Brinquedos e Jogos": "brinquedos"}
LOJAS = {"Mercado Livre": ("no", re.compile(r"https://meli\.la/[A-Za-z0-9]+")),
    "Shopee": ("na", re.compile(r"https://s\.shopee\.com\.br/[A-Za-z0-9]+")),
    "AliExpress": ("no", re.compile(r"https://s\.click\.aliexpress\.com/e/_[A-Za-z0-9]+"))}
AVISO = "Publicidade • Posso receber comissão pela compra."

def slug(t):
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")

def loja(p):
    return p.get("loja", "Mercado Livre")

def onde(p):
    return LOJAS[loja(p)][0] + " " + loja(p)

def cartao(p):
    # "foto": so foto real com uso autorizado; sai original, sem texto nem montagem.
    if p.get("foto"): return p["foto"]
    q = lambda s: quote(s.replace(",", "%2C").replace("/", "%2F"), safe="-")
    return ("https://res.cloudinary.com/ld8ybbmo/image/fetch/c_fill,w_560,h_560/c_lpad,w_1080,h_1080,b_rgb:FDC010,g_north"
        "/l_text:Montserrat_56_bold_center:" + q(p["titulo"]) + ",co_rgb:141414,w_770,c_fit/fl_layer_apply,g_north,y_575"
        "/l_text:Montserrat_40_bold_center:" + q(p["frase"]) + ",co_white,b_rgb:D32F2F,bo_22px_solid_rgb:D32F2F,w_690,c_fit/fl_layer_apply,g_south,y_110"
        "/l_text:Montserrat_30_center:Publicidade%20%E2%80%A2%20Link%20de%20afiliado,co_rgb:141414/fl_layer_apply,g_south,y_40"
        "/f_jpg,q_90/" + SITE + "/lojas/logo-central-whatsapp.jpg")

def validar(fila, nota):
    slugs, links = set(), set()
    for p in fila:
        s = slug(p["titulo"])
        if s in slugs or p["link"] in links: sys.exit("Produto repetido: " + p["titulo"])
        if p["pasta"] not in PASTAS: sys.exit("Pasta desconhecida: " + p["titulo"])
        if loja(p) not in LOJAS: sys.exit("Loja desconhecida: " + p["titulo"])
        if p.get("foto") and not p["foto"].startswith("https://"): sys.exit("Foto invalida: " + p["titulo"])
        if not LOJAS[loja(p)][1].fullmatch(p["link"]): sys.exit("Link invalido: " + p["titulo"])
        if float(p["nota"]) < nota: sys.exit("Nota abaixo do minimo: " + p["titulo"])
        slugs.add(s); links.add(p["link"])

def pagina(p):
    t, f, img = e(p["titulo"]), e(p["frase"]), e(cartao(p))
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t} | Achadinhos e Ofertas Brasil</title><meta name="description" content="{f}">
<meta property="og:title" content="{t}"><meta property="og:description" content="{f}"><meta property="og:image" content="{img}">
<style>body{{margin:0;font:18px/1.5 system-ui,sans-serif;background:#f4f4f4;color:#141414}}main{{max-width:560px;margin:auto;padding:24px 16px;background:#fff}}img{{width:100%;height:auto;border-radius:12px}}h1{{font-size:1.6rem;line-height:1.2}}.b{{display:block;padding:16px;text-align:center;background:#c62828;color:#fff;font-weight:700;border-radius:10px;text-decoration:none}}small{{color:#555}}</style></head>
<body><main><img src="{img}" alt="{t}" width="1080" height="1080"><h1>{t}</h1><p>{f}.</p>
<a class="b" href="{e(p["link"])}" rel="sponsored nofollow">Ver o preço de hoje {onde(p)}</a>
<p><small>Publicidade: link de afiliado. Posso receber comissão pela compra, sem custo extra para você. Confira preço, frete e disponibilidade para o seu CEP.</small></p>
<p><a href="/lojas/">Ver todas as lojas</a></p></main></body></html>
"""

def feed(nome, itens):
    x = "".join(f"""<item><title>{e(p["titulo"])}</title><link>{SITE}/ofertas/{s}.html</link><guid isPermaLink="true">{SITE}/ofertas/{s}.html</guid><description>{e(p["frase"])}. Vendido {onde(p)}. Confira preço, frete e disponibilidade para o seu CEP antes de comprar. {AVISO}</description><enclosure url="{e(cartao(p))}" length="0" type="image/jpeg"/><pubDate>{d}</pubDate></item>
""" for s, p, d in itens)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Achadinhos: {e(nome)}</title><link>{SITE}/lojas/</link><description>Ofertas de {e(nome)}</description><language>pt-BR</language>
{x}</channel></rss>
"""

def rodar(raiz, agora):
    d = raiz / "pinterest"
    ler = lambda n: json.loads((d / n).read_text(encoding="utf-8"))
    cfg, fila, feitos = ler("config.json"), ler("fila.json"), ler("publicados.json")
    validar(fila, cfg["nota_minima"])
    hoje = agora.date().isoformat()
    livres = [p for p in fila if slug(p["titulo"]) not in feitos]
    # Sem "foto" o produto espera na fila e nao entra no feed; "exigir_foto": false no config.json volta ao cartao com logotipo.
    pronto = lambda p: p.get("foto") or not cfg.get("exigir_foto", True)
    if cfg["ativo"]:
        prontos = [p for p in livres if pronto(p) and "susercontent" not in p.get("foto", "")]
        novos = prontos[:max(0, cfg["por_dia"] - sum(v[:10] == hoje for v in feitos.values()))]
    else:
        novos = [p for p in livres if slug(p["titulo"]) == cfg["teste"]]
    for p in novos: feitos[slug(p["titulo"])] = agora.isoformat(timespec="seconds")
    (d / "publicados.json").write_text(json.dumps(feitos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    of = raiz / "ofertas"; of.mkdir(exist_ok=True)
    por = {slug(p["titulo"]): p for p in fila}
    for s in feitos:
        if s in por: (of / (s + ".html")).write_text(pagina(por[s]), encoding="utf-8")
    for nome, arq in PASTAS.items():
        itens = [(s, por[s], format_datetime(datetime.fromisoformat(v))) for s, v in sorted(feitos.items(), key=lambda k: k[1], reverse=True) if s in por and por[s]["pasta"] == nome and pronto(por[s])]
        (of / f"feed-{arq}.xml").write_text(feed(nome, itens[:200]), encoding="utf-8")
    return len(novos), len(livres) - len(novos), cfg

if __name__ == "__main__":
    n, resta, cfg = rodar(Path(__file__).resolve().parent.parent, datetime.now(timezone(timedelta(hours=-3))))
    print(f"{n} novos; {resta} na fila")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as o:
            o.write(f"resta={resta}\nbaixo={'sim' if cfg['ativo'] and resta <= cfg['aviso_estoque'] else 'nao'}\n")
