import ast
import sys
import unittest
from pathlib import Path
from datetime import date
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from qt_pos.demo import DemoRepository
from qt_pos.domain import Cart, OrderRequest, PaymentRequest, OrderStatus

class DemoTests(unittest.TestCase):
    def setUp(self):
        self.repo = DemoRepository()
        self.snapshot = self.repo.load()

    def test_seed_and_fake_contacts(self):
        self.assertEqual(len(self.snapshot.products), 15)
        self.assertEqual(len(self.snapshot.people), 6)
        self.assertEqual(len(self.snapshot.accounts), 5)
        self.assertTrue(all(a.phone.startswith('tel_ficticio_') for a in self.snapshot.accounts))
        self.assertTrue(self.repo.is_demo)
        self.assertFalse(self.repo.is_operational)

    def test_credit_order_payment_and_reset(self):
        person = next(p for p in self.snapshot.people if p.id == 3)
        cart = Cart()
        cart.add(self.snapshot.products[0])
        day = date.today().isoformat()
        order = self.repo.submit_order(OrderRequest(person, cart.lines, Decimal('50'), 'Crédito', day))
        self.assertEqual(order.status, OrderStatus.CONFIRMED)
        account = next(a for a in self.repo.load().accounts if a.id == person.account_id)
        self.assertEqual(account.debt, Decimal('9.50'))
        payment = self.repo.submit_payment(PaymentRequest(account, Decimal('9.50'), Decimal('50'), 'Efectivo $', day))
        self.assertEqual(payment.status, OrderStatus.CONFIRMED)
        self.assertEqual(payment.remaining, Decimal('0'))
        fresh = next(a for a in DemoRepository().load().accounts if a.id == person.account_id)
        self.assertEqual(fresh.debt, Decimal('7.50'))

    def test_simulated_rate(self):
        result = self.repo.action('rate_online', {})
        self.assertEqual(result.status, OrderStatus.CONFIRMED)
        self.assertEqual(self.repo.load().rate_date, date.today().isoformat())

    def test_new_account_cannot_store_real_contact(self):
        result = self.repo.action('client_save', dict(first='Alumno', last='Demo 99', reference='Familia Demo 99', phone='untrusted-input', kind='Estudiante', group='Básica'))
        self.assertEqual(result.status, OrderStatus.CONFIRMED)
        self.assertTrue(all(a.phone.startswith('tel_ficticio_') for a in self.repo.load().accounts))

    def test_only_demo_dependencies(self):
        allowed = {'argparse','ast','collections','csv','dataclasses','datetime','decimal','enum','os','pathlib','re','sys','threading','time','unicodedata','PySide6','qt_pos','text_utils'}
        for path in (ROOT / 'src').rglob('*.py'):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertIn(alias.name.split('.')[0], allowed, path)
                elif isinstance(node, ast.ImportFrom):
                    if not node.level:
                        self.assertIn(node.module.split('.')[0], allowed, path)
                    else:
                        self.assertTrue((path.parent / (node.module + '.py')).exists(), (path, node.module))
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, {'QDesktopServices','QNetworkAccessManager','LiveRepository','ReminderDialog'}, path)
        self.assertFalse((ROOT / 'src' / 'iniciar_qt.py').exists())

if __name__ == '__main__':
    unittest.main()
