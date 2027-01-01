from .models import *
from django.conf import settings
from django.db.models import Q, Count
from django.http import Http404
from datetime import timedelta
from collections import Counter
from django.utils.text import slugify
from copy import copy


def publicados(model):
    qs = (
        model.objects.filter(situacao="publicado", bairro__isnull=False)
        .exclude(capa="")
        .exclude(slug="")
        .select_related("bairro")
        .prefetch_related("fotos", "atributos")
    )
    if not settings.DEMO:
        qs = qs.filter(demo=False)
    return qs


def preparar(o):
    o.galeria = [
        dict(arquivo=o.capa, alt=o.alt or o.titulo, legenda=o.titulo, foco=o.foco)
    ] + [f for f in o.fotos.all() if f.ativa]
    o.tags = {x.slug: x.nome for x in o.atributos.all()}
    return o


def catalogo():
    hoje = timezone.localdate()
    atual = hoje - timedelta(days=6)
    stats = {
        x["oferta"]: (x["a"], x["a"] - x["b"])
        for x in Visita.objects.filter(dia__range=(hoje - timedelta(days=13), hoje))
        .values("oferta")
        .annotate(
            a=Count("id", filter=Q(dia__gte=atual)),
            b=Count("id", filter=Q(dia__lt=atual)),
        )
    }
    cs = {c.pk: preparar(c) for c in publicados(Condominio)}
    itens = []
    for o in (
        publicados(Imovel)
        .filter(tipo__ativo=True)
        .select_related("tipo")
        .prefetch_related("ofertas")
        .order_by("-publicado", "-pk")
    ):
        o.disponiveis = {a.modalidade: a for a in o.ofertas.all() if a.ativa}
        if not o.disponiveis:
            continue
        preparar(o)
        o.predio = cs.get(o.condominio_id)
        o.features = set(o.tags) | (
            set(o.predio.tags) | {"em-condominio"} if o.predio else set()
        )
        for a in o.disponiveis.values():
            a.volume, a.delta = stats.get(a.id, (0, 0))
        itens.append(o)
    return itens, cs


def stories(itens):
    agora = timezone.now()
    idx = {o.pk: o for o in itens}
    for s in Story.objects.filter(ativo=True):
        o = idx.get(s.imovel_id)
        if (
            o
            and s.modalidade in o.disponiveis
            and (not s.inicio or s.inicio <= agora)
            and (not s.fim or s.fim > agora)
        ):
            s.obj = o
            yield s


def selecionar(o, mod):
    x = copy(o)
    x.modo = mod
    x.link = x.url + ("?negociacao=" + mod if mod else "")
    x.opcoes = [o.disponiveis[mod]] if mod else list(o.disponiveis.values())
    x.volume = sum(a.volume for a in x.opcoes)
    x.delta = sum(a.delta for a in x.opcoes)
    return x


def buscar(itens, p, colecao="", facetas=False):
    erro = []
    destaques = set()
    if colecao == "stories":
        ordem = {}
        for s in stories(itens):
            ordem.setdefault(s.imovel_id, s.modalidade)
        itens = sorted(
            [o for o in itens if o.pk in ordem], key=lambda o: list(ordem).index(o.pk)
        )
    elif colecao:
        c = Colecao.objects.filter(slug=colecao).first()
        if not c:
            raise Http404
        destaques = set(c.destacar.values_list("pk", flat=True))
        excluir = set(c.excluir.values_list("pk", flat=True))
        regras = {
            "piscina": lambda o: any(
                k.startswith(("piscina", "c-piscina")) for k in o.features
            ),
            "espaco-gourmet": lambda o: o.features
            & {"espaco-gourmet", "c-espaco-gourmet"},
            "quintal": lambda o: "quintal" in o.tags,
            "para-investir": lambda o: o.investir,
            "mobiliados-para-alugar": lambda o: "mobiliado" in o.tags
            and "aluguel" in o.disponiveis,
        }
        itens = [
            o
            for o in itens
            if o.pk not in excluir and regras.get(colecao, lambda o: True)(o)
        ]
    codigos = {v.strip() for v in p.get("codigo", "").split(",") if v.strip()}
    if codigos:
        itens = [o for o in itens if o.codigo in codigos]
        p = type(p)()
    mod = p.get("negociacao", "")
    if mod not in ("", "venda", "aluguel"):
        erro.append("Negociação inválida.")
        mod = ""
    if colecao == "mobiliados-para-alugar":
        if mod == "venda":
            itens = []
        mod = "aluguel"
    ordem_por = p.get("ordem", "")
    limites = {}
    for k in ("preco", "area"):
        try:
            for f in ("min", "max"):
                v = p.get(k + "_" + f)
                if v:
                    if not re.fullmatch(r"\d{1,12}([.,]\d{1,2})?", v):
                        raise ValueError
                    limites[k + f] = Decimal(v.replace(",", "."))
            if limites.get(k + "min", 0) > limites.get(k + "max", 10**14):
                raise ValueError
        except ValueError:
            erro.append(
                "Confira a faixa de " + ("preço" if k == "preco" else "área") + "."
            )
    if not mod and (
        "precomin" in limites
        or "precomax" in limites
        or ordem_por in ("menor", "maior")
    ):
        erro.append("Escolha comprar ou alugar para comparar preços.")

    def faixa(k, v):
        if k + "min" not in limites and k + "max" not in limites:
            return True
        return v != None and limites.get(k + "min", 0) <= v <= limites.get(
            k + "max", 10**14
        )

    grupos = ["tipo", "bairro", "quartos", "suites", "vagas"]
    selecao = {k: set(p.getlist(k)) for k in grupos}
    lote = (
        selecao["tipo"]
        and not Tipo.objects.filter(slug__in=selecao["tipo"])
        .exclude(categoria="lote")
        .exists()
    )
    if lote:
        for k in grupos[2:]:
            selecao[k].clear()
    attrs = set(p.getlist("atributo"))
    cont = Counter()
    ruas = set()
    predios = set()
    res = []
    for o in itens:
        if mod and mod not in o.disponiveis:
            continue
        x = selecionar(o, mod or (ordem[o.pk] if colecao == "stories" else ""))
        if colecao == "em-alta" and x.delta <= 0:
            continue
        a = x.opcoes[0]
        mensal = mod == "aluguel" and p.get("mensal")
        if not faixa(
            "preco", (None if a.incompleto else a.mensal) if mensal else a.preco
        ) or not faixa("area", o.area[0]):
            continue
        if (
            not lote
            and p.get("banheiros")
            and (
                not o.banheiros
                or not p["banheiros"].isdigit()
                or len(p["banheiros"]) > 2
                or o.banheiros < int(p["banheiros"])
            )
        ):
            continue
        valores = {"tipo": o.tipo.slug, "bairro": o.bairro.slug}
        for k in grupos[2:]:
            v = getattr(o, k)
            if v != None:
                valores[k] = str(min(v, 4))
        falhas = {k for k in grupos if selecao[k] and valores.get(k) not in selecao[k]}
        if not attrs <= o.features:
            falhas.add("atributo")
        rua = o.rua if o.mostrar == "rua" else ""
        predio = o.predio.titulo if o.predio else ""
        for k, v in [("rua", rua), ("condominio", predio)]:
            if slugify(p.get(k, "")) not in slugify(v):
                falhas.add(k)
        if not falhas:
            res.append(x)
        if facetas:
            if not falhas - {"rua"} and rua:
                ruas.add(rua)
            if not falhas - {"condominio"} and predio:
                predios.add(predio)
            for k, v in valores.items():
                if not falhas - {k}:
                    cont[k + ":" + v] += 1
            if not falhas:
                cont.update("atributo:" + v for v in o.features)
    if ordem_por in ["menor", "maior"] and mod:
        res.sort(
            key=lambda o: o.opcoes[0].mensal if mensal else o.opcoes[0].preco,
            reverse=ordem_por == "maior",
        )
    elif ordem_por == "local":
        res.sort(key=lambda o: (o.bairro.cidade, o.bairro.nome, o.endereco))
    elif ordem_por == "popular":
        res.sort(key=lambda o: -o.volume)
    elif not ordem_por and colecao == "em-alta":
        res.sort(key=lambda o: (-o.delta, -o.volume))
    if not ordem_por and colecao:
        res.sort(key=lambda o: o.pk not in destaques)
    elif not ordem_por:
        res.sort(key=lambda o: not o.destaque)
    return dict(
        itens=[] if erro else res,
        total=0 if erro else len(res),
        contagens=dict(cont),
        area="Área do terreno" if lote else "Área de referência",
        erros=erro,
        ruas=sorted(ruas),
        predios=sorted(predios),
    )
