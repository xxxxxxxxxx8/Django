from django.contrib import messages
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .forms import ReportForm
from .models import Report


def own_report(request, pk):
    return get_object_or_404(Report, pk=pk, owner=request.user)


@require_safe
def index(request):
    reports = Report.objects.filter(owner=request.user)
    counts = dict(reports.order_by().values_list('status').annotate(Count('pk')))
    chosen = request.GET.get('status')
    if chosen in Report.Status.values:
        reports = reports.filter(status=chosen)
    return render(request, 'reports/index.html', {
        'reports': reports,
        'chosen': chosen,
        'total': sum(counts.values()),
        'tabs': [(status.value, status.label, counts.get(status.value, 0)) for status in Report.Status],
    })


@require_safe
def detail(request, pk):
    return render(request, 'reports/detail.html', {'report': own_report(request, pk)})


@require_http_methods(['GET', 'POST'])
def write(request, pk=None):
    report = own_report(request, pk) if pk else Report(owner=request.user)
    if report.locked:
        messages.error(request, 'This report has been sent, so its text is locked.')
        return redirect(report)
    form = ReportForm(request.POST or None, instance=report)
    if form.is_valid():
        return redirect(form.save())
    return render(request, 'reports/form.html', {'form': form, 'report': report})


@require_POST
def move(request, pk):
    report = own_report(request, pk)
    try:
        report.move_to(request.POST.get('status'))
    except ValueError as error:
        messages.error(request, error)
    return redirect(report)


@require_http_methods(['GET', 'POST'])
def delete(request, pk):
    report = own_report(request, pk)
    if request.method == 'POST':
        report.delete()
        return redirect('index')
    return render(request, 'reports/delete.html', {'report': report})


@require_safe
def export(request, pk):
    report = own_report(request, pk)
    filename = slugify(report.title) or 'report'
    return HttpResponse(report.as_markdown(), content_type='text/markdown; charset=utf-8', headers={
        'Content-Disposition': f'attachment; filename="{filename}.md"',
    })
