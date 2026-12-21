"""Repositorio exclusivamente en memoria, sin importaciones del sistema operativo."""
from decimal import Decimal
from dataclasses import dataclass, field, replace
from threading import Lock
from datetime import date, datetime, timedelta

from .domain import Person, Product, Session, Snapshot, OrderOutcome, OrderStatus, importe, PAYMENT_METHODS
from .domain import Family, PaymentOutcome, Client, DaySummary, ActionOutcome


@dataclass
class DemoOrder:
    account_id: int
    person_id: int
    person: str
    day: str
    total: Decimal
    balance_paid: Decimal = Decimal('0')
    cash_paid: Decimal = Decimal('0')
    cash_parts: list = field(default_factory=list)

    @property
    def pending(self):
        return self.total - self.balance_paid - self.cash_paid

    @property
    def status(self):
        return 'Pagado' if not self.pending else ('Parcial' if self.pending < self.total else 'Pendiente')


class DemoRepository:
    mode = 'Demostración · datos ficticios'
    is_demo = True
    supports_order_writes = True
    is_operational = False
    session = Session(0, 'Administrador de prueba', 'admin')

    def __init__(self):
        self._lock = Lock()
        self._orders = []
        # Deuda preexistente ficticia, anterior a esta sesión de demostración.
        original = Decimal('7.50')
        self._ledger = {'D-DEUDA': DemoOrder(2, 3, 'Alumno Demo 03',
                                             (date.today()-timedelta(days=10)).isoformat(), original)}
        self._order_details = {'D-DEUDA': (('Sándwich de queso', 3, Decimal('2.50'), original),)}
        self._canceled = set()
        self._account_overrides = {}
        self._deleted_accounts = set()
        self._cash = []
        self._products = None
        self._clients = None
        self._rate = Decimal('50')
        self._rate_date = 'Ficticia'

    def load(self):
        rows = [
            ('Arepa de queso', 'Comidas', '2.00', 'AQ', '#E8A44D'),
            ('Empanada de pollo', 'Comidas', '1.50', 'EP', '#E8A44D'),
            ('Cachito de jamón', 'Comidas', '1.80', 'CJ', '#E8A44D'),
            ('Sándwich de queso', 'Comidas', '2.50', 'SQ', '#E8A44D'),
            ('Jugo de naranja', 'Bebidas', '1.00', 'JN', '#F29C58'),
            ('Jugo de manzana', 'Bebidas', '1.00', 'JM', '#F29C58'),
            ('Agua mineral', 'Bebidas', '0.80', 'AM', '#65A8CF'),
            ('Chicha', 'Bebidas', '1.20', 'CH', '#65A8CF'),
            ('Tequeños · 5 unidades', 'Meriendas', '2.00', 'TQ', '#B590D3'),
            ('Galleta de avena', 'Meriendas', '0.75', 'GA', '#B590D3'),
            ('Torta de chocolate', 'Meriendas', '1.50', 'TC', '#B590D3'),
            ('Ensalada de frutas', 'Meriendas', '1.80', 'EF', '#73BDA6'),
            ('Arepa + jugo', 'Combos', '2.75', 'AJ', '#73BDA6'),
            ('Empanada + jugo', 'Combos', '2.25', 'EJ', '#73BDA6'),
            ('Cachito + chicha', 'Combos', '2.70', 'CC', '#73BDA6'),
        ]
        products = tuple(Product(i, name, category, Decimal(price), initials, color)
                         for i, (name, category, price, initials, color) in enumerate(rows, 1))
        people = (
            Person(1, 'Alumno Demo 01', 'Básica', 1, 'Familia Demo 01', Decimal('4.00')),
            Person(2, 'Alumno Demo 02', 'Básica', 1, 'Familia Demo 01', Decimal('4.00')),
            Person(3, 'Alumno Demo 03', 'Bachillerato', 2, 'Familia Demo 02', Decimal('0.00')),
            Person(4, 'Alumno Demo 04', 'Básica', 3, 'Familia Demo 03', Decimal('2.50')),
            Person(5, 'Alumno Demo 05', 'Preescolar', 4, 'Familia Demo 04', Decimal('0.00')),
            Person(6, 'Docente de demostración', '', 5, 'Cuenta docente ficticia', Decimal('0.00')),
        )
        people = tuple(replace(p,debt=Decimal('7.50') if p.account_id==2 else p.debt,phone='tel_ficticio_'+str(p.account_id)) for p in people)
        families = {}
        for p in people:
            if p.account_id not in families:
                members = ', '.join(q.name for q in people if q.account_id==p.account_id)
                families[p.account_id] = Family(p.account_id,p.account_name,p.phone,p.balance,p.debt,members=members,
                                                 kind='Docente' if p.id == 6 else 'Estudiante')
        with self._lock:
            if self._products is None:
                self._products = products
                self._clients = tuple(Client(p.id,*p.name.split(' ',1),families[p.account_id].kind,p.group,p.account_id) for p in people)
            all_products = self._products
            clients = self._clients
            families.update(self._account_overrides)
            families = {i: a for i, a in families.items() if i not in self._deleted_accounts}
            cash = tuple(self._cash)
            rate, rate_date = self._rate,self._rate_date
            history = self._history_locked()
            pending_by_order = {identifier: entry.pending for identifier, entry in self._ledger.items()}
        families = {identifier:replace(a,members=', '.join(c.first+' '+c.last for c in clients if c.account_id==identifier))
                    for identifier,a in families.items()}
        people = tuple(Person(c.id,c.first+' '+c.last,c.group,c.account_id,families[c.account_id].name,
                              families[c.account_id].balance,families[c.account_id].debt,families[c.account_id].phone)
                       for c in clients if c.active and families[c.account_id].state=='Activo')
        days = []
        for ago in range(6,-1,-1):
            day = (date.today()-timedelta(days=ago)).isoformat()
            orders = [r for r in history if r[3]==day and r[4]!='Anulado']
            incomes = sum((r[5] for r in cash if r[2][:10]==day and r[3]=='Ingreso'),Decimal('0'))
            refunds = sum((r[5] for r in cash if r[2][:10]==day and r[3]=='Devolución'),Decimal('0'))
            unpaid=[r for r in orders if pending_by_order[r[0]] > 0]
            days.append(DaySummary(day,sum((r[5] for r in orders),Decimal('0')),incomes,refunds,len(orders),
                                   sum((pending_by_order[r[0]] for r in unpaid),Decimal('0')),len(unpaid)))
        products = tuple(p for p in all_products if p.state=='Disponible')
        return Snapshot(products,people,rate,rate_date,history,tuple(families.values()),cash,all_products,clients,tuple(days))

    def action(self, name, data):
        snapshot = self.load()
        admin = self.session.role=='admin'
        if name in ('client_state','family_state','rate_save','refund_balance','order_cancel',
                    'product_delete','client_delete','family_delete') or (name=='product_save' and data.get('id')):
            if not admin:
                return ActionOutcome(OrderStatus.REJECTED,'Requiere un administrador.')
        with self._lock:
            if name in ('product_delete','client_delete','family_delete'):
                if name == 'product_delete':
                    product = next((p for p in self._products if p.id == data.get('id')), None)
                    if not product:
                        return ActionOutcome(OrderStatus.REJECTED,'El producto ya no existe. Actualiza el catálogo.')
                    if tuple(data.get('expected',())) != (product.name,product.category,product.price,product.state):
                        return ActionOutcome(OrderStatus.REJECTED,'El producto cambió. Actualiza antes de eliminarlo.')
                    if any(product.name == row[0] for details in self._order_details.values() for row in details):
                        return ActionOutcome(OrderStatus.REJECTED,'No se puede eliminar: el producto tiene historial. Márcalo como descontinuado.')
                    self._products = tuple(p for p in self._products if p.id != product.id)
                    return ActionOutcome(OrderStatus.CONFIRMED,'Producto eliminado solo de la demostración.')
                if name == 'client_delete':
                    client = next((c for c in self._clients if c.id == data.get('id')), None)
                    if not client:
                        return ActionOutcome(OrderStatus.REJECTED,'La persona ya no existe. Actualiza las familias.')
                    expected = tuple(data.get('expected',()))
                    actual = (client.first,client.last,client.kind,client.group,client.account_id,client.active)
                    if expected != actual:
                        return ActionOutcome(OrderStatus.REJECTED,'La persona cambió. Actualiza antes de eliminarla.')
                    if any(entry.person_id == client.id for entry in self._ledger.values()):
                        return ActionOutcome(OrderStatus.REJECTED,'No se puede eliminar: la persona tiene historial. Desactívala.')
                    self._clients = tuple(c for c in self._clients if c.id != client.id)
                    return ActionOutcome(OrderStatus.CONFIRMED,'Persona eliminada solo de la demostración.')
                account = next((a for a in snapshot.accounts if a.id == data.get('id')), None)
                if not account:
                    return ActionOutcome(OrderStatus.REJECTED,'La familia ya no existe. Actualiza las familias.')
                expected = tuple(data.get('expected',()))
                actual = (account.name,account.phone,account.balance,account.state,account.debt)
                if expected != actual:
                    return ActionOutcome(OrderStatus.REJECTED,'La familia cambió. Actualiza antes de eliminarla.')
                if any(c.account_id == account.id for c in self._clients):
                    return ActionOutcome(OrderStatus.REJECTED,'No se puede eliminar: la familia aún tiene integrantes.')
                if account.balance or account.debt:
                    return ActionOutcome(OrderStatus.REJECTED,'No se puede eliminar: la familia conserva saldo o deuda.')
                self._account_overrides.pop(account.id, None)
                self._deleted_accounts.add(account.id)
                return ActionOutcome(OrderStatus.CONFIRMED,'Familia eliminada solo de la demostración.')
            if name in ('product_save','product_state'):
                products = list(self._products)
                previous = next((p for p in products if p.id==data.get('id')),None)
                if data.get('id') and (not previous or tuple(data.get('expected',())) != (previous.name,previous.category,previous.price,previous.state)):
                    return ActionOutcome(OrderStatus.REJECTED,'El producto cambió. Actualiza.')
                if name=='product_state':
                    current = replace(previous,state=data['state'])
                else:
                    if not data['name'].strip() or not data['category'].strip() or importe(data['price'])<=0:
                        return ActionOutcome(OrderStatus.REJECTED,'Completa nombre, categoría y precio positivo.')
                    current = Product(previous.id if previous else max((p.id for p in products),default=0)+1,
                                      data['name'].strip(),data['category'].strip(),importe(data['price']),'','#65A8CF',data['state'])
                self._products = tuple(p for p in products if p.id!=current.id)+(current,)
            elif name=='client_save':
                if not all(str(data[k]).strip() for k in ('first','last','reference')):
                    return ActionOutcome(OrderStatus.REJECTED,'Completa nombre, apellido y familia.')
                account_id = data.get('account_id') or max([a.id for a in snapshot.accounts] + list(self._deleted_accounts), default=0)+1
                account = next((a for a in snapshot.accounts if a.id==account_id),None)
                account = replace(account,name=data['reference'],phone=f'tel_ficticio_{account_id}',kind=data['kind']) if account else Family(
                    account_id,data['reference'],f'tel_ficticio_{account_id}',Decimal('0'),Decimal('0'),kind=data['kind'])
                self._account_overrides[account_id] = account
                identifier = data.get('id') or max((c.id for c in self._clients),default=0)+1
                old = next((c for c in self._clients if c.id==identifier),None)
                current = Client(identifier,data['first'],data['last'],data['kind'],data['group'],account_id,old.active if old else True)
                self._clients = tuple(c for c in self._clients if c.id!=identifier)+(current,)
            elif name=='client_state':
                self._clients = tuple(replace(c,active=data['active']) if c.id==data['id'] else c for c in self._clients)
            elif name=='family_state':
                account = next(a for a in snapshot.accounts if a.id==data['id'])
                self._account_overrides[account.id] = replace(account,state='Activo' if data['active'] else 'Desactivado')
            elif name=='rate_online':
                self._rate_date=date.today().isoformat()
            elif name=='rate_save':
                self._rate,self._rate_date = Decimal(str(data['rate'])),data['day']
            elif name in ('apply_balance','refund_balance'):
                account=next(a for a in snapshot.accounts if a.id==data['id'])
                if account.balance!=data['balance']:
                    return ActionOutcome(OrderStatus.REJECTED,'El saldo cambió. Actualiza.')
                if name=='apply_balance':
                    applied=min(account.balance,account.debt)
                    if applied<=0:return ActionOutcome(OrderStatus.REJECTED,'No hay saldo y deuda que aplicar.')
                    self._allocate_locked(account.id, applied, from_balance=True)
                    self._account_overrides[account.id]=replace(account,balance=account.balance-applied,debt=account.debt-applied)
                else:
                    amount=importe(data['amount'])
                    if not data['reason'].strip() or not 0<amount<=account.balance:
                        return ActionOutcome(OrderStatus.REJECTED,'Revisa el motivo y el saldo a devolver.')
                    self._account_overrides[account.id]=replace(account,balance=account.balance-amount)
                    self._cash.insert(0,(f'DC-{len(self._cash)+1:04}',account.name,date.today().isoformat(),'Devolución',
                                         data['method'],amount,'Activo',importe(amount * Decimal(str(data['rate'])))))
            elif name=='order_cancel':
                identifier = data['id']
                entry = self._ledger.get(identifier)
                if not entry or identifier == 'D-DEUDA' or identifier in self._canceled:
                    return ActionOutcome(OrderStatus.REJECTED,'El pedido no está disponible para anular.')
                if data.get('received') != entry.cash_paid or not data.get('reason','').strip():
                    return ActionOutcome(OrderStatus.REJECTED,'Los pagos cambiaron o falta el motivo. Revisa el pedido.')
                if data.get('destination') not in ('Saldo a favor', 'Devolución'):
                    return ActionOutcome(OrderStatus.REJECTED,'Selecciona el destino del dinero.')
                account = next(a for a in snapshot.accounts if a.id==entry.account_id)
                restored = entry.balance_paid
                if data['destination'] == 'Saldo a favor':
                    restored += entry.cash_paid
                else:
                    for method, amount, bs in entry.cash_parts:
                        self._cash.insert(0,(f'DC-{len(self._cash)+1:04}',account.name,date.today().isoformat(),
                                             'Devolución',method,amount,'Activo',bs))
                self._account_overrides[account.id] = replace(account,balance=account.balance+restored,
                                                               debt=account.debt-entry.pending)
                self._canceled.add(identifier)
            else:
                return ActionOutcome(OrderStatus.REJECTED,'Operación de demostración no disponible.')
        return ActionOutcome(OrderStatus.CONFIRMED,'Cambio de demostración registrado solo en memoria.')

    def report(self, kind, start, end, account_id=None, state='Todos',
               movement_type='Todos', movement_state='Todos', movement_method='Todos'):
        snapshot = self.load()
        accounts = {a.name:a for a in snapshot.accounts}
        def allowed(name):
            a = accounts.get(name)
            return a is not None and (account_id is None or a.id==account_id) and (
                state=='Todos' or state==('Moroso' if a.debt>0 else 'Al día'))
        if kind=='Cuentas':
            return [dict(nombre_referencia=a.name,telefono=a.phone,personas=a.members,deuda_usd=a.debt,saldo_favor_usd=a.balance,
                         estado_cuenta='Moroso' if a.debt>0 else 'Al día') for a in snapshot.accounts if allowed(a.name)]
        if kind=='Ventas':
            with self._lock:
                return [dict(id_pedido=r[0],fecha_pedido=r[3],persona=r[1],cuenta=r[2],total_usd=r[5],
                             pagado_usd=r[5]-self._ledger[r[0]].pending,
                             pendiente_usd=self._ledger[r[0]].pending,estado_pago=r[4]) for r in snapshot.history
                        if start<=r[3][:10]<=end and allowed(r[2]) and r[4]!='Anulado']
        if kind=='Movimientos':
            rows = [dict(referencia=r[0],fecha=r[2],cuenta=r[1],tipo='Cobro' if r[3]=='Ingreso' else r[3],
                         monto_usd=r[5],metodo=r[4],estado_registro=r[6],nota='Demostración') for r in snapshot.cash_history
                    if start<=r[2][:10]<=end and allowed(r[1])]
            rows.extend(dict(referencia=r[0], fecha=r[3], cuenta=r[2], persona=r[1], tipo='Pedido',
                             monto_usd=r[5], metodo='—', estado_registro='Anulado' if r[4]=='Anulado' else 'Activo',
                             id_pedido=r[0], nota='Demostración') for r in snapshot.history
                        if start <= r[3][:10] <= end and allowed(r[2]))
            return [row for row in rows if all(wanted == 'Todos' or row[field] == wanted for field, wanted in
                    (('tipo', movement_type), ('estado_registro', movement_state), ('metodo', movement_method)))]
        raise ValueError('Reporte no reconocido.')

    def save_preview(self, person, lines, method, day, rate=None):
        if not person or not lines:
            raise ValueError('Selecciona una persona y agrega productos.')
        if method not in (*PAYMENT_METHODS, 'Crédito'):
            raise ValueError('Selecciona un método de pago válido.')
        date.fromisoformat(day)
        total = sum((line.total for line in lines), Decimal('0'))
        snapshot = DemoRepository.load(self)
        account = next((a for a in snapshot.accounts if a.id==person.account_id), None)
        if not account or not any(p.id==person.id and p.account_id==account.id for p in snapshot.people):
            raise ValueError('La persona o su cuenta no están activas.')
        with self._lock:
            account = self._account_overrides.get(account.id, account)
            used = min(account.balance, total)
            if used != min(person.balance, total) or account.state != 'Activo':
                raise ValueError('El saldo o la cuenta cambiaron. Actualiza los datos.')
            remainder = total - used
            cash = remainder if method != 'Crédito' else Decimal('0')
            entry = DemoOrder(account.id, person.id, person.name, day, importe(total), used, cash)
            row = (f'D-{len(self._orders) + 1:04}', person.name, person.account_name,
                   day, entry.status, importe(total))
            self._orders.append(row)
            self._order_details[row[0]]=tuple((line.product.name,line.quantity,line.product.price,line.total) for line in lines)
            self._ledger[row[0]] = entry
            self._account_overrides[account.id] = replace(account,balance=account.balance-used,
                                                          debt=account.debt+entry.pending)
            if cash:
                bs = importe(cash * (rate if rate is not None else self._rate))
                entry.cash_parts.append((method, cash, bs))
                self._cash.insert(0,(f'DC-{len(self._cash)+1:04}',account.name,day,'Ingreso',method,cash,'Activo',
                                     bs))
            return row

    def _history_locked(self):
        return tuple((*r[:4], 'Anulado' if r[0] in self._canceled else self._ledger[r[0]].status, r[5])
                     for r in self._orders)

    def history(self):
        with self._lock:
            return self._history_locked()

    def order_summary(self,identifier):
        with self._lock:
            if identifier not in self._order_details:raise ValueError('Pedido de demostración no encontrado.')
            return (dict(estado_registro='Anulado' if identifier in self._canceled else 'Activo',
                         dinero_recibido=self._ledger[identifier].cash_paid),
                    self._order_details[identifier])

    def _pending_locked(self, account_id):
        return sorted(((identifier, entry) for identifier, entry in self._ledger.items()
                       if entry.account_id==account_id and identifier not in self._canceled and entry.pending > 0),
                      key=lambda pair: pair[1].day)

    def _allocate_locked(self, account_id, amount, from_balance=False, method=None, rate=None):
        remaining = amount
        for _, entry in self._pending_locked(account_id):
            applied = min(remaining, entry.pending)
            if from_balance:
                entry.balance_paid += applied
            else:
                entry.cash_paid += applied
                if applied:
                    entry.cash_parts.append((method, applied, importe(applied * rate)))
            remaining -= applied
            if not remaining:
                break

    def cash_close(self, day):
        from .cash_close import ZERO, cash_totals
        groups = {}
        with self._lock:
            for _, _, when, kind, method, usd, state, bs in self._cash:
                if when[:10] != day or state != 'Activo':
                    continue
                kind = 'Cobro' if kind == 'Ingreso' else kind
                group = groups.setdefault((method, kind), dict(
                    metodo_pago=method, tipo=kind, cantidad=0, monto_usd=ZERO, monto_bs=ZERO))
                group['cantidad'] += 1
                group['monto_usd'] += usd
                group['monto_bs'] += bs
        return cash_totals(groups.values())

    def submit_order(self, request):
        row = self.save_preview(request.person, request.lines, request.method, request.day, request.rate)
        with self._lock:
            used = self._ledger[row[0]].balance_paid
        return OrderOutcome(OrderStatus.CONFIRMED, 'Pedido de demostración registrado.', row[0], used)

    def submit_payment(self, request):
        amount = importe(request.amount)
        if amount <= 0:
            return PaymentOutcome(OrderStatus.REJECTED,'Introduce un monto mayor que cero.')
        with self._lock:
            account = self._account_overrides.get(request.account.id,request.account)
            if account.debt != request.account.debt:
                return PaymentOutcome(OrderStatus.REJECTED,'La deuda de demostración cambió. Actualiza la cuenta.')
            applied = min(amount,account.debt)
            self._allocate_locked(account.id, applied, method=request.method, rate=request.rate)
            advance = amount-applied
            remaining = account.debt-applied
            self._account_overrides[account.id] = replace(account,debt=remaining,balance=account.balance+advance)
            reference = f'DC-{len(self._cash)+1:04}'
            self._cash.insert(0,(reference,account.name,request.day,'Ingreso',request.method,amount,'Activo',
                                 importe(amount * request.rate)))
        return PaymentOutcome(OrderStatus.CONFIRMED,'Pago de demostración registrado.',reference,applied,advance,remaining)
