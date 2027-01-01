"""Verzeichnis der Prozessarten. Registriert wird in `gartenberg/processes/types/__init__.py`."""
from gartenberg.processes.definition import ProcessDefinition, StepMail

process_types: dict[str, ProcessDefinition] = {}


def register(definition):
    """Nimmt eine Prozessart auf; `ValueError`, wenn ihre Definition fehlerhaft oder ihr Schlüssel vergeben ist."""
    definition.check()
    if definition.key in process_types:
        raise ValueError(f'Die Prozessart «{definition.key}» ist bereits registriert.')
    process_types[definition.key] = definition


def type_label(process):
    """Bezeichnung der Prozessart, ihr Schlüssel, wenn es sie nicht mehr gibt."""
    definition = process_types.get(process.type)
    return definition.label if definition else process.type


def process_mails() -> dict[str, tuple[ProcessDefinition, StepMail]]:
    """Alle vorgesehenen Mails nach dem Schlüssel ihrer Vorlage (`ProcessMailTemplate.key`)."""
    return {mail_key(definition, step.mail): (definition, step.mail)
            for definition in process_types.values() for step in definition.steps if step.mail}


def mail_key(definition, mail):
    return f'{definition.key}.{mail.key}'
