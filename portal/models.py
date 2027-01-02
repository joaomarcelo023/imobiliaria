from django.db import models as m
from django.core.validators import MinValueValidator, MaxValueValidator, RegexValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from uuid import uuid4
from pathlib import Path
import re


def txt(default="", **kw):
    return m.CharField(max_length=250, blank=True, default=default, **kw)


def num():
    return m.PositiveIntegerField(null=True, blank=True)


def valor():
    return m.DecimalField(
        max_digits=14,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(0)],
        db_index=True,
    )


def opc(s, **kw):
    return m.CharField(
        max_length=40,
        choices=[(v, v.capitalize()) for v in s.split()],
        default=s.split()[0],
        **kw,
    )


def ref(t, **kw):
    return m.ForeignKey(t, on_delete=m.PROTECT, null=True, blank=True, **kw)


def foco():
    return m.PositiveSmallIntegerField(default=50, validators=[MaxValueValidator(100)])


def validar(f):
    fechar = getattr(f, "_committed", False) and f.closed
    try:
        if f.size > 12582912 or Path(f.name).suffix.lower() not in [
            ".jpg",
            ".jpeg",
            ".webp",
            ".png",
        ]:
            raise ValueError
        im = Image.open(f)
        if im.format not in ["JPEG", "PNG", "WEBP"] or im.width * im.height > 24000000:
            raise ValueError
        im.load()
        f.seek(0)
    except Exception as e:
        raise ValidationError(
            "Use JPEG, PNG ou WebP válido até 12 MB e 24 megapixels."
        ) from e
    finally:
        if fechar:
            f.close()


def imagem():
    return m.ImageField(blank=True, validators=[validar])


class Base(m.Model):
    class Meta:
        abstract = True

    def save(self, *a, **kw):
        for field in self._meta.fields:
            if not isinstance(field, m.ImageField):
                continue
            f = getattr(self, field.name)
            if not f or f._committed:
                continue
            validar(f)
            im = ImageOps.exif_transpose(Image.open(f))
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            im.info.clear()
            name = uuid4().hex
            for w in [320, 640, 960, 1280, 1920]:
                if w >= im.width:
                    break
                b = BytesIO()
                im.resize(
                    (w, max(1, round(w * im.height / im.width))),
                    Image.Resampling.LANCZOS,
                ).save(b, "WEBP", quality=84)
                f.storage.save(f"{name}-{w}.webp", ContentFile(b.getvalue()))
            b = BytesIO()
            im.thumbnail((2400, 2400))
            ext = "png" if im.mode == "RGBA" else "jpeg"
            im.save(b, ext, quality=93)
            f.save(name + "." + ext, ContentFile(b.getvalue()), save=False)
        super().save(*a, **kw)


class Configuracao(Base):
    class Meta:
        verbose_name_plural = "Configuração do portal"

    paleta = opc("floresta oceano terracota ameixa")
    cantos = opc("suaves retos arredondados")
    marca = txt("Serra Viva")
    slogan = txt("Imóveis na serra")
    cidade = txt("Teresópolis")
    uf = txt("RJ")
    whatsapp = txt(
        validators=[
            RegexValidator(r"^55[1-9]\d{9,10}$", "Use 55, DDD e número, só dígitos.")
        ]
    )
    email = m.EmailField(blank=True)
    creci = txt()
    horario = txt()
    endereco = txt()
    logo = imagem()
    simbolo = imagem()
    rodape = imagem()
    mapa = imagem()
    banner = imagem()
    celular = imagem()
    social = imagem()
    reserva = imagem()
    titulo = txt("Imóveis à venda e para alugar em {cidade}")
    stories = txt("novidades o tempo todo")
    chamada = txt("Que imóvel você procura?")
    descricao = txt("Conheça casas, apartamentos e terrenos na região serrana.")
    captacao = txt(
        "Da fotografia à negociação, acompanhe cada etapa da divulgação do seu imóvel."
    )
    privacidade = m.TextField(
        default="Favoritos ficam neste navegador até você removê-los. Guardamos até 30 visitas recentes no dispositivo. Limpe o histórico na Minha lista ou apague os dados do site. Usamos cookies de segurança e uma sessão anônima para contar visitas por dia. A rotina de limpeza remove eventos após 14 dias. Ao abrir o WhatsApp, você passa a usar um serviço externo."
    )
    verificacao = txt()
    compra = txt(
        "Olá! Tenho interesse em comprar o imóvel {codigo}, {titulo}, em {bairro}. Pode me passar mais informações? {url}"
    )
    locacao = txt(
        "Olá! Tenho interesse em alugar o imóvel {codigo}, {titulo}, em {bairro}. Ele está disponível? {url}"
    )
    visita = txt("Olá! Gostaria de combinar uma visita ao imóvel {codigo}. {url}")
    vender = txt(
        "Olá! Tenho um imóvel que gostaria de vender. Como funciona a avaliação e a divulgação?"
    )
    alugar = txt(
        "Olá! Sou proprietário e gostaria de colocar meu imóvel para alugar. Como funciona?"
    )

    def __str__(self):
        return (
            self.marca
            if self.whatsapp
            else self.marca + " • Configure o WhatsApp antes de lançar"
        )


class Nome(m.Model):
    nome = m.CharField(max_length=110)
    slug = m.SlugField(unique=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.nome


class ExibicaoDemo(m.Model):
    """Preferência do catálogo independente do ambiente e da identidade visual."""

    ativa = m.BooleanField(default=False)

    @classmethod
    def habilitada(cls):
        from django.conf import settings

        valor = cls.objects.filter(pk=1).values_list("ativa", flat=True).first()
        return settings.DEMO if valor is None else valor


class Bairro(Nome):
    demo = m.BooleanField(default=False, editable=False)
    cidade = txt("Teresópolis")
    uf = txt("RJ")
    sinonimos = txt()


class Tipo(Nome):
    plural = txt()
    categoria = opc("apartamento casa lote comercial")
    ativo = m.BooleanField(default=True)


class Caracteristica(Nome):
    grupo = opc("privativa condomínio")
    filtrar = m.BooleanField(default=True)

    def __str__(self):
        return self.grupo + " • " + self.nome


from .geo import Geografia, Mapa, Referencia


class Lugar(Base, Geografia):
    codigo = m.SlugField(unique=True, max_length=30)
    slug = m.SlugField(max_length=160, blank=True)
    titulo = txt()
    bairro = ref(Bairro)
    interno = txt()
    rua = txt()
    endereco_autorizado = txt()
    mostrar = opc("bairro rua completo")
    descricao = m.TextField(blank=True)
    capa = imagem()
    alt = txt()
    foco = foco()
    ausentes = m.ManyToManyField(
        Caracteristica,
        blank=True,
        related_name="+",
        verbose_name="Ausências confirmadas",
        help_text="Marque apenas características cuja ausência foi verificada.",
    )
    atributos = m.ManyToManyField(Caracteristica, blank=True)
    seo = txt()
    resumo = txt()
    destaque = m.BooleanField(default=False)
    situacao = opc("rascunho publicado suspenso arquivado", db_index=True)
    atualizacao = m.DateTimeField(auto_now=True)
    publicado = m.DateTimeField(null=True, editable=False, db_index=True)
    demo = m.BooleanField(default=False, editable=False)

    class Meta:
        abstract = True

    def __str__(self):
        return self.codigo + " • " + self.titulo

    def clean(self):
        if self.situacao == "publicado":
            campos = ["titulo", "bairro", "descricao", "capa", "slug"] + (
                ["tipo"] if hasattr(self, "tipo_id") else []
            )
            erros = {
                x: "Obrigatório para publicar." for x in campos if not getattr(self, x)
            }
            if erros:
                raise ValidationError(erros)

    def save(self, *a, **kw):
        if self.aprovacao and (
            not self.exibir_no_mapa or self.assinatura() != self.aprovacao
        ):
            self.aprovacao = ""
            self.aprovado_em = None
            self.aprovado_por = None
        if not self.publicado and self.situacao == "publicado":
            self.publicado = timezone.now()
        super().save(*a, **kw)

    @property
    def endereco(self):
        return dict(bairro="", rua=self.rua, completo=self.endereco_autorizado)[
            self.mostrar
        ]


class Condominio(Lugar):
    class Meta:
        verbose_name = "condomínio"

    entrega = txt("Pronto")

    def clean(self):
        super().clean()
        if (
            self.slug
            and Condominio.objects.exclude(pk=self.pk).filter(slug=self.slug).exists()
        ):
            raise ValidationError({"slug": "Já utilizado."})
        if self.pk and self.imovel_set.exclude(bairro=self.bairro).exists():
            raise ValidationError({"bairro": "Confira as unidades vinculadas."})

    @property
    def url(self):
        return "/condominio/" + self.slug + "/"


class Imovel(Lugar):
    class Meta:
        verbose_name = "imóvel"
        verbose_name_plural = "Imóveis"

    tipo = ref(Tipo)
    condominio = ref(Condominio)
    privativa = valor()
    construida = valor()
    total = valor()
    terreno = valor()
    iptu = valor()
    frente = valor()
    topografia = txt()
    quartos = num()
    suites = num()
    banheiros = num()
    vagas = num()
    andar = num()
    conservacao = txt()
    investir = m.BooleanField(default=False)
    similar = m.BooleanField(default=False)

    def clean(self):
        super().clean()
        if self.suites and self.quartos != None and self.suites > self.quartos:
            raise ValidationError({"suites": "Confira o número de quartos."})
        if self.condominio and self.demo != self.condominio.demo:
            raise ValidationError(
                {
                    "condominio": "Não misture imóveis reais e condomínios de demonstração."
                }
            )
        if self.condominio and self.bairro_id != self.condominio.bairro_id:
            raise ValidationError({"bairro": "Use o mesmo bairro do condomínio."})

    @property
    def url(self):
        return f"/imovel/{self.codigo}/{self.slug}/"

    @property
    def area(self):
        fields = {"lote": ["terreno"], "casa": ["privativa", "construida"]}.get(
            self.tipo.categoria, ["privativa"]
        )
        for k in fields + ["total", "iptu"]:
            if getattr(self, k) != None:
                return getattr(self, k), {
                    "construida": "construída",
                    "iptu": "IPTU",
                }.get(k, k)
        return None, ""


MOD = [("venda", "Venda"), ("aluguel", "Locação")]


class Oferta(m.Model):
    imovel = m.ForeignKey(Imovel, on_delete=m.CASCADE, related_name="ofertas")
    modalidade = m.CharField(max_length=10, choices=MOD, db_index=True)
    preco = valor()
    situacao = opc("disponível reservado vendido alugado retirado", db_index=True)
    observacao = txt()
    inicio = m.DateField(null=True, blank=True)
    fim = m.DateField(null=True, blank=True)
    condominio = valor()
    condominio_regra = opc("desconhecido separado incluído isento")
    condominio_anual = m.BooleanField(default=False)
    iptu = valor()
    iptu_regra = opc("desconhecido separado incluído isento")
    iptu_anual = m.BooleanField(default=False)
    outros = valor()
    outros_regra = opc("isento separado incluído desconhecido")
    outros_anual = m.BooleanField(default=False)

    class Meta:
        unique_together = [("imovel", "modalidade")]
        constraints = [
            m.CheckConstraint(
                condition=m.Q(preco__gt=0, preco__isnull=False)
                | ~m.Q(situacao="disponível"),
                name="preco_positivo",
            )
        ]

    def clean(self):
        if self.inicio and self.fim and self.fim < self.inicio:
            raise ValidationError({"fim": "Confira a data."})
        if self.situacao == "disponível" and (self.preco or 0) <= 0:
            raise ValidationError({"preco": "Informe um preço positivo."})
        for k in ["condominio", "iptu", "outros"]:
            if getattr(self, k + "_regra") == "separado" and getattr(self, k) == None:
                raise ValidationError({k: "Informe o valor à parte."})

    @property
    def ativa(self):
        d = timezone.localdate()
        return (
            self.situacao == "disponível"
            and (self.preco or 0) > 0
            and (not self.inicio or self.inicio <= d)
            and (not self.fim or self.fim >= d)
        )

    @property
    def despesas(self):
        for k, label in zip(
            ["condominio", "iptu", "outros"], ["Condomínio", "IPTU", "Outros"]
        ):
            regra = getattr(self, k + "_regra")
            yield label, regra, (
                (
                    getattr(self, k) / (12 if getattr(self, k + "_anual") else 1)
                ).quantize(Decimal(".01"), ROUND_HALF_UP)
                if regra == "separado"
                else None
            )

    @property
    def incompleto(self):
        return any(r == "desconhecido" for _, r, v in self.despesas)

    @property
    def mensal(self):
        return sum(
            (v for _, r, v in self.despesas if v != None),
            self.preco if self.modalidade == "aluguel" else Decimal("0"),
        )

    def __str__(self):
        return f"{self.imovel} • {self.modalidade}"


class Foto(Base):
    imovel = m.ForeignKey(
        Imovel, blank=True, null=True, on_delete=m.CASCADE, related_name="fotos"
    )
    condominio = m.ForeignKey(
        Condominio, blank=True, null=True, on_delete=m.CASCADE, related_name="fotos"
    )
    arquivo = m.ImageField(validators=[validar])
    ambientada = imagem()
    legenda = txt()
    alt = txt()
    credito = txt()
    foco = foco()
    ordem = m.PositiveIntegerField(default=0)
    ativa = m.BooleanField(default=True)

    class Meta:
        ordering = ["ordem", "id"]

    def clean(self):
        if bool(self.imovel_id) == bool(self.condominio_id) and self.pk:
            raise ValidationError("Selecione um vínculo.")

    def __str__(self):
        return self.legenda or "Foto"


class Story(Base):
    imovel = m.ForeignKey(Imovel, on_delete=m.CASCADE)
    modalidade = m.CharField(choices=MOD, max_length=10)
    titulo = txt()
    imagem = imagem()
    foco = foco()
    ordem = m.PositiveIntegerField(default=0)
    ativo = m.BooleanField(default=True)
    inicio = m.DateTimeField(blank=True, null=True)
    fim = m.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["ordem", "pk"]
        verbose_name_plural = "Stories"

    def clean(self):
        if self.inicio and self.fim and self.fim <= self.inicio:
            raise ValidationError({"fim": "Confira a vigência."})
        if (
            self.ativo
            and self.imovel_id
            and not self.imovel.ofertas.filter(modalidade=self.modalidade).exists()
        ):
            raise ValidationError({"modalidade": "Cadastre a oferta."})

    def __str__(self):
        return self.titulo or str(self.imovel)


class Colecao(Nome, Base):
    capa = imagem()
    texto = m.TextField(blank=True)
    destacar = m.ManyToManyField(Imovel, blank=True, related_name="+")
    excluir = m.ManyToManyField(Imovel, blank=True, related_name="+")

    class Meta:
        verbose_name_plural = "Coleções"


class Visita(m.Model):
    oferta = m.ForeignKey(Oferta, on_delete=m.CASCADE)
    sessao = m.CharField(max_length=64)
    dia = m.DateField(default=timezone.localdate, db_index=True)
    instante = m.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("oferta", "sessao", "dia")]


class Pagina(Nome):
    texto = m.TextField()
    menu = m.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Páginas"


class PreferenciasBusca(m.Model):
    voz = m.CharField(
        max_length=12,
        default="flexivel",
        choices=[
            ("flexivel", "Preferir local e oferecer navegador com aviso"),
            ("local", "Somente local"),
            ("desativada", "Desativada"),
        ],
    )
    segundos = m.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(5), MaxValueValidator(60)]
    )
    margem = m.PositiveSmallIntegerField(
        "Faixa de preço aproximada (%)", default=10, validators=[MaxValueValidator(40)]
    )

    class Meta:
        verbose_name_plural = "Pesquisa • voz e preços"

    def __str__(self):
        return self.get_voz_display()


class TermoBusca(m.Model):
    termo = m.CharField(max_length=80)
    normalizado = m.CharField(max_length=160, db_index=True, editable=False)
    tipo = ref(Tipo)
    atributo = ref(Caracteristica)
    bairro = ref(Bairro)
    condominio = ref(Condominio)
    prioridade = m.PositiveSmallIntegerField(
        default=1, validators=[MaxValueValidator(100)]
    )
    peso = m.PositiveSmallIntegerField(
        "Peso de preferência (zero para sinônimo)",
        default=0,
        validators=[MaxValueValidator(100)],
    )
    ativo = m.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Pesquisa • sinônimos e conceitos"

    def clean(self):
        from .pesquisa.interpretador import palavras

        if (
            not palavras(self.termo)
            or sum(
                bool(v)
                for v in [
                    self.tipo_id,
                    self.atributo_id,
                    self.bairro_id,
                    self.condominio_id,
                ]
            )
            != 1
        ):
            raise ValidationError("Informe um termo e escolha exatamente um destino.")
        if self.peso and not self.atributo_id:
            raise ValidationError("Use peso somente com uma característica.")

    def save(self, *a, **kw):
        from .pesquisa.interpretador import palavras

        self.normalizado = palavras(self.termo)
        super().save(*a, **kw)

    def __str__(self):
        return self.termo


class MetricaBusca(m.Model):
    dia = m.DateField(default=timezone.localdate)
    canal = m.CharField(max_length=10)
    estado = m.CharField(max_length=35)
    faixa = m.CharField(max_length=12)
    modalidade = m.CharField(max_length=10, blank=True)
    quantidade = m.PositiveIntegerField(default=0)
    desconhecidos = m.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Pesquisa • estatísticas"
        unique_together = [("dia", "canal", "estado", "faixa", "modalidade")]
