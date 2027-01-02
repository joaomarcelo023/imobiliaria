from decimal import Decimal
from django.utils.text import slugify
from .interpretador import NUMERICOS, OPS, conflito
import re

MANUAIS = set(
    "codigo negociacao tipo bairro quartos suites vagas banheiros rua condominio preco_min preco_max area_min area_max mensal atributo ordem".split()
)
ENTIDADES = set("tipo bairro predio via atributo cidade".split())
EXTRAS = (
    {"preferir", "ou", "preco_alvo", "base", "predio", "via", "cidade"}
    | {"sem_" + k for k in ENTIDADES}
    | {k + "_" + op for k in NUMERICOS for op in OPS}
)
CHAVES = MANUAIS | EXTRAS


def validar(p):
    if sum(len(v) for _, v in p.lists()) > 80:
        return "Reduza a quantidade de opções."
    for k, vs in p.lists():
        for v in vs:
            if not v:
                if k in EXTRAS:
                    return "Critério vazio."
                continue
            if len(v) > 250:
                return "Critério muito longo."
            if k == "ordem":
                ok = v in ("recentes", "menor", "maior", "local", "popular")
            elif k == "preferir":
                ok = re.fullmatch(r"[\w-]+:-?(?:[1-9]\d?|100)", v)
            elif k == "ou":
                ok = re.fullmatch(r"[\w-]+(?:\|[\w-]+){1,7}", v)
            elif k == "base":
                ok = v == "condominio"
            elif k == "mensal":
                ok = v in ("on", "1")
            elif k in ENTIDADES or k.startswith("sem_"):
                ok = re.fullmatch(r"[\w-]+", v)
            elif k in ("quartos", "vagas", "suites", "banheiros"):
                ok = re.fullmatch(r"[0-9]{1,3}", v)
            elif k == "negociacao":
                ok = v in ("venda", "aluguel")
            elif k in EXTRAS or k in ["area_min", "area_max", "preco_min", "preco_max"]:
                ok = re.fullmatch(r"\d{1,12}(?:[.,]\d{1,2})?", v)
            else:
                continue
            if not ok:
                return "Revise os valores dos filtros."
    if p.get("mensal") and p.get("base"):
        return "Escolha apenas uma base de custo mensal."
    if any(p.get(k) for k in ["mensal", "base"]) and p.get("negociacao") != "aluguel":
        return "Escolha aluguel para comparar custos mensais."
    if not p.get("negociacao") and any(
        k.startswith("preco_") and p.get(k) for k in CHAVES
    ):
        return "Escolha comprar ou alugar para comparar preços."
    if conflito(
        {
            k: [v.replace(",", ".") for v in vs if v]
            for k, vs in p.lists()
            if k in CHAVES and any(vs)
        }
    ):
        return "Há limites ou características incompatíveis."
    return ""


def custo(a, p):
    if a.modalidade != "aluguel":
        return a.preco
    if p.get("mensal"):
        return None if a.incompleto else a.mensal
    if p.get("base") == "condominio":
        _, regra, v = next(iter(a.despesas))
        return None if regra == "desconhecido" else a.preco + (v or 0)
    return a.preco


def avaliar(o, p, preco):
    valores = {
        "tipo": o.tipo.slug,
        "bairro": o.bairro.slug,
        "predio": o.predio.slug if o.predio else "",
        "via": slugify(o.rua) if o.mostrar == "rua" else "",
        "cidade": slugify(o.bairro.cidade),
    }
    for k, v in valores.items():
        if k not in ("tipo", "bairro") and p.get(k) and v not in p.getlist(k):
            return False
        if v in p.getlist("sem_" + k):
            return False
    for k in NUMERICOS:
        v = preco if k == "preco" else o.area[0] if k == "area" else getattr(o, k)
        for op in OPS:
            key = k + "_" + op
            if not p.get(key):
                continue
            if v is None:
                return False
            x = Decimal(p[key].replace(",", "."))
            if (
                op == "min"
                and v < x
                or op == "max"
                and v > x
                or op == "gt"
                and v <= x
                or op == "lt"
                and v >= x
                or op == "eq"
                and all(v != Decimal(a.replace(",", ".")) for a in p.getlist(key) if a)
            ):
                return False
    if any(not set(g.split("|")) & o.features for g in p.getlist("ou")):
        return False
    desconhecido = False
    for tag in p.getlist("sem_atributo"):
        if tag in o.features:
            return False
        if tag not in o.negativos:
            desconhecido = True
    if desconhecido:
        return None
    o.pontos = 0
    o.motivos = []
    for pref in p.getlist("preferir"):
        tag, peso = pref.split(":")
        if tag in o.features:
            o.pontos += int(peso)
            if int(peso) > 0:
                o.motivos.append(tag.removeprefix("c-").replace("-", " "))
    return True
