"""Conciliación diaria por método de pago y exportación del acta."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from PySide6.QtCore import QDate, QRegularExpression, Qt
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout,
)

from .cash_close import CashTotal
from .controls import DateField, SelectField
from .domain import display_date
from .exporting import export_csv
from .tasks import Dispatcher
from .theme import set_notice
from .window import button, label


HEADERS = ('Método', 'Moneda', 'Ingresos', 'Devoluciones', 'Neto registrado', 'Neto verificado', 'Diferencia')
KNOWN_CURRENCY = {'Pago Móvil': 'Bs', 'Efectivo Bs': 'Bs', 'Efectivo $': 'USD'}
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


@dataclass
class CloseRow:
    total: CashTotal
    currency: QLabel | SelectField
    amounts: tuple
    observed: QLineEdit
    difference: QLabel

    def unit(self):
        return self.currency.currentData() if isinstance(self.currency, SelectField) else self.currency.text()

    def net_verified(self):
        if not self.observed.hasAcceptableInput():
            return None
        return Decimal(self.observed.text().replace(',', '.')).quantize(Decimal('.01'))


class CashCloseDialog(QDialog):
    def __init__(self, owner, day=None):
        super().__init__(owner)
        self.owner = owner
        self.setWindowTitle('Cierre de caja')
        self.resize(980, 565)
        self.setMinimumSize(780, 480)
        self.dispatcher = Dispatcher(self)
        self.totals = None
        self.rows = []
        self.loading = False
        self.saving = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 18)
        layout.setSpacing(12)
        heading = QHBoxLayout()
        heading.addWidget(label('Conciliación de caja', 'title'), 1)
        heading.addWidget(label('Fecha de los movimientos', 'muted'))
        self.day = DateField(day or QDate.currentDate())
        self.day.setMaximumDate(QDate.currentDate())
        self.day.setAccessibleName('Fecha del cierre de caja')
        heading.addWidget(self.day)
        self.refresh = button('Actualizar', self.load)
        heading.addWidget(self.refresh)
        layout.addLayout(heading)
        guide = label('Introduce el neto que verificaste por cada medio. Resta las devoluciones '
                      'y excluye el fondo inicial de efectivo. Elige la moneda si el medio no tiene una fija.', 'muted')
        guide.setWordWrap(True)
        layout.addWidget(guide)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setMinimumHeight(260)
        layout.addWidget(self.scroll, 1)
        self.note = QLineEdit()
        self.note.setMaxLength(250)
        self.note.setAccessibleName('Observación del cierre')
        self.note.setPlaceholderText('Observación del cierre (obligatoria si hay diferencias)')
        self.note.textChanged.connect(self.compare)
        layout.addWidget(self.note)
        self.status = label('', 'noticeText')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        footer = QHBoxLayout()
        detail = label('Diferencia = neto verificado − neto registrado.', 'muted')
        detail.setWordWrap(True)
        footer.addWidget(detail, 1)
        footer.addWidget(button('Cerrar', self.reject))
        self.save = button('Guardar cierre CSV', self.save_close, 'primary')
        footer.addWidget(self.save)
        layout.addLayout(footer)
        self.day.dateChanged.connect(self.change_day)
        self.load()

    def status_text(self, text, warning=False):
        self.status.setText(text)
        set_notice(self.status, warning)

    def change_day(self):
        self.totals = None
        self.rows = []
        self.note.clear()
        self.load()

    def load(self):
        if self.loading or self.saving:
            return
        day = self.day.date().toString('yyyy-MM-dd')
        self.loading = True
        self.set_controls()
        self.status_text('Consultando todos los movimientos de la jornada…')
        self.dispatcher.submit(lambda: self.owner.repository.cash_close(day), self.loaded)

    def loaded(self, totals, error):
        self.loading = False
        if error:
            self.totals = None
            self.build_rows(())
            self.set_controls()
            self.status_text('No se pudo consultar la caja. Actualiza e inténtalo de nuevo.', True)
            return
        if totals != self.totals:
            self.totals = totals
            self.build_rows(totals)
        self.set_controls()
        self.compare()

    def build_rows(self, totals):
        self.rows = []
        panel = QFrame()
        panel.setObjectName('panel')
        grid = QGridLayout(panel)
        grid.setContentsMargins(14, 12, 14, 12)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(7)
        for column, title in enumerate(HEADERS):
            heading = label(title, 'muted')
            if column >= 2:
                heading.setAlignment(RIGHT)
            grid.addWidget(heading, 0, column)
            grid.setColumnStretch(column, 2 if column == 0 else 1)
        for index, item in enumerate(totals, 1):
            name = label(item.method)
            name.setWordWrap(True)
            name.setToolTip(f'{item.count} movimientos en esta fecha')
            grid.addWidget(name, index, 0)
            fixed = KNOWN_CURRENCY.get(item.method)
            if fixed:
                currency = label(fixed, 'muted')
            else:
                currency = SelectField()
                currency.addItem('Elegir', None)
                currency.addItem('Bs', 'Bs')
                currency.addItem('USD', 'USD')
                currency.setAccessibleName(f'Moneda de {item.method}')
                currency.setToolTip('Elige la moneda en la que verificaste este medio. Usa una sola moneda por método.')
                currency.currentIndexChanged.connect(self.currency_changed)
            grid.addWidget(currency, index, 1)
            amounts = tuple(label('') for _ in range(3))
            for column, amount in enumerate(amounts, 2):
                amount.setAlignment(RIGHT)
                grid.addWidget(amount, index, column)
            observed = QLineEdit()
            observed.setAlignment(RIGHT)
            observed.setPlaceholderText('—')
            observed.setAccessibleName(f'Neto verificado de {item.method}')
            observed.setValidator(QRegularExpressionValidator(
                QRegularExpression(r'-?\d{1,14}([.,]\d{1,2})?'), observed))
            observed.textChanged.connect(self.compare)
            grid.addWidget(observed, index, 5)
            difference = label('—', 'noticeText')
            difference.setAlignment(RIGHT)
            grid.addWidget(difference, index, 6)
            self.rows.append(CloseRow(item, currency, amounts, observed, difference))
        grid.setRowStretch(len(totals) + 1, 1)
        self.scroll.setWidget(panel)

    def currency_changed(self):
        for row in self.rows:
            if row.currency is self.sender():
                row.observed.clear()
                break
        self.compare()

    def set_controls(self):
        active = not self.loading and not self.saving
        self.day.setEnabled(active)
        self.refresh.setEnabled(active)
        self.scroll.setEnabled(active and self.totals is not None)
        self.note.setEnabled(active and self.totals is not None)
        self.save.setEnabled(False)

    def compare(self):
        if self.totals is None or self.loading or self.saving:
            self.save.setEnabled(False)
            return
        incomplete = differences = 0
        has_verified = False
        for row in self.rows:
            unit = row.unit()
            row.observed.setEnabled(unit is not None)
            if unit is None:
                for amount in row.amounts:
                    amount.setText('—')
                row.difference.setText('—')
                incomplete += row.total.count > 0
                continue
            income, refunds = row.total.amounts(unit)
            net = income - refunds
            for amount, value in zip(row.amounts, (income, refunds, net)):
                amount.setText(f'{value:,.2f}')
            observed = row.net_verified()
            incomplete += observed is None and (row.total.count > 0 or bool(row.observed.text()))
            has_verified |= observed is not None
            delta = observed - net if observed is not None else None
            differences += delta is not None and delta != 0
            row.difference.setText('—' if delta is None else (f'{delta:+,.2f}' if delta else '0.00'))
            set_notice(row.difference, delta is not None and delta != 0)

        if incomplete:
            self.status_text(f'Completa la moneda y el neto verificado de los medios pendientes ({incomplete}).', True)
        elif differences:
            message = ('La observación se incluirá en el cierre.' if self.note.text().strip()
                       else 'Registra una observación para guardar.')
            self.status_text(f'Medios con diferencia: {differences}. {message}', True)
        elif has_verified:
            self.status_text('Los importes verificados coinciden con el neto registrado.')
        else:
            self.status_text('Sin movimientos registrados en esta fecha. Puedes indicar 0 si verificaste la caja.')
        self.save.setEnabled(has_verified and not incomplete and (not differences or bool(self.note.text().strip())))

    def save_close(self):
        if not self.save.isEnabled():
            return
        day = self.day.date().toString('yyyy-MM-dd')
        stamp = datetime.now().astimezone()
        prefix = 'Demo_Cierre' if self.owner.repository.is_demo else 'Cierre'
        filename = f'{prefix}_Cantina_RR_{day}_{stamp:%H%M%S}.csv'
        path, _ = QFileDialog.getSaveFileName(self, 'Guardar cierre de caja', filename, 'CSV (*.csv)')
        if not path:
            return
        expected = self.totals
        session = self.owner.repository.session
        output = []
        for row in self.rows:
            observed = row.net_verified()
            if not row.total.count and observed is None:
                continue
            unit = row.unit()
            income, refunds = row.total.amounts(unit)
            net = income - refunds
            difference = observed - net if observed is not None else None
            output.append((day, stamp.isoformat(timespec='seconds'), session.username, row.total.method,
                           unit, row.total.count, income, refunds, net, observed, difference,
                           self.note.text().strip(), 'Demostración' if self.owner.repository.is_demo else 'Caja real'))
        headers = ('Fecha', 'Verificado en', 'Usuario', 'Método', 'Moneda', 'Movimientos', 'Ingresos', 'Devoluciones',
                   'Neto registrado', 'Neto verificado', 'Diferencia', 'Observación', 'Origen')

        def verify_and_save():
            current = self.owner.repository.cash_close(day)
            if current != expected:
                return current
            export_csv(path, headers, output)
            return None

        self.saving = True
        self.set_controls()
        self.status_text('Verificando los importes del día antes de guardar…')
        self.dispatcher.submit(verify_and_save, lambda current, error: self.saved(day, current, error))

    def saved(self, day, current, error):
        self.saving = False
        if error:
            self.set_controls()
            self.compare()
            self.status_text('No se pudo verificar o guardar el cierre. Revisa la conexión y la ruta.', True)
        elif current is not None:
            self.loaded(current, None)
            self.status_text('La caja cambió desde la última consulta. Revisa los nuevos importes antes de guardar.', True)
        else:
            self.set_controls()
            self.compare()
            self.status_text(f'Cierre del {display_date(day)} guardado como CSV.')

    def done(self, result):
        if self.saving:
            return
        self.dispatcher.close()
        super().done(result)
