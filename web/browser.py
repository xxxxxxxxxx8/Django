"""Answers for the page in web/. It starts Paper Trail with the demo reports and logs in as the demo user."""
import io
import json
import os
import re
from datetime import datetime
from html import unescape
from pathlib import Path
from urllib.parse import urljoin

os.environ['DJANGO_DEBUG'] = '1'
os.environ['DJANGO_ALLOWED_HOSTS'] = '127.0.0.1'
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
# The browser always has an event loop running, which Django would otherwise take for async code.
os.environ['DJANGO_ALLOW_ASYNC_UNSAFE'] = '1'

import django  # noqa: E402
from django.conf import settings  # noqa: E402

settings.DATABASES['default']['NAME'] = ':memory:'
# Python in the browser has no PBKDF2. This account only lives in this tab, so a simple hash will do.
settings.PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db.models import F  # noqa: E402
from django.test import Client  # noqa: E402
from django.utils import timezone  # noqa: E402

from reports.models import Report  # noqa: E402

FORM = 'application/x-www-form-urlencoded'
BUILT = Path(__file__).with_name('built.txt')
note = io.StringIO()
call_command('migrate', verbosity=0)
call_command('demo', stdout=note)
client = Client(enforce_csrf_checks=True, SERVER_NAME='127.0.0.1', SERVER_PORT='8000')
client.force_login(get_user_model().objects.get(username='demo'))

# Visitors start with pages that were drawn when the site was built. The demo keeps their dates, and with
# the same secret their forms stay valid. Nobody else can reach this tab, so the secret protects nothing.
client.cookies['csrftoken'] = 'x' * 32
if BUILT.exists():
    Report.objects.update(updated=F('updated') - (timezone.now() - datetime.fromisoformat(BUILT.read_text().strip())))


def answer(method, path, body):
    reply = client.post(path, body, FORM, follow=True) if method == 'POST' else client.get(path, follow=True)
    download = re.search('filename="(.+)"', reply.headers.get('Content-Disposition', ''))
    if download:
        return json.dumps({'file': download[1], 'text': reply.text})
    query = reply.request['QUERY_STRING']
    place = reply.request['PATH_INFO'] + (f'?{query}' if query else '')
    at_login = reply.request['PATH_INFO'] == '/login/'
    return json.dumps({
        'method': reply.request['REQUEST_METHOD'],
        'path': place,
        'html': reply.text,
        'note': note.getvalue().strip() + '.' if at_login else '',
    })


def pages():
    """Every page that can be reached by links alone. Visitors read these while Python is still loading."""
    found, left = {}, ['/']
    while left:
        path = left.pop()
        reply = {} if path in found else json.loads(answer('GET', path, ''))
        if 'html' in reply:
            found[path] = reply['html']
            links = [urljoin(path, unescape(link)) for link in re.findall(r'<a [^>]*href="([^"#]+)', found[path])]
            left += [link for link in links if link.startswith('/')]
    return found
