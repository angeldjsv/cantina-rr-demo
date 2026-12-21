"""Revisión explícita de anulaciones, devoluciones y aplicación de saldo."""
from decimal import Decimal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QVBoxLayout
from .controls import SelectField
from .domain import moneda
from .editors import EditDialog, money
from .models import TableModel
from .tasks import Dispatcher
from .window import button, label, table


class BalanceDialog(EditDialog):
    def __init__(self,owner,account,refund=False):
        super().__init__(owner,'Devolver saldo a favor' if refund else 'Aplicar saldo existente',
                         'refund_balance' if refund else 'apply_balance',6)
        self.account,self.refund=account,refund
        self.form.addRow('Cuenta familiar',label(account.name))
        self.form.addRow('Saldo disponible',label(moneda(account.balance)))
        if refund:
            self.amount=money(account.balance);self.amount.setMaximum(float(account.balance))
            self.method=SelectField();self.method.addItems(('Efectivo $','Efectivo Bs','Pago Móvil','Transferencia'))
            self.reason=QLineEdit();self.reason.setMaxLength(220)
            self.form.addRow('Monto a devolver USD',self.amount)
            self.form.addRow('Medio de devolución',self.method)
            self.form.addRow('Motivo',self.reason)
            self.hint.setText('Esta acción registra una salida real de caja y reduce el saldo de la familia. Verifica el monto antes de devolverlo.')
            self.save.setText('Registrar devolución')
        else:
            self.form.addRow('Deuda actual',label(moneda(account.debt)))
            self.form.addRow('Saldo a aplicar',label(moneda(min(account.balance,account.debt))))
            self.hint.setText('Utiliza el saldo existente para pagar primero los pedidos más antiguos. No registra un nuevo ingreso de dinero.')
            self.save.setText('Aplicar saldo a la deuda')

    def payload(self):
        a=self.account
        data=dict(id=a.id,balance=a.balance,debt=a.debt)
        if self.refund:
            if not self.reason.text().strip() or not 0<self.amount.value()<=a.balance:
                raise ValueError('Indica un monto válido y el motivo de devolución.')
            data.update(amount=Decimal(str(self.amount.value())),rate=self.owner.exchange_rate,
                        method=self.method.currentText(),reason=self.reason.text())
        return data


class CancelDialog(EditDialog):
    def __init__(self,owner,identifier,summary):
        super().__init__(owner,'Anular pedido','order_cancel',3)
        self.identifier,self.summary=identifier,summary
        self.form.addRow('Pedido',label(str(identifier)))
        self.form.addRow('Dinero recibido',label(moneda(summary['dinero_recibido'])))
        self.destination=SelectField();self.destination.addItems(('Saldo a favor','Devolución'))
        self.form.addRow('Destino de pagos recibidos',self.destination)
        self.reason=QLineEdit();self.reason.setMaxLength(220)
        self.form.addRow('Motivo obligatorio',self.reason)
        self.hint.setText('Se conservará el historial. El saldo que ya se utilizó se reintegra a la familia. Los pagos en dinero tendrán el destino elegido.')
        self.save.setText('Confirmar anulación')

    def payload(self):
        if not self.reason.text().strip():raise ValueError('Explica el motivo de anulación.')
        return dict(id=self.identifier,reason=self.reason.text(),destination=self.destination.currentText(),
                    received=self.summary['dinero_recibido'])


class OrderDialog(QDialog):
    def __init__(self,owner,identifier):
        super().__init__(owner)
        self.owner,self.identifier=owner,identifier
        self.dispatcher=Dispatcher(self);self.summary=None
        self.setWindowTitle('Detalle del pedido');self.resize(680,470)
        layout=QVBoxLayout(self);layout.setContentsMargins(22,22,22,22);layout.setSpacing(14)
        layout.addWidget(label('Detalle del pedido '+str(identifier),'section'))
        self.state=label('Consultando pedido…','muted');self.state.setWordWrap(True);layout.addWidget(self.state)
        self.model=TableModel(('Producto','Cantidad','Precio USD','Subtotal USD'),self)
        layout.addWidget(table(self.model),1)
        actions=QHBoxLayout()
        self.cancel_order=button('Anular pedido',self.cancel,'remove');self.cancel_order.setEnabled(False)
        actions.addWidget(self.cancel_order);actions.addStretch();actions.addWidget(button('Cerrar',self.accept))
        layout.addLayout(actions)
        self.load()

    def load(self):
        self.cancel_order.setEnabled(False)
        self.dispatcher.submit(lambda:self.owner.repository.order_summary(self.identifier),self.received)

    def received(self,result,error):
        if error:self.state.setText(error);return
        self.summary,details=result
        self.model.replace((r[0],r[1],moneda(r[2]),moneda(r[3])) for r in details)
        self.state.setText(self.summary['estado_registro']+' · Dinero recibido: '+moneda(self.summary['dinero_recibido']))
        owner=self.owner
        self.cancel_order.setEnabled(owner.repository.session.role=='admin' and (owner.repository.is_demo or owner.repository.is_operational)
                                     and self.summary['estado_registro']=='Activo' and not owner.busy and not owner.order_uncertain)

    def cancel(self):
        if self.cancel_order.isEnabled() and CancelDialog(self.owner,self.identifier,self.summary).exec()==QDialog.DialogCode.Accepted:
            self.load()

    def done(self,result):
        self.dispatcher.close();super().done(result)

    def closeEvent(self,event):
        self.dispatcher.close();super().closeEvent(event)
