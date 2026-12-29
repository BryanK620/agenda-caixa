from datetime import timedelta
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from .models import *

class RegrasTests(TestCase):
    def setUp(self):
        self.c = Cliente.objects.create(nome="Ana")
        self.p = Profissional.objects.create(nome="Beto")
        self.s = Servico.objects.create(nome="Corte", duracao=30, preco=40)
        self.t = timezone.now().replace(second=0, microsecond=0)

    def agendar(self, minutos=0):
        return Agendamento.objects.create(cliente=self.c, profissional=self.p, servico=self.s,
                                          inicio=self.t + timedelta(minutes=minutos))

    def test_sobreposicao(self):
        a = self.agendar()
        for m in (0, 15, -15):
            with self.assertRaises(ValidationError):
                self.agendar(m)
        self.agendar(30)  # encostado pode
        a.status = "CANCELADO"
        a.save()
        self.agendar()  # horário liberado

    def test_concluir_gera_uma_entrada(self):
        a = self.agendar()
        with self.assertRaises(ValidationError):
            a.concluir("")
        a.concluir("PIX")
        with self.assertRaises(ValidationError):
            a.concluir("PIX")
        self.assertEqual(Lancamento.objects.get().valor, 40)

    def test_telas(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.client.force_login(User.objects.create_user("u", is_staff=True))
        a = self.agendar()
        for url in ("/", "/caixa/", "/agenda/novo/", f"/agenda/{a.pk}/", "/clientes/", "/servicos/novo/", f"/clientes/{self.c.pk}/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        dados = {"cliente": self.c.pk, "profissional": self.p.pk, "servico": self.s.pk,
                 "inicio": timezone.localtime(self.t).strftime("%Y-%m-%dT%H:%M")}
        self.assertContains(self.client.post("/agenda/novo/", dados), "já atende")
        self.client.post("/caixa/", {"descricao": "Luz", "valor": "10", "forma_pagamento": "PIX", "data": "2026-12-29"})
        self.assertEqual(Lancamento.objects.get().tipo, "DESPESA")

class AcessoPixTests(RegrasTests):
    def test_pix_e_pagamento_antecipado(self):
        from .pix import crc16
        self.assertEqual(crc16("123456789"), "29B1")
        u = User.objects.create_user("beto")
        self.p.usuario = u
        self.p.save()
        a = self.agendar()
        a.forma_prevista = "PIX"
        a.save()
        self.client.force_login(u)
        with self.settings(PIX_CHAVE="teste@exemplo.com"):
            self.assertContains(self.client.get(f"/agenda/{a.pk}/ver/"), "br.gov.bcb.pix")
        a.receber("PIX")
        a.concluir()
        self.assertEqual(Lancamento.objects.count(), 1)
        for url in ("/", "/calendario/", "/caixa/"):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get("/servicos/novo/").status_code, 403)
        self.client.force_login(User.objects.create_user("outro"))
        self.assertEqual(self.client.get(f"/agenda/{a.pk}/ver/").status_code, 404)

class PublicoTests(TestCase):
    def test_demo_e_reserva(self):
        from django.core.management import call_command
        with self.settings(DEBUG=True, PIX_CHAVE="demonstracao@example.com"):
            call_command("dados_demo", stdout=__import__("io").StringIO())
            p, s = Profissional.objects.first(), Servico.objects.get(nome="Corte")
            url = f"/agendar/?servico={s.pk}&profissional={p.pk}"
            r = self.client.get(url)
            h = r.context["horas"][0]
            dados = {"horario": h.isoformat(), "nome": "Teste", "telefone": "21988887777", "forma": "PIX"}
            r = self.client.post(f"{url}&data={r.context['dia']}", dados, follow=True)
            self.assertContains(r, "br.gov.bcb.pix")
            self.assertContains(self.client.post(url, dados), "não está mais disponível")
            self.assertEqual(self.client.get("/reserva/falso/").status_code, 404)
