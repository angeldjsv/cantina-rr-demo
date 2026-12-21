"""Formularios de mantenimiento: permiso explícito y guardado asíncrono."""
from decimal import Decimal
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLineEdit, QStackedWidget, QVBoxLayout
from .controls import DateField, SelectField
from .domain import SCHOOL_LEVELS, ordered_categories
from .window import button, label


def money(value=0, decimals=2):
    field = QDoubleSpinBox()
    field.setDecimals(decimals)
    field.setRange(0,99999999.99)
    field.setValue(float(value))
    field.setMinimumHeight(38)
    return field


class EditDialog(QDialog):
    def __init__(self, owner, title, action, review_page):
        super().__init__(owner)
        self.owner, self.action, self.review_page = owner,action,review_page
        self.saving = False
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24,24,24,24)
        layout.setSpacing(14)
        layout.addWidget(label(title,'section'))
        self.hint = label('Los cambios se confirman en el servidor.' if not owner.repository.is_demo else
                          'Demostración: cambios solo durante esta sesión.','muted')
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.form = QFormLayout()
        self.form.setSpacing(12)
        layout.addLayout(self.form)
        self.error = label('','errorText')
        self.error.setWordWrap(True)
        layout.addWidget(self.error)
        row = QHBoxLayout()
        self.cancel = button('Cancelar',self.reject)
        self.save = button('Guardar cambios',self.submit,'primary')
        row.addWidget(self.cancel)
        row.addWidget(self.save)
        layout.addLayout(row)

    def submit(self):
        if self.saving:
            return
        try:
            payload = self.payload()
        except ValueError as error:
            self.error.setText(str(error))
            return
        self.saving = True
        self.save.setEnabled(False)
        self.cancel.setEnabled(False)
        if not self.owner.run_action(self.action,payload,self.received,self.review_page):
            self.saving = False
            self.save.setEnabled(True)
            self.cancel.setEnabled(True)
            self.error.setText('Espera la operación pendiente y actualiza los datos.')

    def received(self, outcome):
        from .domain import OrderStatus
        self.saving = False
        if outcome.status != OrderStatus.REJECTED:
            self.accept()
        else:
            self.error.setText(outcome.message)
            self.save.setEnabled(True)
            self.cancel.setEnabled(True)

    def reject(self):
        if not self.saving:
            super().reject()

    def closeEvent(self,event):
        if self.saving:
            event.ignore()
        else:
            super().closeEvent(event)


class ProductDialog(EditDialog):
    def __init__(self,owner,product=None):
        super().__init__(owner,'Editar producto' if product else 'Nuevo producto','product_save',2)
        self.product = product
        self.name = QLineEdit(product.name if product else '')
        self.name.setMaxLength(100)
        self.category = SelectField()
        self.category.setEditable(True)
        self.category.addItems(ordered_categories(p.category for p in owner.snapshot.all_products))
        if product:
            self.category.setCurrentText(product.category)
        self.price = money(product.price if product else 0)
        self.state = SelectField()
        self.state.addItems(('Disponible','Sin existencia','Descontinuado'))
        if product:
            self.state.setCurrentText(product.state)
        for title,field in (('Nombre',self.name),('Categoría',self.category),('Precio USD',self.price),('Estado',self.state)):
            self.form.addRow(title,field)
        self.name.setFocus()

    def payload(self):
        if not self.name.text().strip() or not self.category.currentText().strip() or self.price.value()<=0:
            raise ValueError('Completa nombre, categoría y un precio mayor que cero.')
        p = self.product
        return dict(id=p.id if p else None,name=self.name.text(),category=self.category.currentText(),
                    price=Decimal(str(self.price.value())),state=self.state.currentText(),
                    expected=(p.name,p.category,p.price,p.state) if p else None)


class ClientDialog(EditDialog):
    def __init__(self,owner,client=None):
        super().__init__(owner,'Editar persona y familia' if client else 'Nueva persona','client_save',1)
        self.client = client
        self.accounts = {a.id:a for a in owner.snapshot.accounts}
        self.account = SelectField()
        self.account.addItem('Crear una cuenta familiar',None)
        for a in owner.snapshot.accounts:
            if a.state=='Activo' or (client and a.id==client.account_id):
                self.account.addItem(a.name,a.id)
        self.first = QLineEdit(client.first if client else '')
        self.last = QLineEdit(client.last if client else '')
        self.first.setMaxLength(100);self.last.setMaxLength(100)
        self.kind = SelectField();self.kind.addItems(('Estudiante','Docente','Administrativo','Obrero'))
        self.kind.setCurrentText(client.kind if client else 'Estudiante')
        self.group = QLineEdit(client.group if client and client.kind != 'Estudiante' else '')
        self.group.setMaxLength(50)
        self.level = SelectField()
        self.level.addItem('Selecciona el nivel', '')
        for level in SCHOOL_LEVELS:
            self.level.addItem(level, level)
        if client and client.kind == 'Estudiante' and client.group:
            if self.level.findData(client.group) == -1:
                # No modificar silenciosamente un nivel antiguo no catalogado.
                self.level.addItem(client.group, client.group)
            self.level.setCurrentIndex(self.level.findData(client.group))
        self.group_fields = QStackedWidget()
        self.group_fields.addWidget(self.level)
        self.group_fields.addWidget(self.group)
        self.kind.currentTextChanged.connect(self._kind_changed)
        self._kind_changed(self.kind.currentText())
        self.reference = QLineEdit();self.reference.setMaxLength(100)
        self.phone = QLineEdit();self.phone.setPlaceholderText('Identificador ficticio');self.phone.setMaxLength(25)
        for title,field in (('Cuenta familiar',self.account),('Nombre',self.first),('Apellido',self.last),('Tipo',self.kind),
                            ('Nivel / cargo',self.group_fields),('Representante / familia',self.reference),('Contacto ficticio',self.phone)):
            self.form.addRow(title,field)
        self.phone_hint = label('Identificador ficticio automático. No introduzcas datos personales reales.', 'muted')
        self.phone_hint.setWordWrap(True)
        self.form.addRow('', self.phone_hint)
        self.account.currentIndexChanged.connect(self._account_changed)
        if client:
            self.account.setCurrentIndex(self.account.findData(client.account_id))
            self.account.setEnabled(False)
            self.hint.setText('El nombre de la familia se comparte con todos sus integrantes. El contacto ficticio es automático.')
        self._account_changed()

    def _kind_changed(self, kind):
        self.group_fields.setCurrentIndex(0 if kind == 'Estudiante' else 1)

    def _account_changed(self):
        a = self.accounts.get(self.account.currentData())
        self.reference.setText(a.name if a else '')
        self.phone.setText(a.phone if a else 'tel_ficticio_nueva')
        self.reference.setReadOnly(bool(a and not self.client))
        self.phone.setReadOnly(True)

    def payload(self):
        if not all(f.text().strip() for f in (self.first,self.last,self.reference,self.phone)):
            raise ValueError('Completa nombre, apellido y familia.')
        a = self.accounts.get(self.account.currentData())
        c = self.client
        kind = self.kind.currentText()
        group = self.level.currentData() if kind == 'Estudiante' else self.group.text()
        if kind == 'Estudiante' and not group and not (c and c.kind == kind and not c.group):
            raise ValueError('Selecciona Preescolar, Básica o Bachillerato.')
        phone = self.phone.text()
        return dict(id=c.id if c else None,account_id=a.id if a else None,
                    first=self.first.text(),last=self.last.text(),kind=kind,group=group or '',
                    reference=self.reference.text(),phone=phone,
                    family_expected=(a.name,a.phone,a.kind,a.state) if a else None,
                    expected=(c.first,c.last,c.kind,c.group,c.account_id,c.active) if c else None)


class RateDialog(EditDialog):
    def __init__(self,owner):
        super().__init__(owner,'Registrar tasa manual','rate_save',0)
        self.rate = money(owner.exchange_rate or 0,decimals=6)
        self.rate.setMaximum(999999.999999)
        self.day = DateField(QDate.currentDate())
        self.day.setEnabled(False)
        self.form.addRow('Bs por USD',self.rate)
        self.form.addRow('Fecha de hoy',self.day)
        self.hint.setText('Registra una tasa verificada. Cambiar la referencia no recalcula las ventas históricas.')

    def payload(self):
        if self.rate.value()<=0:
            raise ValueError('Introduce una tasa mayor que cero.')
        return dict(rate=Decimal(str(self.rate.value())),day=self.day.date().toString('yyyy-MM-dd'))
