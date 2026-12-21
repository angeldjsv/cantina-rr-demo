"""Mantenimiento de productos, personas y cuentas familiares."""
from collections import defaultdict
import unicodedata

from PySide6.QtCore import QSortFilterProxyModel, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QMessageBox, QStackedWidget, QTabBar, QVBoxLayout
from .controls import SelectField
from .domain import display_name, moneda, ordered_categories
from .models import TableModel
from .window import label, button, empty_state, table, table_columns


def search_text(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value.casefold()) if not unicodedata.combining(c))


class ManagementFilter(QSortFilterProxyModel):
    def __init__(self, page):
        super().__init__(page)
        self.page = page

    def filterAcceptsRow(self, row, parent):
        page = self.page
        item = page.items[row]
        state = page.state.currentData()
        if page.products:
            if page.category and item.category != page.category:
                return False
            if state and item.state != state:
                return False
        else:
            account = page.families[item.account_id]
            if page.account_filter is not None and page.account_filter != account.id:
                return False
            if state == 'active' and (not item.active or account.state != 'Activo'):
                return False
            if state == 'person' and item.active:
                return False
            if state == 'family' and account.state == 'Activo':
                return False
        if not page.search.text().strip():
            return True
        fields = self.sourceModel().rows[row]
        return search_text(page.search.text().strip()) in search_text(' '.join(fields))


class ManagementPage(QFrame):
    def __init__(self,owner,products=True):
        super().__init__()
        self.owner,self.products = owner,products
        self.items = ()
        self.families = {}
        self.members = {}
        self.category = None
        self.account_filter = None
        self.setObjectName('panel')
        layout=QVBoxLayout(self);layout.setContentsMargins(20,20,20,20);layout.setSpacing(14)
        top=QHBoxLayout()
        top.addWidget(label('Catálogo de productos' if products else 'Personas y cuentas familiares','section'),1)
        self.add=button('Nuevo producto' if products else 'Nueva persona',self.new,'primary')
        top.addWidget(self.add)
        layout.addLayout(top)
        self.count = label('', 'muted')
        top.insertWidget(1, self.count)
        if products:
            self.categories = QTabBar()
            self.categories.setAccessibleName('Categorías de productos')
            self.categories.setDrawBase(False)
            self.categories.setExpanding(False)
            self.categories.currentChanged.connect(self._category_changed)
            layout.addWidget(self.categories)
        filters = QHBoxLayout()
        self.search=QLineEdit();self.search.setPlaceholderText('Buscar producto…' if products else 'Buscar persona, familia o teléfono…')
        self.search.setClearButtonEnabled(True)
        filters.addWidget(self.search, 1)
        self.state = SelectField()
        self.state.setAccessibleName('Filtrar por estado')
        self.state.addItem('Todos los estados', None)
        options = ([(s, s) for s in ('Disponible', 'Sin existencia', 'Descontinuado')] if products else
                   [('Activos para venta', 'active'), ('Personas inactivas', 'person'), ('Familias inactivas', 'family')])
        for caption, value in options:
            self.state.addItem(caption, value)
        filters.addWidget(self.state)
        layout.addLayout(filters)
        headers=('Producto','Categoría','Precio USD','Estado') if products else ('Persona','Tipo / nivel','Familia','Teléfono','Estado')
        self.model=TableModel(headers,self)
        self.proxy = ManagementFilter(self)
        self.proxy.setSourceModel(self.model)
        self.view=table(self.proxy)
        self.view.selectionModel().currentRowChanged.connect(self.refresh_state)
        self.view.doubleClicked.connect(lambda _:self.edit())
        table_columns(self.view, (None, 156, 118, 144) if products else (None, None, None, 135, 130))
        self.results = QStackedWidget()
        self.results.addWidget(self.view)
        self.results.addWidget(empty_state('Sin coincidencias', 'Prueba con otra búsqueda o cambia los filtros.'))
        layout.addWidget(self.results, 1)
        details = QFrame()
        details.setObjectName('detailStrip')
        detail_layout = QVBoxLayout(details)
        detail_layout.setContentsMargins(14, 10, 14, 10)
        self.hint = label('', 'muted')
        self.hint.setWordWrap(True)
        if not products:
            self.hint.setMinimumHeight(2 * self.hint.fontMetrics().lineSpacing() + 6)
        detail_layout.addWidget(self.hint)
        layout.addWidget(details)
        actions=QHBoxLayout()
        self.edit_button=button('Editar producto' if products else 'Editar persona / familia',self.edit, 'primary')
        actions.addWidget(self.edit_button)
        self.family_button=None
        if products:
            self.state_button=button('Cambiar disponibilidad',self.toggle)
            self.delete_button=button('Eliminar producto',self.delete, 'remove')
            actions.addWidget(self.state_button)
            actions.addStretch()
            actions.addWidget(self.delete_button)
        else:
            self.members_button = button('Ver integrantes', self.show_members)
            actions.addWidget(self.members_button)
            self.reset_family = button('Ver todas', self.clear_family)
            actions.addWidget(self.reset_family)
            actions.addStretch()
            self.person_menu_button = button('Persona', name='actionMenu')
            self.person_menu_button.setAccessibleName('Gestionar persona')
            self.person_menu_button.setToolTip('Activar, desactivar o eliminar la persona seleccionada.')
            person_menu = QMenu(self.person_menu_button)
            self.state_button = person_menu.addAction('Estado de la persona', self.toggle)
            person_menu.addSeparator()
            self.delete_button = person_menu.addAction('Eliminar persona', self.delete)
            self.person_menu_button.setMenu(person_menu)
            self.family_menu_button = button('Familia', name='actionMenu')
            self.family_menu_button.setAccessibleName('Gestionar familia')
            self.family_menu_button.setToolTip('Administrar el estado de la familia o eliminar una cuenta sin integrantes.')
            family_menu = QMenu(self.family_menu_button)
            self.family_button = family_menu.addAction('Estado de la familia', self.toggle_family)
            family_menu.addSeparator()
            self.delete_family_button = family_menu.addAction('Eliminar familia sin integrantes…', self.delete_family)
            self.family_menu_button.setMenu(family_menu)
            actions.addWidget(self.person_menu_button)
            actions.addWidget(self.family_menu_button)
        layout.addLayout(actions)
        self.search.textChanged.connect(self.apply_filters)
        self.state.currentIndexChanged.connect(self.apply_filters)
        self.apply_filters()

    def _category_changed(self, index):
        self.category = self.categories.tabData(index)
        self.apply_filters()

    def apply_filters(self, *_):
        self.proxy.invalidate()
        shown = self.proxy.rowCount()
        self.results.setCurrentIndex(0 if shown else 1)
        self.count.setText(f'{shown} de {len(self.items)}')
        self.refresh_state()

    def show_members(self):
        selected = self.selected()
        if selected:
            self.account_filter = selected.account_id
            self.search.clear()
            self.state.setCurrentIndex(0)
            self.apply_filters()

    def clear_family(self):
        self.account_filter = None
        self.apply_filters()

    def selected(self):
        index=self.proxy.mapToSource(self.view.currentIndex())
        return self.items[index.row()] if index.isValid() and index.row()<len(self.items) else None

    def update_snapshot(self,snapshot):
        selected=self.selected();identifier=selected.id if selected else None
        self.items=snapshot.all_products if self.products else snapshot.clients
        self.families = {a.id: a for a in snapshot.accounts}
        self.members = defaultdict(list)
        if self.products:
            rows=((p.name,p.category,moneda(p.price),p.state) for p in self.items)
            categories = ordered_categories(item.category for item in self.items)
            self.category = self.category if self.category in categories else None
            self.categories.blockSignals(True)
            while self.categories.count():
                self.categories.removeTab(0)
            for category in (None, *categories):
                self.categories.setTabData(self.categories.addTab(category or 'Todos'), category)
            self.categories.setCurrentIndex(categories.index(self.category) + 1 if self.category else 0)
            self.categories.blockSignals(False)
        else:
            self.items = tuple(c for c in self.items if c.account_id in self.families)
            for client in self.items:
                self.members[client.account_id].append(display_name(f'{client.first} {client.last}'.strip()))
            if self.account_filter not in self.families:
                self.account_filter = None
            rows = ((
                display_name(f'{c.first} {c.last}'.strip()),
                ' · '.join(part for part in (c.kind, c.group) if part),
                self.families[c.account_id].name,
                self.families[c.account_id].phone,
                'Persona inactiva' if not c.active else ('Activo' if self.families[c.account_id].state == 'Activo' else 'Familia inactiva'),
            ) for c in self.items)
        self.model.replace(rows)
        for row,item in enumerate(self.items):
            if item.id==identifier:
                mapped=self.proxy.mapFromSource(self.model.index(row,0))
                if mapped.isValid():self.view.selectRow(mapped.row())
                break
        self.apply_filters()

    def refresh_state(self,*args):
        selected=self.selected()
        o=self.owner
        enabled=(o.repository.is_demo or o.repository.is_operational) and o._data_fresh and not o.busy and not o.order_uncertain
        admin=o.repository.session.role=='admin'
        self.add.setEnabled(enabled)
        self.edit_button.setEnabled(enabled and selected is not None and (admin or not self.products))
        if self.products and not admin:
            self.edit_button.setText('Editar producto · solo admin')
            self.edit_button.setToolTip('La edición de precios y datos existentes requiere un administrador.')
        else:
            self.edit_button.setText('Editar producto' if self.products else 'Editar persona / familia')
            self.edit_button.setToolTip('')
        self.state_button.setEnabled(enabled and selected is not None and (self.products or admin)
                                     and (not self.products or selected.state!='Descontinuado'))
        self.delete_button.setEnabled(enabled and selected is not None and admin)
        self.delete_button.setToolTip('Solo se puede eliminar si no existe historial asociado; de lo contrario usa Descontinuar.' if admin else
                                      'Solo un administrador puede eliminar registros.')
        if self.products:
            self.state_button.setText({'Disponible': 'Marcar sin existencia', 'Sin existencia': 'Volver a ofrecer'}.get(
                selected.state if selected else None, 'Cambiar disponibilidad'))
            self.state_button.setToolTip('Los productos descontinuados se reactivan desde Editar producto.')
            self.hint.setText(f'{selected.name} · {selected.category} · {moneda(selected.price)} · {selected.state}'
                              if selected else 'Selecciona un producto para ver su precio y disponibilidad.')
        else:
            account = self.families.get(selected.account_id) if selected else self.families.get(self.account_filter)
            self.state_button.setText(('Desactivar persona' if selected.active else 'Reactivar persona')
                                      if selected else 'Estado de la persona')
            self.family_button.setText(('Desactivar familia' if account.state == 'Activo' else 'Reactivar familia')
                                       if account else 'Estado de la familia')
            self.family_button.setEnabled(enabled and selected is not None and admin)
            empty = any(not self.members.get(a.id) for a in self.families.values())
            self.delete_family_button.setEnabled(enabled and admin and empty)
            self.delete_family_button.setToolTip('Solo se puede eliminar una familia vacía, sin saldos ni movimientos.')
            self.person_menu_button.setEnabled(self.state_button.isEnabled() or self.delete_button.isEnabled())
            self.family_menu_button.setEnabled(self.family_button.isEnabled() or self.delete_family_button.isEnabled())
            self.members_button.setEnabled(selected is not None)
            self.reset_family.setVisible(self.account_filter is not None)
            if account:
                members = self.members[account.id]
                person_state = ('Activa' if selected.active else 'Inactiva') if selected else 'Sin seleccionar'
                family_state = 'Activa' if account.state == 'Activo' else 'Inactiva'
                count = '1 integrante' if len(members) == 1 else f'{len(members)} integrantes'
                self.hint.setText(f'{account.name} · {count} · Familia {family_state.lower()}\n'
                                  f'{", ".join(members)} · Persona seleccionada: {person_state}')
            else:
                self.hint.setText('Selecciona una persona para ver quiénes comparten su cuenta.')
            self.hint.setToolTip(self.hint.text())

    def new(self):
        if not self.add.isEnabled():return
        from .editors import ProductDialog,ClientDialog
        (ProductDialog(self.owner) if self.products else ClientDialog(self.owner)).exec()

    def edit(self):
        selected=self.selected()
        if not selected or not self.edit_button.isEnabled():return
        from .editors import ProductDialog,ClientDialog
        (ProductDialog(self.owner,selected) if self.products else ClientDialog(self.owner,selected)).exec()

    def delete(self):
        item = self.selected()
        if not item or not self.delete_button.isEnabled():
            return
        if self.products:
            title = 'Eliminar producto'
            text = (f'¿Eliminar «{item.name}» permanentemente?\n\n'
                    'Solo se permitirá si nunca apareció en un pedido. Si tiene historial, la aplicación lo conservará y podrás descontinuarlo.')
            data = dict(id=item.id, expected=(item.name,item.category,item.price,item.state))
            action, page = 'product_delete', 2
        else:
            title = 'Eliminar persona'
            text = (f'¿Eliminar «{display_name(f"{item.first} {item.last}")}» permanentemente?\n\n'
                    'Solo se permitirá si nunca tuvo pedidos. Si existe historial, debes desactivarla para conservarlo.')
            data = dict(id=item.id, expected=(item.first,item.last,item.kind,item.group,item.account_id,item.active))
            action, page = 'client_delete', 1
        answer = QMessageBox.question(self, title, text,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.owner.run_action(action, data, review_page=page)

    def delete_family(self):
        if not self.delete_family_button.isEnabled():
            return
        # Las familias vacías no tienen fila de persona que se pueda seleccionar.
        eligible = {f'{a.name} · Cuenta {a.id}': a for a in self.families.values()
                    if not self.members.get(a.id)}
        if not eligible:
            return
        choice, accepted = QInputDialog.getItem(self, 'Familias sin integrantes',
                                                'Selecciona la cuenta que deseas eliminar:',
                                                list(eligible), 0, False)
        if not accepted or choice not in eligible:
            return
        account = eligible[choice]
        text = (f'¿Eliminar la familia «{account.name}» permanentemente?\n\n'
                'Solo se permitirá si no tiene integrantes, saldos, pagos, cobros ni movimientos. '
                'Si conserva información, debes desactivarla.')
        answer = QMessageBox.question(self, 'Eliminar familia', text,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            data = dict(id=account.id, expected=(account.name,account.phone,account.balance,
                                                  account.state,account.debt))
            self.owner.run_action('family_delete', data, review_page=1)

    def toggle(self):
        item=self.selected()
        if not item or not self.state_button.isEnabled():return
        if self.products:
            state='Sin existencia' if item.state=='Disponible' else 'Disponible'
            data=dict(id=item.id,state=state,expected=(item.name,item.category,item.price,item.state))
            name='product_state'
            text=f'{item.name}\nNuevo estado: {state}.'
        else:
            data=dict(id=item.id,active=not item.active,expected=item.active)
            name='client_state'
            account = self.families[item.account_id]
            effect = ('Podrá volver a realizar pedidos.' if account.state == 'Activo' else
                      'Podrá realizar pedidos cuando la familia esté activa.') if not item.active else \
                     'La persona dejará de aparecer en Nueva venta. Los demás integrantes conservan su estado.'
            text = f'{display_name(f"{item.first} {item.last}")}\n{effect}'
        if QMessageBox.question(self,self.state_button.text(),text,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.owner.run_action(name,data,review_page=2 if self.products else 1)

    def toggle_family(self):
        item=self.selected()
        if not item or not self.family_button.isEnabled():return
        a=next(a for a in self.owner.snapshot.accounts if a.id==item.account_id)
        text=f'{a.name} · {len(self.members[a.id])} integrante(s)\n'+('Desactivar esta familia impedirá nuevas ventas para todos sus integrantes.' if a.state=='Activo' else
                                'Reactivar la familia conserva las personas retiradas individualmente.')
        if QMessageBox.question(self,self.family_button.text(),text,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.owner.run_action('family_state',dict(id=a.id,expected=a.state,active=a.state!='Activo'),review_page=1)
