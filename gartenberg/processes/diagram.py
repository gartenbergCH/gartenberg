"""Ablaufdiagramm einer Prozessart: Anordnung und Masse für das SVG in `gartenberg/processes/diagram.html`.

Die Spalte ist der längste Weg von einem Anfangsschritt. In der Spalte stehen die Schritte auf der Höhe ihrer
Voraussetzungen, bei gleicher Höhe in der Reihenfolge der Definition. Ein Pfeil über mehrere Spalten belegt dazwischen
eine eigene Zeile, so durchquert er kein Kästchen.
"""
import textwrap
from dataclasses import dataclass
from typing import NamedTuple

from gartenberg.processes.engine import DONE, NOT_APPLICABLE, OPEN, WAITING

# Der Stand ist auch ohne Farbe erkennbar
STATUS_LABELS = {DONE: '✓ erledigt', OPEN: '● offen', WAITING: '… wartet', NOT_APPLICABLE: '– trifft nicht zu'}

# Masse in Pixeln. SVG bricht Text nicht um, deshalb so viele Zeichen je Zeile, wie sicher in ein Kästchen passen
BOX_WIDTH, COLUMN_GAP, ROW_GAP, MARGIN = 190, 50, 20, 10
LABEL_CHARS, LABEL_HEIGHT = 23, 18
NOTE_CHARS, NOTE_HEIGHT = 28, 16
BOX_PADDING = 10


class Line(NamedTuple):
    text: str
    kind: str  # label, note oder status
    y: int


class Arrow(NamedTuple):
    source: str
    target: str
    path: str


@dataclass(frozen=True)
class Box:
    key: str
    column: int
    row: int
    x: int
    y: int
    lines: list[Line]
    status: str


@dataclass(frozen=True)
class Diagram:
    key: str
    label: str
    width: int
    height: int
    box_width: int
    box_height: int
    boxes: list[Box]
    arrows: list[Arrow]


def build_diagram(definition, states=None):
    """Diagramm einer Prozessart, mit `states` (aus `engine.evaluate`) samt dem Stand eines Prozesses."""
    columns = _columns(definition.steps)
    rows = _rows(definition.steps, columns)
    statuses = {key: state.status for key, state in (states or {}).items()}
    texts = {step.key: _texts(definition, step, statuses.get(step.key)) for step in definition.steps}
    box_height = 2 * BOX_PADDING + max((_height(text) for text in texts.values()), default=0)

    def left(column):
        return MARGIN + column * (BOX_WIDTH + COLUMN_GAP)

    def top(row):
        return MARGIN + row * (box_height + ROW_GAP)

    boxes = [
        Box(step.key, columns[step.key], row, left(columns[step.key]), top(row), _lines(texts[step.key], top(row)),
            statuses.get(step.key, ''))
        for step in definition.steps for row in [rows[step.key, columns[step.key]]]]
    arrows = [
        Arrow(source, step.key, _path([
            (left(column), top(rows[source, column]) + box_height // 2)
            for column in range(columns[source], columns[step.key])
        ] + [(left(columns[step.key]), top(rows[step.key, columns[step.key]]) + box_height // 2)]))
        for step in definition.steps for source in step.after]
    return Diagram(
        key=definition.key, label=definition.label, box_width=BOX_WIDTH, box_height=box_height, boxes=boxes,
        arrows=arrows, width=left(max(columns.values(), default=0)) + BOX_WIDTH + MARGIN,
        height=top(max(rows.values(), default=0)) + box_height + MARGIN)


def _columns(steps):
    columns = {}
    for step in steps:  # Voraussetzungen stehen immer weiter oben
        columns[step.key] = max((columns[key] + 1 for key in step.after), default=0)
    return columns


def _rows(steps, columns):
    """Zeile je Schritt und Spalte. Schritte mit späteren Folgeschritten belegen auch in den Spalten dazwischen eine."""
    last = {step.key: columns[step.key] for step in steps}  # letzte Spalte, in der ein Schritt eine Zeile belegt
    for step in steps:
        for key in step.after:
            last[key] = max(last[key], columns[step.key] - 1)
    rows = {}
    for column in range(max(columns.values(), default=-1) + 1):
        heights = []
        for step in steps:
            if columns[step.key] == column:
                before = [rows[key, column - 1] for key in step.after]
                heights.append((sum(before) / len(before) if before else 0, step.key))
            elif columns[step.key] < column <= last[step.key]:
                heights.append((rows[step.key, column - 1], step.key))
        # `sorted` lässt bei gleicher Höhe die Reihenfolge der Definition
        for row, (_, key) in enumerate(sorted(heights, key=lambda entry: entry[0])):
            rows[key, column] = row
    return rows


def _texts(definition, step, status):
    """Textzeilen eines Kästchens als Paare aus Text und Art."""
    texts = [(line, 'label') for line in textwrap.wrap(step.label, LABEL_CHARS)]
    notes = []
    if condition := definition.condition_label(step):
        notes.append(f'nur falls: {condition}')
    if step.detect:
        notes.append('automatisch erkannt')
    texts += [(line, 'note') for note in notes for line in textwrap.wrap(note, NOTE_CHARS)]
    if status:
        texts.append((STATUS_LABELS[status], 'status'))
    return texts


def _line_height(kind):
    return LABEL_HEIGHT if kind == 'label' else NOTE_HEIGHT


def _height(texts):
    return sum(_line_height(kind) for _, kind in texts)


def _lines(texts, top):
    lines, y = [], top + BOX_PADDING
    for text, kind in texts:
        y += _line_height(kind)
        lines.append(Line(text, kind, y - 4))  # y ist die Grundlinie der Schrift
    return lines


def _path(points):
    """Pfad von Kästchen zu Kästchen; `points` sind die linken Ränder auf halber Höhe, dazwischen die belegten Zeilen."""
    (x, y), *following = points
    path = f'M{x + BOX_WIDTH} {y}'
    for index, (next_x, next_y) in enumerate(following, start=1):
        middle = next_x - COLUMN_GAP // 2
        path += f' C{middle} {y} {middle} {next_y} {next_x} {next_y}'
        if index < len(following):
            path += f' H{next_x + BOX_WIDTH}'
        y = next_y
    return path
