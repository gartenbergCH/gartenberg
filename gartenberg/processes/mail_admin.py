"""Mailvorlagen der Prozesse in der Datenverwaltung, samt Beilagen (openspec: process-mails)."""
from pathlib import PurePath

from django import forms
from django.contrib import admin
from django.template.defaultfilters import filesizeformat
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from juntagrico.defaults import sanitize_html

from gartenberg.models import ProcessMailAttachment, ProcessMailTemplate
from gartenberg.processes.forms import MailContentForm
from gartenberg.processes.mails import descriptions, unknown_variables
from gartenberg.processes.registry import process_mails

# Anhänge wachsen in der Mail um einen Drittel, und viele Postfächer weisen ab 20 MB ab
MAX_TOTAL_SIZE = 10 * 1024 * 1024
# Inhaltstyp und Anfangsbytes nach Endung
FILE_TYPES = {
    '.pdf': ('application/pdf', b'%PDF-'),
    '.png': ('image/png', b'\x89PNG\r\n\x1a\n'),
    '.jpg': ('image/jpeg', b'\xff\xd8\xff'),
    '.jpeg': ('image/jpeg', b'\xff\xd8\xff'),
}


class AttachmentForm(forms.ModelForm):
    # Leere Dateien weist `clean_file` ab, damit die Meldung den Namen nennt
    file = forms.FileField(
        label='Datei', allow_empty_file=True, max_length=255,
        widget=forms.FileInput(attrs={'accept': ','.join(FILE_TYPES)}))

    class Meta:
        model = ProcessMailAttachment
        fields = ()

    def clean_file(self):
        file = self.cleaned_data['file']
        content_type, signature = FILE_TYPES.get(PurePath(file.name).suffix.lower(), ('', b''))
        if not content_type:
            raise forms.ValidationError(f'«{file.name}»: Erlaubt sind nur PDF, PNG und JPEG.')
        if not file.size:
            raise forms.ValidationError(f'«{file.name}»: Die Datei ist leer.')
        if file.read(len(signature)) != signature:
            raise forms.ValidationError(f'«{file.name}»: Der Inhalt passt nicht zur Endung.')
        file.content_type = content_type  # nicht, was der Browser angibt
        return file

    def save(self, commit=True):
        file = self.cleaned_data['file']
        file.seek(0)
        self.instance.name, self.instance.size = file.name, file.size
        self.instance.content_type, self.instance.content = file.content_type, file.read()
        return super().save(commit)


class AttachmentFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        kept = [form for form in self.forms if not self._should_delete_form(form)]
        total = sum(form.instance.size for form in kept if form.instance.pk)
        for form in kept:
            if file := not form.instance.pk and form.cleaned_data.get('file'):
                total += file.size
                if total > MAX_TOTAL_SIZE:
                    form.add_error('file', f'«{file.name}»: Alle Beilagen zusammen dürfen höchstens '
                                           f'{filesizeformat(MAX_TOTAL_SIZE)} gross sein.')


class AttachmentInline(admin.TabularInline):
    """Hochladen und entfernen, mit den Rechten der Vorlage; ersetzen heisst entfernen und neu hochladen."""
    model = ProcessMailAttachment
    form, formset = AttachmentForm, AttachmentFormSet
    extra = 1
    fields = ('file', 'file_size')
    readonly_fields = ('file_size',)

    @admin.display(description='Datei')
    def file(self, attachment):
        """Steht bei gespeicherten Beilagen anstelle des Eingabefelds."""
        return format_html('<a href="{}">{}</a>', reverse('process-attachment', args=[attachment.pk]), attachment.name)

    @admin.display(description='Grösse')
    def file_size(self, attachment):
        return filesizeformat(attachment.size) if attachment.pk else ''

    def _template_admin(self):
        return self.admin_site.get_model_admin(ProcessMailTemplate)

    def has_view_permission(self, request, obj=None):
        return self._template_admin().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request, obj=None):
        return self._template_admin().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return self._template_admin().has_change_permission(request, obj)


class MailTemplateForm(forms.ModelForm, MailContentForm):
    class Meta:
        model = ProcessMailTemplate
        fields = ('subject', 'body')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'subject' in self.fields:  # fehlt bei reinem Leserecht
            self.fields['subject'].widget.attrs['class'] = 'vTextField'

    def _checked(self, text):
        text = super()._checked(text)
        if unknown := unknown_variables(text, process_mails()[self.instance.key][0]):
            raise forms.ValidationError(f'Unbekannte Variable: {", ".join(unknown)}')
        return text


@admin.register(ProcessMailTemplate)
class ProcessMailTemplateAdmin(admin.ModelAdmin):
    """Je vorgesehener Mail eine Vorlage, angelegt nach `migrate`. Löschen lassen sich nur nicht mehr verwendete."""
    form = MailTemplateForm
    inlines = (AttachmentInline,)
    list_display = ('__str__', 'is_complete', 'is_used')

    def get_fields(self, request, obj=None):
        # Nur lesend zeigte Django den Text als HTML-Quelltext
        body = 'body' if self.has_change_permission(request, obj) else 'formatted_body'
        return 'subject', body, 'variables'

    def get_readonly_fields(self, request, obj=None):
        return 'formatted_body', 'variables'

    @admin.display(description='Ausgefüllt', boolean=True)
    def is_complete(self, template):
        return bool(template.subject and template.body)

    @admin.display(description='Verwendet', boolean=True)
    def is_used(self, template):
        return template.key in process_mails()

    @admin.display(description='Text')
    def formatted_body(self, template):
        return mark_safe(sanitize_html(template.body))

    @admin.display(description='Variablen')
    def variables(self, template):
        if not self.is_used(template):
            return 'Diese Mail sieht keine Prozessart mehr vor. Die Vorlage lässt sich löschen.'
        rows = descriptions(process_mails()[template.key][0]).items()
        return format_html_join('', '<div><code>{{{{ {} }}}}</code> {}</div>', rows)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or self.is_used(obj))

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and (obj is None or not self.is_used(obj))
