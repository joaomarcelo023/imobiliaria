from django.conf import settings
from django.db import transaction
from django.core.files.base import ContentFile
from django.utils.text import slugify
from portal.models import (
    Configuracao,
    Tipo,
    Caracteristica,
    Colecao,
    Bairro,
    Foto,
    Condominio,
    Imovel,
    Oferta,
    Story,
    ExibicaoDemo,
)
import json

root = settings.BASE_DIR / "seed_assets"


def file(name):
    return ContentFile((root / name).read_bytes(), name=name)


def foto(i, j=0):
    return file(f"{i}-{j}.jpg")


def inicializar_base():
    Configuracao.objects.get_or_create(
        pk=1,
        defaults=dict(
            logo=file("logo.png"),
            rodape=file("logo.png"),
            simbolo=file("simbolo.png"),
            mapa=file("mapa.png"),
            banner=foto(2),
            celular=foto(11),
            reserva=file("social.png"),
            social=file("social.png"),
        ),
    )
    for n, (i, j) in zip(
        "Em Alta|Novidades|Piscina|Espaço gourmet|Quintal|Mobiliados para alugar|Para investir".split(
            "|"
        ),
        [(10, 3), (1, 0), (2, 3), (14, 1), (13, 3), (8, 0), (4, 0)],
    ):
        Colecao.objects.get_or_create(
            slug=slugify(n), defaults=dict(nome=n, capa=foto(i, j))
        )

    return tipos_e_atributos()


def tipos_e_atributos():
    tipos = []
    for i, n in enumerate(
        "Apartamento|Apartamento garden|Cobertura|Casa|Studio|Quitinete|Lote/Terreno|Sítio|Fazenda|Loja|Sala|Galpão|Vaga de garagem".split(
            "|"
        )
    ):
        tipos.append(
            Tipo.objects.get_or_create(
                slug=slugify(n),
                defaults=dict(
                    nome=n,
                    plural={
                        6: "Terrenos",
                        10: "Salas",
                        11: "Galpões",
                        12: "Vagas de garagem",
                    }.get(i, n + "s"),
                    categoria=(
                        "casa"
                        if i in [3, 7, 8]
                        else (
                            "lote"
                            if i == 6
                            else "comercial" if i > 8 else "apartamento"
                        )
                    ),
                ),
            )[0]
        )
    for g, s in [
        (
            "privativa",
            "Andar alto|Com vista|Varanda gourmet|Mobiliado|Piso de madeira|Armários na cozinha|Armários nos quartos|Varanda|Cozinha americana|Cozinha convencional|Terraço|Quintal|Gás canalizado|Água individual|Ar-condicionado|Previsão de ar|Churrasqueira|Espaço gourmet|Lavabo|Piscina|Lareira|Closet|Hidromassagem|Acessibilidade",
        ),
        (
            "condomínio",
            "Portaria|Elevador|Piscina fria|Piscina aquecida|Academia|Salão de festas|Playground|Espaço infantil|Quadras|Beach tennis|Churrasqueira|Sauna|Espaço pet|Praça|Espaço gourmet",
        ),
    ]:
        for n in s.split("|"):
            Caracteristica.objects.get_or_create(
                slug=("c-" if g != "privativa" else "") + slugify(n),
                defaults=dict(nome=n, grupo=g),
            )

    return tipos


def livre(model, campo, base):
    valor = base
    n = 1
    while model.objects.filter(**{campo: valor}).exists():
        n += 1
        valor = f"{base}-{n}"
    return valor


@transaction.atomic
def definir_demo(ativa):
    estado, _ = ExibicaoDemo.objects.select_for_update().get_or_create(pk=1)
    if ativa and not Imovel.objects.filter(demo=True).exists():
        importar_exemplos()
    estado.ativa = ativa
    estado.save(update_fields=["ativa"])


def importar_exemplos(local=False, tipos=None):
    tipos = tipos or tipos_e_atributos()
    bairros = [
        Bairro.objects.get_or_create(
            slug=slugify(n) if local else livre(Bairro, "slug", "demo-" + slugify(n)),
            defaults={"nome": n if local else n + " (demo)", "demo": True},
        )[0]
        for n in ["Agriões", "Alto", "Várzea", "Comary", "Iucas"]
    ]
    labels = {
        x["id"]: x["alt"]
        for x in json.loads((root / "manifesto.json").read_text(encoding="utf8"))
    }

    def galeria(obj, i):
        for j in range(1, 12 if i == 1 else 4):
            Foto.objects.create(
                **{obj._meta.model_name: obj},
                arquivo=foto(i, j),
                legenda=labels[f"{i}-{j}"].split(" •")[0],
                alt=labels[f"{i}-{j}"],
                ordem=j,
            )

    cs = []
    for j, n in enumerate(
        ["Residencial Cedros", "Jardins do Alto", "Vila das Araucárias"]
    ):
        c, new = Condominio.objects.get_or_create(
            codigo=(
                ("C" + str(j)) if local else livre(Condominio, "codigo", f"DEMO-C{j+1}")
            ),
            defaults=dict(
                titulo=n,
                slug=(
                    slugify(n)
                    if local
                    else livre(Condominio, "slug", "demo-" + slugify(n))
                ),
                bairro=bairros[j],
                capa=foto(j + 17),
                demo=True,
                situacao="publicado",
                descricao="Jardins entre os blocos e piscina com vista para a serra em "
                + bairros[j].nome
                + ".",
            ),
        )
        if new:
            galeria(c, j + 17)
            c.atributos.set(
                Caracteristica.objects.filter(
                    slug__in=[
                        "c-portaria",
                        "c-elevador",
                        "c-piscina-fria",
                        "c-espaco-gourmet",
                    ]
                )
            )
        cs.append(c)
    for i, n in enumerate(
        "Varanda com vista para a serra|Casa com piscina e deck|Cobertura com terraço|Loft com pé-direito duplo|Casa entre hortênsias|Studio cheio de luz|Casa térrea com jardim|Apartamento em tons de madeira|Sítio com varanda|Cobertura panorâmica|Chalé na mata|Apartamento com janelões|Garden com quintal|Casa com forno a lenha|Quitinete com varanda|Terreno junto ao bosque".split(
            "|"
        ),
        1,
    ):
        t = tipos[[0, 3, 2, 4, 3, 4, 3, 0, 7, 2, 3, 0, 1, 3, 5, 6][i - 1]]
        c = cs[(i - 1) % 3] if t.categoria == "apartamento" else None
        bairro = c.bairro if c else bairros[(i - 1) % 5]
        q = None if i == 16 else 1 if t.slug in ["studio", "quitinete"] else i % 4 + 1
        o, new = Imovel.objects.get_or_create(
            codigo=f"{i:04}" if local else livre(Imovel, "codigo", f"DEMO-{i:04}"),
            defaults=dict(
                titulo=n,
                slug=slugify(n),
                tipo=t,
                bairro=bairro,
                capa=foto(i),
                condominio=c,
                demo=True,
                situacao="publicado",
                descricao=f"{n} em {bairro}. "
                + (
                    "A vegetação acompanha a inclinação natural do lote."
                    if not q
                    else "A luz natural atravessa os ambientes ao longo do dia. A cozinha se abre para o convívio e os quartos ficam na parte mais reservada."
                ),
                quartos=q,
                suites=int(q > 1) if q else None,
                banheiros=q,
                vagas=i % 3 if q else None,
                privativa=40 + q * 22 if q else None,
                terreno=840 if not q else None,
                investir=i % 2 == 1,
                similar=i <= 4,
                rua="Alameda das Flores",
                mostrar="rua" if c else "bairro",
            ),
        )
        if not new:
            continue
        galeria(o, i)
        o.atributos.set(
            Caracteristica.objects.filter(
                slug__in=["com-vista"]
                + (["mobiliado", "varanda"] if c else [])
                + (["quintal", "churrasqueira"] if i in [5, 7, 13, 14] else [])
                + (["piscina"] if i == 2 else [])
                + (["espaco-gourmet"] if i == 14 else [])
            )
        )
        for m in (
            ["venda", "aluguel"]
            if i % 4 == 1
            else ["aluguel"] if i % 3 == 0 else ["venda"]
        ):
            Oferta.objects.create(
                imovel=o,
                modalidade=m,
                preco=(
                    (685000 if i == 1 else 240000 + 52000 * i)
                    if m == "venda"
                    else 1800 + i * 200
                ),
                condominio="288.28",
                condominio_regra="separado" if c else "isento",
                iptu="186.22",
                iptu_regra="separado",
            )
        Story.objects.create(imovel=o, modalidade=m, ordem=i if local else 1000 + i)
