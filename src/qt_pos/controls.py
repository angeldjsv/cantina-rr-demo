"""Controles compartidos: calendario legible y desplegables de estilo consistente."""
from PySide6.QtCore import QLocale, QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QPalette, QTextCharFormat
from PySide6.QtWidgets import QApplication, QCalendarWidget, QComboBox, QDateEdit, QTableView, QHeaderView
from .theme import colors


def chevron(widget):
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = '#B7C9DB' if colors(widget)['dark'] or widget.objectName()=='themeSwitch' else '#64748B'
    painter.setPen(QPen(QColor(color if widget.isEnabled() else '#A7B0BD'), 1.6))
    x, y = widget.width()-18, widget.height()/2
    painter.drawPolyline(QPolygonF([QPointF(x-4,y-2),QPointF(x,y+2),QPointF(x+4,y-2)]))
    painter.end()


class SelectField(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('selectField')
        self.setMaxVisibleItems(8)
        self.view().setTextElideMode(Qt.TextElideMode.ElideNone)

    def showPopup(self):
        self.view().setMinimumWidth(max(180,self.width()))
        super().showPopup()

    def paintEvent(self, event):
        super().paintEvent(event)
        chevron(self)


class CalendarPopup(QCalendarWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLocale(QLocale('es_VE'))
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        self.setMinimumSize(360,300)
        self.setGridVisible(False)
        grid = self.findChild(QTableView)
        if grid:
            grid.setTextElideMode(Qt.TextElideMode.ElideNone)
            grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            grid.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def showEvent(self,event):
        weekend=QTextCharFormat()
        dark=QApplication.palette().color(QPalette.ColorRole.Window).lightness()<128
        weekend.setForeground(QColor('#FFB4AA' if dark else '#AF332B'))
        for day in (Qt.DayOfWeek.Saturday,Qt.DayOfWeek.Sunday):self.setWeekdayTextFormat(day,weekend)
        super().showEvent(event)


class DateField(QDateEdit):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setObjectName('dateField')
        self.setLocale(QLocale('es_VE'))
        self.setDisplayFormat('dd-MM-yyyy')
        self.setCalendarPopup(True)
        self.setCalendarWidget(CalendarPopup(self))

    def paintEvent(self, event):
        super().paintEvent(event)
        chevron(self)
