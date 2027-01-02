"""Gramática de busca sem dependência do Django ou acesso à rede."""

import re, unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from difflib import SequenceMatcher
from .numeros import ler, VALORES


def normal(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", s.casefold())
        if not unicodedata.combining(c)
    )


def palavras(s):
    return " ".join(re.findall(r"[a-z0-9]+", normal(s)))


@dataclass
class Lexico:
    termos: dict = field(default_factory=dict)
    codigos: dict = field(default_factory=dict)
    nomes: dict = field(default_factory=dict)
    conceitos: dict = field(default_factory=dict)
    margem: int = 10

    def incluir(self, nome, k, v, prioridade=0):
        chave = palavras(nome)
        if not chave:
            return
        atual = self.termos.setdefault(chave, [])
        if atual and atual[0][2] > prioridade:
            return
        if atual and atual[0][2] < prioridade:
            atual.clear()
        if (k, v, prioridade) not in atual:
            atual.append((k, v, prioridade))
        self.nomes.setdefault((k, v), nome)


@dataclass
class Resultado:
    estado: str = "pronto"
    intencao: str = "buscar"
    filtros: dict = field(default_factory=dict)
    tokens: list = field(default_factory=list)
    trechos: list = field(default_factory=list)
    pendencias: list = field(default_factory=list)
    pergunta: str = ""
    opcoes: list = field(default_factory=list)
    codigo: str = ""
    versao: int = 1
    modo: str = "nova"
    ambiguidades: list = field(default_factory=list)

    def perguntar(self, msg, opcoes=()):
        if self.estado == "pronto":
            self.estado = "esclarecer"
            self.pergunta = msg
            self.opcoes = list(opcoes)


UNIDADES = {
    w: k
    for k, ws in [
        ("quartos", "quarto quartos qto qtos q dorm dorms dormitorio dormitorios"),
        ("suites", "suite suites"),
        ("vagas", "vaga vagas vg vgs garagem garagens carros carro"),
        ("banheiros", "banheiro banheiros wc"),
        ("area", "m2 metro metros"),
        ("andar", "andar"),
    ]
    for w in ws.split()
}
OPER = {
    "nao quero menos de": "min",
    "pelo menos": "min",
    "no minimo": "min",
    "a partir de": "min",
    "no maximo": "max",
    "ate": "max",
    "mais de": "gt",
    "acima de": "gt",
    "menos de": "lt",
    "abaixo de": "lt",
    "superior a": "gt",
    "inferior a": "lt",
    "exatamente": "eq",
    "pode aumentar para": "max",
    "aumentar para": "max",
    "entre": "entre",
    "na faixa de": "alvo",
    "por volta de": "alvo",
    "de": "de",
}
MARCAS = {
    "nao faco questao de": "neutro",
    "nao precisa ter": "neutro",
    "tanto faz": "neutro",
    "nao pode faltar": "sim",
    "nao quero": "sem",
    "que nao seja": "sem",
    "fora de": "sem",
    "exceto": "sem",
    "nem": "sem",
    "sem": "sem",
    "prefiro evitar": "evitar",
    "de preferencia": "preferir",
    "preferencia por": "preferir",
    "se possivel": "preferir",
    "seria bom": "preferir",
    "preferencialmente": "preferir",
    "prefiro": "preferir",
    "tirar o filtro de": "tirar",
    "tira o filtro de": "tirar",
    "retirar": "tirar",
    "remover": "tirar",
    "perto": "perto",
    "proximo": "perto",
    "proxima": "perto",
}
NEG = {
    "comprar": "venda",
    "compra": "venda",
    "adquirir": "venda",
    "venda": "venda",
    "alugar": "aluguel",
    "aluguel": "aluguel",
    "locacao": "aluguel",
    "locar": "aluguel",
}
AUX = set(
    "a o os as um uma uns umas agora eu que de da das dos do por em no na nos nas e ou para com sendo ter buscar quero queria procuro preciso estou procurando gostaria imovel imoveis me mostre ver favor so tambem apenas reais real ate bairro rua condominio residencial no mesmo valor preco custa custando no minimo no maximo contar contando incluido incluso incluindo tudo para filtro aumentar pode nesta cidade fica localizado localizada esse essa esta ele ela nao".split()
)
NUMERICOS = (
    "quartos",
    "suites",
    "banheiros",
    "vagas",
    "andar",
    "preco",
    "area",
    "privativa",
    "construida",
    "terreno",
)
OPS = ("min", "max", "gt", "lt", "eq")


def conflito(f):
    for k in NUMERICOS:

        def limite(s, padrao):
            return Decimal(str(f.get(k + "_" + s, [padrao])[0]).replace(",", "."))

        lo = max(limite("min", 0), limite("gt", -1))
        hi = min(limite("max", 10**13), limite("lt", 10**13))
        if lo > hi or lo == hi and (lo == limite("gt", -1) or hi == limite("lt", -1)):
            return True
        if k + "_eq" in f and not any(
            lo <= Decimal(x) <= hi
            and Decimal(x) not in (limite("gt", -1), limite("lt", -1))
            for x in f[k + "_eq"]
        ):
            return True
    q = (
        f.get("quartos_eq")
        or f.get("quartos_max")
        or (f.get("quartos") if "4" not in f.get("quartos", []) else None)
    )
    su = f.get("suites_eq") or f.get("suites_min") or f.get("suites")
    if q and su and min(map(Decimal, su)) > max(map(Decimal, q)):
        return True
    return any(
        set(f.get(k, [])) & set(f.get("sem_" + k, []))
        for k in ["atributo", "bairro", "tipo", "predio", "via"]
    )


def interpretar(texto, lex, contexto=None):
    r = Resultado(modo="refino" if contexto else "nova")
    f = r.filtros = {k: list(v) for k, v in (contexto or {}).items()}
    if len(texto) > 500 or not texto.strip():
        r.estado = "sem_interpretacao"
        r.pergunta = "Escreva um pedido de até 500 caracteres."
        return r
    s = ""
    pos = []
    for idx, c in enumerate(texto):
        p = normal(c)
        s += p
        pos.extend([idx] * len(p))
    matches = list(re.finditer(r"r\$|m2\b|\d+(?:[.,]\d+)*|[a-z]+|[#,+;.!?<>-]", s))
    n = len(matches)
    if n > 100 or "<" in s or ">" in s:
        r.estado = "sem_interpretacao"
        r.pergunta = "Simplifique a frase e use apenas texto."
        return r
    r.tokens = [m[0] for m in matches]
    t = r.tokens + [""] * 12
    usado = set()
    alterados = set()
    novo = False

    def marcar(i, j, regra):
        nonlocal novo
        usado.update(range(i, j))
        novo = True
        a = pos[matches[i].start()]
        b = pos[matches[j - 1].end() - 1] + 1
        r.trechos.append((a, b, regra, texto[a:b]))

    def colocar(k, v, mais=False):
        if k not in alterados and not mais:
            f.pop(k, None)
        alterados.add(k)
        if v not in f.setdefault(k, []):
            f[k].append(v)

    def trecho(i, tabela, maximo=7):
        for j in range(min(i + maximo, n), i, -1):
            nome = " ".join(t[i:j])
            if nome in tabela:
                return j, tabela[nome]
        return i, None

    frase = " ".join(t[:n])
    dono = re.search(
        r"\b(vender|alugar|locar|anunciar|colocar)\s+(?:o )?meu (?:imovel|apartamento|terreno|sitio|studio)|\b(vender|alugar|locar|anunciar|colocar) (?:a )?minha casa|\bsou proprietari[oa]\b",
        frase,
    )
    if dono or re.search(r"\bquero vender\b", frase):
        r.intencao = (
            "proprietario_alugar"
            if re.search("alugar|locar|locacao|aluguel", frase)
            else "proprietario_vender"
        )
        return r
    cod = re.search(
        r"(?:#|\b(?:codigo|cod|ref|referencia)\b\.?\s*#?)\s*([a-z0-9_-]+)", s
    )
    chave = (cod[1] if cod else s.strip()).upper()
    if cod or chave in lex.codigos or chave.isdigit():
        if chave not in lex.codigos:
            r.estado = "codigo_nao_encontrado"
            r.pergunta = "Código indisponível. Confira os dígitos e tente novamente."
            return r
        r.codigo = chave
        r.intencao = "abrir_codigo"
        if cod and set(palavras(s[: cod.start()] + s[cod.end() :]).split()) - AUX:
            r.perguntar(
                "Abrir a ficha pelo código e ignorar os outros critérios?",
                [("#" + chave, "Abrir ficha")],
            )
        return r
    if re.search(r"(?:^|\s|r\$)-\s*\d", s):
        r.perguntar("Use apenas valores positivos.")
        return r
    if re.search(r"\bcom e sem\b", frase):
        r.perguntar("Escolha se quer exigir ou excluir essa característica.")
        return r
    if re.search(r"\b(com tudo|incluindo iptu|custo total|total mensal)\b", frase):
        f["mensal"] = ["on"]
        f.pop("base", None)
    elif re.search(
        r"\b(contando|incluindo|com) (?:o )?condominio(?: incluso| incluido)?\b", frase
    ) and re.search(r"\b(mil|ate|alugar|aluguel|reais)\b", frase):
        f["base"] = ["condominio"]
        f.pop("mensal", None)
    modo = "sim"
    ultimo = None
    i = 0
    while i < n:
        w = t[i]
        j = i
        if w in (",", ";", "."):
            modo = "sim"
            i += 1
            continue
        if w in ("contando", "incluindo") and t[i + 1] in ("iptu", "condominio"):
            usado.update((i, i + 1))
            i += 2
            continue
        if w in NEG:
            v = NEG[w]
            if "negociacao" in alterados and f["negociacao"] != [v]:
                r.perguntar("Escolha apenas uma negociação para comparar preços.")
            colocar("negociacao", v)
            marcar(i, i + 1, "negociação")
            i += 1
            continue
        fim, marca = trecho(i, MARCAS)
        if marca and t[i : i + 4] != ["nao", "quero", "menos", "de"]:
            modo = marca
            usado.update(range(i, fim))
            i = fim
            continue
        if w == "com" and modo in ("sem", "neutro", "perto"):
            modo = "sim"

        if modo == "sem" and w in ("vaga", "vagas", "garagem"):
            colocar("vagas", "0")
            marcar(i, i + 1, "sem vaga")
            modo = "sim"
            i += 1
            continue
        if (
            w in ("primeiro", "segundo", "terceiro", "quarto", "quinto", "sexto")
            and t[i + 1] == "andar"
        ):
            colocar(
                "andar_eq",
                str(
                    "primeiro segundo terceiro quarto quinto sexto".split().index(w) + 1
                ),
            )
            marcar(i, i + 2, "andar")
            i += 2
            continue
        fim, entries = trecho(i, lex.termos, 10)
        if entries and w not in ("um", "uma") and (not w[0].isdigit() or fim > i + 1):
            if modo == "perto":
                r.pendencias.append("Proximidade de " + " ".join(t[i:fim]))
                usado.update(range(i, fim))
                modo = "sim"
                i = fim
                continue
            if len(entries) > 1:
                r.perguntar("Qual local ou característica você quis dizer?")
                r.ambiguidades = [
                    (" ".join(t[i:fim]), k, v, lex.nomes[(k, v)])
                    for k, v, _ in entries[:5]
                ]
                return r
            k, v, _ = entries[0]
            if k == "atributo":
                if t[fim : fim + 2] == ["no", "condominio"] or t[fim] == "coletiva":
                    v = "c-" + v.removeprefix("c-")
                    fim += 2 if t[fim] == "no" else 1
                elif t[fim] in ("privativa", "privativo"):
                    v = v.removeprefix("c-")
                    fim += 1
                if ("atributo", v) not in lex.nomes:
                    r.pendencias.append(" ".join(t[i:fim]))
                    usado.update(range(i, fim))
                    i = fim
                    modo = "sim"
                    continue
            if k == "conceito" and modo in ("sem", "evitar", "neutro", "tirar"):
                r.pendencias.append(" ".join(t[i:fim]))
            elif k == "conceito":
                for a, peso in lex.conceitos[v]:
                    colocar("preferir", a + ":" + str(peso), True)
            elif modo in ("neutro", "tirar"):
                retirou = False
                for key in (k, "sem_" + k, "preferir", "ou"):
                    if key in f:
                        antes = len(f[key])
                        f[key] = [
                            x for x in f[key] if v not in x.split(":")[0].split("|")
                        ]
                        retirou |= len(f[key]) < antes
                        if not f[key]:
                            del f[key]
                if modo == "tirar" and not retirou:
                    r.perguntar(
                        "Não encontrei esse filtro. Revise os critérios da busca."
                    )
            elif k == "atributo" and modo in ("preferir", "evitar"):
                colocar("preferir", v + (":-1" if modo == "evitar" else ":1"), True)
            elif (
                k == "atributo"
                and i
                and t[i - 1] == "ou"
                and ultimo
                and ultimo in f.get("atributo", [])
            ):
                f["atributo"].remove(ultimo)
                if not f["atributo"]:
                    del f["atributo"]
                colocar("ou", ultimo + "|" + v, True)
            else:
                key = ("sem_" if modo == "sem" else "") + k
                colocar(key, v, k == "atributo" or modo == "sem" or "tambem" in t[:i])
                ultimo = v if k == "atributo" else None
            marcar(i, fim, k)
            if t[fim] != "nem":
                modo = "sim"
            i = fim
            continue
        j, op = trecho(i, OPER)
        if t[j] == "uns":
            j += 1
            op = op or "alvo"
        moeda = t[j] == "r$"
        if moeda:
            j += 1
        if t[j : j + 2] == ["garagem", "para"]:
            j += 2
        if t[j] in VALORES or t[j] == "mil" or t[j][:1].isdigit():
            try:
                valor, h, escala = ler(t, j, op == "entre")
                segundo = None
                conjunto = t[h] == "ou"
                if (
                    conjunto
                    or (op == "entre" and t[h] == "e")
                    or (op == "de" and t[h] == "a")
                ):
                    z = h + 1 + (t[h + 1] == "r$")
                    outro = ler(t, z)
                    if outro:
                        segundo, h, esc2 = outro
                        if not escala and esc2 and not conjunto:
                            valor *= esc2
                        escala = escala or esc2
                if t[h] == "+" or t[h : h + 2] == ["ou", "mais"]:
                    op = "min"
                    h += 1 if t[h] == "+" else 2
                k = UNIDADES.get(t[h])
                if k:
                    h += 1
                    if k == "area":
                        if t[h] in ("quadrados", "quadrado"):
                            h += 1
                        if t[h] == "de" and t[h + 1] in (
                            "area",
                            "privativa",
                            "construida",
                            "terreno",
                        ):
                            h += 1
                        if t[h] == "area":
                            h += 1
                        if t[h] in ("privativa", "construida", "terreno"):
                            k = t[h]
                            h += 1
                elif (
                    moeda
                    or escala
                    or t[h] in ("real", "reais")
                    or op not in (None, "de")
                    or valor >= 100
                    and op == "de"
                ):
                    k = "preco"
                    if t[h] in ("real", "reais"):
                        h += 1
                if not k:
                    i += 1
                    continue
                if modo in ("sem", "perto"):
                    r.perguntar(
                        "Especifique um limite com “até”, “mais de” ou “menos de”."
                    )
                    return r
                if "aumentar" in t[i:j] and not any(
                    key.startswith(k + "_") for key in f
                ):
                    r.perguntar(
                        "Qual é o limite inicial? Use “até” para definir um novo teto."
                    )
                    return r
                if k in ("quartos", "suites", "andar", "vagas", "banheiros"):
                    if any(x != int(x) or x > 999 for x in (valor, segundo or 0)):
                        raise ValueError
                    valor = Decimal(int(valor))
                    if segundo is not None:
                        segundo = Decimal(int(segundo))
                if k == "preco" and (valor <= 0 or segundo == 0):
                    raise ValueError
                if op == "entre" and segundo is None:
                    raise ValueError
                if segundo is not None and not conjunto and valor > segundo:
                    raise ValueError
                if k not in alterados:
                    for sufixo in OPS:
                        if "aumentar" not in t[:j] or sufixo != "min":
                            f.pop(k + "_" + sufixo, None)
                    f.pop(k, None)
                    f.pop(k + "_alvo", None)
                alterados.add(k)

                def numero(oper, x):
                    v = (
                        format(
                            x.quantize(Decimal(".01"), rounding=ROUND_HALF_UP), ".2f"
                        )
                        if k == "preco"
                        else format(x, "f")
                    )
                    key = k + "_" + oper
                    if (
                        k in ("quartos", "suites", "vagas")
                        and oper == "eq"
                        and x < 4
                        and (x or k == "vagas")
                    ):
                        key = k
                    if key in f and oper != "eq":
                        v = (min if oper in ("max", "lt") else max)(
                            v, f[key][0], key=Decimal
                        )
                        f.pop(key)
                    colocar(key, v)

                if conjunto and segundo is not None:
                    if max(valor, segundo) >= 4:
                        colocar(k + "_eq", str(valor))
                        colocar(k + "_eq", str(segundo))
                    else:
                        numero("eq", valor)
                        numero("eq", segundo)
                elif segundo is not None:
                    numero("min", valor)
                    numero("max", segundo)
                elif k == "preco" and op in (None, "de", "alvo"):
                    margem = Decimal(lex.margem) / 100
                    numero("min", valor * (1 - margem))
                    numero("max", valor * (1 + margem))
                    numero("alvo", valor)
                else:
                    numero(op if op in OPS else "eq", valor)
                marcar(i, h, k)
                i = h
                continue
            except (ValueError, ArithmeticError):
                r.perguntar("Confira os números e os limites da faixa.")
                return r
        i += 1
    if conflito(f) or (
        "casa" not in f.get("tipo", [])
        and f.get("tipo") == ["loteterreno"]
        and any(k.startswith(("quartos", "suites", "banheiros")) for k in f)
    ):
        r.perguntar(
            "Há critérios incompatíveis. Revise os limites, os cômodos ou as exclusões."
        )
    elif any(k.startswith("preco_") for k in f) and not f.get("negociacao"):
        r.perguntar(
            "Você quer comprar ou alugar?",
            [(v + " " + texto, v.capitalize()) for v in ("comprar", "alugar")],
        )
    elif f.get("negociacao") == ["venda"] and ("mensal" in f or "base" in f):
        r.perguntar("O custo mensal é usado para locação. Revise a negociação.")
    for i, w in enumerate(r.tokens):
        if i in usado or w in AUX or w in ",;.!?" or w in ("r$",):
            continue
        if len(w) >= 5 and w.isalpha() and r.estado == "pronto":
            pontos = sorted(
                (
                    (SequenceMatcher(None, w, a).ratio(), a)
                    for a in list(lex.termos)[:350]
                    if a[0] == w[0] and abs(len(w) - len(a)) < 3
                ),
                reverse=True,
            )
            if pontos and pontos[0][0] >= 0.75:
                a = pos[matches[i].start()]
                b = pos[matches[i].end() - 1] + 1
                r.perguntar(
                    "Você quis dizer…?",
                    [
                        (texto[:a] + x + texto[b:], x.title())
                        for score, x in pontos[:3]
                        if score >= 0.75
                    ]
                    + [(texto[:a] + texto[b:], "Ignorar este termo")],
                )
        r.pendencias.append(
            texto[pos[matches[i].start()] : pos[matches[i].end() - 1] + 1]
        )
    if r.estado == "pronto":
        if (
            not novo
            or not f
            and not (
                contexto
                and any(w in t for w in ("tirar", "tira", "retirar", "remover"))
            )
        ):
            r.estado = "sem_interpretacao"
            r.pergunta = "Descreva um imóvel, um bairro ou uma característica."
        elif r.pendencias:
            r.estado = "parcial"
    return r
