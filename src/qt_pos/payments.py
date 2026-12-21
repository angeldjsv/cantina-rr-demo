"""Cobros por cuenta familiar; las escrituras usan el servicio financiero existente."""
from decimal import Decimal

from PySide6.QtCore import QDate, QLocale, QSortFilterProxyModel, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLineEdit,
    QMessageBox, QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from .controls import DateField, SelectField
from .domain import PAYMENT_METHODS, PaymentRequest, PaymentOutcome, OrderStatus, importe, moneda, display_date
from .models import TableModel
from .window import button, empty_state, label, rule, table, table_columns
from .theme import set_notice


class AccountFilter(QSortFilterProxyModel):
    def __init__(self, page):
        super().__init__(page)
        self.page = page

    def filterAcceptsRow(self, row, parent):
        account = self.page.accounts[row]
        balance = self.page.balance_filter.currentData()
        if balance == 'debt' and account.debt <= 0:
            return False
        if balance == 'credit' and account.balance <= 0:
            return False
        return super().filterAcceptsRow(row, parent)


class AccountsPage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.accounts = ()
        self.account = None
        self.pending_request = None
        self._compact_table = None
        self.full_payment = False
        self.review_needed = False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(20)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        layout.addWidget(self.tabs, 1)
        accounts_panel = QFrame()
        accounts_panel.setObjectName('panel')
        left = QVBoxLayout(accounts_panel)
        left.setContentsMargins(18, 18, 18, 18)
        left.setSpacing(12)
        self.totals = label('Cargando cuentas…', 'section')
        self.totals.setWordWrap(True)
        accounts_header = QHBoxLayout()
        accounts_header.addWidget(self.totals, 1)
        accounts_header.addWidget(button('Cierre de caja', lambda: self.open_cash_close()))
        left.addLayout(accounts_header)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText('Buscar familia, teléfono o alumno…')
        self.search.setAccessibleName('Buscar cuenta para cobrar')
        self.search.setClearButtonEnabled(True)
        filters.addWidget(self.search, 1)
        self.balance_filter = SelectField()
        self.balance_filter.setAccessibleName('Filtrar cuentas por saldo')
        for caption, value in (('Todas las cuentas', None), ('Con deuda', 'debt'), ('Con saldo a favor', 'credit')):
            self.balance_filter.addItem(caption, value)
        filters.addWidget(self.balance_filter)
        left.addLayout(filters)
        self.model = TableModel(('Cuenta familiar', 'Deuda USD', 'A favor USD', 'Estado'), self)
        self.proxy = AccountFilter(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        # La columna oculta mantiene teléfono y miembros disponibles en la búsqueda.
        self.model.headers += ('Búsqueda',)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)
        self.balance_filter.currentIndexChanged.connect(lambda _: self.proxy.invalidate())
        self.account_table = table(self.proxy)
        self.account_table.hideColumn(4)
        table_columns(self.account_table, (None, 102, 108, 110))
        self.account_table.setAccessibleName('Cuentas familiares para cobrar')
        self.account_table.selectionModel().currentRowChanged.connect(self._selected)
        self.account_results = QStackedWidget()
        self.account_results.addWidget(self.account_table)
        self.account_results.addWidget(empty_state('No hay cuentas para mostrar', 'Cambia el filtro de saldo o la búsqueda.'))
        left.addWidget(self.account_results, 1)
        self.proxy.rowsInserted.connect(self._empty_state)
        self.proxy.rowsRemoved.connect(self._empty_state)
        self.proxy.modelReset.connect(self._empty_state)
        self.tabs.addTab(accounts_panel, 'Cuentas familiares')
        cash_panel = QFrame()
        cash_panel.setObjectName('panel')
        cash_layout = QVBoxLayout(cash_panel)
        cash_layout.setContentsMargins(18, 18, 18, 18)
        cash_header = QHBoxLayout()
        cash_header.addWidget(label('Últimos 100 movimientos de caja', 'section'), 1)
        cash_header.addWidget(button('Cierre de caja', lambda: self.open_cash_close(), 'primary'))
        cash_layout.addLayout(cash_header)
        hint = label('Incluye ingresos y devoluciones. El estado indica si fueron anulados.', 'muted')
        hint.setWordWrap(True)
        cash_layout.addWidget(hint)
        self.cash_model = TableModel(('Ref.', 'Familia', 'Fecha', 'Tipo', 'Método', 'USD', 'Estado'), self)
        self.cash_table = table(self.cash_model)
        table_columns(self.cash_table, (75, None, 112, 104, 114, 100, 98))
        self.cash_results = QStackedWidget()
        self.cash_results.addWidget(self.cash_table)
        self.cash_results.addWidget(empty_state('Caja sin movimientos', 'Los cobros y devoluciones registrados aparecerán aquí.'))
        cash_layout.addWidget(self.cash_results, 1)
        self.tabs.addTab(cash_panel, 'Movimientos de caja')
        self.panel = QFrame()
        self.panel.setObjectName('panel')
        self.panel.setFixedWidth(330)
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        self.payment_content = QStackedWidget()
        panel_layout.addWidget(self.payment_content, 1)
        self.payment_content.addWidget(empty_state('Selecciona una cuenta', 'Aquí encontrarás la deuda, el saldo a favor y las acciones de pago.'))
        body = QWidget()
        self.payment_content.addWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(16, 14, 16, 6)
        column.setSpacing(7)
        self.account_title = label('Selecciona una cuenta', 'section')
        self.account_title.setWordWrap(True)
        column.addWidget(self.account_title)
        self.details = label('El pago se distribuye primero a los pedidos pendientes más antiguos.', 'muted')
        self.details.setWordWrap(True)
        column.addWidget(self.details)
        account_actions = QHBoxLayout()
        movements = button('Historial', self.show_movements)
        movements.setAccessibleName('Ver movimientos de la cuenta')
        account_actions.addWidget(movements, 1)
        column.addLayout(account_actions)
        self.payment_inputs = QWidget()
        column.addWidget(self.payment_inputs)
        form = QVBoxLayout(self.payment_inputs)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(7)
        form.addWidget(rule())
        form.addWidget(label('Monto recibido en USD', 'muted'))
        self.amount = QDoubleSpinBox()
        self.amount.setObjectName('moneyInput')
        self.amount.setLocale(QLocale('en_US'))
        self.amount.setGroupSeparatorShown(False)
        self.amount.setDecimals(2)
        self.amount.setRange(0, 999999.99)
        self.amount.setPrefix('$ ')
        self.amount.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.amount.setAccessibleName('Monto recibido en dólares')
        self.amount.valueChanged.connect(self._amount_changed)
        amount_row = QHBoxLayout()
        amount_row.addWidget(self.amount, 1)
        self.full_button = button('Deuda total', self._fill_debt)
        self.full_button.setToolTip('Rellenar con la deuda total de la cuenta')
        amount_row.addWidget(self.full_button)
        form.addLayout(amount_row)
        self.equivalent = label('Equivalente: Bs —', 'muted')
        self.equivalent.setWordWrap(True)
        form.addWidget(self.equivalent)
        self.method = SelectField()
        self.method.addItems(PAYMENT_METHODS)
        self.method.setAccessibleName('Método del cobro')
        self.day = DateField(QDate.currentDate())
        self.day.setMaximumDate(QDate.currentDate())
        self.day.setAccessibleName('Fecha del cobro')
        payment_options = QHBoxLayout()
        for title, field in (('Método', self.method), ('Fecha', self.day)):
            field.setStyleSheet('QComboBox#selectField, QDateEdit#dateField {padding-right: 6px;}')
            option = QVBoxLayout()
            option.setSpacing(4)
            option.addWidget(label(title, 'muted'))
            option.addWidget(field)
            payment_options.addLayout(option, 1)
        form.addLayout(payment_options)
        form.addWidget(rule())
        self.allocation = label('', 'noticeText')
        self.allocation.setWordWrap(True)
        self.review = button('Revisé los importes', self._reviewed)
        self.review.hide()
        form.addWidget(self.review)
        self.message = label('', 'noticeText')
        self.message.setWordWrap(True)
        self.message.setMaximumHeight(52)
        self.message.hide()
        self.apply_balance = button('Aplicar saldo',lambda:self.balance_operation(False))
        self.refund_balance = button('Devolver saldo',lambda:self.balance_operation(True),'remove')
        balance_actions = QHBoxLayout()
        balance_actions.addWidget(self.apply_balance, 1)
        balance_actions.addWidget(self.refund_balance, 1)
        form.addLayout(balance_actions)
        column.addWidget(self.message)
        footer = QVBoxLayout()
        footer.addWidget(self.allocation)
        self.submit_button = button('Selecciona una cuenta', self.submit, 'primary')
        self.submit_button.setMinimumHeight(48)
        footer.addWidget(self.submit_button)
        column.addLayout(footer)
        column.addStretch()
        layout.addWidget(self.panel)
        self.tabs.currentChanged.connect(lambda index: self.panel.setVisible(index == 0))
        self._empty_state()
        self.cash_results.setCurrentIndex(1)
        self.refresh_state()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, 'account_table'):
            return
        # En pantallas pequeñas, priorizar el nombre y los saldos. El estado
        # sigue disponible al seleccionar la cuenta (y en la tabla amplia).
        compact = event.size().width() < 960
        if compact != self._compact_table:
            self._compact_table = compact
            self.account_table.setColumnHidden(3, compact)
            table_columns(self.account_table, (None, 96, 100, 110) if compact else (None, 102, 108, 110))

    def _empty_state(self, *args):
        self.account_results.setCurrentIndex(0 if self.proxy.rowCount() else 1)
        if self.account is not None and not self.owner.order_uncertain:
            for row, account in enumerate(self.accounts):
                if account.id == self.account.id and not self.proxy.mapFromSource(self.model.index(row, 0)).isValid():
                    self.account = None
                    self.amount.setValue(0)
                    self.message.hide()
                    self.refresh_state()
                    break

    def update_snapshot(self, snapshot):
        self.day.setMaximumDate(QDate.currentDate())
        previous = self.account
        self.accounts = snapshot.accounts
        self.account_table.selectionModel().blockSignals(True)
        self.model.replace((a.name, moneda(a.debt), moneda(a.balance), a.state,
                            f'{a.phone} {a.members}') for a in self.accounts)
        self.account_table.selectionModel().blockSignals(False)
        if previous and not self.owner.order_uncertain:
            self.account = next((a for a in self.accounts if a.id == previous.id), None)
            if self.account and self.account.debt != previous.debt and self.amount.value() > 0:
                self.review_needed = True
                self.full_payment = False
                self.notice('La deuda familiar cambió. Revisa la distribución antes de cobrar.', True)
            if self.account is None:
                self.amount.setValue(0)
                self.notice('La cuenta seleccionada ya no está disponible.', True)
        if self.account:
            for row, account in enumerate(self.accounts):
                if account.id == self.account.id:
                    mapped = self.proxy.mapFromSource(self.model.index(row, 0))
                    if mapped.isValid():
                        self.account_table.selectionModel().blockSignals(True)
                        self.account_table.selectRow(mapped.row())
                        self.account_table.selectionModel().blockSignals(False)
                    break
        debt = sum((a.debt for a in self.accounts), Decimal('0'))
        balance = sum((a.balance for a in self.accounts), Decimal('0'))
        self.totals.setText(f'{len(self.accounts)} cuentas · Deuda {moneda(debt)} · A favor {moneda(balance)}')
        self.cash_model.replace((row[0],row[1],display_date(row[2]),row[3],row[4],moneda(row[5]),row[6]) for row in snapshot.cash_history)
        self.cash_results.setCurrentIndex(0 if self.cash_model.rowCount() else 1)
        self._empty_state()
        self.refresh_state()

    def _selected(self, current, previous):
        if self.owner.busy or self.owner.order_uncertain:
            return
        source = self.proxy.mapToSource(current)
        if source.isValid():
            self.select_account(self.accounts[source.row()])

    def select_account(self, account):
        if self.owner.busy or self.owner.order_uncertain:
            return
        if self.account is None or self.account.id != account.id:
            self.amount.setValue(0)
            self.full_payment = False
            self.review_needed = False
            self.message.hide()
        self.account = account
        self.refresh_state()

    def open_account(self, account_id):
        self.tabs.setCurrentIndex(0)
        self.search.clear()
        self.balance_filter.setCurrentIndex(0)
        for row, account in enumerate(self.accounts):
            if account.id == account_id:
                self.account_table.selectRow(self.proxy.mapFromSource(self.model.index(row, 0)).row())
                self.select_account(account)
                break

    def show_debt_accounts(self):
        self.tabs.setCurrentIndex(0)
        self.search.clear()
        self.balance_filter.setCurrentIndex(self.balance_filter.findData('debt'))

    def show_movements(self):
        if self.account:
            self.owner.reports_page.open_movements(self.account.id)

    def open_cash_close(self, day=None):
        if self.owner.busy or self.owner.order_uncertain:
            self.owner._notice('Resuelve la operación pendiente antes de conciliar la caja.', True)
            return
        from .cash_close_dialog import CashCloseDialog
        CashCloseDialog(self.owner, day).exec()

    def _amount_changed(self):
        self.full_payment = False
        self.refresh_state()

    def balance_operation(self,refund):
        control=self.refund_balance if refund else self.apply_balance
        if not control.isEnabled():return
        from .operations import BalanceDialog
        BalanceDialog(self.owner,self.account,refund).exec()

    def _fill_debt(self):
        if self.account:
            self.amount.setValue(float(self.account.debt))
            self.full_payment = True
            self.refresh_state()

    def _reviewed(self):
        self.review_needed = False
        self.refresh_state()

    def notice(self, text, warning=False):
        self.message.setText(text)
        self.message.setToolTip(text)
        set_notice(self.message,warning)
        self.message.show()

    def refresh_state(self):
        owner = self.owner
        self.payment_content.setCurrentIndex(1 if self.account else 0)
        allowed = owner.repository.is_demo or owner.repository.is_operational
        self.payment_inputs.setVisible(allowed)
        self.submit_button.setVisible(allowed and bool(self.account))
        self.allocation.setVisible(allowed and bool(self.account) and self.amount.value() > 0)
        amount = importe(self.amount.value())
        debt = self.account.debt if self.account else Decimal('0')
        applied, advance = min(amount, debt), max(amount-debt, Decimal('0'))
        self.account_title.setText(self.account.name if self.account else 'Selecciona una cuenta')
        if self.account:
            details = f'Deuda: {moneda(debt)} · A favor: {moneda(self.account.balance)}'
            if self.account.state != 'Activo':
                details += '\nCuenta inactiva: solo admite pagar su deuda.'
            self.details.setText(details)
            self.details.setToolTip('El pago cubre primero los pedidos más antiguos.')
        self.allocation.setText(f'A deuda: {moneda(applied)} · A favor: {moneda(advance)}\nDeuda restante: {moneda(debt-applied)}')
        rate = owner.exchange_rate
        self.equivalent.setText(f'Equivalente: Bs {importe(amount*rate):,.2f}' if rate else
                               'Sin tasa guardada. Actualiza antes de cobrar.')
        locked = owner.busy or owner.order_uncertain
        enabled = self.account is not None and not locked
        for control in (self.amount, self.method, self.day):
            control.setEnabled(allowed and enabled)
        self.full_button.setEnabled(allowed and enabled and debt > 0)
        self.account_table.setEnabled(not locked)
        self.review.setVisible(self.review_needed)
        self.review.setEnabled(not locked)
        valid = (allowed and enabled and amount > 0 and owner._data_fresh and rate is not None
                 and not self.review_needed and (self.account.state == 'Activo' or advance == 0))
        self.submit_button.setEnabled(bool(valid))
        self.apply_balance.setEnabled(bool(allowed and enabled and owner._data_fresh and self.account.balance>0 and debt>0))
        self.refund_balance.setEnabled(bool(allowed and enabled and owner._data_fresh and self.account.balance>0 and rate is not None
                                           and owner.repository.session.role=='admin'))
        has_balance = bool(self.account and self.account.balance > 0)
        self.apply_balance.setVisible(has_balance and debt > 0)
        self.refund_balance.setVisible(has_balance and owner.repository.session.role == 'admin')
        self.submit_button.setText('Registrando…' if owner.busy and self.pending_request else
                                   ('Verifica la operación pendiente' if owner.order_uncertain else
                                    ('Recibir ' + moneda(amount) if self.account else 'Selecciona una cuenta')))

    def submit(self):
        if not self.submit_button.isEnabled() or self.owner.pages.currentIndex() != 4 or self.tabs.currentIndex() != 0:
            return
        self.pending_request = PaymentRequest(self.account, importe(self.amount.value()), self.owner.exchange_rate,
                                              self.method.currentText(), self.day.date().toString('yyyy-MM-dd'),
                                              self.full_payment)
        self.owner.busy = True
        self.owner.refresh_cart()
        self.owner.dispatcher.submit(lambda request=self.pending_request: self.owner.repository.submit_payment(request),
                                     self._saved)

    def _saved(self, outcome, error):
        owner = self.owner
        owner.busy = False
        if error or not isinstance(outcome, PaymentOutcome):
            outcome = PaymentOutcome(OrderStatus.REJECTED if owner.repository.is_demo else OrderStatus.UNCERTAIN,
                                     error or 'No se recibió la confirmación del pago.')
        if outcome.status == OrderStatus.CONFIRMED:
            self.amount.setValue(0)
            self.notice(f'{outcome.reference} · Pago registrado.\nA deuda: {moneda(outcome.applied)} · '
                        f'A favor: {moneda(outcome.advance)}\nDeuda restante: {moneda(outcome.remaining)}')
            self.pending_request = None
        elif outcome.status == OrderStatus.UNCERTAIN:
            owner.order_uncertain = True
            owner._uncertain_payment = True
            owner.resolve_button.setText('Hay un cobro sin confirmar · Revisar resultado')
            owner.resolve_button.show()
            self.notice(outcome.message + ' No se repetirá automáticamente.', True)
            self.tabs.setCurrentIndex(1)
        else:
            self.notice(outcome.message, True)
            self.pending_request = None
        owner.refresh_cart()
        owner.reload_data()

    def resolve_pending(self):
        request = self.pending_request
        if request is None:
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle('Verificar resultado del cobro')
        dialog.setText('Revisa los movimientos de caja y confirma si el pago aparece registrado.')
        dialog.setInformativeText(f'Cuenta: {request.account.name}\nMonto: {moneda(request.amount)}\n'
                                  f'Fecha: {request.day} · Método: {request.method}\n'
                                  'Esta revisión no vuelve a enviar el pago.')
        registered = dialog.addButton('Ya está registrado', QMessageBox.ButtonRole.AcceptRole)
        missing = dialog.addButton('Verifiqué que no está registrado', QMessageBox.ButtonRole.ActionRole)
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        if dialog.clickedButton() in (registered, missing):
            self._resolve_pending(dialog.clickedButton() == registered)

    def _resolve_pending(self, registered):
        owner = self.owner
        owner.order_uncertain = False
        owner._uncertain_payment = False
        owner.resolve_button.hide()
        if registered:
            self.amount.setValue(0)
        self.pending_request = None
        self.notice('Resultado revisado por el operador. No se volvió a registrar automáticamente.', True)
        owner.navigate(4)
        owner.reload_data()
