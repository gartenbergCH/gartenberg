"""Seiten der Prozesse: Übersicht, Abläufe, ein einzelner Prozess und die Handlungen daran (openspec: processes)."""
from django.contrib import admin, messages
from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import content_disposition_header
from django.views import View
from django.views.generic import TemplateView

from gartenberg.models import Process, ProcessMailAttachment, ProcessMailTemplate
from gartenberg.processes import engine
from gartenberg.processes.access import can_manage, managers
from gartenberg.processes.diagram import build_diagram
from gartenberg.processes.forms import AbortForm, AssignForm, DueForm, FilterForm
from gartenberg.processes.presentation import Rejected, process_page, running_rows
from gartenberg.processes.registry import process_types, type_label


class ProcessAccessMixin(AccessMixin):
    """Für alle Seiten der Prozesse: ohne Anmeldung zur Anmeldeseite, ohne Zuweisung der Berechtigung 403."""
    def dispatch(self, request, *args, **kwargs):
        if not self.has_access():
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)

    def has_access(self):
        return can_manage(self.request.user)


def _sorted_managers():
    return managers().order_by('first_name', 'last_name', 'pk')


class ProcessListView(ProcessAccessMixin, TemplateView):
    template_name = 'gartenberg/processes/list.html'

    def get_context_data(self, **kwargs):
        members = list(_sorted_managers())
        form = FilterForm(members, self.request.GET)
        processes = form.apply(Process.objects.all(), self.request.user.member)
        running = running_rows(processes)  # zuerst: Der Abgleich kann Prozesse beenden
        ended = (processes.exclude(status=Process.RUNNING).select_related('assignee').order_by('-ended_at', '-pk')
                 .annotate(done=Count('steps', filter=Q(steps__completed_at__isnull=False))))
        return super().get_context_data(
            form=form, running=running, manager_ids={member.pk for member in members},
            ended=[(process, type_label(process)) for process in ended], **kwargs)


class ProcessFlowsView(ProcessAccessMixin, TemplateView):
    template_name = 'gartenberg/processes/flows.html'

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            diagrams=[build_diagram(definition) for definition in process_types.values()], **kwargs)


class AttachmentView(ProcessAccessMixin, View):
    """Beilage einer Mailvorlage herunterladen, auch für jene, die nur die Vorlagen ansehen dürfen."""
    def has_access(self):
        templates = admin.site.get_model_admin(ProcessMailTemplate)
        return super().has_access() or (
            admin.site.has_permission(self.request) and templates.has_view_permission(self.request))

    def get(self, request, pk):
        attachment = get_object_or_404(ProcessMailAttachment, pk=pk)
        return HttpResponse(bytes(attachment.content), content_type=attachment.content_type, headers={
            'Content-Disposition': content_disposition_header(True, attachment.name)})


class ProcessView(ProcessAccessMixin, View):
    """Basis für Ansicht und Handlungen; ein gelöschter Prozess führt zur Übersicht."""
    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except Process.DoesNotExist:
            messages.warning(request, 'Diesen Prozess gibt es nicht mehr.')
            return redirect('process-list')

    def render_page(self, process, rejected=None):
        page = process_page(process, self.request.user.member, rejected)
        members = _sorted_managers()
        return render(self.request, 'gartenberg/processes/detail.html', {
            'page': page, 'process': process, 'running': process.status == Process.RUNNING,
            'assignee': process.assignee if process.assignee in members else None,
            'assign_form': AssignForm(members, initial={'member': process.assignee_id}),
        })


class ProcessDetailView(ProcessView):
    def get(self, request, pk):
        return self.render_page(Process.objects.select_related('assignee').get(pk=pk))


class InvalidInput(Exception):
    """Ungültige Eingabe; die Seite erscheint mit ihr und den Fehlern wieder."""
    def __init__(self, rejected):
        self.rejected = rejected


class ProcessActionView(ProcessView):
    """Eine Handlung, nur als POST. Danach erscheint der Prozess, bei ungültiger Eingabe mit ihr und den Fehlern."""
    message = ''  # Bestätigung

    def post(self, request, pk, **kwargs):
        process = Process.objects.get(pk=pk)
        try:
            self.perform(process, request.POST, **kwargs)
        except InvalidInput as error:
            return self.render_page(process, error.rejected)
        except engine.ActionRejected as reason:
            messages.warning(request, f'Nicht übernommen: {reason}')
        else:
            messages.success(request, self.message)
            return self.success_response(pk)
        return redirect('process-detail', pk)

    def perform(self, process, data, **kwargs):
        raise NotImplementedError

    def success_response(self, pk):
        return redirect('process-detail', pk)


class AssignView(ProcessActionView):
    message = 'Die Zuweisung ist gespeichert.'

    def perform(self, process, data):
        form = AssignForm(managers(), data)
        if not form.is_valid():
            raise engine.ActionRejected('Diese Person hat keinen Zugriff auf die Prozesse.')
        engine.assign(process, form.cleaned_data['member'])


class AbortView(ProcessActionView):
    message = 'Der Prozess ist abgebrochen.'

    def perform(self, process, data):
        form = AbortForm(data)
        if not form.is_valid():
            raise InvalidInput(Rejected('abort', data))
        engine.abort(process, form.cleaned_data['reason'])


class DeleteView(ProcessActionView):
    message = 'Der Prozess ist gelöscht.'

    def perform(self, process, data):
        engine.delete(process)

    def success_response(self, pk):
        return redirect('process-list')


class StepInputView(ProcessActionView):
    """Basis für die Handlungen mit Angaben zum Schritt."""
    form = 'record'  # Formular auf der Seite, siehe `Rejected`

    def perform(self, process, data, key):
        try:
            self.record(process, data, key)
        except ValidationError as errors:
            raise InvalidInput(Rejected(self.form, data, key, errors)) from errors

    def record(self, process, data, key):
        raise NotImplementedError


class CompleteStepView(StepInputView):
    message = 'Der Schritt ist erledigt.'

    def record(self, process, data, key):
        engine.complete_step(
            process, key, self.request.user, outcome=data.get('outcome', ''), note=data.get('note', ''), data=data)


class SaveStepView(StepInputView):
    message = 'Die Angaben sind gespeichert, der Schritt ist weiterhin offen.'

    def record(self, process, data, key):
        engine.save_step(process, key, note=data.get('note', ''), data=data)


class SendMailView(StepInputView):
    message = 'Die Mail ist versendet.'
    form = 'mail'

    def record(self, process, data, key):
        engine.send_mail(process, key, self.request.user, data)


class ReopenStepView(ProcessActionView):
    message = 'Der Schritt ist wieder offen.'

    def perform(self, process, data, key):
        engine.reopen_step(process, key)


class StepDueView(ProcessActionView):
    message = 'Die Frist ist gespeichert.'

    def perform(self, process, data, key):
        if 'remove' in data:
            engine.set_custom_due(process, key, None)
            return
        form = DueForm(data)
        if not form.is_valid():
            raise InvalidInput(Rejected('due', data, key))
        engine.set_custom_due(process, key, form.cleaned_data['date'])
