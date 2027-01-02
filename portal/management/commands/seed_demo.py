from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import transaction
from portal.demo import inicializar_base, importar_exemplos, foto


class Command(BaseCommand):
    def add_arguments(self, p):
        p.add_argument("--base", action="store_true")

    @transaction.atomic
    def handle(self, base=False, **kw):
        if not base and not settings.DEMO:
            raise CommandError("Demonstração bloqueada.")
        tipos = inicializar_base()
        if not base:
            importar_exemplos(local=True, tipos=tipos)
            self.stdout.write("Carga concluída.")
