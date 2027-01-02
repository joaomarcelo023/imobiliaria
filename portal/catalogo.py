from .models import *
from django.conf import settings
from django.db.models import Q, Count
from django.http import Http404
from datetime import timedelta
from collections import Counter
from django.utils.text import slugify
from copy import copy
from .pesquisa.criterios import avaliar, custo, validar as validar_parametros


def publicados(model, exibir_demo, leve=False):
    qs = (
        model.objects.filter(situacao="publicado", bairro__isnull=False)
        .exclude(capa="")
        .exclude(slug="")
        .select_related("bairro", "referencia")
        .prefetch_related("atributos", "ausentes")
    )
    if not leve:
        qs = qs.prefetch_related("fotos")
    if not exibir_demo:
        qs = qs.filter(demo=False)
    return qs


def preparar(o, leve=False):
    o.galeria = [
        dict(arquivo=o.capa, alt=o.alt or o.titulo, legenda=o.titulo, foco=o.foco)
    ] + ([] if leve else [f for f in o.fotos.all() if f.ativa])
    o.tags = {x.slug: x.nome for x in o.atributos.all()}
    o.negativos = {x.slug for x in o.ausentes.all()}
    return o


def catalogo(exibir_demo=None, leve=False):
    if exibir_demo is None:
        exibir_demo = ExibicaoDemo.habilitada()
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
    cs = {c.pk: preparar(c, leve) for c in publicados(Condominio, exibir_demo, leve)}
    itens = []
    for o in (
        publicados(Imovel, exibir_demo, leve)
        .filter(tipo__ativo=True)
        .select_related("tipo")
        .prefetch_related("ofertas")
        .order_by("demo", "-publicado", "-pk")
    ):
        o.disponiveis = {a.modalidade: a for a in o.ofertas.all() if a.ativa}
        if not o.disponiveis:
            continue
        preparar(o, leve)
        o.predio = cs.get(o.condominio_id)
        o.features = set(o.tags) | (
            set(o.predio.tags) | {"em-condominio"} if o.predio else set()
        )
        if o.predio:
            o.negativos |= o.predio.negativos
            if {"c-piscina-fria", "c-piscina-aquecida"} <= o.negativos:
                o.negativos.add("c-piscina")
        if {"c-piscina-fria", "c-piscina-aquecida"} & o.features:
            o.features.add("c-piscina")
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
    problema = validar_parametros(p)
    if problema:
        return dict(
            itens=[],
            total=0,
            contagens={},
            area="Área de referência",
            erros=[problema],
            ruas=[],
            predios=[],
            pendentes=[],
        )
    mod = p.get("negociacao", "")
    if mod not in ("", "venda", "aluguel"):
        erro.append("Negociação inválida.")
        mod = ""
    if colecao == "mobiliados-para-alugar":
        if mod == "venda":
            itens = []
        mod = "aluguel"
    ordem_por = p.get("ordem", "")
    if not mod and ordem_por in ("menor", "maior"):
        erro.append("Escolha comprar ou alugar para comparar preços.")

    grupos = ["tipo", "bairro", "quartos", "suites", "vagas"]
    selecao = {k: set(filter(None, p.getlist(k))) for k in grupos}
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
    pendentes = []
    for o in itens:
        if mod and mod not in o.disponiveis:
            continue
        x = selecionar(o, mod or (ordem[o.pk] if colecao == "stories" else ""))
        if colecao == "em-alta" and x.delta <= 0:
            continue
        a = x.opcoes[0]
        x.custo = custo(a, p)
        situacao = avaliar(
            x,
            p,
            (
                x.custo
                if x.custo is not None
                else a.mensal if p.get("mensal") else a.preco
            ),
        )
        if situacao is False:
            continue
        if situacao is None:
            x.pendente = "Característica a confirmar"
        elif x.custo is None:
            x.pendente = "Valor a confirmar"
        else:
            x.pendente = ""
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
        if x.pendente:
            if not falhas:
                pendentes.append(x)
            continue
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
            key=lambda o: o.custo,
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
    if not ordem_por and (p.get("preferir") or p.get("preco_alvo")):
        alvo = (
            Decimal(p["preco_alvo"].replace(",", ".")) if p.get("preco_alvo") else None
        )
        res.sort(key=lambda o: (-o.pontos, abs(o.custo - alvo) if alvo else 0))
    return dict(
        pendentes=pendentes,
        itens=[] if erro else res,
        total=0 if erro else len(res),
        contagens=dict(cont),
        area="Área do terreno" if lote else "Área de referência",
        erros=erro,
        ruas=sorted(ruas),
        predios=sorted(predios),
    )
