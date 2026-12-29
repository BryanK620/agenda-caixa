import random
from datetime import datetime, time, timedelta
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from core.models import *

class Command(BaseCommand):
    help = "Cria dados fictícios (somente com DEBUG)."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Só em desenvolvimento.")
        if User.objects.filter(username__in=["dono", "carlos", "marina", "rafael"]).exists():
            raise CommandError("Os dados de demonstração já existem (ou há usuário com o mesmo nome).")
        random.seed(1)
        User.objects.create_superuser("dono", password="demo12345")
        profs = []
        for login, nome, esp in [("carlos", "Carlos Lima", "Barbeiro"), ("marina", "Marina Souza", "Cabeleireira"),
                                 ("rafael", "Rafael Alves", "Barbeiro")]:
            p = Profissional.objects.create(nome=nome, especialidade=esp,
                usuario=User.objects.create_user(login, password="demo12345"))
            profs.append(p)
            for d in range(6):
                for ini, fim in [(9, 12), (13, 18)]:
                    Expediente.objects.create(profissional=p, dia_semana=d, inicio=time(ini), fim=time(fim))
        servicos = [Servico.objects.create(nome=n, duracao=d, preco=v) for n, d, v in
            [("Corte", 30, 40), ("Barba", 30, 30), ("Corte e barba", 60, 65), ("Coloração", 90, 120)]]
        clientes = [Cliente.objects.create(nome=f"{n} (fictício)", telefone=f"2190000000{i}") for i, n in
            enumerate(["Ana", "Bruno", "Carla", "Diego", "Elisa", "Felipe"])]
        hoje = timezone.localdate()
        for delta in [*range(-150, -7, 5), *range(-7, 8)]:
            dia = hoje + timedelta(delta)
            if dia.weekday() == 6:
                continue
            for p in profs:
                for hora in random.sample([9, 10, 13, 15, 16], 2):
                    forma = random.choice(Lancamento.Forma.values)
                    try:
                        a = Agendamento.objects.create(cliente=random.choice(clientes), profissional=p,
                            servico=random.choice(servicos), forma_prevista=forma,
                            inicio=timezone.make_aware(datetime.combine(dia, time(hora))))
                    except ValidationError:
                        continue
                    if delta < 0:
                        a.concluir(forma)
                        Lancamento.objects.filter(agendamento=a).update(data=dia)
            if delta <= 0 and delta % 5 == 0:
                Lancamento.objects.create(tipo="DESPESA", data=dia, descricao="Material de limpeza (fictício)",
                    valor=random.randint(20, 90), forma_pagamento="PIX")
        self.stdout.write("Pronto. Usuários: dono, carlos, marina, rafael. Senha: demo12345")
