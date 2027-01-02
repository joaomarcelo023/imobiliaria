from django.core.cache import cache
from django.core import signing
from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.models import F
from django.http import JsonResponse, QueryDict
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.views.decorators.debug import sensitive_post_parameters
from decimal import Decimal, ROUND_HALF_UP
from portal.catalogo import catalogo, buscar
from portal.models import Configuracao, Colecao, MetricaBusca
from portal.templatetags.ui import reais
from .interpretador import interpretar
from .lexico import construir, sugerir
from .criterios import CHAVES, MANUAIS, validar
from hashlib import sha256
from time import time
import re


def limite(request, n):
    chave = sha256(request.META.get("CSRF_COOKIE", "").encode()).hexdigest()[:24]
    k = f"busca:{request.path}:{chave}:{int(time()//60)}"
    cache.add(k, 0, 65)
    try:
        return cache.incr(k) > n
    except ValueError:
        return False


def limpar(p):
    q = QueryDict("", mutable=True)
    for k in sorted(CHAVES):
        vs = [v for v in p.getlist(k) if v]
        if vs:
            q.setlist(k, list(dict.fromkeys(vs)))
    return q


def estado(p, colecao):
    return signing.dumps((limpar(p).urlencode(), colecao), salt="busca", compress=True)


def url_lista(q, c):
    return (f"/selecao/{c}/" if c else "/imoveis/") + ("?" + q.urlencode() if q else "")


def texto_chip(k, v):
    def nome(a):
        return (
            "condomínio fechado"
            if a == "c-condominio-fechado"
            else a.removeprefix("c-").replace("-", " ")
            + (
                " no condomínio"
                if a.startswith("c-")
                else " privativa" if a == "piscina" else ""
            )
        )

    if k == "tipo" and v == "loteterreno":
        return "Lote ou terreno"
    if k == "negociacao":
        return "Comprar" if v == "venda" else "Alugar"
    if k == "preferir":
        return ("Evitar " if ":-" in v else "Preferência por ") + nome(v.split(":")[0])
    if k == "ou":
        return " ou ".join(map(nome, v.split("|"))).capitalize()
    if k == "mensal":
        return "Custo mensal completo"
    if k == "base":
        return "Aluguel + condomínio"
    if k == "atributo":
        return (
            nome(v).capitalize()
            if v != "c-condominio-fechado"
            else "Condomínio fechado"
        )
    if k.startswith("sem_"):
        return ("Sem " if k == "sem_atributo" else "Exceto ") + nome(v)
    if k in ("tipo", "bairro", "predio", "via", "cidade", "rua", "condominio"):
        return v.replace("-", " ").title()
    if k == "codigo":
        return "#" + v
    campo, _, op = k.partition("_")
    legenda = {
        "min": "A partir de ",
        "max": "Até ",
        "gt": "Mais de ",
        "lt": "Menos de ",
        "eq": "",
        "alvo": "Por volta de ",
    }.get(op, "")
    try:
        if campo == "preco":
            if not re.fullmatch(r"[0-9]{1,12}(?:[.,][0-9]{1,2})?", v):
                return "Preço inválido"
            return legenda + reais(Decimal(v.replace(",", ".")))
    except ArithmeticError:
        return "Preço inválido"
    if campo in ("area", "privativa", "construida", "terreno"):
        return (
            legenda
            + v
            + " m² "
            + {
                "area": "",
                "privativa": "privativos",
                "construida": "construídos",
                "terreno": "de terreno",
            }[campo]
        )
    if not op and v == "4":
        v += "+"
    if not op and campo == "banheiros":
        legenda = "A partir de "
    if v == "0" and campo == "vagas":
        return "Sem vaga"
    return legenda + v + " " + ("suítes" if campo == "suites" else campo)


def resumo(q):
    return [texto_chip(k, v) for k, vs in q.lists() for v in vs if v and k != "ordem"]


def retirar(p, k, v):
    q = p.copy()
    q.pop("page", None)
    vs = [x for x in q.getlist(k) if x != v]
    if vs:
        q.setlist(k, vs)
    else:
        q.pop(k, None)
    if k == "negociacao":
        for key in list(q):
            if key.startswith("preco_") or key in ("mensal", "base"):
                q.pop(key)
    if k in ("preco_max", "preco_min"):
        q.pop("preco_alvo", None)
    if k == "preco_alvo":
        for key in ["preco_min", "preco_max"]:
            q.pop(key, None)
    return q


def apresentacao(itens, p, c, total):
    chips = []
    extras = []
    alternativas = []
    testes = 0
    for k, vs in p.lists():
        if k not in CHAVES or k == "ordem":
            continue
        for v in set(vs):
            if not v:
                continue
            nome = texto_chip(k, v)
            q = retirar(p, k, v)
            chips.append((nome, url_lista(q, c)))
            if k not in MANUAIS:
                extras.append((k, v, nome))
            if (
                not total
                and testes < 4
                and len(alternativas) < 3
                and not k.startswith(
                    (
                        "sem_",
                        "preco",
                        "negociacao",
                        "base",
                        "mensal",
                        "codigo",
                        "preferir",
                    )
                )
                and "acessibilidade" not in v
            ):
                testes += 1
                qtd = buscar(itens, q, c)["total"]
                if qtd:
                    alternativas.append((nome, qtd, url_lista(q, c)))
    teto = None
    ampliar = None
    if "piscina" in p.getlist("sem_atributo") and "c-piscina" not in p.getlist(
        "sem_atributo"
    ) + p.getlist("atributo"):
        q = p.copy()
        q.pop("page", None)
        q.appendlist("sem_atributo", "c-piscina")
        ampliar = url_lista(q, c)
    if (
        not total
        and testes < 5
        and len(alternativas) < 3
        and p.get("preco_max")
        and not p.get("preco_alvo")
        and not validar(p)
    ):
        q = p.copy()
        q.pop("page", None)
        valor = (Decimal(p["preco_max"].replace(",", ".")) * Decimal("1.10")).quantize(
            Decimal(".01"), ROUND_HALF_UP
        )
        q["preco_max"] = str(valor)
        qtd = buscar(itens, q, c)["total"]
        if qtd:
            teto = (reais(valor), qtd, url_lista(q, c))
    return dict(
        chips=chips,
        extras=extras,
        alternativas=alternativas,
        teto=teto,
        ampliar=ampliar,
        contexto=estado(p, c),
    )


def registrar(request, r, total):
    if request.user.is_staff:
        return
    try:
        with transaction.atomic():
            obj, _ = MetricaBusca.objects.get_or_create(
                dia=timezone.localdate(),
                canal="voz" if request.POST.get("canal") == "voz" else "texto",
                estado=r.estado,
                faixa=(
                    "0"
                    if not total
                    else "1-5" if total <= 5 else "6-20" if total <= 20 else "21+"
                ),
                modalidade=r.filtros.get("negociacao", [""])[0],
            )
            MetricaBusca.objects.filter(pk=obj.pk).update(
                quantidade=F("quantidade") + 1,
                desconhecidos=F("desconhecidos") + len(r.pendencias),
            )
    except DatabaseError:
        pass


@never_cache
@require_POST
@sensitive_post_parameters()
def sugestoes(request):
    if limite(request, 100):
        return JsonResponse([], safe=False, status=429)
    q = request.POST.get("q", "").strip()
    return JsonResponse(
        sugerir(q, construir(q)) if 2 <= len(q) <= 80 else [], safe=False
    )


@never_cache
@sensitive_post_parameters()
def pesquisa(request, simular=False):
    if simular and not (
        request.user.is_active and request.user.is_staff and request.user.is_superuser
    ):
        return redirect("/painel/entrar/?next=/painel/pesquisa/")
    if not simular and request.method != "POST":
        return redirect("/imoveis/")
    cfg = Configuracao.objects.first() or Configuracao()
    entrada = request.POST.get("escolha", request.POST.get("texto", ""))
    contexto = request.POST.get("contexto", "")
    args = dict(
        cfg=cfg,
        simular=simular,
        texto=entrada[:500],
        contexto=contexto,
        canal=request.POST.get("canal", "texto"),
    )

    def exibir(**kw):
        return render(request, "pesquisa/revisao.html", {**args, **kw})

    if request.method != "POST":
        return exibir()
    if limite(request, 35):
        return exibir(aviso="Muitas consultas. Aguarde um minuto e tente novamente.")
    p = QueryDict("")
    c = ""
    if contexto:
        try:
            params, c = signing.loads(contexto, salt="busca")
            p = limpar(QueryDict(params))
            if validar(p) or (
                c and c != "stories" and not Colecao.objects.filter(slug=c).exists()
            ):
                raise ValueError
        except (signing.BadSignature, ValueError):
            return exibir(
                aviso="Filtros inválidos. Inicie uma nova busca.", contexto=""
            )
    if len(entrada) > 500:
        return exibir(aviso="Use no máximo 500 caracteres.")
    if re.match(r"^nova busca\b", entrada, re.I):
        p = QueryDict("")
        c = ""
        entrada = entrada[10:].strip()
        args.update(contexto="", texto=entrada)
    if p.get("codigo") and entrada:
        return exibir(
            aviso="A busca por código abre uma ficha. Comece uma nova pesquisa para usar outros critérios.",
            contexto="",
        )
    if c == "mobiliados-para-alugar" and not p.get("negociacao"):
        p = p.copy()
        p["negociacao"] = "aluguel"
    lex = construir(entrada)
    escolhas = []
    for token in request.POST.getlist("decisao")[:10]:
        try:
            chave, k, v = signing.loads(token, salt="entidade")
        except signing.BadSignature:
            return exibir(aviso="Opção inválida. Tente novamente.")
        correspondencias = [
            item for item in lex.termos.get(chave, []) if item[:2] == (k, v)
        ]
        if not correspondencias:
            return exibir(aviso="Opção indisponível. Revise o pedido.")
        lex.termos[chave] = correspondencias
        escolhas.append(token)
    filtros = dict(p.lists())
    for k, vs in filtros.items():
        if k.split("_")[0] in (
            "quartos",
            "suites",
            "vagas",
            "banheiros",
            "andar",
            "area",
            "preco",
            "privativa",
            "construida",
            "terreno",
        ):
            filtros[k] = [v.replace(",", ".") for v in vs]
    r = interpretar(entrada, lex, filtros)
    args["escolhas"] = escolhas
    grupos = {
        "predio": "Condomínio",
        "bairro": "Bairro",
        "tipo": "Tipo",
        "atributo": "Característica",
        "cidade": "Cidade",
        "via": "Rua",
        "conceito": "Preferência",
    }
    args["ambiguidades"] = [
        (signing.dumps([chave, k, v], salt="entidade"), grupos[k] + " · " + nome)
        for chave, k, v, nome in r.ambiguidades
    ]
    q = QueryDict("", mutable=True)
    for k, vs in sorted(r.filtros.items()):
        if k in CHAVES and vs:
            q.setlist(k, vs)
    problema = validar(q)
    if problema and r.estado in ("pronto", "parcial"):
        r.estado = "pronto"
        r.perguntar(problema)
    url = None
    total = 0
    if r.estado == "pronto" and r.intencao == "abrir_codigo":
        url = ("/previa/" + r.codigo + "/") if simular else lex.codigos[r.codigo]
        total = 1
    elif r.intencao.startswith("proprietario"):
        from portal.views import whatsapp

        msg = cfg.vender if r.intencao == "proprietario_vender" else cfg.alugar
        args["proprietario"] = True
        args["contato"] = whatsapp("" if settings.DEMO else cfg.whatsapp, msg)
    elif r.estado in ("pronto", "parcial") and (q or p):
        total = buscar(catalogo()[0], q, c)["total"]
        url = url_lista(q, c)
    if not simular:
        registrar(request, r, total)
        if url and r.estado == "pronto":
            return redirect(url)
    return exibir(r=r, resumo=resumo(q), url=url, total=total)
