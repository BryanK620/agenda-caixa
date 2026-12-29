from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone

POSITIVO = [MinValueValidator(Decimal("0.01"))]

class Cadastro(models.Model):
    nome = models.CharField(max_length=100)
    ativo = models.BooleanField(default=True)
    class Meta:
        abstract = True
        ordering = ["nome"]
    def __str__(self):
        return self.nome

class Cliente(Cadastro):
    telefone = models.CharField(max_length=20, blank=True)

class Profissional(Cadastro):
    especialidade = models.CharField(max_length=80, blank=True)
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, models.SET_NULL, null=True, blank=True,
        verbose_name="usuário de acesso")

class Servico(Cadastro):
    duracao = models.PositiveIntegerField("duração (min)", validators=[MinValueValidator(1)])
    preco = models.DecimalField("preço", max_digits=8, decimal_places=2, validators=POSITIVO)
    class Meta(Cadastro.Meta):
        verbose_name = "serviço"

class Agendamento(models.Model):
    class Status(models.TextChoices):
        AGENDADO = "AGENDADO", "Agendado"
        CONFIRMADO = "CONFIRMADO", "Confirmado"
        CONCLUIDO = "CONCLUIDO", "Concluído"
        CANCELADO = "CANCELADO", "Cancelado"

    cliente = models.ForeignKey(Cliente, models.PROTECT)
    profissional = models.ForeignKey(Profissional, models.PROTECT)
    servico = models.ForeignKey(Servico, models.PROTECT, verbose_name="serviço")
    inicio = models.DateTimeField("início")
    fim = models.DateTimeField("término", blank=True, help_text="Deixe em branco para calcular pela duração.")
    status = models.CharField(max_length=10, choices=Status, default=Status.AGENDADO)
    valor = models.DecimalField(max_digits=8, decimal_places=2, editable=False)

    forma_prevista = models.CharField("forma de pagamento", max_length=8, blank=True,
        choices=[("PIX", "PIX"), ("CARTAO", "Cartão"), ("DINHEIRO", "Dinheiro")])
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, models.SET_NULL, null=True, editable=False)

    @property
    def pago(self):
        return Lancamento.objects.filter(agendamento_id=self.pk).exists()

    class Meta:
        ordering = ["inicio"]
        indexes = [models.Index(fields=["profissional", "inicio"])]
        constraints = [models.CheckConstraint(condition=models.Q(fim__gt=models.F("inicio")), name="fim_depois_do_inicio")]

    def __str__(self):
        return f"{self.cliente} - {timezone.localtime(self.inicio):%d/%m %H:%M}"

    def preparar(self):
        if self.servico_id:
            if self.inicio and not self.fim:
                self.fim = self.inicio + timedelta(minutes=self.servico.duracao)
            if self.valor is None:
                self.valor = self.servico.preco

    def clean(self):
        self.preparar()
        anterior = Agendamento.objects.filter(pk=self.pk).values_list("status", flat=True).first()
        if anterior == self.Status.CONCLUIDO:
            raise ValidationError("Agendamento concluído não pode ser alterado.")
        if self.status == self.Status.CONCLUIDO and not Lancamento.objects.filter(agendamento_id=self.pk).exists():
            raise ValidationError("Use a ação Concluir para informar a forma de pagamento.")
        if self.pk and self.pago:
            if self.status == self.Status.CANCELADO:
                raise ValidationError("Já foi pago; o sistema ainda não faz estorno.")
            if Lancamento.objects.get(agendamento_id=self.pk).valor != self.valor:
                raise ValidationError("Não troque o valor de um serviço já pago.")
        if not (self.inicio and self.fim and self.profissional_id):
            return
        if self.fim <= self.inicio:
            raise ValidationError("O término deve ser depois do início.")
        if self.status == self.Status.CANCELADO:
            return
        # Há sobreposição quando um começa antes do outro terminar, e vice-versa.
        conflito = (Agendamento.objects
            .filter(profissional_id=self.profissional_id, inicio__lt=self.fim, fim__gt=self.inicio)
            .exclude(status=self.Status.CANCELADO).exclude(pk=self.pk).first())
        if conflito:
            raise ValidationError(f"{self.profissional} já atende neste horário ({conflito}).")

    def save(self, *args, **kwargs):
        with transaction.atomic():
            # Trava o profissional para duas gravações simultâneas não passarem juntas.
            Profissional.objects.select_for_update().get(pk=self.profissional_id)
            self.preparar()
            self.clean()
            super().save(*args, **kwargs)

    @transaction.atomic
    def receber(self, forma_pagamento):
        atual = Agendamento.objects.select_for_update().get(pk=self.pk)
        if atual.status == self.Status.CANCELADO or atual.pago:
            raise ValidationError("Agendamento cancelado ou já pago.")
        entrada = Lancamento(tipo=Lancamento.Tipo.ENTRADA, agendamento=atual, valor=atual.valor,
            forma_pagamento=forma_pagamento, descricao=f"{atual.servico} - {atual.cliente}")
        entrada.full_clean()
        entrada.save()

    @transaction.atomic
    def concluir(self, forma_pagamento=""):
        atual = Agendamento.objects.select_for_update().get(pk=self.pk)
        if atual.status in (self.Status.CONCLUIDO, self.Status.CANCELADO):
            raise ValidationError("Este agendamento já foi encerrado.")
        if not atual.pago:
            atual.receber(forma_pagamento)
        atual.status = self.Status.CONCLUIDO
        atual.save()

class Lancamento(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        DESPESA = "DESPESA", "Despesa"
    class Forma(models.TextChoices):
        PIX = "PIX", "PIX"
        CARTAO = "CARTAO", "Cartão"
        DINHEIRO = "DINHEIRO", "Dinheiro"

    tipo = models.CharField(max_length=7, choices=Tipo)
    data = models.DateField(default=timezone.localdate)
    descricao = models.CharField("descrição", max_length=200)
    valor = models.DecimalField(max_digits=8, decimal_places=2, validators=POSITIVO)
    forma_pagamento = models.CharField("forma de pagamento", max_length=8, choices=Forma)
    agendamento = models.OneToOneField(Agendamento, models.PROTECT, null=True, blank=True)

    class Meta:
        ordering = ["-data", "-id"]

class Expediente(models.Model):
    DIAS = list(enumerate(["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]))
    profissional = models.ForeignKey(Profissional, models.CASCADE)
    dia_semana = models.IntegerField(choices=DIAS)
    inicio = models.TimeField("início")
    fim = models.TimeField("término")

    class Meta:
        ordering = ["profissional", "dia_semana", "inicio"]
        constraints = [models.CheckConstraint(condition=models.Q(fim__gt=models.F("inicio")), name="expediente_valido")]

    def __str__(self):
        return f"{self.profissional}: {self.get_dia_semana_display()} {self.inicio:%H:%M}-{self.fim:%H:%M}"
