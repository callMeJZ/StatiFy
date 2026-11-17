import io

from pypdf import PdfReader
from reportlab.platypus import SimpleDocTemplate

from app.reports.math_equations import Equation, frac, row, sub, sup, text


def test_pdf_fraction_places_numerator_above_denominator_with_vector_text():
    stream = io.BytesIO()
    SimpleDocTemplate(stream).build([Equation(row("b = ", frac(text("17"), text("42"))))])
    positions = {}

    def visit(value, matrix, text_matrix, font, size):
        if value.strip() in ("17", "42"):
            positions[value.strip()] = matrix[5] + text_matrix[5]

    page = PdfReader(stream).pages[0]
    page.extract_text(visitor_text=visit)
    assert positions["17"] > positions["42"]
    assert "/XObject" not in page["/Resources"]  # Equations remain vector text, not raster pictures.


def test_long_equation_wraps_without_reducing_math_to_unreadable_size():
    equation = Equation(row(*[row(" + ", sub("X",j), " × ", sup(text("123.45"),2)) for j in range(1,11)]))
    width, height = equation.wrap(300,700)
    assert width <= 300
    assert height > 25
    assert equation.render_size >= 8
