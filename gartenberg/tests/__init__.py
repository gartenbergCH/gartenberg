import logging
import warnings

# Die Tests lösen Login-Sperren und weitere Fehlerfälle absichtlich aus. Die dabei erwarteten
# Warnungen füllen sonst die Ausgabe; Fehler (ERROR) bleiben sichtbar.
logging.getLogger('axes').setLevel(logging.ERROR)
logging.getLogger('django.request').setLevel(logging.ERROR)

# WhiteNoise sucht STATIC_ROOT, das es ohne collectstatic nicht gibt.
warnings.filterwarnings('ignore', message='No directory at', category=UserWarning)

# Im Testcontainer liegt die Schrift Symbola nicht unter dem in den PDF-Templates fest verdrahteten
# Produktionspfad /code/static. xhtml2pdf meldet das (samt HTML-Dump) bei jedem PDF und weicht auf
# Helvetica aus; für die Testaussagen ist das ohne Belang.
logging.getLogger('xhtml2pdf').setLevel(logging.ERROR)
