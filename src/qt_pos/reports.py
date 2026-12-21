"""Reportes completos por período y exportación explícita a CSV privado."""
from decimal import Decimal
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget
from .controls import DateField, SelectField
from .domain import display_date, display_name, moneda
from .exporting import export_csv
from .models import TableModel
from .tasks import Dispatcher
from .window import button, empty_state, label, table, table_columns

FIELDS={
    'Ventas':(('Pedido','Fecha','Persona','Familia','Total USD','Pagado USD','Pendiente USD','Estado'),
              ('id_pedido','fecha_pedido','persona','cuenta','total_usd','pagado_usd','pendiente_usd','estado_pago')),
    'Cuentas':(('Familia','Integrantes','Teléfono','Deuda USD','A favor USD','Estado'),
               ('nombre_referencia','personas','telefono','deuda_usd','saldo_favor_usd','estado_cuenta')),
    'Movimientos':(('Referencia','Fecha','Familia','Persona','Tipo','USD','Método','Estado','Nota'),
                   ('referencia','fecha','cuenta','persona','tipo','monto_usd','metodo','estado_registro','nota')),
}

WIDTHS = {
    'Ventas': (80, 108, None, None, 105, 105, 123, 104),
    'Cuentas': (None, None, 135, 112, 112, 96),
    'Movimientos': (106, 108, None, None, 125, 94, 111, 100, None),
}


class ReportsPage(QFrame):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner;self.dispatcher=Dispatcher(self);self.ticket=None
        self.rows=();self.headers=();self.result_key=None
        self.order_ids = ()
        self._exporting=False
        self.setObjectName('panel')
        layout=QVBoxLayout(self);layout.setContentsMargins(20,20,20,20);layout.setSpacing(14)
        layout.addWidget(label('Configurar reporte','section'))
        row=QHBoxLayout()
        self.kind=SelectField();self.kind.addItems(tuple(FIELDS))
        self.start=DateField(QDate.currentDate().addDays(1-QDate.currentDate().day()))
        self.end=DateField(QDate.currentDate())
        self.family=SelectField();self.family.addItem('Todas las familias',None)
        self.state=SelectField();self.state.addItems(('Todos','Moroso','Al día'))
        for title, field, stretch in (('Tipo de reporte', self.kind, 1), ('Cuenta familiar', self.family, 2),
                                      ('Solvencia actual', self.state, 1)):
            field.setAccessibleName(title)
            col = QVBoxLayout()
            col.addWidget(label(title, 'muted'))
            col.addWidget(field)
            row.addLayout(col, stretch)
        layout.addLayout(row)
        self.period = QWidget()
        dates = QHBoxLayout(self.period)
        dates.setContentsMargins(0, 0, 0, 0)
        for title, field in (('Desde', self.start), ('Hasta', self.end)):
            field.setAccessibleName(title)
            dates.addWidget(label(title, 'muted'))
            dates.addWidget(field)
        for caption, offset in (('Hoy', 0), ('Este mes', None), ('Mes anterior', -1)):
            dates.addWidget(button(caption, lambda checked=False, days=offset: self.set_period(days), 'category'))
        dates.addStretch()
        layout.addWidget(self.period)
        self.movement_filters = QWidget()
        filters = QHBoxLayout(self.movement_filters)
        filters.setContentsMargins(0, 0, 0, 0)
        self.movement_type = SelectField()
        self.movement_type.addItems(('Todos', 'Pedido', 'Cobro', 'Aplicación de pago', 'Uso de saldo',
                                     'Anticipo', 'Reintegro', 'Apertura', 'Devolución', 'Anulación'))
        self.movement_method = SelectField()
        self.movement_method.addItems(('Todos', 'Efectivo $', 'Efectivo Bs', 'Pago Móvil', 'Transferencia', 'Saldo a Favor'))
        self.movement_state = SelectField()
        self.movement_state.addItems(('Todos', 'Activo', 'Anulado'))
        for caption, control in (('Tipo de movimiento', self.movement_type), ('Método', self.movement_method),
                                 ('Estado del registro', self.movement_state)):
            control.setAccessibleName(caption)
            col = QVBoxLayout()
            col.addWidget(label(caption, 'muted'))
            col.addWidget(control)
            filters.addLayout(col, 1)
            control.currentIndexChanged.connect(self.filters_changed)
        layout.addWidget(self.movement_filters)
        actions = QHBoxLayout()
        self.note = label('', 'muted')
        self.note.setWordWrap(True)
        actions.addWidget(self.note, 1)
        self.generate = button('Generar', self.load, 'primary')
        self.export = button('Exportar CSV', self.export_current)
        self.details = button('Ver pedido', lambda: self.open_sale(self.view.currentIndex()))
        self.export.setEnabled(False)
        actions.addWidget(self.details)
        actions.addWidget(self.generate)
        actions.addWidget(self.export)
        layout.addLayout(actions)
        self.results = QStackedWidget()
        self.results.addWidget(empty_state('Prepara tu reporte', 'Elige un tipo de reporte y los filtros. Luego pulsa Generar.'))
        self.results.addWidget(empty_state('Sin resultados', 'Cambia las fechas, la cuenta o la solvencia y vuelve a generar.'))
        self.results.addWidget(empty_state('Generando reporte…', 'Puedes seguir navegando mientras se consulta la información.'))
        self.model = TableModel((), self)
        self.view = table(self.model)
        self.view.doubleClicked.connect(self.open_sale)
        self.view.selectionModel().currentRowChanged.connect(self.update_details)
        self.results.addWidget(self.view)
        self.summary = label('', 'reportTotals')
        self.summary.setWordWrap(True);layout.addWidget(self.summary)
        layout.addWidget(self.results, 1)
        for control,signal in ((self.kind,'currentIndexChanged'),(self.family,'currentIndexChanged'),
                               (self.state,'currentIndexChanged'),(self.start,'dateChanged'),(self.end,'dateChanged')):
            getattr(control,signal).connect(self.filters_changed)
        self.filters_changed()

    def set_period(self, days):
        today = QDate.currentDate()
        first = today.addDays(1 - today.day())
        self.start.setDate(first.addMonths(-1) if days == -1 else (first if days is None else today.addDays(-days)))
        self.end.setDate(first.addDays(-1) if days == -1 else today)

    def current_key(self):
        kind = self.kind.currentText()
        dates = ('', '') if kind == 'Cuentas' else (self.start.date().toString('yyyy-MM-dd'), self.end.date().toString('yyyy-MM-dd'))
        key = (kind, *dates, self.family.currentData(), self.state.currentText())
        if kind == 'Movimientos':
            key += tuple(field.currentText() for field in (self.movement_type, self.movement_state, self.movement_method))
        return key

    def filters_changed(self,*args):
        is_current = self.result_key == self.current_key()
        self.export.setEnabled(not self._exporting and is_current and bool(self.rows))
        accounts = self.kind.currentText() == 'Cuentas'
        self.period.setVisible(not accounts)
        self.movement_filters.setVisible(self.kind.currentText() == 'Movimientos')
        self.results.setCurrentIndex((3 if self.rows else 1) if is_current else 0)
        self.summary.setVisible(is_current and bool(self.rows))
        self.update_details()
        if not is_current:
            self.note.setText('Cuentas muestra saldos actuales. Pulsa Generar.' if accounts else
                              'Pulsa Generar para consultar el período seleccionado.')

    def update_snapshot(self,snapshot):
        if self.ticket is not None:
            self.dispatcher.discard(self.ticket)
            self.ticket=None
            self.generate.setEnabled(True)
        identifier=self.family.currentData()
        self.family.blockSignals(True);self.family.clear();self.family.addItem('Todas las familias',None)
        for a in snapshot.accounts:self.family.addItem(a.name,a.id)
        self.family.setCurrentIndex(max(0,self.family.findData(identifier)));self.family.blockSignals(False)
        # Una escritura puede haber cambiado los registros que originaron el CSV.
        self.result_key=None
        self.filters_changed()
        self.note.setText('Datos actualizados. Pulsa Generar para obtener el reporte vigente.')

    def load(self):
        key=self.current_key()
        if key[0]!='Cuentas' and key[1]>key[2]:
            self.note.setText('Desde debe ser anterior o igual a Hasta.');return
        if self.ticket is not None:self.dispatcher.discard(self.ticket)
        self.generate.setEnabled(False);self.export.setEnabled(False)
        self.result_key = None
        self.update_details()
        self.results.setCurrentIndex(2)
        self.summary.hide()
        self.note.setText('Generando reporte… Puedes seguir navegando.')
        self.ticket=self.dispatcher.submit(lambda:self.owner.repository.report(*key),lambda rows,error:self.received(key,rows,error))

    def received(self,key,rows,error):
        self.ticket=None;self.generate.setEnabled(True)
        if key!=self.current_key():
            self.filters_changed()
            self.note.setText('Filtros modificados. Genera nuevamente el reporte.');return
        if error:
            self.filters_changed()
            self.note.setText(error);return
        self.result_key=key
        self.headers,fields=FIELDS[key[0]]
        self.rows=tuple(tuple(display_date(r.get(f)) if f in ('fecha','fecha_pedido') else r.get(f,'') for f in fields) for r in rows)
        self.order_ids = tuple(r.get('id_pedido') for r in rows)
        table_rows = (
            tuple(moneda(value) if 'USD' in title and value != '' else
                  display_name(value) if field == 'persona' else value
                  for title, field, value in zip(self.headers, fields, row))
            for row in self.rows
        )
        self.model.beginResetModel()
        self.model.headers = self.headers
        self.model.rows = tuple(table_rows)
        self.model.endResetModel()
        table_columns(self.view, WIDTHS[key[0]])
        self.filters_changed()
        if key[0]=='Ventas':
            self.summary.setText('Ventas: '+moneda(sum((Decimal(str(r['total_usd'])) for r in rows),Decimal('0')))+
                                 ' · Pendiente: '+moneda(sum((Decimal(str(r['pendiente_usd'])) for r in rows),Decimal('0'))))
        elif key[0]=='Cuentas':
            self.summary.setText('Deuda actual: '+moneda(sum((Decimal(str(r['deuda_usd'])) for r in rows),Decimal('0')))+
                                 ' · A favor: '+moneda(sum((Decimal(str(r['saldo_favor_usd'])) for r in rows),Decimal('0'))))
        else:
            def total(kind):return sum((Decimal(str(r['monto_usd'])) for r in rows if r['tipo']==kind and r['estado_registro']=='Activo'),Decimal('0'))
            self.summary.setText('Ingresos: '+moneda(total('Cobro'))+' · Devoluciones: '+moneda(total('Devolución')))
        count = '1 resultado' if len(self.rows) == 1 else f'{len(self.rows)} resultados'
        self.note.setText(f'{count}. '+('Sin resultados para estos filtros.' if not self.rows else
                         ('Saldo actual de las familias.' if key[0]=='Cuentas' else 'No se suman aplicaciones y anticipos como ingresos adicionales.')))

    def open_sale(self, index):
        if not index.isValid() or self.result_key != self.current_key():
            return
        identifier = self.order_ids[index.row()]
        if identifier is None:
            return
        from .operations import OrderDialog
        OrderDialog(self.owner, identifier).exec()

    def update_details(self, *_):
        index = self.view.currentIndex()
        self.details.setEnabled(index.isValid() and self.result_key == self.current_key()
                                and index.row() < len(self.order_ids) and self.order_ids[index.row()] is not None)

    def open_movements(self, account_id):
        index = self.family.findData(account_id)
        if index < 0:
            return
        self.owner.navigate(6)
        self.kind.setCurrentText('Movimientos')
        self.family.setCurrentIndex(index)
        self.state.setCurrentIndex(0)
        for field in (self.movement_type, self.movement_state, self.movement_method):
            field.setCurrentIndex(0)
        self.set_period(None)
        self.load()

    def export_current(self):
        if not self.export.isEnabled() or self._exporting:return
        path,_=QFileDialog.getSaveFileName(self,'Guardar reporte de demostración','Cantina_RR_Demo_'+QDate.currentDate().toString('yyyyMMdd')+'.csv','CSV (*.csv)')
        if not path:return
        headers,rows=self.headers,self.rows
        self._exporting=True
        self.export.setEnabled(False)
        self.note.setText('Guardando CSV…')
        self.dispatcher.submit(lambda:export_csv(path,headers,rows),self.exported)

    def exported(self,value,error):
        self._exporting=False
        self.note.setText('No se pudo guardar el archivo. Revisa su carpeta y permisos.' if error else
                          'Reporte de demostración guardado. No introduzcas datos personales reales.')
        self.export.setEnabled(self.result_key is not None and self.result_key==self.current_key() and bool(self.rows))
