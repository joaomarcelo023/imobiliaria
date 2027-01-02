from .catalogo import *
from .pesquisa.web import apresentacao
from django.http import HttpResponse, JsonResponse, QueryDict
from django.shortcuts import render, redirect, get_object_or_404
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.utils.html import escape
from django.template.loader import render_to_string
from django.middleware.csrf import get_token
from urllib.parse import quote
from secrets import token_hex
import json


def whatsapp(tel, texto, **dados):
    if not re.fullmatch(r"55[1-9]\d{9,10}", tel):
        return ""
    return (
        "https://wa.me/"
        + tel
        + "?text="
        + quote(
            re.sub(
                r"{(codigo|titulo|bairro|url)}", lambda m: dados.get(m[1], ""), texto
            ),
            safe="",
        )
    )


def filtros(p, exibir_demo):
    def grupo(k, n, pares):
        return (k, n, [(s, v, s in p.getlist(k)) for s, v in pares])

    yield grupo(
        "tipo",
        "Tipo de imóvel",
        Tipo.objects.filter(ativo=True).values_list("slug", "nome"),
    )
    bairros = Bairro.objects.all()
    if not exibir_demo:
        bairros = bairros.filter(
            Q(demo=False) | Q(imovel__demo=False) | Q(condominio__demo=False)
        ).distinct()
    yield grupo("bairro", "Bairro", bairros.values_list("slug", "nome"))
    for k, n in [("quartos", "Quartos"), ("suites", "Suítes"), ("vagas", "Vagas")]:
        yield grupo(
            k,
            n,
            [
                (str(i), ["Sem vaga", "1", "2", "3", "4+"][i])
                for i in range(0 if k == "vagas" else 1, 5)
            ],
        )
    tags = list(Caracteristica.objects.filter(filtrar=True))
    rapidas = [
        "andar-alto",
        "com-vista",
        "varanda-gourmet",
        "mobiliado",
        "piso-de-madeira",
    ]
    yield grupo(
        "atributo",
        "Preferências",
        [(t.slug, t.nome) for t in tags if t.slug in rapidas],
    )
    for g in ["privativa", "condomínio"]:
        yield grupo(
            "atributo",
            "Características • " + g,
            (
                [
                    ("em-condominio", "Em condomínio"),
                    ("c-piscina", "Piscina no condomínio"),
                ]
                if g == "condomínio"
                else []
            )
            + [
                (t.slug, t.nome) for t in tags if t.grupo == g and t.slug not in rapidas
            ],
        )


@never_cache
def page(request, tela="home", slug="", codigo="", mod="", tipo=""):
    cfg = Configuracao.objects.first() or Configuracao()
    exibir_demo = ExibicaoDemo.habilitada()
    from . import mapa

    itens, cs = catalogo(exibir_demo, leve=tela == "mapa")
    origin = settings.ORIGIN
    p = request.GET.copy()
    title = cfg.titulo.replace("{cidade}", cfg.cidade)
    desc = cfg.descricao
    foto = cfg.social
    path = request.path
    colecao = slug if tela == "lista" else ""
    ctx = dict(voz=PreferenciasBusca.objects.first() or PreferenciasBusca())
    if tela == "home":
        ctx.update(
            tipos_busca=Tipo.objects.filter(ativo=True),
            bairros_busca=sorted({o.bairro for o in itens}, key=str),
        )
    tel = "" if settings.DEMO else cfg.whatsapp
    index = (
        settings.INDEX
        and bool(tel)
        and not set(p) - {"page", "negociacao"}
        and tela not in ("minha", "previa")
    )
    graph = [
        {"@type": "WebSite", "name": cfg.marca, "url": origin + "/"},
        {"@type": "RealEstateAgent", "name": cfg.marca, "url": origin + "/"},
    ]
    if tela == "home":
        base = mapa.config()
        ctx.update(
            geo=base.publica(),
            texto_mapa=base.texto,
            lista="/imoveis/",
            url_mapa="/mapa/",
        )
        ctx["atalhos"] = [
            (u, label)
            for tipo_slug, m, u, label in [
                (
                    "apartamento",
                    "venda",
                    "/venda/apartamentos/",
                    "Apartamentos à venda",
                ),
                ("casa", "aluguel", "/aluguel/casas/", "Casas para alugar"),
                ("casa", "venda", "/venda/casas/", "Casas à venda"),
            ]
            if any(i.tipo.slug == tipo_slug and m in i.disponiveis for i in itens)
        ]
        vendas = buscar(itens, QueryDict("negociacao=venda&ordem=popular"))["itens"]
        alugueis = buscar(itens, QueryDict("negociacao=aluguel&ordem=popular"))["itens"]
        ctx.update(
            stories=list(stories(itens)),
            similares=[selecionar(o, "") for o in itens if o.similar][:4],
            vendas=vendas[:8],
            alugueis=alugueis[:8],
            colecoes=Colecao.objects.all(),
            quantidade=(
                sum(not o.demo for o in itens) if not settings.DEMO else len(itens)
            ),
        )
    elif tela == "mapa":
        title = "Imóveis no mapa"
        desc = (
            "Explore imóveis em "
            + cfg.cidade
            + " por localização, referência ou distância."
        )
        index = False
        ctx.update(mapa.contexto(p, itens))
        colecao = ctx["colecao_mapa"]
    elif tela == "lista":
        title = "Todos os imóveis"
        if tipo:
            t = get_object_or_404(
                Tipo,
                slug={"apartamentos": "apartamento", "casas": "casa"}.get(tipo, tipo),
                ativo=True,
            )
            p.setlist("tipo", [t.slug])
            p["negociacao"] = mod
            title = t.plural + (" à venda" if mod == "venda" else " para alugar")
        if colecao:
            c = None if slug == "stories" else get_object_or_404(Colecao, slug=slug)
            title = c.nome if c else "Stories"
            ctx["texto"] = c.texto if c else ""
            index = index and bool(ctx["texto"])
        ctx["url_mapa"] = mapa.url_mapa(p, colecao)
        r = buscar(itens, p, colecao, True)
        if not r["total"] and not r["erros"] and tel and p:
            criterios = []
            if p.get("negociacao"):
                criterios.append("compra" if p["negociacao"] == "venda" else "locação")
            criterios += sorted(
                {o.tipo.nome for o in itens if o.tipo.slug in p.getlist("tipo")}
            )
            criterios += sorted(
                {o.bairro.nome for o in itens if o.bairro.slug in p.getlist("bairro")}
            )
            ctx["consulta_wa"] = whatsapp(
                tel,
                "Olá! Gostaria de ajuda para encontrar um imóvel"
                + (" (" + ", ".join(criterios) + ")" if criterios else "")
                + ".",
            )
        pag = Paginator(r.pop("itens"), 24).get_page(p.get("page"))
        if pag.number > 1:
            path += "?page=" + str(pag.number)
        index = (
            index
            and bool(r["total"])
            and (not request.GET.get("negociacao") or bool(tipo))
        )
        ctx.update(
            r,
            pag=pag,
            cards=pag,
            **apresentacao(itens, p, colecao, r["total"]),
            ordens=[
                ("recentes", "Recentes"),
                ("menor", "Menor preço"),
                ("maior", "Maior preço"),
                ("local", "Localização"),
                ("popular", "Popularidade"),
            ],
        )
        graph.append(
            {
                "@type": "ItemList",
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "url": origin + o.url}
                    for i, o in enumerate(
                        (x for x in pag if not x.demo), pag.start_index()
                    )
                ],
            }
        )
    elif tela in ("ficha", "previa"):
        preview = tela == "previa"
        if preview and not request.user.has_perm("portal.view_imovel"):
            raise Http404
        o = next((o for o in itens if o.codigo == codigo), None)
        if preview and not o:
            o = preparar(get_object_or_404(Imovel, codigo=codigo))
            o.predio = cs.get(o.condominio_id)
            o.disponiveis = {a.modalidade: a for a in o.ofertas.all() if a.ativa}
        if not o:
            if Imovel.objects.filter(
                codigo=codigo, situacao="arquivado", demo=False
            ).exists():
                return HttpResponse("Anúncio encerrado.", status=410)
            raise Http404
        if preview or o.demo:
            tel = ""
        if not preview and slug != o.slug:
            return redirect(o.url + ("?" + p.urlencode() if p else ""), permanent=True)
        modo = p.get("negociacao") or next(iter(o.disponiveis), "")
        if modo and modo not in o.disponiveis:
            return redirect(o.url)
        o = selecionar(o, modo)
        a = o.disponiveis.get(modo)
        title = o.titulo
        dados = dict(
            codigo=o.codigo,
            titulo=o.titulo,
            bairro=str(o.bairro or ""),
            url=origin + o.link,
        )
        ctx.update(
            o=o,
            a=a,
            preview=preview,
            contato=whatsapp(
                tel, cfg.compra if modo == "venda" else cfg.locacao, **dados
            ),
            visita=whatsapp(tel, cfg.visita, **dados),
        )
        graph.append(
            {
                "@type": "RealEstateListing",
                "name": title,
                "url": origin + o.url,
                "about": {"@type": "Residence", "name": title},
                "offers": [
                    {
                        "@type": "Offer",
                        "priceCurrency": "BRL",
                        "price": str(v.preco),
                        "name": "Aluguel mensal" if k == "aluguel" else "Venda",
                        "url": origin + o.url + "?negociacao=" + k,
                    }
                    for k, v in o.disponiveis.items()
                ],
            }
        )
    elif tela == "condominios":
        index = index and bool(cs)
        title = "Condomínios"
        ctx.update(predios_lista=cs.values())
    elif tela == "condominio":
        o = next((c for c in cs.values() if c.slug == slug), None)
        if not o:
            raise Http404
        title = o.titulo
        unidades = [i for i in itens if i.predio == o]
        ctx.update(
            o=o,
            cards=buscar(unidades, p)["itens"],
            nv=sum("venda" in i.disponiveis for i in unidades),
            na=sum("aluguel" in i.disponiveis for i in unidades),
        )
    elif tela == "minha":
        title = "Minha lista"
    elif tela == "privacidade":
        title = "Privacidade"
        ctx["texto"] = (
            cfg.privacidade
            + "\n\nMapa e localização\nSomente ao solicitar, sua posição é usada neste navegador para calcular distâncias em linha reta. Não enviamos a coordenada pessoal ao site. Ao abrir o mapa, o OpenStreetMap recebe o IP, a origem do site e a região dos blocos solicitados. Os imóveis consultados também podem indicar a região. Use uma referência pública se preferir. Limpar ou sair descarta sua posição."
            + "\n\nPesquisa por voz\nO site não recebe áudio. O navegador pode processar a fala em um serviço externo se você autorizar. Revise antes de enviar. Sugestões usam o trecho digitado. Não inclua dados pessoais. Guardamos contagens agregadas, sem gravar frases. Os filtros da URL podem ficar no histórico e nos registros do servidor."
        )
    else:
        pagina = get_object_or_404(Pagina, slug=slug)
        title = pagina.nome
        ctx["texto"] = pagina.texto
    exemplo = bool(ctx.get("o") and ctx["o"].demo)
    misto = (
        (tela == "home" and any(i.demo for i in itens))
        or (tela == "lista" and any(i.demo for i in pag))
        or (tela == "condominios" and any(c.demo for c in cs.values()))
    )
    if exemplo:
        tel = ""
        graph = graph[:2]
        title = "Demonstração · " + title
    if exemplo or misto:
        index = False
    seo = title
    if "o" in ctx:
        foto = o.capa or foto
        desc = o.resumo or o.descricao[:165]
        seo = o.seo or title + (" em " + str(o.bairro) if o.bairro else "")
    if exemplo:
        desc = "Anúncio fictício para demonstração. " + desc
    canonical = origin + path
    if tela != "home":
        graph.append(
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": i, "name": n, "item": u}
                    for i, (n, u) in enumerate(
                        [("Início", origin + "/"), (title, canonical)], 1
                    )
                ],
            }
        )
    if tela == "ficha" and "anon" not in request.session:
        request.session["anon"] = token_hex(24)
    get_token(request)
    response = render(
        request,
        "site.html",
        dict(
            ctx,
            cfg=cfg,
            title=title,
            seo=seo,
            desc=desc,
            canonical=canonical,
            social=origin + foto.url if foto else "",
            ld=json.dumps({"@context": "https://schema.org", "@graph": graph}).replace(
                "<", "\\u003c"
            ),
            index=index,
            origin=origin,
            demo=exemplo or misto,
            exemplo=exemplo,
            permitir_visita=settings.DEMO or not exemplo,
            tela=tela,
            p=p,
            grupos=filtros(p, exibir_demo),
            colecao=colecao,
            acao=request.path if colecao or tela == "mapa" else "/imoveis/",
            links=Pagina.objects.filter(menu=True),
            vender=whatsapp(tel, cfg.vender),
            alugar=whatsapp(tel, cfg.alugar),
            wa=whatsapp(tel, "Olá! Gostaria de mais informações."),
        ),
    )
    response.pode_ditar = ctx["voz"].voz != "desativada"
    return response


def contagem(request):
    r = buscar(catalogo()[0], request.GET, request.GET.get("colecao", ""), True)
    r.pop("itens")
    r.pop("pendentes", None)
    return JsonResponse(r)


@require_POST
@never_cache
def lote(request):
    try:
        data = json.loads(request.body) if len(request.body) < 20000 else []
    except ValueError:
        return HttpResponse(status=400)
    if not isinstance(data, list):
        return HttpResponse(status=400)
    idx = {o.codigo: o for o in catalogo()[0]}
    cards = {}
    for row in data[:60]:
        if (
            not isinstance(row, list)
            or len(row) != 2
            or not all(isinstance(i, str) for i in row)
        ):
            continue
        k, mod = row
        if k in idx and k not in cards:
            cards[k] = selecionar(idx[k], mod if mod in idx[k].disponiveis else "")
    return JsonResponse(
        {
            "ids": list(cards),
            "html": render_to_string(
                "cards.html", {"cards": cards.values(), "origin": settings.ORIGIN}
            ),
        }
    )


@require_POST
def registrar(request):
    if request.user.is_staff or re.search(
        "bot|spider|crawler|preview", request.headers.get("User-Agent", ""), re.I
    ):
        return HttpResponse(status=204)
    a = next(
        (
            a
            for o in catalogo()[0]
            if settings.DEMO or not o.demo
            for a in o.disponiveis.values()
            if str(a.pk) == request.POST.get("id")
        ),
        None,
    )
    if not a:
        raise Http404
    sessao = request.session.setdefault("anon", token_hex(24))
    if Visita.objects.filter(sessao=sessao, dia=timezone.localdate()).count() >= 80:
        return HttpResponse(status=429)
    Visita.objects.get_or_create(sessao=sessao, oferta=a, dia=timezone.localdate())
    return HttpResponse(status=204)


def robots(request):
    return HttpResponse(
        "User-agent: *\nAllow: /\nSitemap: " + settings.ORIGIN + "/sitemap.xml",
        content_type="text/plain",
    )


def sitemap(request):
    urls = []
    if settings.INDEX and Configuracao.objects.exclude(whatsapp="").exists():
        itens, cs = catalogo(False)
        misto = ExibicaoDemo.habilitada()
        urls = (
            ([] if misto else [("/", "")])
            + ([("/condominios/", "")] if cs and not misto else [])
            + ([("/imoveis/", "")] if itens and not misto else [])
            + [(o.url, o.atualizacao.date()) for o in [*itens, *cs.values()]]
        )
    xml = "".join(
        "<url><loc>"
        + escape(settings.ORIGIN + u)
        + "</loc>"
        + ("<lastmod>" + str(d) + "</lastmod>" if d else "")
        + "</url>"
        for u, d in urls
    )
    return HttpResponse(
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + xml
        + "</urlset>",
        content_type="application/xml",
    )


def favicon(request):
    cfg = Configuracao.objects.first()
    return (
        redirect(cfg.simbolo.url) if cfg and cfg.simbolo else HttpResponse(status=204)
    )
