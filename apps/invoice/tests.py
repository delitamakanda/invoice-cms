from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.urls import reverse

from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from apps.client.models import Client
from apps.team.models import Team

from .models import Invoice, Item


class PdfEndpointsTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('alice', password='secret')
        self.other = User.objects.create_user('bob', password='secret')
        self.team = Team.objects.create(
            name='Acme', email='acme@example.com', created_by=self.user, bankaccount='FR76')
        self.client_obj = Client.objects.create(
            name='Café Müller', email='client@example.com', created_by=self.user)
        self.invoice = self.make_invoice(invoice_number=1)
        self.credit_note = self.make_invoice(invoice_number=2, is_credit_for=self.invoice)
        self.token = Token.objects.create(user=self.user)
        self.other_token = Token.objects.create(user=self.other)

    def make_invoice(self, **kwargs):
        invoice = Invoice.objects.create(
            client_name='Café Müller', client_email='client@example.com',
            gross_amount=Decimal('120.00'), vat_amount=Decimal('20.00'),
            net_amount=Decimal('100.00'), discount_amount=Decimal('0.00'),
            team=self.team, client=self.client_obj,
            created_by=self.user, modified_by=self.user, **kwargs)
        Item.objects.create(
            invoice=invoice, title='Développement', quantity=1,
            unit_price=Decimal('100.00'), net_amount=Decimal('100.00'), vat_rate=20)
        return invoice

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION='Token %s' % token.key)

    def pdf_url(self, invoice):
        return reverse('generate_pdf', args=[invoice.pk])

    def test_generate_pdf_invoice(self):
        self.auth(self.token)
        response = self.client.get(self.pdf_url(self.invoice))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="invoice.pdf"')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generate_pdf_credit_note(self):
        self.auth(self.token)
        response = self.client.get(self.pdf_url(self.credit_note))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generate_pdf_other_user_gets_404(self):
        self.auth(self.other_token)
        response = self.client.get(self.pdf_url(self.invoice))
        self.assertEqual(response.status_code, 404)

    def test_generate_pdf_unauthenticated_gets_401(self):
        response = self.client.get(self.pdf_url(self.invoice))
        self.assertEqual(response.status_code, 401)

    def test_send_reminder_attaches_pdf(self):
        self.auth(self.token)
        response = self.client.get(reverse('send_reminder', args=[self.invoice.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['client@example.com'])
        self.assertEqual(len(message.attachments), 1)
        name, content, mimetype = message.attachments[0]
        self.assertEqual(name, 'invoice_1.pdf')
        self.assertEqual(mimetype, 'application/pdf')
        self.assertTrue(content.startswith(b'%PDF'))
