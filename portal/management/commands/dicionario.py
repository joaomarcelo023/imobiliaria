from django.core.management.base import BaseCommand
from portal.models import TermoBusca, Caracteristica, Tipo, PreferenciasBusca


class Command(BaseCommand):
    def handle(self, **kwargs):
        if not PreferenciasBusca.objects.exists():
            PreferenciasBusca.objects.create()
        for slug, nome, grupo in [
            ("terrea", "Térrea", "privativa"),
            ("aceita-pet", "Aceita pet", "privativa"),
            ("c-condominio-fechado", "Condomínio fechado", "condomínio"),
        ]:
            if not Caracteristica.objects.filter(nome__iexact=nome).exists():
                Caracteristica.objects.get_or_create(
                    slug=slug, defaults={"nome": nome, "grupo": grupo}
                )
        for slug, termo in [
            ("apartamento", "apart"),
            ("quitinete", "kitinete"),
            ("casa", "moradia"),
        ]:
            t = Tipo.objects.filter(slug=slug).first()
            if t:
                TermoBusca.objects.get_or_create(termo=termo, tipo=t)
        for termo, itens in [
            (
                "boa para receber amigos",
                {
                    "espaco-gourmet": 30,
                    "churrasqueira": 20,
                    "piscina": 15,
                    "quintal": 10,
                    "varanda": 10,
                },
            ),
            ("refúgio na serra", {"lareira": 30, "com-vista": 15, "jardim": 10}),
        ]:
            for slug, peso in itens.items():
                a = Caracteristica.objects.filter(slug=slug).first()
                if a:
                    TermoBusca.objects.get_or_create(
                        termo=termo, atributo=a, defaults={"peso": peso}
                    )
        self.stdout.write("Dicionário preparado.")
