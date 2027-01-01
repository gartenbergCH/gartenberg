"""Ablaufdiagramme (openspec: processes)."""
import re

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from gartenberg.processes.definition import Condition, Outcome, outcome_is
from gartenberg.processes.diagram import build_diagram
from gartenberg.processes.types.example import ExampleProcess
from gartenberg.tests.processes_base import Flow, ProcessMixin, noted, step
from gartenberg.tests.test_assignment_amount import STORAGES

DECISION = (Outcome('ja', 'Verlängern'), Outcome('nein', 'Nicht verlängern'))
BRANCH = (
    step('entscheid', outcomes=DECISION),
    step('umwandeln', 'entscheid', condition=outcome_is('entscheid', 'ja')),
    step('beenden', 'entscheid', condition=outcome_is('entscheid', 'nein')),
)


class LayoutTest(SimpleTestCase):
    """Anordnung der Kästchen und Pfeile"""
    def places(self, *steps):
        """Spalte und Zeile je Schritt."""
        self.diagram = build_diagram(Flow(*steps))
        return {box.key: (box.column, box.row) for box in self.diagram.boxes}

    def arrows(self):
        return [(arrow.source, arrow.target) for arrow in self.diagram.arrows]

    def test_verzweigung(self):
        self.assertEqual(self.places(*BRANCH), {'entscheid': (0, 0), 'umwandeln': (1, 0), 'beenden': (1, 1)})
        self.assertEqual(self.arrows(), [('entscheid', 'umwandeln'), ('entscheid', 'beenden')])
        self.assertEqual([[line.text for line in box.lines if line.kind == 'note'] for box in self.diagram.boxes],
                         [[], ['nur falls: Verlängern'], ['nur falls: Nicht verlängern']])

    def test_unabhaengige_schritte(self):
        self.assertEqual(self.places(step('a'), step('b'), step('c')), {'a': (0, 0), 'b': (0, 1), 'c': (0, 2)})
        self.assertEqual(self.arrows(), [])

    def test_parallel_und_wieder_zusammen(self):
        places = self.places(step('a'), step('b', 'a'), step('c', 'a'), step('d', 'b', 'c'))
        self.assertEqual(places, {'a': (0, 0), 'b': (1, 0), 'c': (1, 1), 'd': (2, 0)})
        self.assertEqual(self.arrows(), [('a', 'b'), ('a', 'c'), ('b', 'd'), ('c', 'd')])

    def test_laengster_weg_bestimmt_die_spalte(self):
        places = self.places(step('a'), step('b', 'a'), step('c', 'a', 'b'))
        self.assertEqual(places['c'][0], 2)

    def test_folgeschritt_auf_hoehe_seiner_voraussetzung(self):
        places = self.places(step('a'), step('b'), step('zu_b', 'b'), step('zu_a', 'a'))
        self.assertEqual((places['zu_a'], places['zu_b']), ((1, 0), (1, 1)))

    def test_pfeile_durchqueren_kein_kaestchen(self):
        for steps in ((step('a'), step('b', 'a'), step('c', 'b'), step('d', 'a', 'c')), ExampleProcess.steps):
            self.places(*steps)
            boxes = {box.key: box for box in self.diagram.boxes}
            self.assertEqual(len({(box.column, box.row) for box in boxes.values()}), len(boxes))
            for arrow in self.diagram.arrows:
                for y, left in self.lanes(arrow):
                    crossed = [box.key for box in boxes.values()
                               if box.x == left and box.y <= y <= box.y + self.diagram.box_height]
                    self.assertEqual(crossed, [], f'{arrow.source} -> {arrow.target}')

    def lanes(self, arrow):
        """Waagrechte Stücke eines Pfeils zwischen zwei Spalten: Höhe und linker Rand."""
        return [(int(y), int(x)) for x, y in re.findall(r'(\d+) (\d+) H', arrow.path)]

    def test_alles_liegt_im_bild(self):
        self.places(*ExampleProcess.steps)
        for box in self.diagram.boxes:
            self.assertLess(box.x + self.diagram.box_width, self.diagram.width)
            self.assertLess(box.y + self.diagram.box_height, self.diagram.height)
            self.assertLess(max(line.y for line in box.lines), box.y + self.diagram.box_height)


@override_settings(STORAGES=STORAGES)
class DiagramPagesTest(ProcessMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.manager('Anna'))

    def test_ablaeufe(self):
        self.define(*BRANCH, step('abo', 'umwandeln', detect=noted('aktiv')),
                    step('kinder', condition=Condition('Mit Kindern', noted('Kinder'))))
        response = self.client.get(reverse('process-flows'))
        self.assertContains(response, 'Testablauf')
        for text in ('nur falls: Verlängern', 'nur falls: Nicht verlängern', 'nur falls: Mit Kindern',
                     'automatisch erkannt'):
            self.assertContains(response, text, 1)
        self.assertContains(response, 'data-from="entscheid" data-to="beenden"', 1)
        self.assertNotContains(response, 'offen')

    def test_ohne_prozessart(self):
        self.assertContains(self.client.get(reverse('process-flows')), 'Es gibt noch keine Prozessarten.')

    def test_stand_eines_prozesses(self):
        self.start(*BRANCH, step('abschluss', 'umwandeln', 'beenden'))
        self.done('entscheid', outcome='ja')
        response = self.client.get(reverse('process-detail', args=[self.process.pk]))
        svg = re.search(r'<svg.*?</svg>', response.content.decode(), re.DOTALL).group()
        shown = dict(re.findall(r'data-step="(\w+)".*?<text class="status"[^>]*>([^<]*)', svg, re.DOTALL))
        self.assertEqual(shown, {'entscheid': '✓ erledigt', 'umwandeln': '● offen', 'beenden': '– trifft nicht zu',
                                 'abschluss': '… wartet'})
