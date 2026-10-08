"""Fase 0 (spike): prova de coleta da Biblioteca de Anúncios da Meta, sem login.

Abre a busca em um navegador automatizado, rola a página em ritmo humano e
guarda os dados que a própria página recebe. Não faz login e não usa conta.

Uso:
    python coleta_teste.py --termo "frete grátis" --pais BR --meta 500
    python coleta_teste.py --pagina 123456789 --pais BR
"""

import argparse
import json
import random
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright

SAIDA = Path(__file__).parent / "saida"
CHAVE_RESULTADOS = "search_results_connection"


def achar_conexoes(obj, achados):
    """Procura recursivamente os blocos de resultado dentro de um JSON qualquer."""
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            if chave == CHAVE_RESULTADOS and isinstance(valor, dict):
                achados.append(valor)
            else:
                achar_conexoes(valor, achados)
    elif isinstance(obj, list):
        for item in obj:
            achar_conexoes(item, achados)


def extrair_anuncios(conexao):
    anuncios = []
    for edge in conexao.get("edges") or []:
        node = edge.get("node") or {}
        for ad in node.get("collated_results") or []:
            anuncios.append(ad)
    return anuncios


def resumir(ad):
    snap = ad.get("snapshot") or {}
    body = snap.get("body") or {}
    videos = snap.get("videos") or []
    imagens = snap.get("images") or []
    cards = snap.get("cards") or []
    link = snap.get("link_url") or next((c.get("link_url") for c in cards if c.get("link_url")), None)
    texto = body.get("text") if isinstance(body, dict) else None
    if not texto:
        texto = next((c.get("body") for c in cards if c.get("body")), None)
    return {
        "ad_archive_id": ad.get("ad_archive_id"),
        "collation_id": ad.get("collation_id"),
        "collation_count": ad.get("collation_count"),
        "page_id": ad.get("page_id"),
        "page_name": ad.get("page_name") or snap.get("page_name"),
        "page_like_count": snap.get("page_like_count"),
        "brazil_tax_id": snap.get("brazil_tax_id"),
        "is_active": ad.get("is_active"),
        "start_date": ad.get("start_date"),
        "end_date": ad.get("end_date"),
        "publisher_platform": ad.get("publisher_platform"),
        "display_format": snap.get("display_format"),
        "cta_text": snap.get("cta_text"),
        "title": snap.get("title"),
        "caption": snap.get("caption"),
        "link_url": link,
        "texto": texto,
        "tem_video": bool(videos) or any(c.get("video_hd_url") or c.get("video_sd_url") for c in cards),
        "tem_imagem": bool(imagens) or any(c.get("original_image_url") for c in cards),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--termo", default="frete grátis")
    p.add_argument("--pais", default="BR")
    p.add_argument("--pagina", help="page_id de um concorrente; troca a busca por termo pela busca por página")
    p.add_argument("--meta", type=int, default=500)
    p.add_argument("--max-rolagens", type=int, default=120)
    p.add_argument("--visivel", action="store_true", help="mostra a janela do navegador")
    args = p.parse_args()

    SAIDA.mkdir(exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
    bruto_path = SAIDA / f"bruto-{args.pais}-{carimbo}.jsonl"
    resumo_path = SAIDA / f"anuncios-{args.pais}-{carimbo}.json"

    params = {
        "active_status": "active",
        "ad_type": "all",
        "country": args.pais,
        "media_type": "all",
    }
    if args.pagina:
        params.update({"view_all_page_id": args.pagina, "search_type": "page"})
    else:
        params.update({"q": args.termo, "search_type": "keyword_unordered"})
    url = "https://www.facebook.com/ads/library/?" + urlencode(params)

    anuncios = {}
    stats = {"respostas_graphql": 0, "respostas_com_anuncios": 0, "status_erro": [], "nomes_consulta": {}}
    bruto = bruto_path.open("w", encoding="utf-8")

    def guardar(conexoes, origem):
        novos = 0
        for con in conexoes:
            for ad in extrair_anuncios(con):
                bruto.write(json.dumps({"origem": origem, "ad": ad}, ensure_ascii=False) + "\n")
                chave = ad.get("ad_archive_id")
                if chave and chave not in anuncios:
                    anuncios[chave] = resumir(ad)
                    novos += 1
        return novos

    def ao_responder(resp):
        if "/api/graphql" not in resp.url:
            return
        stats["respostas_graphql"] += 1
        nome = (resp.request.headers.get("x-fb-friendly-name") or "?")
        stats["nomes_consulta"][nome] = stats["nomes_consulta"].get(nome, 0) + 1
        if resp.status != 200:
            stats["status_erro"].append(resp.status)
            return
        try:
            corpo = resp.text()
        except Exception:
            return
        if CHAVE_RESULTADOS not in corpo:
            return
        achados = []
        # a resposta pode vir em várias linhas JSON
        for linha in corpo.splitlines():
            linha = linha.strip()
            if linha.startswith("for (;;);"):
                linha = linha[len("for (;;);"):]
            if not linha:
                continue
            try:
                achar_conexoes(json.loads(linha), achados)
            except json.JSONDecodeError:
                continue
        if guardar(achados, nome):
            stats["respostas_com_anuncios"] += 1

    inicio = time.time()
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(headless=not args.visivel)
        contexto = navegador.new_context(
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            viewport={"width": 1366, "height": 900},
        )
        pagina = contexto.new_page()
        pagina.on("response", ao_responder)
        print(f"Abrindo: {url}")
        resp = pagina.goto(url, wait_until="domcontentloaded", timeout=60000)
        print(f"Status da página: {resp.status if resp else '?'} | URL final: {pagina.url}")
        pagina.wait_for_timeout(5000)

        # primeira leva de resultados vem embutida no HTML
        blocos = pagina.evaluate(
            """() => Array.from(document.querySelectorAll('script[type="application/json"]'))
                     .map(s => s.textContent).filter(t => t && t.includes('search_results_connection'))"""
        )
        achados = []
        for t in blocos:
            try:
                achar_conexoes(json.loads(t), achados)
            except json.JSONDecodeError:
                pass
        n = guardar(achados, "html_inicial")
        print(f"Anúncios no HTML inicial: {n}")

        pagina.screenshot(path=str(SAIDA / f"tela-inicial-{carimbo}.png"))

        sem_novidade = 0
        for i in range(args.max_rolagens):
            if len(anuncios) >= args.meta:
                break
            antes = len(anuncios)
            pagina.mouse.wheel(0, random.randint(2500, 4000))
            pagina.wait_for_timeout(random.randint(2000, 4000))
            # alguns layouts pedem clique em "Ver mais"
            try:
                botao = pagina.get_by_role("button", name="Ver mais").first
                if botao.is_visible(timeout=500):
                    botao.click()
                    pagina.wait_for_timeout(2000)
            except Exception:
                pass
            ganho = len(anuncios) - antes
            sem_novidade = 0 if ganho else sem_novidade + 1
            print(f"rolagem {i + 1:3d} | total {len(anuncios):4d} | +{ganho}")
            if sem_novidade >= 8:
                print("Oito rolagens seguidas sem anúncio novo; parando.")
                break

        pagina.screenshot(path=str(SAIDA / f"tela-final-{carimbo}.png"))
        titulo = pagina.title()
        navegador.close()

    bruto.close()
    duracao = time.time() - inicio
    lista = list(anuncios.values())
    total = len(lista)

    def pct(campo):
        if not total:
            return 0.0
        return round(100 * sum(1 for a in lista if a.get(campo) not in (None, "", [], False)) / total, 1)

    relatorio = {
        "termo": args.termo,
        "pais": args.pais,
        "coletado_em": datetime.now(timezone.utc).isoformat(),
        "titulo_pagina": titulo,
        "duracao_segundos": round(duracao, 1),
        "total_anuncios_unicos": total,
        "anuncios_por_minuto": round(total / (duracao / 60), 1) if duracao else 0,
        "cobertura_campos_pct": {
            c: pct(c)
            for c in ["collation_count", "link_url", "start_date", "page_name", "texto", "publisher_platform", "tem_video", "tem_imagem"]
        },
        "com_mais_de_1_variacao": sum(1 for a in lista if (a.get("collation_count") or 0) > 1),
        "maior_collation_count": max((a.get("collation_count") or 0 for a in lista), default=0),
        "por_formato": dict(Counter(a.get("display_format") for a in lista).most_common()),
        "anunciantes_distintos": len({a.get("page_id") for a in lista}),
        "top_anunciantes": Counter(a.get("page_name") for a in lista).most_common(10),
        "grupos_distintos": len({a.get("collation_id") for a in lista if a.get("collation_id")}),
        "rede": stats,
    }
    resumo_path.write_text(json.dumps({"relatorio": relatorio, "anuncios": lista}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(relatorio, ensure_ascii=False, indent=2))
    print(f"Arquivo: {resumo_path}")
    return 0 if total else 1


if __name__ == "__main__":
    sys.exit(main())
