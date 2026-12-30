from django.db.models import Value
from django.db.models.functions import Coalesce, NullIf


def job_title(prefix=''):
    """Bezeichnung eines Einsatzes als Ausdruck für `annotate`, wie juntagricos `job.type.get_name`.

    Über `job.type` bräuchte es je Einsatz eine Abfrage. `prefix` ist der Weg zum Einsatz, etwa `job__`.
    """
    recuring, onetime = f'{prefix}recuringjob__type__', f'{prefix}onetimejob__'
    return Coalesce(
        NullIf(f'{recuring}displayed_name', Value('')), f'{recuring}name',
        NullIf(f'{onetime}displayed_name', Value('')), f'{onetime}name')
