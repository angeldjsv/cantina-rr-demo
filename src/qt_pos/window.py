"""Primera interfaz Qt: ventas, selección familiar, catálogo y actividad ficticios."""
from datetime import datetime
from decimal import Decimal
from time import perf_counter

from PySide6.QtCore import QDate, QLocale, QSize, Qt, QTimer, Signal, QSortFilterProxyModel, QSettings
from PySide6.QtGui import QFont, QFontMetrics, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QComboBox, QDateEdit, QDialog,
    QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPushButton, QSizePolicy, QStackedWidget, QTableView, QVBoxLayout, QWidget, QScrollArea,
)

from .domain import Cart, OrderRequest, OrderOutcome, OrderStatus, PAYMENT_METHODS, moneda, display_date, display_name, ActionOutcome, importe, ordered_categories
from .models import PRODUCT_ROLE, CartModel, CatalogFilter, ProductDelegate, ProductModel, TableModel
from .tasks import Dispatcher
from .controls import DateField, SelectField
from .theme import FONT, ThemeSwitch, brand_pixmap, mark, nav_icon, stylesheet, apply_application_theme, set_notice


def label(text, name=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        widget.setObjectName(name)
    return widget


def button(text, callback=None, name=None):
    widget = QPushButton(text)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if name:
        widget.setObjectName(name)
    if callback:
        widget.clicked.connect(callback)
    return widget


def rule():
    widget = QFrame()
    widget.setObjectName('rule')
    widget.setFixedHeight(1)
    return widget


def table(model):
    view = QTableView()
    view.setObjectName('dataTable')
    view.setModel(model)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(46)
    view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    view.horizontalHeader().setMinimumSectionSize(75)
    view.setAlternatingRowColors(True)
    view.setWordWrap(False)
    view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    view.setShowGrid(False)
    return view


def table_columns(view, widths):
    """Reserva espacio para códigos, fechas y montos. El texto ocupa el resto."""
    header = view.horizontalHeader()
    for column, width in enumerate(widths):
        if width is None:
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        else:
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            view.setColumnWidth(column, width)


def empty_state(title, description):
    panel = QFrame()
    panel.setObjectName('emptyState')
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(24, 18, 24, 18)
    layout.addStretch()
    for text, name in ((title, 'section'), (description, 'muted')):
        caption = label(text, name)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption.setWordWrap(True)
        layout.addWidget(caption)
    layout.addStretch()
    return panel


class CatalogView(QListView):
    """Grid de productos estable, sin relayout ni auto-scroll involuntario.

    ``QListView.ResizeMode.Adjust`` vuelve a ordenar visualmente las tarjetas
    cada vez que el ancho del viewport cambia. En Windows ese ancho puede
    oscilar unos píxeles cuando aparece o desaparece la barra vertical y el
    resultado se percibe como un catálogo que "baila". El catálogo es una
    superficie de selección, no un área de arrastre: dejamos el movimiento y
    el auto-scroll desactivados y solo recalculamos el ancho de las columnas
    cuando realmente cambia el tamaño disponible.
    """

    CARD_MIN_WIDTH = 215
    CARD_HEIGHT = 188
    COLUMN_GAP = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Fixed)
        self.setMovement(QListView.Movement.Static)
        self.setAutoScroll(False)
        self.setWrapping(True)
        self.setUniformItemSizes(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._updating_grid = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._updating_grid:
            return
        width = max(self.CARD_MIN_WIDTH, self.viewport().width() - 6)
        columns = max(1, (width + self.COLUMN_GAP) // (self.CARD_MIN_WIDTH + self.COLUMN_GAP))
        card_width = max(self.CARD_MIN_WIDTH,
                         (width - (columns - 1) * self.COLUMN_GAP) // columns)
        grid = QSize(card_width, self.CARD_HEIGHT)
        if grid == self.gridSize():
            return
        self._updating_grid = True
        try:
            self.setGridSize(grid)
        finally:
            self._updating_grid = False


class FamilyDialog(QDialog):
    def __init__(self, people, parent):
        super().__init__(parent)
        self.setWindowTitle('¿Para quién es el pedido?')
        screen = parent.screen().availableGeometry()
        width = min(840, round(screen.width() * .9))
        height = min(640, round(screen.height() * .88))
        self.setMinimumSize(min(width, 600), min(height, 420))
        self.resize(width, height)
        self.person = None
        self.people = people
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(12)
        layout.addWidget(label('Selecciona una persona', 'section'))
        layout.addWidget(label('Los hermanos comparten su cuenta familiar.', 'muted'))
        self.search = QLineEdit()
        self.search.setPlaceholderText('Buscar alumno o familia…')
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName('Buscar persona o familia')
        self.search.textChanged.connect(self.filter)
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.setObjectName('familyList')
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setWordWrap(True)
        for person in people:
            phone = ' · ' + person.phone if person.phone else ''
            item = QListWidgetItem(f'{display_name(person.name)}   ·   {person.group}\n{person.account_name}{phone}    |    Saldo: {moneda(person.balance)}')
            item.setData(Qt.ItemDataRole.UserRole, person)
            item.setToolTip(item.text())
            self.list.addItem(item)
        self.list.itemDoubleClicked.connect(lambda _: self.choose())
        layout.addWidget(self.list)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        choose = buttons.addButton('Seleccionar', QDialogButtonBox.ButtonRole.AcceptRole)
        choose.setObjectName('primary')
        choose.clicked.connect(self.choose)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.search.setFocus()

    def filter(self, text):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(text.casefold() not in item.text().casefold())

    def choose(self):
        item = self.list.currentItem()
        if item and not item.isHidden():
            self.person = item.data(Qt.ItemDataRole.UserRole)
            self.accept()


class PosWindow(QMainWindow):
    logoutRequested = Signal()

    def __init__(self, repository):
        super().__init__()
        self.repository = repository
        self.cart = Cart()
        self.person = None
        self.people = ()
        self.busy = False
        self.loaded = False
        self._data_fresh = False
        self.order_uncertain = False
        self._uncertain_payment = False
        self._other_pending = None
        self.snapshot = None
        self._load_ticket = None
        self.exchange_rate = None
        self.history_rows = ()
        self.timings = {}
        self.category = 'Todos'
        self.dispatcher = Dispatcher(self)
        self.setWindowTitle('Cantina R.R. · ' + ('DEMOSTRACIÓN' if repository.is_demo else
                                               ('Operación' if repository.is_operational else 'Consulta')))
        self.setWindowIcon(mark())
        self.resize(1380, 860)
        self.setMinimumSize(1060, 720)
        self.dark_theme = QSettings('CantinaRRDemo','Interfaz').value('dark',False,type=bool)
        self.setProperty('darkTheme',self.dark_theme)
        self.setStyleSheet(stylesheet(self.dark_theme))
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._sidebar())
        main = QVBoxLayout()
        main.setContentsMargins(26, 23, 26, 16)
        main.setSpacing(18)
        outer.addLayout(main, 1)

        top = QHBoxLayout()
        title_column = QVBoxLayout()
        title_column.setSpacing(3)
        title_column.addWidget(label('CANTINA ESCOLAR R.R.', 'overline'))
        self.heading = label('Nueva venta', 'title')
        title_column.addWidget(self.heading)
        self.subtitle = label('Selecciona productos y asigna el pedido a una persona.', 'subtitle')
        self.subtitle.setWordWrap(True)
        title_column.addWidget(self.subtitle)
        top.addLayout(title_column,1)
        date_text = QLocale('es_VE').toString(QDate.currentDate(), 'ddd, d MMM yyyy')
        self.header_date = label(date_text,'muted')
        top.addWidget(self.header_date)
        top.addSpacing(12)
        self.refresh_button = button('Actualizar datos', self.reload_data)
        self.refresh_button.setToolTip('Recargar productos, familias y movimientos de la sesión ficticia.')
        top.addWidget(self.refresh_button)
        mode = label('DEMOSTRACIÓN' if repository.is_demo else
                     ('DATOS REALES · OPERACIÓN' if repository.is_operational else 'DATOS REALES · CONSULTA'),
                     'demo' if repository.is_demo else 'real')
        mode.setFixedHeight(30)
        top.addWidget(mode)
        main.addLayout(top)
        self.resolve_button = button('Hay un pedido sin confirmar · Revisar resultado', self.resolve_uncertain)
        self.resolve_button.setStyleSheet('background: #FFF3DC; color: #8C6425;')
        self.resolve_button.hide()
        main.addWidget(self.resolve_button)
        self.action_notice = label('','noticeText')
        self.action_notice.setWordWrap(True)
        self.action_notice.hide()
        main.addWidget(self.action_notice)

        self.pages = QStackedWidget()
        main.addWidget(self.pages, 1)
        self.pages.addWidget(self._sale_page())
        from .catalog import ManagementPage
        self.clients_manager = ManagementPage(self,products=False)
        self.family_page = self.clients_manager
        self.family_model = self.clients_manager.model
        self.pages.addWidget(self.family_page)
        self.family_table = self.family_page.findChild(QTableView)
        self.catalog_manager = ManagementPage(self)
        self.products_page = self.catalog_manager
        self.products_table_model = self.catalog_manager.model
        self.pages.addWidget(self.products_page)
        self.history_model, self.history_page = self._table_page(
            'Pedidos de esta sesión' if repository.is_demo else 'Últimos 100 pedidos',
            ('Referencia', 'Persona', 'Familia', 'Fecha', 'Método' if repository.is_demo else 'Estado', 'Total USD'))
        self.pages.addWidget(self.history_page)
        self.history_view = self.history_page.findChild(QTableView)
        table_columns(self.history_view, (90, None, None, 116, 116, 110))
        history_actions = QHBoxLayout()
        self.detail_button = button('Ver detalle', self.open_order)
        self.history_count = label('', 'muted')
        history_actions.addWidget(self.history_count)
        history_actions.addStretch()
        history_actions.addWidget(self.detail_button)
        self.history_page.layout().addLayout(history_actions)
        self.history_view.selectionModel().currentRowChanged.connect(self._history_state)
        self.history_view.doubleClicked.connect(lambda _: self.open_order())
        history_proxy = self.history_view.model()
        for signal in (history_proxy.rowsInserted, history_proxy.rowsRemoved, history_proxy.modelReset):
            signal.connect(self._history_state)
        self._history_state()
        from .payments import AccountsPage
        self.payments_page = AccountsPage(self)
        self.pages.addWidget(self.payments_page)
        from .dashboard import Dashboard
        from .reports import ReportsPage
        self.dashboard = Dashboard(self)
        self.reports_page = ReportsPage(self)
        self.pages.addWidget(self.dashboard)
        self.pages.addWidget(self.reports_page)
        bottom = QHBoxLayout()
        self.status = label('Cargando datos…', 'muted')
        self.status.setAccessibleName('Estado de la aplicación')
        bottom.addWidget(self.status, 1)
        bottom.addWidget(label('No modifica datos reales' if repository.is_demo else
                               ('Pedidos y cobros habilitados' if repository.is_operational else 'Consulta · escrituras deshabilitadas'), 'muted'))
        main.addLayout(bottom)
        self.shortcuts = []
        for key, action in (('Ctrl+F', self.focus_search), ('Ctrl+K', self.choose_person),
                            ('F8', self.checkout), ('Delete', lambda: self.change_quantity(remove=True))):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
            self.shortcuts.append(shortcut)
        self.set_theme(self.dark_theme)
        self.reload_data()

    def _sidebar(self):
        side = QFrame()
        side.setObjectName('sidebar')
        side.setFixedWidth(238)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(18, 24, 18, 18)
        layout.setSpacing(8)
        self.brand_area = QFrame()
        self.brand_area.setObjectName('brandArea')
        self.brand_area.setMinimumHeight(80)
        brand_column = QVBoxLayout(self.brand_area)
        brand_column.setContentsMargins(0, 0, 0, 0)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        brand_logo = label('', 'brandLogo')
        brand_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_logo.setFixedSize(66, 66)
        brand_logo.setPixmap(brand_pixmap(66))
        brand_row.addWidget(brand_logo)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(3)
        brand_text.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        brand_title = label('Cantina Escolar', 'sidebarBrandTitle')
        brand_text.addWidget(brand_title)
        brand_text.addWidget(label('Punto de venta', 'sidebarBrandCaption'))
        brand_row.addLayout(brand_text, 1)
        brand_column.addLayout(brand_row)
        self.brand_area.setToolTip('Sistema de gestión de la Cantina Escolar R.R.')
        layout.addWidget(self.brand_area)
        layout.addSpacing(3)
        layout.addWidget(self._rate_card())
        layout.addSpacing(16)
        layout.addWidget(label('ESPACIO DE TRABAJO', 'overline'))
        layout.addSpacing(8)
        self.navigation = []
        self.nav_group = QButtonGroup(self)
        for i, text in enumerate(('Nueva venta', 'Familias', 'Catálogo', 'Actividad', 'Cobros y saldos', 'Dashboard', 'Reportes')):
            nav = button(text, lambda checked=False, page=i: self.navigate(page), 'nav')
            nav.setIcon(nav_icon(i))
            nav.setIconSize(QSize(19, 19))
            nav.setCheckable(True)
            # Siete destinos deben caber también en pantallas de 768 px de
            # alto; conserva la separación visual sin recortar «Reportes».
            nav.setMinimumHeight(34)
            self.nav_group.addButton(nav)
            self.navigation.append(nav)
        nav_scroll = QScrollArea()
        self.nav_scroll = nav_scroll
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background: transparent;}')
        nav_body = QWidget()
        nav_column = QVBoxLayout(nav_body)
        nav_column.setContentsMargins(0,0,0,0)
        nav_column.setSpacing(3)
        for index in (5, 0, 4, 1, 2, 3, 6):
            nav_column.addWidget(self.navigation[index])
        nav_column.addStretch()
        nav_scroll.setWidget(nav_body)
        layout.addWidget(nav_scroll,1)
        self.navigation[0].setChecked(True)
        self.theme_switch = ThemeSwitch()
        self.theme_switch.changed.connect(lambda dark: self.set_theme(dark, persist=True))
        layout.addWidget(self.theme_switch)
        session = QFrame()
        session.setObjectName('sessionPanel')
        session_column = QVBoxLayout(session)
        session_column.setContentsMargins(12,9,12,9)
        session_column.setSpacing(5)
        session_column.addWidget(label(self.repository.session.role_label, 'roleBadge'))
        user_name = label('@'+self.repository.session.username,'username')
        user_name.setWordWrap(True)
        session_column.addWidget(user_name)
        layout.addWidget(session)
        self.logout_button = button('Cerrar demostración' if self.repository.is_demo else 'Cerrar sesión',
                                    self._request_logout, 'logout')
        layout.addWidget(self.logout_button)
        return side

    def set_theme(self,dark,persist=False):
        self.dark_theme=bool(dark)
        self.theme_switch.set_dark(self.dark_theme)
        self.setProperty('darkTheme',self.dark_theme)
        style=stylesheet(self.dark_theme)
        self.setStyleSheet(style)
        apply_application_theme(QApplication.instance(),self.dark_theme)
        self.catalog_view.viewport().update()
        self.dashboard.chart.update()
        if persist:QSettings('CantinaRRDemo','Interfaz').setValue('dark',self.dark_theme)

    def _rate_card(self):
        card = QFrame()
        card.setObjectName('ratePanel')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12,12,12,12)
        layout.setSpacing(4)
        layout.addWidget(label('TASA DEMO · Bs / USD' if self.repository.is_demo else 'TASA GUARDADA · Bs / USD','rateUnit'))
        self.rate_label = label('…','rateValue')
        layout.addWidget(self.rate_label)
        self.rate_hint = label('Referencia ficticia.' if self.repository.is_demo else 'Consultando fecha…','rateDate')
        self.rate_hint.setWordWrap(True)
        layout.addWidget(self.rate_hint)
        self.rate_update_button = button('Simular tasa',self.update_rate,'rateUpdate')
        self.rate_update_button.setToolTip('Simular una actualización de la tasa local, sin consultar internet.')
        layout.addWidget(self.rate_update_button)
        self.rate_edit_button = button('Registrar tasa',self.edit_rate,'rateEdit')
        layout.addWidget(self.rate_edit_button)
        card.setToolTip('Tasa ficticia para ventas. Puedes simular una actualización o registrar una tasa manual.')
        return card

    def update_rate(self):
        if not self.rate_update_button.isEnabled():return
        self.rate_update_button.setText('Consultando…')
        self.run_action('rate_online',dict(expected_rate=self.exchange_rate,expected_day=self.snapshot.rate_date),review_page=0)

    def edit_rate(self):
        if not self.rate_edit_button.isEnabled():return
        from .editors import RateDialog
        RateDialog(self).exec()

    def _sale_page(self):
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(22)
        catalog = QVBoxLayout()
        catalog.setSpacing(15)
        self.search = QLineEdit()
        self.search.setMinimumHeight(46)
        self.search.setPlaceholderText('Buscar producto por nombre…')
        self.search.setToolTip('Buscar producto · Ctrl+F')
        self.search.setAccessibleName('Buscar producto')
        self.search.textChanged.connect(self._schedule_filter)
        catalog.addWidget(self.search)
        categories_scroll = QScrollArea()
        categories_scroll.setWidgetResizable(True)
        categories_scroll.setFrameShape(QFrame.Shape.NoFrame)
        categories_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        categories_scroll.setFixedHeight(51)
        categories_scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background: transparent;}')
        categories_widget = QWidget()
        self.categories_layout = QHBoxLayout(categories_widget)
        self.categories_layout.setContentsMargins(0, 0, 0, 0)
        self.categories_layout.setSpacing(7)
        self.category_group = QButtonGroup(self)
        self.category_buttons = {}
        self._set_categories(('Todos',))
        categories_scroll.setWidget(categories_widget)
        catalog.addWidget(categories_scroll)
        catalog_head = QHBoxLayout()
        catalog_head.addWidget(label('Catálogo', 'section'))
        catalog_head.addStretch()
        self.catalog_count = label('Cargando…', 'muted')
        catalog_head.addWidget(self.catalog_count)
        catalog.addLayout(catalog_head)
        self.catalog_model = ProductModel(self)
        self.catalog_filter = CatalogFilter(self)
        self.catalog_filter.setSourceModel(self.catalog_model)
        self.catalog_view = CatalogView()
        self.catalog_view.setAccessibleName('Catálogo de productos')
        self.catalog_view.setModel(self.catalog_filter)
        self.catalog_view.setItemDelegate(ProductDelegate(self.catalog_view))
        self.catalog_view.setGridSize(QSize(220, 188))
        self.catalog_view.setMouseTracking(True)
        self.catalog_view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.catalog_view.clicked.connect(self.add_product)
        self.catalog_enter = QShortcut(QKeySequence('Return'), self.catalog_view)
        self.catalog_enter.setContext(Qt.ShortcutContext.WidgetShortcut)
        self.catalog_enter.activated.connect(lambda: self.add_product(self.catalog_view.currentIndex()))
        catalog.addWidget(self.catalog_view, 1)
        self.empty_catalog = label('No hay productos que coincidan. Prueba otra búsqueda.', 'muted')
        self.empty_catalog.setWordWrap(True)
        self.empty_catalog.hide()
        catalog.addWidget(self.empty_catalog)
        catalog.addWidget(label('Un clic agrega el producto. Ajusta las cantidades en el pedido.', 'muted'))
        layout.addLayout(catalog, 1)
        layout.addWidget(self._basket())
        self.filter_timer = QTimer(self)
        self.filter_timer.setSingleShot(True)
        self.filter_timer.setInterval(120)
        self.filter_timer.timeout.connect(self.apply_filter)
        return page

    def _basket(self):
        panel = QFrame()
        panel.setObjectName('panel')
        panel.setFixedWidth(370)
        footer = QVBoxLayout(panel)
        footer.setContentsMargins(18, 18, 18, 18)
        footer.setSpacing(8)
        # Mantener los totales y el botón de registro visibles en pantallas
        # bajas. Solo el contenido superior puede necesitar desplazamiento.
        scroll = QScrollArea()
        scroll.setObjectName('basketScroll')
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet('QScrollArea#basketScroll, QWidget#basketContent { background: transparent; border: none; }')
        content = QWidget()
        content.setObjectName('basketContent')
        scroll.setWidget(content)
        footer.addWidget(scroll, 1)
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 2, 0)
        column.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(label('Tu pedido', 'section'))
        top.addStretch()
        self.quantity_label = label('0 productos', 'muted')
        top.addWidget(self.quantity_label)
        self.clear_button = button('Vaciar', self.clear_cart, 'text')
        top.addWidget(self.clear_button)
        column.addLayout(top)
        self.receipt_label = label('', 'noticeText')
        self.receipt_label.setWordWrap(True)
        self.receipt_label.hide()
        column.addWidget(self.receipt_label)
        self.family_button = button('Seleccionar persona', self.choose_person, 'personSelect')
        self.family_button.setMinimumHeight(44)
        self.family_button.setAccessibleName('Seleccionar persona y cuenta familiar')
        column.addWidget(self.family_button)
        self.family_details = label('Asigna el pedido a un alumno o una cuenta.', 'muted')
        self.family_details.setWordWrap(True)
        column.addWidget(self.family_details)
        column.addWidget(rule())
        self.cart_stack = QStackedWidget()
        self.cart_stack.setMinimumHeight(140)
        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch()
        empty_title = label('Tu pedido empieza aquí', 'section')
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(empty_title)
        detail = label('Selecciona productos del catálogo\ny aparecerán en esta lista.', 'muted')
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(detail)
        empty_layout.addStretch()
        self.cart_stack.addWidget(empty)
        self.cart_model = CartModel(self.cart, self)
        self.cart_view = table(self.cart_model)
        self.cart_view.setAccessibleName('Líneas del pedido')
        self.cart_view.horizontalHeader().hide()
        self.cart_view.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.cart_view.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.cart_view.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.cart_view.horizontalHeader().setMinimumSectionSize(36)
        self.cart_view.setColumnWidth(1, 42)
        self.cart_view.setColumnWidth(2, 85)
        self.cart_view.verticalHeader().setDefaultSectionSize(66)
        self.cart_view.setObjectName('cartTable')
        self.cart_view.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.cart_view.setAlternatingRowColors(True)
        self.cart_stack.addWidget(self.cart_view)
        column.addWidget(self.cart_stack, 1)
        self.cart_actions = QWidget()
        actions = QVBoxLayout(self.cart_actions)
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(6)
        self.selected_line = label('', 'selectionHint')
        self.selected_line.setWordWrap(True)
        actions.addWidget(self.selected_line)
        quantities = QHBoxLayout()
        self.quantity_buttons = []
        for text, role, hint, action in (
            ('−', 'decrease', 'Disminuir cantidad', lambda: self.change_quantity(-1)),
            ('+', 'increase', 'Aumentar cantidad', lambda: self.change_quantity(1)),
            ('Quitar', 'remove', 'Quitar producto', lambda: self.change_quantity(remove=True)),
        ):
            item = button(text, action, role)
            item.setToolTip(hint)
            item.setMinimumHeight(38)
            item.setAccessibleName(hint)
            quantities.addWidget(item, 1 if role == 'remove' else 0)
            if role != 'remove':
                item.setFixedWidth(54)
            self.quantity_buttons.append(item)
        actions.addLayout(quantities)
        self.cart_view.selectionModel().currentRowChanged.connect(self._line_selected)
        column.addWidget(self.cart_actions)
        column = footer
        column.addWidget(rule())
        self.subtotal_label = self._amount_row(column, 'Subtotal')
        self.balance_label = self._amount_row(column, 'Saldo a favor a usar')
        total_row = QHBoxLayout()
        self.total_caption = label('Por cobrar', 'section')
        total_row.addWidget(self.total_caption)
        total_row.addStretch()
        self.total_label = label('$0.00', 'total')
        total_row.addWidget(self.total_label)
        column.addLayout(total_row)
        self.settlement_status = label('', 'settlementStatus')
        self.settlement_status.setWordWrap(True)
        self.settlement_status.hide()
        column.addWidget(self.settlement_status)
        self.bs_label = label('Bs 0,00 · tasa ficticia', 'muted')
        self.bs_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        column.addWidget(self.bs_label)
        controls = QGridLayout()
        controls.addWidget(label('Método', 'muted'), 0, 0)
        controls.addWidget(label('Fecha', 'muted'), 0, 1)
        self.method = SelectField()
        self.method.addItems((*PAYMENT_METHODS, 'Crédito'))
        self.method.setCurrentText('Crédito')
        self.method.setAccessibleName('Método de pago')
        self.day = DateField(QDate.currentDate())
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat('dd-MM-yyyy')
        self.day.setMaximumDate(QDate.currentDate())
        self.day.setAccessibleName('Fecha del pedido')
        controls.addWidget(self.method, 1, 0)
        controls.addWidget(self.day, 1, 1)
        column.addLayout(controls)
        self.checkout_button = button('Registrar pedido de prueba' if self.repository.is_demo else 'Registro de pedidos en preparación',
                                      self.checkout, 'primary')
        self.checkout_button.setMinimumHeight(49)
        self.checkout_button.setEnabled(False)
        self.method.currentTextChanged.connect(lambda _: self.refresh_cart())
        column.addWidget(self.checkout_button)
        hint = label('Solo demostración · no genera cobros reales' if self.repository.is_demo else
                     ('F8: registrar · revisa persona, método y total' if self.repository.is_operational else 'Consulta habilitada · sin registrar ventas'), 'muted')
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(hint)
        return panel

    def _amount_row(self, column, title):
        row = QHBoxLayout()
        row.addWidget(label(title, 'muted'))
        row.addStretch()
        amount = label('$0.00')
        row.addWidget(amount)
        column.addLayout(row)
        return amount

    def _table_page(self, title, headers):
        page = QFrame()
        page.setObjectName('panel')
        layout = QVBoxLayout(page)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.addWidget(label(title, 'section'))
        model = TableModel(headers, self)
        proxy = QSortFilterProxyModel(page)
        proxy.setSourceModel(model)
        proxy.setFilterKeyColumn(-1)
        proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        search = QLineEdit()
        search.setPlaceholderText('Buscar pedido, persona, familia o estado…')
        search.setClearButtonEnabled(True)
        search.setAccessibleName('Buscar en ' + title)
        search.textChanged.connect(proxy.setFilterFixedString)
        self.history_search = search
        layout.addWidget(search)
        self.history_results = QStackedWidget()
        self.history_results.addWidget(table(proxy))
        self.history_results.addWidget(empty_state('Sin pedidos para mostrar', 'Aquí aparecerán los pedidos registrados. Revisa la búsqueda si esperabas resultados.'))
        layout.addWidget(self.history_results, 1)
        return model, page

    def _history_state(self, *_):
        count = self.history_view.model().rowCount()
        self.history_results.setCurrentIndex(0 if count else 1)
        self.history_count.setText(f'{count} de {self.history_model.rowCount()} pedidos')
        self.detail_button.setEnabled(self.history_view.currentIndex().isValid())

    def _set_history(self, rows):
        self.history_model.replace((r[0], display_name(r[1]), r[2], display_date(r[3]), r[4], moneda(r[5]))
                                   for r in rows)

    def focus_search(self):
        field = {
            0: self.search,
            1: self.clients_manager.search,
            2: self.catalog_manager.search,
            3: self.history_search,
            4: self.payments_page.search,
        }.get(self.pages.currentIndex())
        if field and field.isVisible():
            field.setFocus()
            field.selectAll()

    def reload_data(self):
        if self.busy:
            return
        self.day.setMaximumDate(QDate.currentDate())
        self.header_date.setText(QDate.currentDate().toString('dd-MM-yyyy'))
        if self._load_ticket is not None:
            self.dispatcher.discard(self._load_ticket)
        self.refresh_button.setEnabled(False)
        self._data_fresh = False
        self.refresh_cart()
        self.status.setText('Actualizando datos… Puedes seguir navegando.')
        self._load_started = perf_counter()
        self._load_ticket = self.dispatcher.submit(self.repository.load, self._loaded)

    def _loaded(self, value, error):
        self._load_ticket = None
        self.refresh_button.setEnabled(True)
        if error:
            self.status.setText(error + (' Se conservan los datos anteriores.' if self.loaded else ''))
            return
        products, self.people = value.products, value.people
        self.snapshot = value
        self._data_fresh = True
        self.exchange_rate = value.exchange_rate
        self.history_rows = value.history
        self.catalog_model.replace(products)
        price_changes = []
        if not self.order_uncertain:
            self.cart_model.change(lambda: price_changes.append(self.cart.reconcile(products)))
        if any(price_changes):
            self._notice('Los precios del carrito se actualizaron. Revisa el total antes de registrar.', warning=True)
        self._set_categories(('Todos',) + ordered_categories(p.category for p in products))
        self.clients_manager.update_snapshot(value)
        self.catalog_manager.update_snapshot(value)
        self._set_history(value.history)
        self.payments_page.update_snapshot(value)
        self.dashboard.update_snapshot(value)
        self.reports_page.update_snapshot(value)
        # La interfaz muestra la tasa comercial a dos decimales; el Decimal
        # completo permanece en memoria y se usa para calcular los importes.
        rate_text=f'{self.exchange_rate:,.2f}' if self.exchange_rate else ''
        text='Bs '+rate_text if rate_text else 'Sin tasa'
        size=22
        available=max(150,self.rate_label.width())
        while size>16:
            font=QFont(FONT);font.setPixelSize(size);font.setWeight(QFont.Weight.Bold)
            if QFontMetrics(font).horizontalAdvance(text)<=available:break
            size-=1
        self.rate_label.setStyleSheet(f'font-size: {size}px;')
        self.rate_label.setText(text)
        self.rate_label.setToolTip('Tasa aplicada: '+text)
        self.rate_hint.setText('Referencia ficticia.\nNo es la tasa BCV.' if self.repository.is_demo else
                               ('Fecha: ' + display_date(value.rate_date) if self.exchange_rate else 'No se calcularán importes en Bs.'))
        if self.person and not self.order_uncertain:
            self.person = next((p for p in self.people if p.id == self.person.id), None)
            if self.person:
                self.select_person(self.person)
            else:
                self.family_button.setText('Seleccionar persona')
                self.family_details.setText('La persona seleccionada ya no está disponible.')
        self.loaded = True
        self.timings['load_ms'] = round((perf_counter() - self._load_started) * 1000, 2)
        self.apply_filter()
        self.refresh_cart()
        self.status.setText(('Listo para explorar' if self.repository.is_demo else 'Datos actualizados a las ' + datetime.now().strftime('%H:%M:%S'))
                            + ' · Ctrl+K: elegir persona · Ctrl+F: buscar')

    def _set_categories(self, categories):
        if tuple(self.category_buttons) == tuple(categories):
            return
        while self.categories_layout.count():
            item = self.categories_layout.takeAt(0)
            if item.widget():
                self.category_group.removeButton(item.widget())
                item.widget().deleteLater()
        self.category_buttons = {}
        if self.category not in categories:
            self.category = 'Todos'
        for category in categories:
            item = button(category, lambda checked=False, value=category: self.set_category(value), 'category')
            item.setCheckable(True)
            item.setChecked(category == self.category)
            self.category_group.addButton(item)
            self.category_buttons[category] = item
            self.categories_layout.addWidget(item)
        self.categories_layout.addStretch()

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        self.navigation[index].setChecked(True)
        self.nav_scroll.ensureWidgetVisible(self.navigation[index], 0, 3)
        self.heading.setText(('Nueva venta', 'Familias', 'Catálogo', 'Actividad', 'Cobros y saldos', 'Dashboard', 'Reportes')[index])
        self.subtitle.setText(('Selecciona productos y asigna el pedido a una persona.',
                               'Cada persona, conectada a su cuenta familiar.',
                               'Precios, categorías y disponibilidad de los productos.',
                               'Pedidos de prueba de esta sesión.' if self.repository.is_demo else 'Últimos pedidos y su estado.',
                               'Abonos, pagos completos y anticipos por cuenta familiar.',
                               'Ventas y caja por día; deuda y anticipos actuales.',
                               'Filtros por período y familia, con exportación a CSV.')[index])
        if index == 3:
            history = self.repository.history() if self.repository.is_demo else self.history_rows
            self._set_history(history)

    def set_category(self, category):
        self.category = category
        self.category_buttons[category].setChecked(True)
        self.apply_filter()

    def open_order(self):
        current=self.history_view.model().mapToSource(self.history_view.currentIndex())
        history=self.repository.history() if self.repository.is_demo else self.history_rows
        if not current.isValid() or current.row()>=len(history):
            self.status.setText('Selecciona un pedido para ver su detalle.');return
        reference=history[current.row()][0]
        identifier=reference if self.repository.is_demo else int(reference.lstrip('#'))
        from .operations import OrderDialog
        OrderDialog(self,identifier).exec()

    def _schedule_filter(self, _text):
        self.filter_timer.start()

    def apply_filter(self):
        start = perf_counter()
        self.catalog_filter.apply(self.search.text(), self.category)
        count = self.catalog_filter.rowCount()
        self.catalog_count.setText(f'{count} productos')
        self.empty_catalog.setVisible(self.loaded and count == 0)
        self.timings['last_filter_ms'] = round((perf_counter() - start) * 1000, 2)

    def add_product(self, index):
        if self.busy or self.order_uncertain:
            return
        product = index.data(PRODUCT_ROLE)
        if product:
            self.receipt_label.hide()
            start = perf_counter()
            try:
                self.cart_model.change(lambda: self.cart.add(product))
            except ValueError as error:
                self.status.setText(str(error))
                return
            self.refresh_cart()
            row = next(i for i, line in enumerate(self.cart.lines) if line.product.id == product.id)
            self.cart_view.selectRow(row)
            self.cart_view.scrollTo(self.cart_model.index(row, 0))
            self.timings['last_add_ms'] = round((perf_counter() - start) * 1000, 2)

    def refresh_cart(self):
        total, used, due = self.cart.preview(self.person.balance if self.person else 0)
        covered = bool(self.person and total > 0 and due == 0)
        credit = self.method.currentText() == 'Crédito'
        quantity = self.cart.quantity
        self.quantity_label.setText(f'{quantity} producto' if quantity == 1 else f'{quantity} productos')
        self.subtotal_label.setText(moneda(total))
        self.balance_label.setText('− ' + moneda(used))
        self.total_label.setText(moneda(due))
        self.total_caption.setText('Total del pedido' if not self.person else
                                   'Por cobrar' if covered or not credit or not total else 'Pendiente a crédito')
        self.settlement_status.setText('El saldo a favor cubre el pedido. No requiere cobro adicional.' if covered else
                                       'El resto quedará como deuda familiar.' if total and self.person and credit and used else '')
        self.settlement_status.setVisible(bool(self.settlement_status.text()))
        if self.settlement_status.property('covered') != covered:
            self.settlement_status.setProperty('covered', covered)
            self.settlement_status.style().unpolish(self.settlement_status)
            self.settlement_status.style().polish(self.settlement_status)
        has_person = bool(self.person)
        if self.family_button.property('selectedPerson') != has_person:
            self.family_button.setProperty('selectedPerson', has_person)
            self.family_button.style().unpolish(self.family_button)
            self.family_button.style().polish(self.family_button)
        self.bs_label.setText(f'Bs {importe(due * self.exchange_rate):,.2f}' + (' · tasa ficticia' if self.repository.is_demo else '')
                             if self.exchange_rate else 'Bs — · sin tasa guardada')
        self.cart_stack.setCurrentIndex(1 if self.cart.lines else 0)
        self.cart_actions.setVisible(bool(self.cart.lines))
        self._line_selected()
        available = {p.id for p in self.catalog_model.products}
        missing = any(line.product.id not in available for line in self.cart.lines)
        can_register = (bool(self.cart.lines and self.person) and not self.busy and not self.order_uncertain
                        and self.repository.supports_order_writes and self._data_fresh and not missing
                        and self.exchange_rate is not None)
        self.checkout_button.setEnabled(can_register)
        self.checkout_button.setToolTip('Quita del carrito los productos que ya no están disponibles.' if missing else '')
        if not self.busy:
            text = 'Registro de pedidos en preparación'
            if self.repository.is_demo or self.repository.is_operational:
                text = ('Registrar con saldo' if covered else
                        'Registrar a crédito · ' + moneda(due) if credit else 'Registrar y cobrar · ' + moneda(due))
            self.checkout_button.setText('Verifica el pedido pendiente' if self.order_uncertain else text)
        self.clear_button.setEnabled(bool(self.cart.lines) and not self.busy and not self.order_uncertain)
        self.logout_button.setEnabled(not self.busy and not self.order_uncertain)
        self.rate_edit_button.setEnabled((self.repository.is_demo or self.repository.is_operational) and
                                        self.repository.session.role=='admin' and self._data_fresh and not self.busy and not self.order_uncertain)
        self.rate_update_button.setEnabled((self.repository.is_demo or self.repository.is_operational) and
                                          self._data_fresh and not self.busy and not self.order_uncertain)
        if not self.busy:self.rate_update_button.setText('Simular tasa')
        for name in ('clients_manager','catalog_manager'):
            if hasattr(self,name):getattr(self,name).refresh_state()
        if hasattr(self, 'payments_page'):
            self.payments_page.refresh_state()

    def change_quantity(self, delta=0, remove=False):
        if self.busy or self.order_uncertain:
            return
        row = self.cart_view.currentIndex().row()
        if not 0 <= row < len(self.cart.lines):
            return
        line = self.cart.lines[row]
        quantity = 0 if remove else line.quantity + delta
        try:
            self.cart_model.change(lambda: self.cart.set_quantity(line.product, quantity))
        except ValueError as error:
            self.status.setText(str(error))
        self.refresh_cart()
        if self.cart.lines:
            self.cart_view.selectRow(min(row, len(self.cart.lines) - 1))

    def _line_selected(self, current=None, previous=None):
        row = self.cart_view.currentIndex().row()
        lines = self.cart.lines
        line = lines[row] if 0 <= row < len(lines) else None
        self.selected_line.setText(('Cantidad de «' + line.product.name + '»') if line
                                   else 'Selecciona un producto del pedido para ajustar la cantidad.')
        enabled = line is not None and not self.busy and not self.order_uncertain
        for control in self.quantity_buttons:
            control.setEnabled(enabled)

    def clear_cart(self):
        if self.cart.lines and not self.busy and not self.order_uncertain:
            answer = QMessageBox.question(self, 'Vaciar pedido', '¿Quieres quitar los productos de este pedido?',
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer == QMessageBox.StandardButton.Yes:
                self.cart_model.change(self.cart.clear)
                self.refresh_cart()

    def choose_person(self):
        if not self.loaded or self.busy or self.order_uncertain:
            return
        dialog = FamilyDialog(self.people, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.select_person(dialog.person)

    def select_person(self, person):
        if self.person and self.person.id != person.id:
            self.receipt_label.hide()
        self.person = person
        self.family_button.setText(display_name(person.name) + ' · Cambiar')
        balance_title = 'Saldo familiar de muestra' if self.repository.is_demo else 'Saldo familiar disponible'
        self.family_details.setText(f'{person.account_name} · {person.group}\n{balance_title}: {moneda(person.balance)}')
        self.refresh_cart()

    def _choose_from_table(self, index):
        source = self.family_table.model().mapToSource(index)
        if source.isValid() and not self.busy and not self.order_uncertain:
            self.select_person(self.people[source.row()])
            self.navigate(0)

    def checkout(self):
        if self.pages.currentIndex() != 0 or not self.checkout_button.isEnabled():
            return
        request = OrderRequest(self.person, self.cart.lines, self.exchange_rate,
                               self.method.currentText(), self.day.date().toString('yyyy-MM-dd'))
        self.busy = True
        self.refresh_cart()
        self.checkout_button.setText('Registrando…')
        self.family_button.setEnabled(False)
        self.method.setEnabled(False)
        self.day.setEnabled(False)
        self.dispatcher.submit(lambda: self.repository.submit_order(request), self._saved)

    def _request_logout(self):
        if self.busy or self.order_uncertain:
            return
        if self.cart.lines:
            answer = QMessageBox.question(self, 'Cerrar sesión', 'El pedido que estás preparando no se guardará. ¿Quieres cerrar sesión?',
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.logoutRequested.emit()

    def _saved(self, row, error):
        self.busy = False
        if error or not isinstance(row, OrderOutcome):
            row = OrderOutcome(OrderStatus.REJECTED if self.repository.is_demo else OrderStatus.UNCERTAIN,
                               error or 'No se recibió la confirmación del pedido.')
        if row.status == OrderStatus.CONFIRMED:
            remaining = max(self.cart.total - row.used_balance, Decimal('0'))
            new_debt = self.method.currentText() == 'Crédito' and remaining > 0
            self.cart_model.change(self.cart.clear)
            self._notice(f'Pedido {row.reference} registrado.' +
                         (f' Saldo utilizado: {moneda(row.used_balance)}.' if row.used_balance else '') +
                         (f' Deuda añadida: {moneda(remaining)}.' if new_debt else '') +
                         (' Solo demostración.' if self.repository.is_demo else ''))
            if self.repository.is_demo:
                self._set_history(self.repository.history())
        elif row.status == OrderStatus.UNCERTAIN:
            self.order_uncertain = True
            self.resolve_button.setText('Hay un pedido sin confirmar · Revisar resultado')
            self.resolve_button.show()
            self._notice(row.message + ' No se repetirá automáticamente.', warning=True)
            self.navigate(3)
        else:
            self._notice(row.message, warning=True)
            self.status.setText(row.message)
        for control in (self.family_button, self.method, self.day):
            control.setEnabled(not self.order_uncertain)
        self.refresh_cart()
        if row.status == OrderStatus.CONFIRMED or not self.repository.is_demo:
            self.reload_data()

    def _notice(self, message, warning=False):
        self.receipt_label.setText(message)
        set_notice(self.receipt_label,warning)
        self.receipt_label.show()

    def resolve_uncertain(self):
        if not self.order_uncertain or self.busy:
            return
        if self._other_pending:
            name,data,page = self._other_pending
            self.navigate(page)
            answer=QMessageBox.question(self,'Revisar operación pendiente',
                                       'Actualiza y revisa los registros antes de repetir el cambio.\n'
                                       '¿Ya comprobaste el resultado? Esta respuesta no vuelve a enviar la operación.',
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                       QMessageBox.StandardButton.No)
            if answer==QMessageBox.StandardButton.Yes:
                self._other_pending=None;self.order_uncertain=False;self.resolve_button.hide();self.reload_data()
            return
        if self._uncertain_payment:
            self.navigate(4)
            self.payments_page.resolve_pending()
            return
        dialog = QMessageBox(self)
        dialog.setWindowTitle('Verificar resultado del pedido')
        dialog.setText('Revisa la actividad y confirma si este pedido ya aparece registrado.')
        dialog.setInformativeText('Persona: ' + self.person.name + '\nTotal del pedido: ' + moneda(self.cart.total)
                                  + '\nNo se enviará ninguna operación al resolver esta pregunta.')
        registered = dialog.addButton('Ya está registrado', QMessageBox.ButtonRole.AcceptRole)
        missing = dialog.addButton('Verifiqué que no está registrado', QMessageBox.ButtonRole.ActionRole)
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        if dialog.clickedButton() not in (registered, missing):
            return
        self._resolve_pending(dialog.clickedButton() == registered)

    def _resolve_pending(self, registered):
        self.order_uncertain = False
        self.resolve_button.hide()
        if registered:
            self.cart_model.change(self.cart.clear)
        self._notice('Resultado revisado por el operador. No se volvió a registrar automáticamente.', warning=True)
        for control in (self.family_button, self.method, self.day):
            control.setEnabled(True)
        self.navigate(0)
        self.reload_data()

    def run_action(self,name,data,callback=None,review_page=0):
        if self.busy or self.order_uncertain or not self._data_fresh or not (self.repository.is_demo or self.repository.is_operational):
            return False
        self.busy=True
        self.refresh_cart()
        self.dispatcher.submit(lambda:self.repository.action(name,data),
                               lambda outcome,error:self._action_saved(name,data,callback,review_page,outcome,error))
        return True

    def _action_saved(self,name,data,callback,page,outcome,error):
        self.busy=False
        if not isinstance(outcome,ActionOutcome):
            outcome=ActionOutcome(OrderStatus.REJECTED if self.repository.is_demo else OrderStatus.UNCERTAIN,
                                  'No se pudo confirmar la operación. Revisa los registros antes de repetirla.')
        self.action_notice.setText(outcome.message)
        set_notice(self.action_notice,outcome.status!=OrderStatus.CONFIRMED)
        self.action_notice.show()
        if outcome.status==OrderStatus.UNCERTAIN:
            self.order_uncertain=True
            self._other_pending=(name,data,page)
            self.resolve_button.setText('Hay un cambio sin confirmar · Revisar resultado')
            self.resolve_button.show()
            self.navigate(page)
            if page==6:
                self.reports_page.kind.setCurrentText('Movimientos')
                index=self.reports_page.family.findData(data.get('id'))
                self.reports_page.family.setCurrentIndex(max(0,index))
                self.reports_page.load()
        self.refresh_cart()
        if callback:callback(outcome)
        self.reload_data()

    def closeEvent(self, event):
        if self.busy or self.order_uncertain:
            self.status.setText('Espera a que termine el registro y resuelve cualquier confirmación pendiente antes de cerrar.')
            event.ignore()
            return
        self.dispatcher.close()
        self.reports_page.dispatcher.close()
        super().closeEvent(event)
