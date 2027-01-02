from django.db.models import Q, Exists, OuterRef
from django.utils import timezone
from django.utils.text import slugify
from portal.models import (
    Imovel,
    Condominio,
    Oferta,
    Tipo,
    Caracteristica,
    TermoBusca,
    PreferenciasBusca,
    ExibicaoDemo,
)
from portal.catalogo import publicados
from .interpretador import Lexico, palavras, normal
from difflib import SequenceMatcher


def construir(entrada=""):
    hoje = timezone.localdate()
    demo = ExibicaoDemo.habilitada()
    lex = Lexico(
        margem=(PreferenciasBusca.objects.first() or PreferenciasBusca()).margem
    )
    ofertas = Oferta.objects.filter(
        imovel_id=OuterRef("pk"), situacao="disponível", preco__gt=0
    ).filter(Q(inicio=None) | Q(inicio__lte=hoje), Q(fim=None) | Q(fim__gte=hoje))
    qs = publicados(Imovel, demo).filter(Exists(ofertas), tipo__ativo=True)
    cs = publicados(Condominio, demo).filter(pk__in=qs.values("condominio_id"))
    entidades = {}
    for id, nome, sl in cs.values_list("pk", "titulo", "slug"):
        lex.incluir(nome, "predio", sl, 101)
        entidades["condominio", id] = ("predio", sl)
        curto = palavras(nome).removesuffix(" residencial")
        if curto != palavras(nome):
            lex.incluir(curto, "predio", sl)
        if curto == "golden green":
            lex.incluir("golden grin", "predio", sl)
    for id, nome, sl, sinonimos, cidade in qs.values_list(
        "bairro_id",
        "bairro__nome",
        "bairro__slug",
        "bairro__sinonimos",
        "bairro__cidade",
    ).distinct():
        lex.incluir(nome, "bairro", sl, 101)
        lex.incluir(cidade, "cidade", slugify(cidade))
        entidades["bairro", id] = ("bairro", sl)
        simples = nome.removesuffix(" (demo)")
        if nome != simples:
            lex.incluir(simples, "bairro", sl)
        for x in sinonimos.replace(";", ",").split(","):
            lex.incluir(x, "bairro", sl)
        if palavras(simples) == "comary":
            lex.incluir("comari", "bairro", sl)
    for rua in (
        qs.filter(mostrar="rua")
        .exclude(rua="")
        .values_list("rua", flat=True)
        .distinct()
    ):
        lex.incluir(rua, "via", slugify(rua))
    for id, nome, slug, plural in Tipo.objects.filter(ativo=True).values_list(
        "id", "nome", "slug", "plural"
    ):
        lex.incluir(nome, "tipo", slug, 101)
        lex.incluir(plural, "tipo", slug)
        entidades["tipo", id] = ("tipo", slug)
        for x in {
            "apartamento": ["apto", "ap", "apt", "apê"],
            "casa": ["residência"],
            "loteterreno": ["terreno", "lote"],
            "studio": ["estúdio"],
            "quitinete": ["kitnet"],
            "sala": ["sala comercial"],
        }.get(slug, []):
            lex.incluir(x, "tipo", slug)
    for id, nome, slug, grupo in Caracteristica.objects.filter(
        filtrar=True
    ).values_list("id", "nome", "slug", "grupo"):
        lex.incluir(nome, "atributo", slug, 101 if grupo == "privativa" else 100)
        entidades["atributo", id] = ("atributo", slug)
        if slug == "c-portaria":
            lex.incluir("portaria 24 horas", "atributo", slug)
        if slug == "aceita-pet":
            lex.incluir("aceita pets", "atributo", slug)
        if slug == "mobiliado":
            lex.incluir("mobiliada", "atributo", slug)
    lex.incluir("em condomínio", "atributo", "em-condominio")
    lex.incluir("piscina no condomínio", "atributo", "c-piscina")
    for a in TermoBusca.objects.filter(ativo=True).order_by("-prioridade", "pk"):
        for k in ("tipo", "bairro", "atributo", "condominio"):
            dest = entidades.get((k, getattr(a, k + "_id")))
            if not dest:
                continue
            if a.peso:
                lex.conceitos.setdefault(a.normalizado, []).append((dest[1], a.peso))
                lex.incluir(a.termo, "conceito", a.normalizado, a.prioridade)
            else:
                lex.incluir(a.termo, *dest, a.prioridade)
    import re

    chave = re.search(
        r"(?:#|\b(?:codigo|cod|ref|referencia)\b\.?\s*#?)\s*([a-z0-9_-]+)",
        normal(entrada),
    )
    prefixo = chave[1] if chave else entrada.strip().lstrip("#")
    if not re.fullmatch(r"[\w-]{1,30}", prefixo):
        return lex
    for codigo, slug in (
        qs.filter(codigo__istartswith=prefixo[:30])
        .order_by("codigo")
        .values_list("codigo", "slug")[:60]
    ):
        lex.codigos[codigo.upper()] = f"/imovel/{codigo}/{slug}/"
    return lex


def sugerir(prefixo, lex):
    q = palavras(prefixo)
    if len(q) < 2:
        return []
    encontrados = {}
    for codigo, url in lex.codigos.items():
        if codigo.startswith(prefixo.lstrip("#").upper()):
            encontrados[url] = (
                0 if codigo == prefixo.lstrip("#").upper() else 2,
                {"nome": "#" + codigo, "grupo": "Código", "url": url},
            )
        if len(encontrados) >= 50:
            break
    grupos = {
        "tipo": "Tipo",
        "bairro": "Bairro",
        "via": "Rua",
        "predio": "Condomínio",
        "atributo": "Característica",
        "cidade": "Cidade",
        "conceito": "Preferência",
    }
    for i, (s, entries) in enumerate(lex.termos.items()):
        if s == q:
            rank = 1
        elif s.startswith(q):
            rank = 2
        elif any(w.startswith(q) for w in s.split()):
            rank = 3
        elif (
            len(q) >= 5
            and i < 200
            and s[0] == q[0]
            and abs(len(s) - len(q)) <= 2
            and SequenceMatcher(None, q, s).ratio() >= 0.78
        ):
            rank = 6
        else:
            continue
        for k, v, _ in entries:
            nome = lex.nomes[k, v]
            nota = rank + int(palavras(nome) != s)
            if (k, v) not in encontrados or encontrados[k, v][0] > nota:
                encontrados[k, v] = (nota, dict(nome=nome, grupo=grupos[k]))
    return [
        a
        for _, a in sorted(encontrados.values(), key=lambda x: (x[0], x[1]["nome"]))[:8]
    ]
