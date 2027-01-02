import os, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from unittest import skipUnless
from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import TestCase, Client, override_settings
from .models import (
    Imovel,
    Oferta,
    Condominio,
    Caracteristica,
    Tipo,
    TermoBusca,
    MetricaBusca,
    PreferenciasBusca,
)
from .pesquisa.lexico import construir, sugerir
from .pesquisa.interpretador import interpretar

POST = "/pesquisa/interpretar/"


@override_settings(DEMO=True)
class Pesquisa(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        tmp = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.enterClassContext(override_settings(MEDIA_ROOT=Path(tmp)))
        call_command("seed_demo")
        call_command("dicionario")
        Condominio.objects.filter(slug="residencial-cedros").update(
            titulo="Golden Green Residencial", slug="golden-green"
        )
        Imovel.objects.filter(codigo="0001").update(codigo="001548", quartos=2)
        Imovel.objects.filter(codigo="0016").update(
            condominio=Condominio.objects.get(slug="golden-green")
        )
        Imovel.objects.filter(codigo="0009").update(
            situacao="suspenso", rua="Rua Secreta"
        )
        cls.lex = construir("#001548")

    def postar(self, s, **kw):
        return self.client.post(POST, dict(texto=s, **kw))

    def ids(self, s):
        r = self.postar(s)
        self.assertEqual(r.status_code, 302, s)
        page = self.client.get(r.url)
        ids = [o.codigo for o in page.context["cards"]]
        self.assertEqual(
            self.client.get("/api/imoveis/contagem/?" + urlsplit(r.url).query).json()[
                "total"
            ],
            len(ids),
        )
        return ids

    def test_gramatica(self):
        for entrada, esperado in [
            ("1548 m²", "area_eq=1548"),
            ("APÊ em AGRIOES", "tipo=apartamento bairro=agrioes"),
            (
                "apartamento no Alto em andar alto",
                "tipo=apartamento bairro=alto atributo=andar-alto",
            ),
            (
                "terreno no Golden Green até 300 mil para comprar",
                "tipo=loteterreno predio=golden-green preco_max=300000.00 negociacao=venda",
            ),
            (
                "comprar ap 2 qtos em Agriões ou no Alto até 400k",
                "negociacao=venda tipo=apartamento quartos=2 bairro=agrioes,alto preco_max=400000.00",
            ),
            (
                "casa no Comary sem piscina e com lareira",
                "tipo=casa bairro=comary sem_atributo=piscina atributo=lareira",
            ),
            ("não pode faltar elevador", "atributo=c-elevador"),
            ("não quero menos de três quartos", "quartos_min=3"),
            ("três quartos sendo uma suíte e duas vagas", "quartos=3 suites=1 vagas=2"),
            ("dois ou três quartos", "quartos=2,3"),
            ("quatro quartos", "quartos_eq=4"),
            ("quatro ou mais quartos", "quartos_min=4"),
            ("mais de 100 m² e até 150 m²", "area_gt=100 area_max=150"),
            (
                "comprar entre 500 e 800 mil",
                "negociacao=venda preco_min=500000.00 preco_max=800000.00",
            ),
            (
                "comprar casa de 1 milhão com 200 m²",
                "negociacao=venda tipo=casa preco_min=900000.00 preco_alvo=1000000.00 preco_max=1100000.00 area_eq=200",
            ),
            ("alugar até R$ 2.450,90", "negociacao=aluguel preco_max=2450.90"),
            (
                "alugar até 3 mil contando condomínio",
                "negociacao=aluguel preco_max=3000.00 base=condominio",
            ),
            (
                "aluguel até três mil com tudo",
                "negociacao=aluguel preco_max=3000.00 mensal=on",
            ),
            ("quero alugar um imóvel", "negociacao=aluguel"),
            ("piscina ou churrasqueira", "ou=piscina|churrasqueira"),
            ("piscina e churrasqueira", "atributo=piscina,churrasqueira"),
            ("preferência por lareira", "preferir=lareira:1"),
            *[
                ("comprar até " + v, "negociacao=venda preco_max=1200000.00")
                for v in [
                    "um milhão e duzentos mil",
                    "1,2 milhão",
                    "1.2 milhão",
                    "um vírgula dois milhão",
                    "1 milhão e 200 mil",
                ]
            ],
        ]:
            with self.subTest(entrada=entrada):
                r = interpretar(entrada, self.lex)
                esperado = {
                    k: v.split(",")
                    for k, v in (it.split("=") for it in esperado.split())
                }
                self.assertEqual(r.filtros, esperado)
                self.assertEqual(r.estado, "pronto", r)
                resp = self.postar(entrada)
                self.assertEqual(resp.status_code, 302, entrada)
                self.assertEqual(
                    dict(self.client.get(resp.url).wsgi_request.GET.lists()), esperado
                )

    def test_revisao(self):
        for s in [
            "com piscina e sem piscina",
            "casa até 800 mil",
            "até 500 mil e acima de 600 mil",
            "2 quartos 3 suítes",
            "comprar até -1000",
            "comprar 2 quartos e 4 suítes",
        ]:
            self.assertEqual(interpretar(s, self.lex).estado, "esclarecer", s)
        self.assertFalse(interpretar("não faço questão de piscina", self.lex).filtros)
        self.assertEqual(
            interpretar("quero alugar meu imóvel", self.lex).intencao,
            "proprietario_alugar",
        )
        for s in ["apartamento perto do Alto", "apto em bairro inexistente"]:
            self.assertEqual(interpretar(s, self.lex).estado, "parcial")
            self.assertContains(self.postar(s), "Não consegui aplicar")
        for s in ["", "x" * 501, "<script>bad()</script>", "(a+)*" * 200, "9" * 500]:
            self.assertNotContains(self.postar(s), "<script>bad()")
        self.assertEqual(
            Client(enforce_csrf_checks=True).post(POST, {"texto": "ap"}).status_code,
            403,
        )
        for q in [
            "quartos=2.1&suites=2",
            "preferir=",
            "preco_max=1e99999999",
            "area_gt=abc",
            "ou=0",
            "sem_atributo=",
        ]:
            self.assertEqual(self.client.get("/imoveis/?" + q).status_code, 200)

    def test_codigo_e_privacidade(self):
        ficha = Imovel.objects.get(codigo="001548").url
        for s in ["#001548", "código 001548", "001548"]:
            self.assertEqual(self.postar(s).url, ficha)
        self.assertNotIn("Rua Secreta", str(sugerir("secre", self.lex)))
        self.assertContains(self.postar("#0009"), "indisponível")
        self.assertEqual(sugerir("001548", self.lex)[0]["url"], ficha)
        Imovel.objects.filter(codigo="001548").update(situacao="arquivado")
        self.assertContains(self.postar("#001548"), "indisponível")
        self.assertEqual(self.client.get(ficha).status_code, 404)
        self.assertFalse(sugerir("001548", construir("001548")))

    def test_refino(self):
        ctx = ""
        for s in [
            "comprar casa até 1 milhão",
            "só as com piscina",
            "exceto no Alto",
            "pode aumentar para 1 milhão e 200 mil",
            "tirar o filtro de piscina",
        ]:
            r = self.postar(s, contexto=ctx)
            self.assertEqual(r.status_code, 302, s)
            page = self.client.get(r.url)
            ctx = page.context["contexto"]
        self.assertEqual(
            dict(page.wsgi_request.GET.lists()),
            dict(
                negociacao=["venda"],
                tipo=["casa"],
                sem_bairro=["alto"],
                preco_max=["1200000.00"],
            ),
        )
        self.assertEqual(
            self.postar("nova busca apartamento", contexto=ctx).url,
            "/imoveis/?tipo=apartamento",
        )
        self.assertContains(self.postar("casa", contexto=ctx + "x"), "inválidos")

    def test_ofertas(self):
        Oferta.objects.all().delete()
        for codigo, aluguel, taxa in [
            ("001548", 3200, 0),
            ("0002", 2500, 400),
            ("0003", 2800, 500),
        ]:
            o = Imovel.objects.get(codigo=codigo)
            Oferta.objects.create(
                imovel=o,
                modalidade="aluguel",
                preco=aluguel,
                condominio=taxa,
                condominio_regra="separado",
                iptu_regra="desconhecido",
                outros_regra="isento",
            )
            Oferta.objects.create(imovel=o, modalidade="venda", preco=800000)
        self.assertEqual(self.ids("comprar até 400 mil"), [])
        Oferta.objects.filter(imovel__codigo="001548", modalidade="venda").update(
            preco=350000
        )
        self.assertEqual(self.ids("comprar até 400 mil"), ["001548"])
        self.assertEqual(self.ids("alugar até 3 mil contando condomínio"), ["0002"])
        self.assertEqual(self.ids("aluguel até três mil com tudo"), [])
        Oferta.objects.filter(imovel__codigo="0003").update(
            condominio_regra="incluído", iptu_regra="isento"
        )
        self.assertEqual(self.ids("aluguel até três mil com tudo"), ["0003"])

    def test_escopo(self):
        piscina = Caracteristica.objects.get(slug="piscina")
        lareira = Caracteristica.objects.get(slug="lareira")
        o = Imovel.objects.get(codigo="0014")
        o.atributos.set([lareira])
        s = "casa no Comary sem piscina e com lareira"
        self.assertEqual(self.ids(s), [])
        o.ausentes.add(piscina)
        self.assertEqual(self.ids(s), ["0014"])
        self.assertCountEqual(
            self.ids("preferência por lareira"), self.ids("Teresópolis")
        )
        t = TermoBusca.objects.create(termo="castelo", tipo=o.tipo)
        self.assertEqual(self.ids("castelo"), self.ids("casa"))
        t.tipo = Tipo.objects.get(slug="apartamento")
        t.save()
        self.assertEqual(self.ids("castelo"), self.ids("ap"))

    def test_operadores(self):
        for s, valor in [
            ("meio milhão", "500000.00"),
            ("R$ 500.000,00", "500000.00"),
            ("1 milhão e meio", "1500000.00"),
            ("dois mil e quinhentos reais", "2500.00"),
            ("uns 800 mil", "800000.00"),
        ]:
            self.assertEqual(
                interpretar("comprar até " + s, self.lex).filtros["preco_max"], [valor]
            )
        for s in ["de 500 mil a 1 milhão", "de 1 a 1,5 milhão"]:
            self.assertEqual(interpretar("comprar " + s, self.lex).estado, "pronto")
        self.assertEqual(
            interpretar("comprar até 1 milhão e 2 quartos", self.lex).filtros[
                "quartos"
            ],
            ["2"],
        )
        self.assertEqual(
            interpretar("casa térrea aceita pet", self.lex).filtros["atributo"],
            ["terrea", "aceita-pet"],
        )
        self.assertEqual(
            interpretar("agora sem condomínio fechado", self.lex).filtros[
                "sem_atributo"
            ],
            ["c-condominio-fechado"],
        )
        self.assertEqual(
            interpretar("piscina no condomínio", self.lex).filtros["atributo"],
            ["c-piscina"],
        )
        self.assertEqual(
            interpretar("não quero piscina nem churrasqueira", self.lex).filtros[
                "sem_atributo"
            ],
            ["piscina", "churrasqueira"],
        )
        self.assertEqual(
            interpretar(
                "comprar casa de 1 milhão com 200 metros quadrados", self.lex
            ).filtros["area_eq"],
            ["200"],
        )
        self.assertTrue(
            interpretar("boa para receber amigos", self.lex).filtros["preferir"]
        )
        ctx = self.client.get("/imoveis/?atributo=piscina").context["contexto"]
        self.assertEqual(
            self.postar("tirar o filtro de piscina", contexto=ctx).url, "/imoveis/"
        )

    def test_desempate(self):
        for slug in ("casa", "apartamento"):
            TermoBusca.objects.create(termo="lar", tipo=Tipo.objects.get(slug=slug))
        r = self.postar("comprar lar")
        self.assertEqual(len(r.context["ambiguidades"]), 2)
        token = next(t for t, n in r.context["ambiguidades"] if "Casa" in n)
        self.assertEqual(
            self.postar("comprar lar", decisao=token).url,
            "/imoveis/?negociacao=venda&tipo=casa",
        )
        self.assertContains(self.postar("lar", decisao="inválida"), "inválida")

    def test_paginacao(self):
        o = Imovel.objects.get(codigo="0002")
        for i in range(26):
            o.pk = None
            o.codigo = "extra" + str(i)
            o.slug = o.codigo
            o.save()
            Oferta.objects.create(imovel=o, preco=100000 + i, modalidade="venda")
        url = self.postar("comprar casa até 200 mil").url
        p1 = self.client.get(url + "&ordem=menor")
        p2 = self.client.get(url + "&ordem=menor&page=2")
        self.assertEqual(
            [x.codigo for x in list(p1.context["cards"]) + list(p2.context["cards"])],
            ["extra" + str(i) for i in range(26)],
        )
        self.assertIn("page=2", p1.content.decode())
        self.assertTrue(all("page=" not in u for n, u in p2.context["chips"]))
        ctx = self.client.get("/selecao/stories/").context["contexto"]
        self.assertEqual(
            self.postar("casa", contexto=ctx).url, "/selecao/stories/?tipo=casa"
        )

    def test_admin(self):
        self.assertEqual(self.client.get("/painel/pesquisa/").status_code, 302)
        self.client.force_login(get_user_model().objects.create_superuser("gestora"))
        self.assertContains(
            self.client.post("/painel/pesquisa/", {"texto": "casa"}), "Diagnóstico"
        )
        self.assertFalse(MetricaBusca.objects.exists())
        PreferenciasBusca.objects.update(voz="desativada")
        page = self.client.get("/")
        self.assertNotContains(page, 'class="ditar')
        self.assertIn("microphone=()", page["Permissions-Policy"])
