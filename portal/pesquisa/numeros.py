"""Leitura de um único grupo numérico. Nenhuma unidade é presumida."""

from decimal import Decimal
import re

VALORES = {
    k: Decimal(i)
    for i, k in enumerate(
        "zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
    )
}
for base, words in [
    (10, "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa"),
    (
        100,
        "duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos",
    ),
]:
    for i, w in enumerate(words.split(), 2):
        VALORES[w] = Decimal(i * base)
        if base == 100:
            VALORES[w[:-2] + "as"] = VALORES[w]
VALORES.update(
    uma=Decimal(1),
    duas=Decimal(2),
    cem=Decimal(100),
    cento=Decimal(100),
    catorze=Decimal(14),
    meio=Decimal(".5"),
    meia=Decimal(".5"),
)
ESCALA = {"k": 1000, "mil": 1000, "mi": 1000000, "milhao": 1000000, "milhoes": 1000000}


def simples(s):
    if s in VALORES:
        return VALORES[s]
    if not s or not s[0].isdigit():
        return
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", s):
        s = s.replace(".", "")
    if not re.fullmatch(r"\d{1,12}(?:[.,]\d{1,2})?", s):
        raise ValueError
    return Decimal(s.replace(",", "."))


def ler(t, i, faixa=False):
    total = Decimal(0)
    escala = 0
    while True:
        n = simples(t[i])
        if n is None:
            if t[i] != "mil":
                return
            n = Decimal(1)
        else:
            i += 1
        while t[i] == "e" and not faixa:
            v = simples(t[i + 1])
            if v is None or not (
                n >= 100
                and n % 100 == 0
                and v < 100
                or n >= 20
                and n % 10 == 0
                and v < 10
            ):
                break
            n += v
            i += 2
        if t[i] == "virgula" and simples(t[i + 1]) is not None:
            v = simples(t[i + 1])
            if not 0 <= v < 100:
                raise ValueError
            n += v / (10 if v < 10 else 100)
            i += 2
        if t[i] not in ESCALA:
            total += n
            break
        mult = ESCALA[t[i]]
        if escala and mult >= escala:
            raise ValueError
        escala = mult
        total += n * mult
        i += 1
        if t[i] == "e" and not faixa and simples(t[i + 1]) != None:
            if t[i + 1] in ("meio", "meia"):
                total += Decimal("0.5") * mult
                i += 2
                break
            if simples(t[i + 1]) >= mult or t[i + 2] in (
                "m2",
                "metros",
                "metro",
                "quartos",
                "qtos",
                "quarto",
                "vagas",
                "vaga",
                "suites",
                "suite",
                "banheiros",
                "banheiro",
                "andar",
            ):
                break
            i += 1
        elif not faixa and t[i] in VALORES and VALORES[t[i]] >= 100:
            continue
        else:
            break
    if total >= 10**12:
        raise ValueError
    return total, i, escala
