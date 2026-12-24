# Paper Trail

A private desk for bug reports, written in Django. Draft a finding, send it, and follow it until somebody fixes it.

**[Try it in your browser](https://xxxxxxxxxx8.github.io/Django/)**, with a few sample reports. What you write stays in your own tab.

![A finished report with a green stamp that says accepted.](docs/report.png)

It won't let a report go out half done: without a summary, steps and impact, it stays a draft. Once a report is sent, its text is locked, so your copy always matches what the company read. Any report downloads as Markdown, ready to paste into a bug bounty form or an email.

![The list of reports, filed under tabs for each status.](docs/list.png)

## Run it

You need Python 3.10 or newer.

```sh
git clone https://github.com/xxxxxxxxxx8/Django.git paper-trail
cd paper-trail
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

export DJANGO_DEBUG=1
python manage.py migrate
python manage.py demo
python manage.py runserver
```

`demo` creates an account with a few sample reports and prints its password. For real use, run `python manage.py createsuperuser` and add people at `/admin/`.

## Who can see what

A tool that stores unfixed bugs should not have any of its own.

- Every page needs a login, including any page added later. Only the login forms are public.
- A report is always looked up by number and owner together. Someone else's report answers 404, exactly like one that never existed.
- Owner and status can't be set through a form, and a status only moves one step at a time.
- Reports are left out of the admin site. It manages accounts and nothing else.
- Report text is shown as plain text, under a content security policy that blocks inline scripts.

The [tests](reports/tests.py) try to break each of these rules. Run them with `python manage.py test`.

## Putting it online

Leave `DJANGO_DEBUG` unset and give it a `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`. It then insists on HTTPS and secure cookies, and it won't start without the key. Login attempts are not limited, so keep it behind a VPN or a proxy that does that.

## The browser version

The demo is the same Django code. [Pyodide](https://pyodide.org/), a Python that runs in the browser, answers every request inside the tab, so there is no server and nothing is stored. To build it and try it on your own machine:

```sh
web/build.sh
python3 -m http.server --directory site
```

`web/publish.sh` puts the result on GitHub Pages.

## Further reading

- [What makes a good report](https://docs.hackerone.com/en/articles/8475116-quality-reports), by HackerOne
- [Reporting a bug](https://docs.bugcrowd.com/researchers/reporting-managing-submissions/reporting-a-bug/), by Bugcrowd
- [Security in Django](https://docs.djangoproject.com/en/5.2/topics/security/) and its [deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [Content security policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP), on MDN
