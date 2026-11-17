"""Vector mathematics for PDF worksheets: fractions, scripts, radicals, accents.

These are PDF display equations, not editable Word/OMML document objects.
"""

from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import Flowable


class Math:
    def __init__(self, kind, *parts):
        self.kind, self.parts = kind, parts

    def metrics(self, size):
        kind, p = self.kind, self.parts
        if kind == "text":
            return pdfmetrics.stringWidth(p[0], p[1], size), .85 * size, .25 * size
        if kind == "row":
            m = [part.metrics(size) for part in p]
            return sum(v[0] for v in m), max(v[1] for v in m), max(v[2] for v in m)
        if kind == "fraction":
            a, b = p[0].metrics(size * .9), p[1].metrics(size * .9)
            return max(a[0], b[0]) + 6, .2 * size + 3 + a[2] + a[1], b[1] + b[2] + 3 - .2 * size
        if kind == "limits":
            a, lower, upper = p[0].metrics(size * 1.3), p[1].metrics(size * .55), p[2].metrics(size * .55)
            return max(a[0], lower[0], upper[0]) + 3, a[1] + upper[1] + upper[2] + 2, a[2] + lower[1] + lower[2] + 2
        a = p[0].metrics(size)
        if kind in ("sub", "sup"):
            b = p[1].metrics(size * .65)
            shift = -.3 * size if kind == "sub" else .6 * size
            return a[0] + b[0], max(a[1], shift + b[1]), max(a[2], b[2] - shift)
        return a[0] + (9 if kind == "sqrt" else 0), a[1] + 4, a[2]

    def draw(self, canvas, x, baseline, size):
        kind, p = self.kind, self.parts
        if kind == "text":
            canvas.setFont(p[1], size)
            canvas.drawString(x, baseline, p[0])
        elif kind == "row":
            for part in p:
                part.draw(canvas, x, baseline, size)
                x += part.metrics(size)[0]
        elif kind == "fraction":
            width = self.metrics(size)[0]
            a, b = p[0].metrics(size * .9), p[1].metrics(size * .9)
            bar = baseline + .2 * size
            p[0].draw(canvas, x + (width - a[0]) / 2, bar + 3 + a[2], size * .9)
            p[1].draw(canvas, x + (width - b[0]) / 2, bar - 3 - b[1], size * .9)
            canvas.setLineWidth(.6)
            canvas.line(x, bar, x + width, bar)
        elif kind in ("sub", "sup"):
            p[0].draw(canvas, x, baseline, size)
            p[1].draw(canvas, x + p[0].metrics(size)[0], baseline + (-.3 if kind == "sub" else .6) * size, size * .65)
        elif kind == "limits":
            width = self.metrics(size)[0]
            a, lower, upper = p[0].metrics(size * 1.3), p[1].metrics(size * .55), p[2].metrics(size * .55)
            p[0].draw(canvas, x + (width - a[0]) / 2, baseline, size * 1.3)
            p[1].draw(canvas, x + (width - lower[0]) / 2, baseline - a[2] - lower[1] - 2, size * .55)
            p[2].draw(canvas, x + (width - upper[0]) / 2, baseline + a[1] + upper[2] + 2, size * .55)
        elif kind == "sqrt":
            a = p[0].metrics(size)
            p[0].draw(canvas, x + 9, baseline, size)
            path = canvas.beginPath()
            path.moveTo(x, baseline + 2)
            path.lineTo(x + 3, baseline - a[2])
            path.lineTo(x + 7, baseline + a[1] + 2)
            path.lineTo(x + 9 + a[0], baseline + a[1] + 2)
            canvas.setLineWidth(.7)
            canvas.drawPath(path)
        else:
            a = p[0].metrics(size)
            p[0].draw(canvas, x, baseline, size)
            canvas.setLineWidth(.6)
            if kind == "bar":
                canvas.line(x, baseline + a[1] + 1, x + a[0], baseline + a[1] + 1)
            else:
                path = canvas.beginPath()
                path.moveTo(x, baseline + a[1])
                path.lineTo(x + a[0] / 2, baseline + a[1] + 3)
                path.lineTo(x + a[0], baseline + a[1])
                canvas.drawPath(path)


def text(value, italic=False):
    return Math("text", str(value), "Times-Italic" if italic else "Times-Roman")


def row(*parts):
    return Math("row", *(part if isinstance(part, Math) else text(part) for part in parts))


def sub(base, index):
    return Math("sub", base if isinstance(base, Math) else text(base, True), text(index))


def sup(base, exponent):
    return Math("sup", base if isinstance(base, Math) else text(base, True), text(exponent))


def frac(numerator, denominator):
    return Math("fraction", row(numerator), row(denominator))


def sqrt(value):
    return Math("sqrt", row(value))


def bar(value):
    return Math("bar", row(value))


def hat(value):
    return Math("hat", row(value))


def summation(value, lower="i=1", upper="n"):
    return row(Math("limits", text("∑"), text(lower), text(upper)), value)


class Equation(Flowable):
    """An unsplittable display equation, with measured size and vector text."""
    def __init__(self, expression, size=11):
        super().__init__()
        self.expression = expression if expression.kind == "row" else row(expression)
        self.size = size
        self.spaceBefore = 5
        self.spaceAfter = 7
        self.hAlign = "LEFT"

    def wrap(self, available_width, available_height):
        self.render_size = self.size
        width, ascent, descent = self.expression.metrics(self.render_size)
        if width > available_width:
            self.render_size = max(8, self.size * available_width / width)
        self.lines = []
        parts, line_width = [], 0
        for part in self.expression.parts:
            part_width = part.metrics(self.render_size)[0]
            if part_width > available_width:
                return self._single_line(available_width)
            if parts and line_width + part_width > available_width:
                self.lines.append(row(*parts))
                parts, line_width = [], 0
            parts.append(part)
            line_width += part_width
        if parts:
            self.lines.append(row(*parts))
        metrics = [line.metrics(self.render_size) for line in self.lines]
        self.width = max(m[0] for m in metrics)
        self.height = sum(m[1] + m[2] for m in metrics) + 5 * (len(metrics) - 1)
        return self.width, self.height

    def _single_line(self, available_width):
        self.render_size = min(self.size, self.size * available_width / self.expression.metrics(self.size)[0])
        self.lines = [self.expression]
        self.width, ascent, descent = self.expression.metrics(self.render_size)
        self.height = ascent + descent
        return self.width, self.height

    def draw(self):
        self.canv.saveState()
        self.canv.setFillColor(colors.HexColor("#121A46"))
        self.canv.setStrokeColor(colors.HexColor("#121A46"))
        y = self.height
        for line in self.lines:
            _, ascent, descent = line.metrics(self.render_size)
            line.draw(self.canv, 0, y - ascent, self.render_size)
            y -= ascent + descent + 5
        self.canv.restoreState()
