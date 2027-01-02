import json, re
from django.conf import settings
from django.http import JsonResponse, Http404
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from .catalogo import buscar, catalogo
from .geo import config, distancia, Referencia
from .pesquisa.web import limpar, url_lista, apresentacao
from .pesquisa.criterios import CHAVES, validar
from .pesquisa.interpretador import palavras
from .models import Colecao, Imovel, Condominio


def lugares():
    qs = Referencia.objects.filter(ativa=True).select_related("bairro")
    if not settings.DEMO:
        qs = qs.filter(demo=False)
    return qs.order_by("-prioridade", "nome", "pk")


def caixa(s):
    a, b, c, d = map(float, s.split(","))
    if not (
        -85.051128 <= a < c <= 85.051128
        and -180 <= b < d <= 180
        and c - a <= 15
        and d - b <= 25
    ):
        raise ValueError
    return [a, b, c, d]


def parametros(p):
    if set(p) - CHAVES - {
        "colecao",
        "area",
        "zoom",
        "raio",
        "referencia",
        "cursor",
        "page",
    } or validar(p):
        raise ValueError
    c = p.get("colecao", "")
    if c and c != "stories" and not Colecao.objects.filter(slug=c).exists():
        raise ValueError
    cfg = config().publica()
    area = caixa(p["area"]) if "area" in p else None
    zoom = int(p.get("zoom", cfg["zoom"]))
    raio = int(p.get("raio", cfg["raio"]))
    if not cfg["min"] <= zoom <= cfg["max"] or raio not in cfg["raios"]:
        raise ValueError
    ref = None
    if "referencia" in p:
        ref = lugares().filter(slug=p["referencia"]).first()
        if not ref or area:
            raise ValueError
    return (
        limpar(p),
        c,
        dict(
            **cfg,
            area=area,
            inicial=zoom,
            raioInicial=raio,
            referencia=ref.publica() if ref else None
        ),
    )


def url_mapa(p, c):
    q = limpar(p)
    if c:
        q["colecao"] = c
    return "/mapa/" + ("?" + q.urlencode() if q else "")


def contexto(p, itens):
    try:
        q, c, cfg = parametros(p)
    except (ValueError, OverflowError):
        raise Http404
    return dict(
        geo=cfg,
        lista=url_lista(q, c),
        colecao_mapa=c,
        extras=apresentacao(itens, q, c, 1)["extras"],
    )


def projetar(o):
    ponto = o.ponto(o.predio)
    if not ponto:
        return
    lat, lng = ponto
    c = o.predio if o.origem == "predio" else None
    return dict(
        id=o.codigo,
        lat=lat,
        lng=lng,
        precisao=o.precisao,
        bairro=o.bairro.nome,
        condominio_publico=c.titulo if c else None,
        grupo=c.slug if c else None,
        ofertas={a.modalidade: int(a.preco * 100) for a in o.opcoes},
    )


def selecao(p, leve):
    q, c, cfg = parametros(p)
    r = buscar(catalogo(leve=leve)[0], q, c)
    if r["erros"]:
        raise ValueError
    pares = []
    area = cfg["area"]
    ref = cfg["referencia"]
    mapeavel = 0
    for o in r["itens"]:
        item = projetar(o)
        if not item:
            continue
        mapeavel += 1
        a, b = item["lat"], item["lng"]
        if area and not (area[0] <= a <= area[2] and area[1] <= b <= area[3]):
            continue
        if ref:
            if item["precisao"] == "regional":
                continue
            item["distancia"] = distancia((a, b), (ref["lat"], ref["lng"]))
            if item["distancia"] > cfg["raioInicial"]:
                continue
        pares.append((item, o))
    if ref:
        pares.sort(key=lambda par: par[0]["distancia"])
    return pares, dict(
        total_catalogo=r["total"], total_mapeavel=mapeavel, total_na_area=len(pares)
    )


def invalido():
    return JsonResponse({"erro": "Confira a área e os filtros."}, status=400)


@never_cache
@require_GET
def pontos(request):
    try:
        pares, totais = selecao(request.GET, True)
        inicio = int(request.GET.get("cursor", "0"))
        if not 0 <= inicio <= len(pares):
            raise ValueError
    except (ValueError, OverflowError):
        return invalido()
    fim = inicio + 400
    return JsonResponse(
        dict(
            **totais,
            pontos=[data for data, _ in pares[inicio:fim]],
            completo=fim >= len(pares),
            proximo_cursor=fim if fim < len(pares) else None
        )
    )


@never_cache
@require_POST
def cards(request):
    if len(request.body) > 4096:
        return invalido()
    try:
        ids = json.loads(request.body)
        if (
            not isinstance(ids, list)
            or len(ids) > 24
            or not all(
                isinstance(i, str) and re.fullmatch(r"[\w-]{1,30}", i) for i in ids
            )
        ):
            raise ValueError
        pares, _ = selecao(request.GET, False)
    except (ValueError, OverflowError, RecursionError):
        return invalido()
    idx = {o.codigo: (data, o) for data, o in pares}
    selecionados = [idx[k] for k in dict.fromkeys(ids) if k in idx]
    for data, o in selecionados:
        if not data["grupo"]:
            o.predio = None
    html = render_to_string(
        "cards.html",
        dict(cards=[o for _, o in selecionados], origin=settings.ORIGIN, no_mapa=True),
    )
    return JsonResponse(dict(html=html, pontos=[data for data, _ in selecionados]))


@never_cache
@require_GET
def referencias(request):
    termo = request.GET.get("q", "")
    if len(termo) > 80:
        return invalido()
    q = palavras(termo)
    itens = []
    for r in lugares():
        if not q or any(
            palavras(s).startswith(q) for s in [r.nome, *re.split("[,;]", r.aliases)]
        ):
            itens.append(r.publica())
            if len(itens) == 8:
                break
    return JsonResponse(itens, safe=False)


@never_cache
@staff_member_required
def carteira(request):
    if not request.user.is_superuser:
        raise Http404
    itens, cs = catalogo(leve=True)
    ids = {i.pk for i in itens}
    pontos = []
    linhas = []
    for model in (Imovel, Condominio):
        for o in model.objects.select_related("referencia", "bairro").order_by(
            "situacao", "codigo"
        ):
            p = o.ponto(cs.get(getattr(o, "condominio_id", None)))
            publico = bool(p and (o.pk in cs if model == Condominio else o.pk in ids))
            linhas.append((o, model._meta.model_name, publico))
            if p:
                pontos.append(
                    dict(
                        codigo=o.codigo,
                        lat=p[0],
                        lng=p[1],
                        situacao=o.situacao,
                        publico=publico,
                    )
                )
    return render(
        request,
        "mapa/carteira.html",
        dict(geo=config().publica(), linhas=linhas, pontos=pontos),
    )
