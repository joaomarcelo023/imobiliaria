from statistics import median
from time import perf_counter
from django.core.management.base import BaseCommand
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.http import QueryDict
from portal.pesquisa.lexico import construir, sugerir
from portal.pesquisa.interpretador import interpretar
from portal.catalogo import catalogo, buscar


class Command(BaseCommand):
    help = "Mede consultas de leitura sem gravar métricas ou dados no catálogo."

    def handle(self, **kw):
        frase = "comprar casa no Alto ou Comary pelo menos três quartos até 1,2 milhão sem piscina de preferência com lareira"
        lex = construir(frase)
        p = QueryDict("negociacao=venda&tipo=casa&preco_max=1200000.00")
        self.stdout.write(f"{len(catalogo()[0])} imóveis, {connection.vendor}")
        for nome, fn in [
            ("interpretador", lambda: interpretar(frase, lex)),
            ("sugestões", lambda: sugerir("ap", construir("ap"))),
            ("consulta", lambda: buscar(catalogo()[0], p)),
            ("contagem", lambda: buscar(catalogo()[0], p, facetas=True)),
        ]:
            with CaptureQueriesContext(connection) as queries:
                fn()
            tempos = []
            for i in range(40):
                inicio = perf_counter()
                fn()
                tempos.append((perf_counter() - inicio) * 1000)
            self.stdout.write(
                f"{nome} mediana {median(tempos):.2f} p95 {sorted(tempos)[37]:.2f} ms, SQL {len(queries)}"
            )
