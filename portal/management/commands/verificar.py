from .seed_demo import *


class Command(BaseCommand):
    def handle(self, **kw):
        erros = []
        for x in json.loads((root / "manifesto.json").read_text(encoding="utf8")):
            try:
                with Image.open(root / x["arquivo"]) as im:
                    if list(im.size) != x["dimensoes"]:
                        erros.append(x["id"])
                    im.verify()
            except OSError:
                erros.append(x["id"])
        for model in [Configuracao, Imovel, Condominio, Foto, Colecao, Story]:
            for obj in model.objects.all():
                for f in obj._meta.fields:
                    if isinstance(f, m.ImageField):
                        v = getattr(obj, f.name)
                        if v and not v.storage.exists(v.name):
                            erros.append(v.name)
        if erros:
            raise CommandError(str(erros))
        self.stdout.write("Mídia verificada.")
