from django.conf import settings
from django.db import models
from django.urls import reverse


class Report(models.Model):
    class Severity(models.IntegerChoices):
        LOW = 1
        MEDIUM = 2
        HIGH = 3
        CRITICAL = 4

    class Status(models.TextChoices):
        DRAFT = 'draft'
        SENT = 'sent'
        ACCEPTED = 'accepted'
        FIXED = 'fixed'
        CLOSED = 'closed'

    NEXT = {
        Status.DRAFT: [Status.SENT],
        Status.SENT: [Status.ACCEPTED, Status.CLOSED],
        Status.ACCEPTED: [Status.FIXED, Status.CLOSED],
    }

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, models.CASCADE, related_name='reports', editable=False)
    status = models.CharField(max_length=10, choices=Status, default=Status.DRAFT, editable=False)
    title = models.CharField(max_length=160)
    target = models.CharField(max_length=200, help_text='The site, app or repository, such as shop.example.com.')
    severity = models.PositiveSmallIntegerField(choices=Severity, default=Severity.MEDIUM)
    summary = models.TextField(blank=True, help_text='What is wrong, in two or three sentences.')
    steps = models.TextField('steps to reproduce', blank=True, help_text='Write them for someone who has never seen it.')
    impact = models.TextField(blank=True, help_text='What an attacker could do with it.')
    fix = models.TextField('suggested fix', blank=True, help_text='Optional, but welcome.')
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated']

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('report', args=[self.pk])

    @property
    def locked(self):
        return self.status != self.Status.DRAFT

    @property
    def next_steps(self):
        return self.NEXT.get(self.status, [])

    def sections(self):
        names = ['summary', 'steps', 'impact', 'fix']
        return [(self._meta.get_field(name).verbose_name.capitalize(), getattr(self, name)) for name in names]

    def missing(self):
        return [label.lower() for label, text in self.sections()[:3] if not text.strip()]

    def move_to(self, status):
        if status not in self.next_steps:
            raise ValueError('This report cannot take that step from here.')
        if status == self.Status.SENT and self.missing():
            raise ValueError(f'Not ready to send. Still missing: {", ".join(self.missing())}.')
        self.status = status
        self.save()

    def as_markdown(self):
        text = f'# {self.title}\n\nTarget: {self.target}  \nSeverity: {self.get_severity_display()}\n'
        for label, body in self.sections():
            if body.strip():
                text += f'\n## {label}\n\n{body.strip()}\n'
        return text.replace('\r\n', '\n')
