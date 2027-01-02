"""Regras de divulgação. Nenhuma coordenada privada entra na projeção."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models as m
from django.utils import timezone
from hashlib import sha256
from math import radians, cos, sin, asin, sqrt, isfinite

RAIOS = (250, 500, 1000, 2000, 5000, 10000, 20000)


def coord(limite, **kw):
    return m.DecimalField(
        max_digits=10,
        decimal_places=7,
        validators=[MinValueValidator(-limite), MaxValueValidator(limite)],
        **kw,
    )


def par(lat, lng):
    if lat is None or lng is None:
        raise ValueError
    a, b = float(lat), float(lng)
    if (
        not isfinite(a)
        or not isfinite(b)
        or abs(a) > 85.051128
        or abs(b) > 180
        or not (a or b)
    ):
        raise ValueError
    return a, b


def distancia(a, b):
    x, y = map(radians, par(*a))
    u, v = map(radians, par(*b))
    h = sin((u - x) / 2) ** 2 + cos(x) * cos(u) * sin((v - y) / 2) ** 2
    return 12742000 * asin(sqrt(min(1, max(0, h))))


def validar_par(lat, lng, opcional=False):
    if opcional and lat is None and lng is None:
        return
    try:
        return par(lat, lng)
    except (ValueError, TypeError):
        raise ValidationError(
            "Confira latitude e longitude, nessa ordem. Informe um par válido para o mapa."
        )


class Mapa(m.Model):
    lat = coord(90, default="-22.4167000", verbose_name="Latitude central")
    lng = coord(180, default="-42.9667000", verbose_name="Longitude central")
    zoom_min = m.PositiveSmallIntegerField(default=8)
    zoom = m.PositiveSmallIntegerField(default=13)
    zoom_max = m.PositiveSmallIntegerField(default=19)
    raio = m.PositiveIntegerField(default=1000, choices=[(v, f"{v} m") for v in RAIOS])
    raios = m.CharField(
        max_length=80,
        default="250,500,1000,2000,5000,10000,20000",
        help_text="Metros separados por vírgula. Use as opções do raio padrão.",
    )
    camada = m.CharField(
        max_length=10,
        choices=[("osm", "OpenStreetMap"), ("lista", "Somente lista")],
        default="osm",
    )
    texto = m.CharField(
        max_length=180,
        default="Explore a região ou use sua localização para encontrar imóveis próximos.",
    )

    class Meta:
        verbose_name_plural = "Mapa • configuração"

    def __str__(self):
        return self.get_camada_display()

    def clean(self):
        validar_par(self.lat, self.lng)
        if (
            not all((self.zoom_min, self.zoom, self.zoom_max))
            or not 1 <= self.zoom_min <= self.zoom <= self.zoom_max <= 19
        ):
            raise ValidationError("Confira os limites de zoom de 1 a 19.")
        try:
            r = set(map(int, self.raios.split(",")))
        except ValueError:
            r = set()
        if self.raio not in r or not r.issubset(RAIOS):
            raise ValidationError("Confira os raios e inclua o padrão.")

    def publica(self):
        return dict(
            centro=par(self.lat, self.lng),
            zoom=self.zoom,
            min=self.zoom_min,
            max=self.zoom_max,
            raio=self.raio,
            raios=sorted(set(map(int, self.raios.split(",")))),
            ativa=self.camada == "osm",
        )


def config():
    return Mapa.objects.first() or Mapa()


class Referencia(m.Model):
    nome = m.CharField(max_length=100)
    slug = m.SlugField(unique=True)
    categoria = m.CharField(
        max_length=24,
        choices=[
            (x, x.capitalize())
            for x in "educação saúde comércio lazer turismo transporte serviços bairro condomínio rua".split()
        ],
    )
    aliases = m.CharField(max_length=250, blank=True)
    descricao = m.CharField(max_length=180, blank=True)
    bairro = m.ForeignKey("portal.Bairro", on_delete=m.PROTECT)
    lat = coord(90, verbose_name="Latitude pública")
    lng = coord(180, verbose_name="Longitude pública")
    prioridade = m.PositiveSmallIntegerField(default=1)
    fonte = m.CharField(max_length=180)
    revisao = m.DateField(default=timezone.localdate)
    icone = m.CharField(
        max_length=12,
        choices=[
            (x, x.capitalize()) for x in ["local", "escola", "saúde", "parque", "rua"]
        ],
        default="local",
    )
    ativa = m.BooleanField(
        default=False, verbose_name="Confirmo a posição e autorizo a publicação"
    )
    demo = m.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name_plural = "Mapa • referências"

    def __str__(self):
        return self.nome + " · " + str(self.bairro)

    def clean(self):
        a = validar_par(self.lat, self.lng)
        if distancia(a, config().publica()["centro"]) > 100000:
            raise ValidationError(
                "Fora da região. Confira a ordem latitude, longitude e o centro."
            )

    def publica(self):
        a, b = par(self.lat, self.lng)
        return dict(
            slug=self.slug,
            nome=self.nome,
            categoria=self.categoria,
            bairro=self.bairro.nome,
            cidade=self.bairro.cidade,
            icone=self.icone,
            descricao=self.descricao,
            lat=a,
            lng=b,
        )


class Geografia(m.Model):
    lat_real = coord(90, null=True, blank=True, verbose_name="Latitude real • privada")
    lng_real = coord(
        180, null=True, blank=True, verbose_name="Longitude real • privada"
    )
    lat_publica = coord(90, null=True, blank=True, verbose_name="Latitude pública")
    lng_publica = coord(180, null=True, blank=True, verbose_name="Longitude pública")
    precisao = m.CharField(
        "Precisão",
        max_length=15,
        default="oculta",
        choices=[
            (v, v.capitalize()) for v in ["oculta", "aproximada", "regional", "exata"]
        ],
    )
    origem = m.CharField(
        max_length=12,
        choices=[
            ("propria", "Própria"),
            ("predio", "Herdar do condomínio"),
            ("bairro", "Centro do bairro"),
        ],
        default="propria",
    )
    referencia = m.ForeignKey(
        Referencia,
        on_delete=m.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={"categoria": "bairro", "ativa": True},
    )
    exibir_no_mapa = m.BooleanField(default=False, db_index=True)
    faixa_m = m.PositiveSmallIntegerField(
        default=200,
        validators=[MinValueValidator(100), MaxValueValidator(300)],
        verbose_name="Orientação em metros",
    )
    notas_geo = m.TextField(blank=True, verbose_name="Observações internas")
    aprovado_em = m.DateTimeField(null=True, editable=False)
    aprovado_por = m.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        editable=False,
        on_delete=m.SET_NULL,
        related_name="+",
    )
    aprovacao = m.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        abstract = True

    def assinatura(self):
        dados = [
            self.codigo,
            self.bairro_id,
            self.precisao,
            self.origem,
            self.referencia_id,
            getattr(self, "condominio_id", None),
            self.mostrar,
            self.rua,
            self.endereco_autorizado,
        ]
        for v in [self.lat_publica, self.lng_publica] + (
            [self.lat_real, self.lng_real] if self.precisao == "exata" else []
        ):
            dados.append(None if v is None else round(float(v), 7))
        return sha256(repr(dados).encode()).hexdigest()

    def conferir(self):
        real = validar_par(self.lat_real, self.lng_real, True)
        pub = validar_par(self.lat_publica, self.lng_publica, True)
        for ponto in [real, pub]:
            if ponto and distancia(ponto, config().publica()["centro"]) > 100000:
                raise ValidationError(
                    "Fora da região. Confira a ordem das coordenadas e o centro."
                )
        if not self.exibir_no_mapa:
            return
        if self.precisao == "oculta":
            raise ValidationError("Desmarque a exibição ou escolha outra precisão.")
        if self.precisao == "exata" and (
            self.mostrar != "completo" or not self.endereco_autorizado.strip()
        ):
            raise ValidationError(
                "Posição exata exige divulgação completa do endereço autorizado."
            )
        if self.precisao == "regional":
            if (
                self.origem != "bairro"
                or not self.referencia_id
                or not self.referencia.ativa
                or self.referencia.categoria != "bairro"
                or self.referencia.bairro_id != self.bairro_id
                or self.referencia.demo
                and not self.demo
            ):
                raise ValidationError(
                    "Escolha um centro público ativo do mesmo bairro."
                )
        elif self.origem == "predio":
            c = getattr(self, "condominio", None)
            if (
                not c
                or c.precisao != self.precisao
                or c.situacao != "publicado"
                or not c.ponto()
            ):
                raise ValidationError(
                    "Escolha um condomínio publicado e aprovado com a mesma precisão."
                )
            pub = c.ponto()
        elif not pub or self.origem != "propria":
            raise ValidationError(
                "Defina um ponto público próprio ou escolha uma origem compatível."
            )
        if (
            self.precisao == "aproximada"
            and real
            and (distancia(real, pub) < 30 or distancia(real, pub) > 2000)
        ):
            raise ValidationError(
                "Escolha uma referência pública próxima, entre 30 m e 2 km da posição real."
            )

    def confirmar(self, user):
        self.conferir()
        self.aprovado_por = user
        self.aprovado_em = timezone.now()
        self.aprovacao = self.assinatura()

    def ponto(self, predio=None):
        if (
            not self.exibir_no_mapa
            or not self.aprovado_em
            or self.precisao == "oculta"
            or self.aprovacao != self.assinatura()
        ):
            return
        if self.precisao == "exata" and (
            self.mostrar != "completo" or not self.endereco_autorizado.strip()
        ):
            return
        try:
            if self.precisao == "regional":
                r = self.referencia
                if (
                    self.origem == "bairro"
                    and r
                    and r.ativa
                    and r.categoria == "bairro"
                    and r.bairro_id == self.bairro_id
                    and (not r.demo or settings.DEMO)
                ):
                    return par(r.lat, r.lng)
                return
            if self.origem == "predio":
                if (
                    not predio
                    or predio.pk != getattr(self,"condominio_id",None)
                    or predio.precisao != self.precisao
                    or predio.bairro_id != self.bairro_id
                    or predio.situacao != "publicado"
                ):
                    return
                p = predio.ponto()
            elif self.origem == "propria":
                p = par(self.lat_publica, self.lng_publica)
            else:
                return

            return p
        except (ValueError, TypeError):
            return
