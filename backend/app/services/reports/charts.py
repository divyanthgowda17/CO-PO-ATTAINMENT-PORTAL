"""Native Excel charts for the CO attainment workbook.

The charts read cells in the workbook, so they follow any later correction made in Excel.
"""
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties

INK, TARGET, GRID = "257DE0", "3F3F46", "E7E7E7"
# Colour-blind-safe order, assigned by position (same as the portal's charts).
SLOTS = ("257DE0", "F47230", "00B894", "F2A600", "EE7FAC", "008A17", "6A4CE2")


def _axes(chart, y_title, x_title=None, percent=False, top=None):
    chart.x_axis.delete = chart.y_axis.delete = False   # openpyxl hides axes unless told otherwise
    chart.y_axis.title, chart.x_axis.title = y_title, x_title
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill=GRID, w=6350))
    chart.y_axis.scaling.min = 0
    if top is not None:
        chart.y_axis.scaling.max = top
    chart.y_axis.number_format = "0%" if percent else "0"
    chart.y_axis.numFmt.sourceLinked = False
    chart.legend.position = "b"


def _labels(series, fmt, position=None):
    series.dLbls = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False,
                                 numFmt=fmt, dLblPos=position)


def _fill(series, colour):
    series.graphicalProperties = GraphicalProperties(solidFill=colour)
    series.graphicalProperties.line.solidFill = colour


def attained_vs_target(ws, title, header_row, rows, cat_col, attained_col, target_col=None, width=17, height=8.5):
    """Columns for the attained share, with the target drawn as a marked line."""
    first, last = header_row + 1, header_row + rows
    bar = BarChart()
    bar.type, bar.title, bar.gapWidth = "col", title, 80
    bar.add_data(Reference(ws, min_col=attained_col, min_row=header_row, max_row=last), titles_from_data=True)
    bar.set_categories(Reference(ws, min_col=cat_col, min_row=first, max_row=last))
    _fill(bar.series[0], INK)
    _labels(bar.series[0], "0%", "inBase")
    bar.series[0].dLbls.txPr = _white()
    _axes(bar, "% of students" if target_col else "Attainment", percent=True, top=1)
    if target_col:
        line = LineChart()
        line.add_data(Reference(ws, min_col=target_col, min_row=header_row, max_row=last), titles_from_data=True)
        s = line.series[0]
        s.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=TARGET, w=22225, prstDash="dash"))
        s.marker.symbol, s.marker.size = "diamond", 8
        s.marker.graphicalProperties = GraphicalProperties(solidFill=TARGET)
        s.smooth = False
        bar += line
    else:
        bar.legend = None
    bar.width, bar.height = width, height
    return bar


def _white():
    from openpyxl.chart.text import RichText
    from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
    cp = CharacterProperties(b=True, sz=1000, solidFill="FFFFFF")
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp), endParaRPr=cp)])


def stacked_components(ws, title, header_row, rows, cat_col, first_col, n, width=17, height=8.5):
    ch = BarChart()
    ch.type, ch.grouping, ch.overlap, ch.gapWidth, ch.title = "col", "stacked", 100, 80, title
    ch.add_data(Reference(ws, min_col=first_col, max_col=first_col + n - 1, min_row=header_row, max_row=header_row + rows),
                titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=cat_col, min_row=header_row + 1, max_row=header_row + rows))
    for s, c in zip(ch.series, SLOTS):
        _fill(s, c)
    _axes(ch, "Average points (out of 100)", top=100)
    ch.width, ch.height = width, height
    return ch


def score_bands(ws, title, header_row, rows, cat_col, first_col, n, width=17, height=8.5):
    ch = BarChart()
    ch.type, ch.grouping, ch.gapWidth, ch.title = "col", "clustered", 60, title
    ch.add_data(Reference(ws, min_col=first_col, max_col=first_col + n - 1, min_row=header_row, max_row=header_row + rows),
                titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=cat_col, min_row=header_row + 1, max_row=header_row + rows))
    for i, s in enumerate(ch.series):
        _fill(s, SLOTS[i % len(SLOTS)])
    _axes(ch, "Students", "CO score")
    ch.width, ch.height = width, height
    return ch
