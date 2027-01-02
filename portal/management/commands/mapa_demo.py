from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from portal.models import Imovel, Condominio, Referencia, Oferta


class Command(BaseCommand):
    help = "Adiciona posições fictícias ao catálogo local de demonstração."

    @transaction.atomic
    def handle(self, **kw):
        if settings.PROD or not settings.DEMO:
            raise CommandError("Apenas no ambiente local de demonstração.")
        if Imovel.objects.filter(codigo="DEMO-INATIVO").exists():
            return
        itens = {
            o.codigo: o
            for o in Imovel.objects.filter(demo=True).select_related(
                "bairro", "condominio"
            )
        }
        if not "0001" in itens:
            raise CommandError("Execute seed_demo na base de demonstração.")

        def referencia(slug, nome, bairro, a, b, categoria):
            return Referencia.objects.get_or_create(
                slug=slug,
                defaults=dict(
                    nome=nome,
                    bairro=bairro,
                    lat=a,
                    lng=b,
                    ativa=True,
                    demo=True,
                    fonte="Simulação local",
                    categoria=categoria,
                    aliases="praça teste" if categoria == "lazer" else "",
                ),
            )[0]

        referencia(
            "praca-demo",
            "Praça das Araucárias • fictícia",
            itens["0001"].bairro,
            -22.4167,
            -42.9667,
            "lazer",
        )

        def vazio(o):
            return not (
                o.aprovado_em
                or o.lat_real is not None
                or o.lat_publica is not None
                or o.precisao != "oculta"
                or o.notas_geo
            )

        def definir(o, x, y):
            o.precisao = "aproximada"
            o.exibir_no_mapa = True
            o.lat_publica = -22.4167 + x / 10000
            o.lng_publica = -42.9667 + y / 10000
            o.lat_real = o.lat_publica + 0.0016
            o.lng_real = o.lng_publica - 0.0005
            o.notas_geo = "Simulação de mapa"
            o.confirmar(None)
            o.save()

        c = itens["0001"].condominio
        if c and c.demo and vazio(c):
            definir(c, 24, -32)
        for i, (x, y) in enumerate(
            [
                (24, -32),
                (2, 12),
                (38, 55),
                (24, -32),
                (-32, -89),
                (-55, 47),
                (79, -126),
                (-20, 128),
                (440, -230),
                (23, -39),
                (-101, 26),
                (119, 94),
                (-135, -50),
                (-260, 233),
                (90, -5),
            ],
            1,
        ):
            o = itens.get(f"{i:04}")
            if not o or not vazio(o):
                continue
            if i in (1, 4) and c and o.condominio_id == c.pk and c.ponto():
                o.condominio = c
                o.precisao = "aproximada"
                o.origem = "predio"
            elif i == 15:
                o.precisao = "regional"
                o.origem = "bairro"
                o.referencia = referencia(
                    "bairro-demo",
                    "Centro de bairro • fictício",
                    o.bairro,
                    -22.408,
                    -42.967,
                    "bairro",
                )
            else:
                definir(o, x, y)
                continue
            o.exibir_no_mapa = True
            o.confirmar(None)
            o.save()
        a = itens["0001"]
        o, new = Imovel.objects.get_or_create(
            codigo="DEMO-INATIVO",
            defaults=dict(
                titulo="Teste de suspensão",
                slug="teste-suspenso",
                tipo=a.tipo,
                bairro=a.bairro,
                capa=a.capa.name,
                demo=True,
                situacao="suspenso",
            ),
        )
        if new:
            Oferta.objects.create(imovel=o, modalidade="venda", preco=420000)
            definir(o, 1, 1)
        self.stdout.write("Localizações de demonstração preparadas.")
