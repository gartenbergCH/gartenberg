"""Verzeichnis der Prozessarten. Registriert wird in `gartenberg/processes/types/__init__.py`."""
from gartenberg.processes.definition import ProcessDefinition

process_types: dict[str, ProcessDefinition] = {}


def register(definition):
    """Nimmt eine Prozessart auf; `ValueError`, wenn ihre Definition fehlerhaft oder ihr Schlüssel vergeben ist."""
    definition.check()
    if definition.key in process_types:
        raise ValueError(f'Die Prozessart «{definition.key}» ist bereits registriert.')
    process_types[definition.key] = definition
