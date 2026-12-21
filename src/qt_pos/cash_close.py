"""Importes del cierre por medio de pago, a partir de movimientos de caja."""
from dataclasses import dataclass
from decimal import Decimal

from .domain import PAYMENT_METHODS, importe

ZERO = Decimal('0.00')


@dataclass(frozen=True)
class CashTotal:
    method: str
    count: int = 0
    income_usd: Decimal = ZERO
    income_bs: Decimal = ZERO
    refunds_usd: Decimal = ZERO
    refunds_bs: Decimal = ZERO

    def amounts(self, currency):
        if currency == 'USD':
            return self.income_usd, self.refunds_usd
        return self.income_bs, self.refunds_bs


def cash_totals(groups):
    """Cada grupo representa cobros o devoluciones vigentes de un solo medio."""
    by_method = {}
    for group in groups:
        kind = group['tipo']
        method = group['metodo_pago']
        if kind not in ('Cobro', 'Devolución') or method in ('Crédito', 'Saldo a Favor'):
            continue
        totals = by_method.setdefault(method, {})
        totals[kind] = (int(group['cantidad']), importe(group['monto_usd']), importe(group['monto_bs']))

    extra = sorted(set(by_method).difference(PAYMENT_METHODS))
    result = []
    for method in (*PAYMENT_METHODS, *extra):
        totals = by_method.get(method, {})
        income = totals.get('Cobro', (0, ZERO, ZERO))
        refund = totals.get('Devolución', (0, ZERO, ZERO))
        result.append(CashTotal(method, income[0] + refund[0], income[1], income[2], refund[1], refund[2]))
    return tuple(result)
