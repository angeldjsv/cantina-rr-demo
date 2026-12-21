"""Modelos y dibujo de datos: sin un árbol de widgets por cada producto."""
from PySide6.QtCore import QAbstractListModel, QAbstractTableModel, QModelIndex, QRectF, QSize, Qt, QSortFilterProxyModel
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QStyledItemDelegate, QStyle

from .domain import moneda
from .theme import FONT, colors, category_palette

PRODUCT_ROLE = Qt.ItemDataRole.UserRole + 1


class ProductModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.products = ()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.products)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.products):
            return None
        product = self.products[index.row()]
        if role == PRODUCT_ROLE:
            return product
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return f'{product.name} · {moneda(product.price)}'

    def replace(self, products):
        self.beginResetModel()
        self.products = tuple(products)
        self.endResetModel()


class CatalogFilter(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.text = ''
        self.category = 'Todos'

    def apply(self, text, category):
        self.beginFilterChange()
        self.text = text.casefold().strip()
        self.category = category
        self.endFilterChange()

    def filterAcceptsRow(self, row, parent):
        product = self.sourceModel().data(self.sourceModel().index(row, 0), PRODUCT_ROLE)
        return (self.category == 'Todos' or product.category == self.category) and all(
            word in (product.name + ' ' + product.category).casefold() for word in self.text.split())


class ProductDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().gridSize()

    def paint(self, painter, option, index):
        product = index.data(PRODUCT_ROLE)
        if product is None:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(option.rect).adjusted(5, 5, -5, -5)
        palette = colors(self.parent())
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.setBrush(QColor(palette['selection'] if selected else palette['hover'] if hovered else palette['surface']))
        painter.setPen(QPen(QColor(palette['selection_border'] if selected or hovered else palette['border']), 1.3))
        painter.drawRoundedRect(box, 13, 13)
        badge_bg, badge_text = category_palette(product.category, palette['dark'])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(badge_bg))
        badge = QRectF(box.left() + 13, box.top() + 12, box.width()-26, 25)
        painter.drawRoundedRect(badge, 6, 6)
        painter.setPen(QColor(badge_text))
        painter.setFont(QFont(FONT, 9, QFont.Weight.DemiBold))
        painter.drawText(badge.adjusted(9,0,-9,0),
                         Qt.AlignmentFlag.AlignVCenter, product.category)
        painter.setPen(QColor(palette['text']))
        painter.setFont(QFont(FONT, 12, QFont.Weight.DemiBold))
        painter.drawText(QRectF(box.left() + 15, box.top() + 47, box.width() - 30, 65),
                         Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignTop, product.name)
        painter.setFont(QFont(FONT, 17, QFont.Weight.Bold))
        painter.drawText(QRectF(box.left() + 15, box.bottom() - 38, box.width() - 62, 25),
                         Qt.AlignmentFlag.AlignVCenter, moneda(product.price))
        plus = QRectF(box.right() - 44, box.bottom() - 43, 29, 29)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette['soft']))
        painter.drawRoundedRect(plus, 8, 8)
        painter.setPen(QPen(QColor(palette['accent']), 1.6))
        cx, cy = plus.center().x(), plus.center().y()
        painter.drawLine(int(cx - 5), int(cy), int(cx + 5), int(cy))
        painter.drawLine(int(cx), int(cy - 5), int(cx), int(cy + 5))
        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setPen(QPen(QColor(palette['accent']), 2, Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(box.adjusted(3, 3, -3, -3), 10, 10)
        painter.restore()


class CartModel(QAbstractTableModel):
    def __init__(self, cart, parent=None):
        super().__init__(parent)
        self.cart = cart

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.cart.lines)

    def columnCount(self, parent=QModelIndex()):
        return 3

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.cart.lines):
            return None
        line = self.cart.lines[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return (f'{line.product.name}\n{moneda(line.product.price)} c/u', str(line.quantity), moneda(line.total))[index.column()]
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int((Qt.AlignmentFlag.AlignLeft if index.column() == 0 else Qt.AlignmentFlag.AlignCenter) |
                       Qt.AlignmentFlag.AlignVCenter)

    def change(self, action):
        self.beginResetModel()
        try:
            action()
        finally:
            self.endResetModel()


class TableModel(QAbstractTableModel):
    def __init__(self, headers, parent=None):
        super().__init__(parent)
        self.headers = headers
        self.rows = ()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return str(self.rows[index.row()][index.column()])
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return self.alignment(index.column())

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.headers):
            if role == Qt.ItemDataRole.DisplayRole:
                return self.headers[section]
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return self.alignment(section)

    def alignment(self, column):
        name = self.headers[column]
        if 'USD' in name:
            horizontal = Qt.AlignmentFlag.AlignRight
        elif name in ('Fecha', 'Estado', 'Referencia', 'Ref.', 'Pedido', 'Cantidad'):
            horizontal = Qt.AlignmentFlag.AlignHCenter
        else:
            horizontal = Qt.AlignmentFlag.AlignLeft
        return int(horizontal | Qt.AlignmentFlag.AlignVCenter)

    def replace(self, rows):
        self.beginResetModel()
        self.rows = tuple(rows)
        self.endResetModel()
