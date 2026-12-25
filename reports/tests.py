import json
import os
import re
import subprocess
import sys

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .models import Report

Status = Report.Status


@override_settings(SECURE_SSL_REDIRECT=False)
class ReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.alice = users.create_user('alice')
        cls.mallory = users.create_user('mallory')
        cls.report = Report.objects.create(
            owner=cls.alice, title='Open invoices', target='shop.example.com', severity=3,
            summary='No owner check.', steps='1. Change the number.', impact='Every invoice is readable.')

    def setUp(self):
        self.client.force_login(self.alice)

    def url(self, name):
        return reverse(name, args=[self.report.pk])

    def test_every_page_asks_for_a_login(self):
        pages = [reverse('index'), reverse('new')]
        pages += [self.url(name) for name in ('report', 'edit', 'move', 'delete', 'export')]
        self.client.logout()
        for page in pages:
            for send in (self.client.get, self.client.post):
                with self.subTest(page=page, method=send.__name__):
                    self.assertRedirects(send(page), f'{reverse("login")}?next={page}')

    def test_reports_of_other_people_do_not_exist(self):
        self.client.force_login(self.mallory)
        self.assertNotContains(self.client.get(reverse('index')), 'Open invoices')
        for name in ('report', 'edit', 'delete', 'export'):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(self.url(name)).status_code, 404)
        for name in ('edit', 'move', 'delete'):
            with self.subTest(action=name):
                self.assertEqual(self.client.post(self.url(name), {'status': 'sent'}).status_code, 404)

    def test_form_cannot_change_owner_or_status(self):
        self.client.post(self.url('edit'), {
            'title': 'New title', 'target': 'x', 'severity': 1, 'owner': self.mallory.pk, 'status': 'fixed'})
        self.report.refresh_from_db()
        self.assertEqual(self.report.title, 'New title')
        self.assertEqual((self.report.owner, self.report.status), (self.alice, Status.DRAFT))

    def test_new_report_belongs_to_its_author(self):
        self.client.post(reverse('new'), {'title': 'Second', 'target': 'x', 'severity': 2})
        self.assertEqual(Report.objects.get(title='Second').owner, self.alice)

    def test_half_written_report_cannot_be_sent(self):
        Report.objects.update(impact=' ')
        page = self.client.post(self.url('move'), {'status': 'sent'}, follow=True)
        self.assertContains(page, 'Still missing: impact.')
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, Status.DRAFT)

    def test_text_is_locked_once_sent(self):
        self.client.post(self.url('move'), {'status': 'sent'})
        page = self.client.post(self.url('edit'), {'title': 'Changed', 'target': 'x', 'severity': 1}, follow=True)
        self.assertContains(page, 'its text is locked')
        self.report.refresh_from_db()
        self.assertEqual((self.report.title, self.report.status), ('Open invoices', Status.SENT))

    def test_status_only_moves_along_the_listed_steps(self):
        for start in Status:
            for end in [*Status, 'nonsense', '']:
                with self.subTest(start=start, end=end):
                    Report.objects.update(status=start)
                    self.client.post(self.url('move'), {'status': end})
                    self.report.refresh_from_db()
                    self.assertEqual(self.report.status, end if end in Report.NEXT.get(start, []) else start)

    def test_export_is_a_markdown_file(self):
        Report.objects.update(title='Open "invoices"\r\nX-Evil: 1', steps='one\r\ntwo')
        reply = self.client.get(self.url('export'))
        self.assertEqual(reply['Content-Disposition'], 'attachment; filename="open-invoices-x-evil-1.md"')
        self.assertIn('Severity: High\n', reply.text)
        self.assertIn('## Steps to reproduce\n\none\ntwo\n', reply.text)
        self.assertNotIn('Suggested fix', reply.text)

    def test_html_in_a_report_stays_text(self):
        Report.objects.update(title='<script>1</script>', summary='<img src=x onerror=alert(1)>')
        for page in (reverse('index'), self.url('report'), self.url('delete')):
            self.assertNotContains(self.client.get(page), '<script>1')
        self.assertNotContains(self.client.get(self.url('report')), '<img')

    def test_status_filter(self):
        self.assertContains(self.client.get('/?status=draft'), 'Open invoices')
        self.assertNotContains(self.client.get('/?status=sent'), 'Open invoices')
        self.assertContains(self.client.get('/?status=nonsense'), 'Open invoices')

    def test_delete_needs_a_confirmation(self):
        self.client.get(self.url('delete'))
        self.assertTrue(Report.objects.exists())
        self.client.post(self.url('delete'))
        self.assertFalse(Report.objects.exists())

    def test_forms_need_a_csrf_token(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.alice)
        self.assertEqual(browser.post(self.url('delete')).status_code, 403)

    def test_security_headers(self):
        headers = self.client.get(reverse('index')).headers
        self.assertIn("default-src 'none'", headers['Content-Security-Policy'])
        self.assertEqual(headers['X-Frame-Options'], 'DENY')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')

    def test_strange_ids_are_not_found(self):
        self.assertEqual(self.client.get(f'/{"9" * 40}/').status_code, 404)

    def test_missing_page_leads_back_and_gives_nothing_away(self):
        self.client.force_login(self.mallory)
        foreign = self.client.get(self.url('report'))
        self.assertContains(foreign, 'There is no page at this address', status_code=404)
        self.assertContains(foreign, f'<a href="{reverse("index")}">See all your reports</a>', status_code=404, html=True)
        # Each page has a new CSRF token, which says nothing about the report.
        self.assertHTMLEqual(*(re.sub('value="[^"]+"', '', page.text) for page in (foreign, self.client.get('/12345/'))))

    def test_demo_account_is_refused_on_a_public_server(self):
        with self.assertRaises(CommandError):
            call_command('demo')


class BrowserVersionTests(SimpleTestCase):
    def ask(self, *request):
        code = 'import browser, sys; print(browser.answer(*sys.argv[1:]))'
        env = {**os.environ, 'PYTHONPATH': os.pathsep.join([str(settings.BASE_DIR), str(settings.BASE_DIR / 'web')])}
        command = [sys.executable, '-c', code, *request]
        return json.loads(subprocess.run(command, env=env, capture_output=True, text=True, check=True).stdout)

    def test_front_page_lists_the_demo_reports(self):
        reply = self.ask('GET', '/', '')
        self.assertEqual((reply['method'], reply['path'], reply['note']), ('GET', '/', ''))
        self.assertIn('Any customer can open any invoice', reply['html'])

    def test_missing_report_shows_no_debug_page(self):
        reply = self.ask('GET', '/99/', '')
        self.assertIn('There is no page at this address', reply['html'])
        self.assertNotIn('DEBUG', reply['html'])

    def test_download(self):
        reply = self.ask('GET', '/1/export/', '')
        self.assertEqual(reply['file'], 'any-customer-can-open-any-invoice.md')
        self.assertTrue(reply['text'].startswith('# Any customer can open any invoice'))
