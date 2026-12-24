from django import forms

from .models import Report


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['title', 'target', 'severity', 'summary', 'steps', 'impact', 'fix']
        widgets = {
            'summary': forms.Textarea({'rows': 3}),
            'steps': forms.Textarea({'rows': 6}),
            'impact': forms.Textarea({'rows': 3}),
            'fix': forms.Textarea({'rows': 3}),
        }
