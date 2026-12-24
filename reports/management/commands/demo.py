import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from reports.models import Report

SAMPLES = [
    {
        'title': 'Any customer can open any invoice',
        'target': 'shop.example.com',
        'severity': Report.Severity.HIGH,
        'status': Report.Status.ACCEPTED,
        'summary': 'The invoice page finds invoices by number and never checks who is asking.',
        'steps': '1. Log in as a normal customer and open one of your invoices, such as /invoices/1001.\n'
                 '2. Change 1001 to 1002 in the address bar.\n'
                 '3. The page shows an invoice that belongs to someone else.',
        'impact': 'Anyone with an account can read every invoice in the shop. The numbers go up one by one, '
                  'so a short script collects them all.',
        'fix': 'Look the invoice up by number and owner together, and answer 404 when it is not theirs.',
    },
    {
        'title': 'Profile form accepts a role field',
        'target': 'api.example.com',
        'severity': Report.Severity.CRITICAL,
        'status': Report.Status.DRAFT,
        'summary': 'The profile endpoint saves every field it receives, including role.',
        'steps': '1. Send PATCH /profile with {"role": "admin"}.\n2. Reload the page. The admin menu is there.',
    },
    {
        'title': 'Password reset link works more than once',
        'target': 'accounts.example.com',
        'severity': Report.Severity.MEDIUM,
        'status': Report.Status.SENT,
        'summary': 'A reset link stays valid after it has been used.',
        'steps': '1. Ask for a reset link and use it.\n2. Open the same link again and set another password.',
        'impact': 'Anyone who finds an old reset email can take over the account.',
        'fix': 'Expire the link the first time it is used.',
    },
    {
        'title': 'Comments run JavaScript for every visitor',
        'target': 'blog.example.com',
        'severity': Report.Severity.HIGH,
        'status': Report.Status.FIXED,
        'summary': 'Comments are printed into the page without escaping.',
        'steps': '1. Post the comment <img src=x onerror=alert(document.domain)>.\n2. Open the page in another browser.',
        'impact': 'One comment can act as every reader who is logged in.',
    },
    {
        'title': 'Error page shows the server version',
        'target': 'www.example.com',
        'severity': Report.Severity.LOW,
        'status': Report.Status.CLOSED,
        'summary': 'The 404 page prints the exact web server version.',
        'steps': '1. Open any address that does not exist.',
        'impact': 'It saves an attacker a little time. Not much more.',
    },
]


class Command(BaseCommand):
    help = 'Create a demo account with a few sample reports. Local use only.'

    def handle(self, **options):
        if not settings.DEBUG:
            raise CommandError('The demo account is for local use only. Start with DJANGO_DEBUG=1.')
        password = secrets.token_urlsafe(9)
        user, _ = get_user_model().objects.get_or_create(username='demo')
        user.set_password(password)
        user.save()
        user.reports.all().delete()
        for age, sample in enumerate(SAMPLES):
            report = Report.objects.create(owner=user, **sample)
            Report.objects.filter(pk=report.pk).update(updated=timezone.now() - timedelta(days=age * 9))
        self.stdout.write(f'Log in as demo with the password {password}')
