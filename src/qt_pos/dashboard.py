"""Resumen de la semana: ventas y caja representan conceptos distintos."""
from datetime import date, timedelta
from decimal import Decimal
from PySide6.QtCore import QDate, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QScrollArea, QToolTip, QVBoxLayout, QWidget
from .controls import DateField
from .domain import DaySummary, display_date, moneda
from .theme import FONT, colors
from .window import label, button, table, table_columns
from .models import TableModel


class WeekChart(QWidget):
    day_clicked = Signal(str)

    def __init__(self):
        super().__init__()
        self.days=()
        self.selected_day = None
        self.setMinimumHeight(236)
        self.setMouseTracking(True)
        self.setAccessibleName('Comparación de ventas e ingresos de los últimos siete días en USD')

    def _plot(self):
        return self.rect().adjusted(81, 14, -14, -36)

    def _day_at(self, point):
        plot = self._plot()
        if plot.left() <= point.x() < plot.right() and self.days:
            return self.days[min(len(self.days) - 1, int((point.x() - plot.left()) * len(self.days) / plot.width()))]
        return None

    def mouseMoveEvent(self, event):
        day = self._day_at(event.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if day else Qt.CursorShape.ArrowCursor)
        if day:
            QToolTip.showText(event.globalPosition().toPoint(), f'{display_date(day.day)}\n'
                              f'Ventas: {moneda(day.sales)} · Ingresos: {moneda(day.receipts)}\n'
                              f'Devoluciones: {moneda(day.refunds)} · Pedidos: {day.orders}', self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, event):
        day = self._day_at(event.position())
        if day and event.button() == Qt.MouseButton.LeftButton:
            self.day_clicked.emit(day.day)

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette=colors(self)
        painter.setFont(QFont(FONT,9))
        plot = self._plot()
        activity = max((max(day.sales, day.receipts) for day in self.days), default=Decimal(0))
        maximum = max(activity, Decimal(1))
        step = plot.width() / 7
        active = next((i for i, day in enumerate(self.days) if day.day == self.selected_day), None)
        if active is not None:
            painter.fillRect(QRectF(plot.left() + active * step + 2, plot.top(), step - 4, plot.height() + 30),
                             QColor('#233B51' if palette['dark'] else '#EAF1F8'))
        for tick in range(5):
            y = plot.bottom() - round(plot.height() * tick / 4)
            painter.setPen(QColor(palette['border']))
            painter.drawLine(plot.left(), y, plot.right(), y)
            if activity or tick == 0:
                painter.setPen(QColor(palette['muted']))
                painter.drawText(QRectF(0, y - 9, plot.left() - 9, 18), Qt.AlignmentFlag.AlignRight,
                                 moneda(maximum * tick / 4))
        bar_width = min(34, step * .22)
        for i, day in enumerate(self.days):
            center = plot.left() + (i + .5) * step
            for value, color, x in (
                (day.sales, '#4B8BD1', center - bar_width - 3),
                (day.receipts, '#169878', center + 3),
            ):
                if value:
                    height = max(2, float(value / maximum) * plot.height())
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(color))
                    painter.drawRoundedRect(QRectF(x, plot.bottom() - height, bar_width, height), 4, 4)
            painter.setPen(QColor(palette['text'] if i == active else palette['muted']))
            painter.drawText(QRectF(center - step / 2, plot.bottom() + 7, step, 24),
                             Qt.AlignmentFlag.AlignCenter, display_date(day.day)[:5])
        if not activity:
            painter.fillRect(QRectF(plot.center().x() - 142, plot.center().y() - 17, 284, 34),
                             QColor(palette['surface']))
            painter.setPen(QColor(palette['text']))
            painter.drawText(QRectF(plot.center().x() - 142, plot.center().y() - 17, 284, 34),
                             Qt.AlignmentFlag.AlignCenter, 'Sin ventas ni ingresos en estos días' if self.days
                             else 'Consultando la actividad…')
        painter.end()


class Dashboard(QScrollArea):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.snapshot=None
        self.setWidgetResizable(True);self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background: transparent;}')
        body=QWidget();self.setWidget(body)
        layout=QVBoxLayout(body);layout.setContentsMargins(0,0,0,0);layout.setSpacing(18)
        top=QHBoxLayout();top.addStretch()
        top.addWidget(label('Resumen del día','muted'))
        self.day=DateField(QDate.currentDate());self.day.setMinimumDate(QDate.currentDate().addDays(-6))
        self.day.setMaximumDate(QDate.currentDate());self.day.dateChanged.connect(self.render)
        top.addWidget(self.day)
        top.addWidget(button('Hoy', lambda: self.day.setDate(QDate.currentDate())))
        top.addWidget(button('Cierre de caja', self.open_cash_close))
        layout.addLayout(top)
        pending_panel=QFrame();pending_panel.setObjectName('family')
        pending_row=QHBoxLayout(pending_panel);pending_row.setContentsMargins(16,14,16,14)
        pending_column=QVBoxLayout();pending_column.setSpacing(5)
        self.pending=label('','section');self.pending.setWordWrap(True)
        self.pending_hint=label('','muted');self.pending_hint.setWordWrap(True)
        pending_column.addWidget(self.pending);pending_column.addWidget(self.pending_hint)
        pending_row.addLayout(pending_column,1)
        pending_row.addWidget(button('Ver cuentas con deuda', self.show_debts))
        layout.addWidget(pending_panel)
        grid=QGridLayout();grid.setSpacing(14)
        self.values={}
        for i,(key,title,note) in enumerate((('sales','Ventas del día','Pedidos activos, incluidos los de crédito.'),
                                            ('receipts','Ingresos de caja','Dinero recibido durante el día.'),
                                            ('net','Caja neta','Ingresos menos devoluciones del día.'),
                                            ('orders','Pedidos del día','Sin incluir pedidos anulados.'))):
            card=QFrame();card.setObjectName('metricCard')
            column=QVBoxLayout(card);column.setContentsMargins(17,16,17,16);column.setSpacing(8)
            column.addWidget(label(title,'muted'))
            value=label('—','metricValue');column.addWidget(value)
            hint=label(note,'muted');hint.setWordWrap(True);column.addWidget(hint)
            column.addStretch()
            grid.addWidget(card, 0, i);grid.setColumnStretch(i, 1);self.values[key]=value
        layout.addLayout(grid)
        debt_panel=QFrame();debt_panel.setObjectName('panel')
        debt_layout=QVBoxLayout(debt_panel);debt_layout.setContentsMargins(18,18,18,18)
        self.debt_heading=label('Familias con deuda','section');debt_layout.addWidget(self.debt_heading)
        debt_note=label('Mayor saldo pendiente actual. Doble clic para abrir la cuenta familiar.','muted')
        debt_note.setWordWrap(True);debt_layout.addWidget(debt_note)
        self.top_accounts=()
        self.debt_model=TableModel(('Familia','Deuda USD'),self)
        self.debt_view=table(self.debt_model)
        table_columns(self.debt_view, (None, 142))
        self.debt_view.doubleClicked.connect(self.open_account)
        debt_layout.addWidget(self.debt_view)
        self.empty_debt=label('No hay cuentas con deuda pendiente.','noticeText');debt_layout.addWidget(self.empty_debt)
        balances = QHBoxLayout()
        for key, title in (('debt', 'Deuda familiar actual'), ('balance', 'Saldo a favor actual')):
            card = QFrame();card.setObjectName('metricCard')
            items = QVBoxLayout(card);items.setContentsMargins(14, 12, 14, 12)
            items.addWidget(label(title, 'muted'))
            self.values[key] = label('—', 'metricValue')
            items.addWidget(self.values[key])
            balances.addWidget(card, 1)
        debt_layout.insertLayout(1, balances)
        chart_panel=QFrame();chart_panel.setObjectName('panel')
        chart_layout=QVBoxLayout(chart_panel);chart_layout.setContentsMargins(18,18,18,12)
        chart_header = QHBoxLayout()
        chart_header.addWidget(label('Últimos 7 días · USD', 'section'), 1)
        for caption, name in (('Ventas', 'salesLegend'), ('Ingresos de caja', 'cashLegend')):
            chart_header.addWidget(label(caption, name))
        chart_layout.addLayout(chart_header)
        self.chart=WeekChart();chart_layout.addWidget(self.chart)
        self.chart.day_clicked.connect(lambda day: self.day.setDate(QDate.fromString(day, 'yyyy-MM-dd')))
        self.refunds=label('','muted');chart_layout.addWidget(self.refunds)
        layout.insertWidget(1, chart_panel)
        layout.addWidget(debt_panel)
        layout.addStretch()

    def update_snapshot(self,snapshot):
        self.snapshot=snapshot
        today=QDate.currentDate()
        follow_today=self.day.date()==self.day.maximumDate() and self.day.maximumDate()<today
        self.day.setMinimumDate(today.addDays(-6));self.day.setMaximumDate(today)
        if follow_today:self.day.setDate(today)
        by_day={d.day:d for d in snapshot.days}
        self.chart.days=tuple(by_day.get(day,DaySummary(day,Decimal('0'),Decimal('0'),Decimal('0'),0))
                              for i in range(6,-1,-1) for day in [(date.today()-timedelta(days=i)).isoformat()])
        owing=tuple(sorted((a for a in snapshot.accounts if a.debt>0),key=lambda a:(-a.debt,a.id)))
        self.top_accounts=owing[:5]
        self.debt_model.replace((a.name,moneda(a.debt)) for a in self.top_accounts)
        self.debt_heading.setText(f"{len(owing)} {'familia' if len(owing)==1 else 'familias'} con deuda · "+moneda(sum((a.debt for a in owing),Decimal('0'))))
        self.debt_view.setVisible(bool(owing));self.empty_debt.setVisible(not owing)
        self.debt_view.setFixedHeight(45 + len(self.top_accounts) * 46)
        self.chart.update();self.render()

    def open_account(self,index):
        if not index.isValid() or index.row()>=len(self.top_accounts):return
        account=self.top_accounts[index.row()]
        self.owner.navigate(4)
        page=self.owner.payments_page
        page.open_account(account.id)

    def show_debts(self):
        self.owner.navigate(4)
        self.owner.payments_page.show_debt_accounts()

    def open_cash_close(self):
        self.owner.payments_page.open_cash_close(self.day.date())

    def render(self,*args):
        if self.snapshot is None:return
        day=self.day.date().toString('yyyy-MM-dd')
        summary=next((d for d in self.snapshot.days if d.day==day),DaySummary(day,Decimal('0'),Decimal('0'),Decimal('0'),0))
        net=summary.receipts-summary.refunds
        amounts=dict(sales=moneda(summary.sales),receipts=moneda(summary.receipts),
                     net=('− '+moneda(-net)) if net<0 else moneda(net),orders=str(summary.orders),
                     debt=moneda(sum((a.debt for a in self.snapshot.accounts),Decimal('0'))),
                     balance=moneda(sum((a.balance for a in self.snapshot.accounts),Decimal('0'))))
        for key,value in amounts.items():self.values[key].setText(value)
        self.pending.setText(f'Por cobrar de los pedidos del {display_date(day)}: {moneda(summary.pending)}')
        self.pending_hint.setText(f'{summary.unpaid_orders} pedidos pendientes o parciales · saldo pendiente actual')
        self.refunds.setText(f'{display_date(day)} · Devoluciones: {moneda(summary.refunds)}')
        self.chart.selected_day = day
        self.chart.update()
