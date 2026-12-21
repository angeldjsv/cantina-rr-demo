"""Datos y carrito de presentación. No importa la conexión ni escribe archivos.

Los importes y saldos de esta demostración son ficticios.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from datetime import date, datetime
from text_utils import formatear_titulo_es

PAYMENT_METHODS = ('Pago Móvil', 'Efectivo $', 'Efectivo Bs', 'Transferencia')
PRODUCT_CATEGORIES = ('Combos', 'Comidas', 'Bebidas', 'Meriendas')
SCHOOL_LEVELS = ('Preescolar', 'Básica', 'Bachillerato')


def ordered_categories(values):
    """Las categorías principales siempre conservan su posición."""
    return PRODUCT_CATEGORIES + tuple(sorted(set(values) - set(PRODUCT_CATEGORIES), key=str.casefold))


def display_name(value):
    """Da formato a nombres heredados en mayúsculas, conservando nombres mixtos."""
    return formatear_titulo_es(value) if value and value.isupper() else value


def display_date(value):
    """Formato de presentación venezolano; las fechas de persistencia siguen ISO."""
    if isinstance(value, (date, datetime)):
        return value.strftime('%d-%m-%Y')
    try:
        return date.fromisoformat(str(value)[:10]).strftime('%d-%m-%Y')
    except (ValueError, TypeError):
        return str(value or '—')


def importe(valor):
    numero = Decimal(str(valor))
    if not numero.is_finite() or numero < 0:
        raise ValueError('Importe inválido.')
    return numero.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)


def moneda(valor):
    return f'${importe(valor):,.2f}'


@dataclass(frozen=True)
class Product:
    id: int
    name: str
    category: str
    price: Decimal
    initials: str
    color: str
    state: str = 'Disponible'


@dataclass(frozen=True)
class Person:
    id: int
    name: str
    group: str
    account_id: int
    account_name: str
    balance: Decimal
    debt: Decimal = Decimal('0.00')
    phone: str = ''


@dataclass(frozen=True)
class Session:
    user_id: int
    username: str
    role: str

    def __post_init__(self):
        if self.role not in ('admin', 'encargada') or not self.username:
            raise ValueError('La sesión no tiene un rol habilitado.')

    @property
    def role_label(self):
        return 'Administrador' if self.role == 'admin' else 'Encargada'

    @property
    def can_manage_catalog(self):
        return self.role == 'admin'


@dataclass(frozen=True)
class Family:
    id: int
    name: str
    phone: str
    balance: Decimal
    debt: Decimal
    state: str = 'Activo'
    members: str = ''
    kind: str = 'Estudiante'


@dataclass(frozen=True)
class Snapshot:
    products: tuple
    people: tuple
    exchange_rate: Decimal | None
    rate_date: str
    history: tuple = ()
    accounts: tuple = ()
    cash_history: tuple = ()
    all_products: tuple = ()
    clients: tuple = ()
    days: tuple = ()


@dataclass(frozen=True)
class Client:
    id: int
    first: str
    last: str
    kind: str
    group: str
    account_id: int
    active: bool = True


@dataclass(frozen=True)
class DaySummary:
    day: str
    sales: Decimal
    receipts: Decimal
    refunds: Decimal
    orders: int
    pending: Decimal = Decimal('0.00')
    unpaid_orders: int = 0


@dataclass(frozen=True)
class ActionOutcome:
    status: 'OrderStatus'
    message: str
    data: object = None


@dataclass(frozen=True)
class Line:
    product: Product
    quantity: int

    @property
    def total(self):
        return importe(self.product.price * self.quantity)


@dataclass(frozen=True)
class OrderRequest:
    person: Person
    lines: tuple
    rate: Decimal
    method: str
    day: str


class OrderStatus(str, Enum):
    CONFIRMED = 'confirmed'
    REJECTED = 'rejected'
    UNCERTAIN = 'uncertain'


@dataclass(frozen=True)
class OrderOutcome:
    status: OrderStatus
    message: str
    reference: str = ''
    used_balance: Decimal = Decimal('0.00')


@dataclass(frozen=True)
class PaymentRequest:
    account: Family
    amount: Decimal
    rate: Decimal
    method: str
    day: str
    full_payment: bool = False


@dataclass(frozen=True)
class PaymentOutcome:
    status: OrderStatus
    message: str
    reference: str = ''
    applied: Decimal = Decimal('0.00')
    advance: Decimal = Decimal('0.00')
    remaining: Decimal = Decimal('0.00')


class Cart:
    def __init__(self):
        self._lines = {}

    @property
    def lines(self):
        return tuple(self._lines.values())

    @property
    def quantity(self):
        return sum(line.quantity for line in self.lines)

    @property
    def total(self):
        return sum((line.total for line in self.lines), Decimal('0.00'))

    def add(self, product):
        importe(product.price)
        previous = self._lines.get(product.id)
        self.set_quantity(product, previous.quantity + 1 if previous else 1)

    def set_quantity(self, product, quantity):
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not 0 <= quantity <= 999:
            raise ValueError('La cantidad debe estar entre 0 y 999.')
        if quantity == 0:
            self._lines.pop(product.id, None)
        else:
            self._lines[product.id] = Line(product, quantity)

    def clear(self):
        self._lines.clear()

    def reconcile(self, products):
        """Actualiza precios/metadatos, conservando cantidades y líneas ausentes."""
        catalog = {p.id: p for p in products}
        changed = False
        for identifier, line in tuple(self._lines.items()):
            current = catalog.get(identifier)
            if current is not None and current != line.product:
                changed = changed or current.price != line.product.price
                self._lines[identifier] = Line(current, line.quantity)
        return changed

    def preview(self, balance=0):
        used = min(importe(balance), self.total)
        return self.total, used, self.total - used
