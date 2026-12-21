"""Tokens, estilos e identidad visual de Cantina R.R."""
from pathlib import Path
import os
import sys

from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap, QPalette, QPen
from PySide6.QtCore import QPointF, Qt, QRectF, QSize, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QPushButton

INK = '#17263A'
MUTED = '#748095'
ACCENT = '#0D8B78'
BG = '#F4F6F9'
FONT = 'Segoe UI'
ASSETS = Path(__file__).resolve().parent / 'assets'


def _asset_path(filename):
    """Busca un recurso tanto en código fuente como en una aplicación congelada.

    El ejecutable de Windows puede vivir en otra carpeta que el módulo Python.
    Nunca devolvemos una ruta inexistente como si fuera un logo válido: las
    funciones de abajo dibujan una identidad de respaldo para evitar cuadros
    vacíos en la interfaz.
    """
    roots = [ASSETS]
    frozen_root = getattr(sys, '_MEIPASS', None)
    if frozen_root:
        roots.append(Path(frozen_root) / 'assets')
    roots.append(Path(sys.executable).resolve().parent / 'assets')
    for root in roots:
        candidate = root / filename
        if candidate.is_file():
            return candidate
    return None


def colors(widget=None):
    value = widget.window().property('darkTheme') if widget else False
    dark = bool(value) if value is not None else widget.palette().color(QPalette.ColorRole.Window).lightness()<128
    return dict(dark=dark, surface='#1B2B40' if dark else '#FFFFFF',
                text='#EDF4FC' if dark else '#142236', muted='#B9C9DC' if dark else '#405269',
                border='#41556D' if dark else '#CBD6E2',
                soft='#224739' if dark else '#E0F3EC',
                accent='#6AE1BD' if dark else '#08755E',
                hover='#233449' if dark else '#F4F7FA',
                selection='#263A50' if dark else '#EEF3F8',
                selection_border='#6D92B4' if dark else '#738FAA')


def category_palette(category, dark=False):
    """Un color semántico por categoría, no por producto ni por repositorio."""
    groups = {
        'combos': ('#EEE8F8', '#594581', '#382E52', '#E4D7FA'),
        'comidas': ('#FAEEDC', '#81541D', '#47371F', '#F6D6A6'),
        'bebidas': ('#E4EEF8', '#315D80', '#253F57', '#CBE2F9'),
        'meriendas': ('#F5E7ED', '#814C65', '#472E40', '#F2CDDF'),
    }
    values = groups.get(category.strip().casefold(),
                        ('#E9EDF2', '#405269', '#34465B', '#D6E4F2'))
    return values[2:] if dark else values[:2]


def stylesheet(dark=False):
    style = STYLE
    if dark:
        substitutions = {'#F4F6F9':'#101D2D','#17263A':'#EDF4FC','#748095':'#B9C9DC','#53657A':'#B9C9DC','#405269':'#B9C9DC',
                         '#8190A6':'#A9BED3','#E2E7EE':'#41556D','#E0E5EC':'#41556D','#CBD6E2':'#41556D',
                         '#DDE4EB':'#41556D','#EDF0F4':'#32465E','#E9EDF2':'#26394F',
                         '#F7F9FB':'#22374F','#EAF5F0':'#244E43','#F1F6F5':'#294237',
                         '#E1F1EB':'#244E43','#E7F5EF':'#244E43','#F0F8F6':'#203F38',
                         '#D7EBE5':'#3A695B','#147454':'#75DCB6','#DEF0E9':'#244E43',
                         '#CFEDE4':'#345B52','#DAE7E3':'#304B45','#718D84':'#BDD0C7',
                         '#E2F3EC':'#244E43','#116F5B':'#8EE6C8','#FFF3DC':'#4B3B22',
                         '#8C6425':'#FFD08A','#A14036':'#FFB4AA','#926016':'#FFD08A'}
        for old,new in substitutions.items():
            style = style.replace(old,new)
        style = style.replace('background: white','background: #1B2B40')
        style += '''
QFrame#loginForm { background: #101D2D; }
QFrame#emptyState, QFrame#detailStrip { background: #192A3F; border-color: #41556D; }
QLabel#salesLegend { background: #223C56; color: #C4E0FC; }
QLabel#cashLegend { background: #20443C; color: #CAEEE2; }
QLabel#reportTotals { background: #223B51; border-color: #41556D; }
QTableView#dataTable { alternate-background-color: #192A3F; }
QTableView#cartTable { background: #162438; alternate-background-color: #192A3F; border-color: #41556D; }
QTableView#cartTable::item { border-bottom-color: #304459; }
QTableView#cartTable::item:selected { background: #304962; color: #F2F7FC; }
QPushButton#decrease:enabled, QPushButton#increase:enabled { background: #20394A; color: #E0EDF6; border-color: #4A647C; }
QPushButton#decrease:hover:enabled, QPushButton#increase:hover:enabled { background: #304962; }
QPushButton#remove:enabled { background: #372932; color: #FFC1B8; border-color: #6B474D; }
QPushButton#remove:hover:enabled { background: #50323B; }
QPushButton#personSelect:enabled { background: #22354A; color: #F1F6FC; border-color: #637C96; }
QPushButton#personSelect[selectedPerson="true"]:enabled { background: #2C4259; border-color: #829DB8; }
QPushButton#personSelect:hover:enabled { background: #344D65; border-color: #B1C9DE; }
QPushButton#personSelect:focus:enabled { border: 2px solid #91B3D5; }
QLabel#settlementStatus { color: #D1E4F5; background: #283D52; border-color: #415B74; }
QLabel#settlementStatus[covered="true"] { color: #B6E9D1; background: #214439; border-color: #40705D; }
QPushButton#increase:enabled { background: #24463F; color: #CBF2E0; border-color: #527E71; }
QPushButton#increase:hover:enabled { background: #315D50; }
QMenu { background: #1B2B40; color: #EDF4FC; border: 1px solid #41556D; }
QMenu::item:selected { background: #304962; color: #F2F7FC; }
QMenu::item:disabled { color: #899BAD; }
'''
    return style


def apply_application_theme(app,dark):
    previous=app.property('cantinaDarkTheme')
    if previous is not None and bool(previous)==bool(dark):return
    app.setProperty('cantinaDarkTheme',bool(dark))
    palette=QPalette()
    surface='#1B2B40' if dark else '#FFFFFF'
    text='#EDF4FC' if dark else '#17263A'
    for role,value in ((QPalette.ColorRole.Window,'#101D2D' if dark else '#F4F6F9'),
                       (QPalette.ColorRole.Base,surface),(QPalette.ColorRole.Button,surface),
                       (QPalette.ColorRole.WindowText,text),(QPalette.ColorRole.Text,text),
                       (QPalette.ColorRole.ButtonText,text),(QPalette.ColorRole.Highlight,'#244E43' if dark else '#DEF0E9'),
                       (QPalette.ColorRole.HighlightedText,text),(QPalette.ColorRole.PlaceholderText,'#A9BED3' if dark else '#64748B')):
        palette.setColor(role,QColor(value))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(dark))


def set_notice(widget,warning=False):
    widget.setProperty('noticeTone','warning' if warning else 'success')
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def prepare_fonts(app):
    # El plugin offscreen de Windows puede arrancar sin enumerar las fuentes
    # del sistema. Se registran desde su ubicación original, sin redistribuirlas.
    if os.name == 'nt':
        folder = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
        for name in ('segoeui.ttf', 'segoeuib.ttf', 'seguisb.ttf'):
            path = folder / name
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
    app.setFont(QFont(FONT, 10))


def logo_pixmap(filename, size):
    """Carga un logo del paquete y lo escala sin deformarlo."""
    path = _asset_path(filename)
    pixmap = QPixmap(str(path)) if path else QPixmap()
    if pixmap.isNull():
        return QPixmap()
    return pixmap.scaled(QSize(size, size), Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)


def _fallback_pixmap(size, kind):
    """Identidad legible aun si el empaquetado no llevó los archivos de imagen."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == 'cantina':
        painter.setBrush(QColor('#FFFFFF'))
        painter.setPen(QColor('#D7E4EA'))
        painter.drawRoundedRect(QRectF(2, 2, size - 4, size - 4), 18, 18)
        painter.setPen(QColor('#7C321F'))
        painter.setFont(QFont(FONT, max(8, size // 10), QFont.Weight.Bold))
        painter.drawText(pixmap.rect().adjusted(4, 5, -4, -5),
                         Qt.AlignmentFlag.AlignCenter, 'CANTINA\nESCOLAR R.R.')
    else:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(ACCENT))
        painter.drawRoundedRect(QRectF(1, 1, size - 2, size - 2), 18, 18)
        painter.setPen(QColor('white'))
        painter.setFont(QFont(FONT, max(10, size // 4), QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, 'R.R.')
    painter.end()
    return pixmap


def brand_pixmap(size=64):
    pixmap = _brand_asset('sistemacantinarr', size)
    return pixmap if not pixmap.isNull() else _fallback_pixmap(size, 'brand')


def cantina_pixmap(size=160):
    pixmap = _brand_asset('cantina-escolar-rr', size)
    return pixmap if not pixmap.isNull() else _fallback_pixmap(size, 'cantina')


def _brand_asset(name, size):
    # Ambos archivos vienen de la misma imagen. WebP permite conservar el arte
    # si el PNG se daña y la instalación dispone del plugin de Qt.
    for extension in ('png', 'webp'):
        pixmap = logo_pixmap(f'{name}.{extension}', size)
        if not pixmap.isNull():
            return pixmap
    return QPixmap()


def mark():
    return QIcon(brand_pixmap(64))


def nav_icon(kind):
    # Dibujamos en alta resolución y dejamos que QIcon reduzca el resultado.
    # A 22 px los trazos enteros del icono de Dashboard se veían dentados en
    # algunas escalas de Windows (especialmente con la pantalla al 125%).
    base = 22
    scale = 4
    pixmap = QPixmap(base * scale, base * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.scale(scale, scale)
    pen = QPen(QColor('#D7E7E3'), 1.45)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if kind == 0:
        painter.drawRoundedRect(QRectF(4, 7, 14, 12), 2, 2)
        painter.drawArc(QRectF(7, 2, 8, 10), 0, 180 * 16)
    elif kind == 1:
        painter.drawEllipse(QRectF(7, 3, 8, 8))
        painter.drawArc(QRectF(4, 12, 14, 12), 0, 180 * 16)
    elif kind == 2:
        for x in (4, 12):
            for y in (4, 12):
                painter.drawRoundedRect(QRectF(x, y, 6, 6), 1, 1)
    elif kind == 4:
        painter.drawRoundedRect(QRectF(3, 5, 17, 13), 2, 2)
        painter.drawLine(4, 9, 19, 9)
        painter.drawLine(13, 13, 17, 13)
    elif kind == 5:
        # Dashboard: ejes y tres barras con alturas claramente distintas.
        painter.drawLine(QPointF(3.5, 19), QPointF(20, 19))
        painter.setBrush(QColor('#D7E7E3'))
        painter.drawRoundedRect(QRectF(5, 11, 3.2, 8), 1, 1)
        painter.drawRoundedRect(QRectF(10, 7, 3.2, 12), 1, 1)
        painter.drawRoundedRect(QRectF(15, 4, 3.2, 15), 1, 1)
    elif kind == 6:
        painter.drawRoundedRect(QRectF(5,2,13,18),2,2)
        for y in (7,11,15):painter.drawLine(8,y,15,y)
    else:
        for y in (5, 11, 17):
            painter.drawLine(5, y, 17, y)
        painter.drawLine(3, 5, 3, 5)
    painter.end()
    return QIcon(pixmap)


def theme_icon(dark):
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)
    pen = QPen(QColor('#D8EFE9'))
    pen.setWidthF(1.25)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    if dark:
        from PySide6.QtGui import QPainterPath
        moon = QPainterPath(QPointF(7, 2.5))
        moon.cubicTo(2.5, 3.2, 1, 8.4, 4, 11.7)
        moon.cubicTo(7, 15, 12.4, 13.7, 13.6, 9)
        moon.cubicTo(9.3, 11, 5.2, 6.7, 7, 2.5)
        painter.drawPath(moon)
    else:
        painter.drawEllipse(QPointF(8, 8), 3.1, 3.1)
        for x, y in ((0, 1), (0, -1), (1, 0), (-1, 0), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)):
            painter.drawLine(QPointF(8 + x * 5.2, 8 + y * 5.2), QPointF(8 + x * 7, 8 + y * 7))
    painter.end()
    return QIcon(pixmap)


class ThemeSwitch(QFrame):
    changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('themeSwitch')
        self.setAccessibleName('Tema de apariencia')
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        self.group = QButtonGroup(self)
        for index, name in enumerate(('Claro', 'Oscuro')):
            option = QPushButton(name)
            option.setObjectName('themeOption')
            option.setAccessibleName(f'Tema {name.lower()}')
            option.setIcon(theme_icon(bool(index)))
            option.setIconSize(QSize(16, 16))
            option.setCursor(Qt.CursorShape.PointingHandCursor)
            option.setAutoDefault(False)
            option.setCheckable(True)
            option.setMinimumHeight(30)
            self.group.addButton(option, index)
            row.addWidget(option, 1)
        self.group.idClicked.connect(lambda index: self.changed.emit(bool(index)))

    def set_dark(self, dark):
        self.group.button(int(dark)).setChecked(True)


STYLE = '''
QWidget { font-family: "Segoe UI"; font-size: 15px; color: #17263A; }
QMainWindow, QDialog { background: #F4F6F9; }
QFrame#sidebar { background: #132630; border: none; }
QFrame#sidebar QLabel { color: #B7C2D1; background: transparent; }
QFrame#brandArea { background: transparent; border: none; }
QFrame#sidebar QLabel#sidebarBrandTitle { color: #F4F8F6; font-size: 16px; font-weight: 700; }
QFrame#sidebar QLabel#sidebarBrandCaption { color: #A8C6C4; font-size: 12px; }
QFrame#ratePanel { background: #20364A; border: 1px solid #345267; border-radius: 12px; }
QFrame#sidebar QLabel#rateValue { color: white; font-size: 22px; font-weight: 700; }
QFrame#sidebar QLabel#rateUnit { color: #9EDACD; font-size: 10px; font-weight: 600; }
QFrame#sidebar QLabel#rateDate { color: #C4D2DF; font-size: 11px; }
QLabel#overline { color: #8190A6; font-size: 10px; font-weight: 700; }
QLabel#title { font-size: 27px; font-weight: 700; color: #17263A; }
QLabel#subtitle, QLabel#muted { color: #748095; }
QLabel#section { font-size: 19px; font-weight: 700; }
QLabel#demo { background: #FFF3DC; color: #8C6425; border-radius: 8px; padding: 7px 12px; font-size: 11px; font-weight: 600; }
QLabel#real { background: #E2F3EC; color: #116F5B; border-radius: 8px; padding: 7px 12px; font-size: 11px; font-weight: 600; }
QLabel#errorText { color: #A14036; }
QLabel#total { font-size: 30px; font-weight: 700; color: #17263A; }
QFrame#panel { background: white; border: 1px solid #E2E7EE; border-radius: 16px; }
QFrame#emptyState, QFrame#detailStrip { background: #F7F9FB; border: 1px solid #E2E7EE; border-radius: 11px; }
QLabel#salesLegend, QLabel#cashLegend { border-radius: 8px; padding: 5px 9px; font-size: 12px; font-weight: 600; }
QLabel#salesLegend { color: #204F7F; background: #E4EFFA; }
QLabel#cashLegend { color: #175A4B; background: #E1F3EC; }
QLabel#reportTotals { background: #EAF1F8; border: 1px solid #E2E7EE; border-radius: 9px; padding: 9px 12px; font-weight: 600; }
QFrame#family { background: #F0F8F6; border: 1px solid #D7EBE5; border-radius: 12px; }
QFrame#notice { background: #E7F5EF; border-radius: 8px; }
QLabel#noticeText { color: #147454; }
QLabel#noticeText[noticeTone="warning"] { color: #926016; }
QFrame#rule { background: #E9EDF2; border: none; }
QPushButton { border: 1px solid #E0E5EC; background: white; border-radius: 9px; padding: 9px 12px; font-weight: 600; }
QPushButton:hover { background: #F1F6F5; border-color: #B9DAD0; }
QPushButton:pressed { background: #E1F1EB; }
QPushButton:focus { border: 2px solid #0D8B78; }
QPushButton:disabled { color: #9BA7B6; background: #E9EDF2; border-color: #E9EDF2; }
QPushButton#primary { color: white; background: #087666; border: none; padding: 13px 16px; }
QPushButton#primary:hover { background: #065F53; }
QPushButton#primary:disabled { background: #DAE7E3; color: #718D84; }
QPushButton#category { border: 1px solid #E0E5EC; border-radius: 17px; padding: 8px 10px; font-size: 12px; }
QPushButton#category:checked { color: white; background: #172D40; border-color: #172D40; }
QPushButton#nav { text-align: left; border: none; color: #D3DDE8; background: transparent; padding: 8px 12px; font-size: 14px; }
QPushButton#nav:hover { background: #21344A; color: white; }
QPushButton#nav:checked { background: #284B47; color: #E3FAF1; border: 1px solid #40675E; }
QPushButton#text { border: none; background: transparent; color: #748095; padding: 5px; }
QPushButton#text:hover { color: #BD5549; }
QLineEdit { background: white; border: 1px solid #DDE4EB; border-radius: 10px; padding: 11px 14px; selection-background-color: #CFEDE4; }
QLineEdit:focus { border: 1px solid #0D8B78; }
QDoubleSpinBox#moneyInput { background: white; border: 1px solid #DDE4EB; border-radius: 8px; padding: 9px 12px; font-size: 23px; font-weight: 600; }
QDoubleSpinBox#moneyInput:focus { border-color: #0D8B78; }
QTabWidget::pane { border: none; }
QTabBar { qproperty-drawBase: 0; background: transparent; border: none; }
QTabBar::tab { background: #E9EDF2; color: #17263A; padding: 11px 15px; margin-right: 6px; margin-bottom: 8px; border: none; border-radius: 8px; }
QTabBar::tab:selected { background: #0D8B78; color: white; font-weight: 600; }
QPushButton#decrease, QPushButton#increase { font-size: 20px; padding: 4px 12px; }
QPushButton#decrease:enabled, QPushButton#increase:enabled { background: #EDF3F8; color: #263F56; border-color: #C2D1DF; }
QPushButton#decrease:hover:enabled, QPushButton#increase:hover:enabled { background: #DCE9F4; }
QPushButton#remove:enabled { background: #FBF0EE; color: #893A33; border-color: #E5C4BE; }
QPushButton#remove:hover:enabled { background: #F4DFDA; }
QPushButton#personSelect:enabled { background: #F7F9FC; color: #243E58; border-color: #9DB0C6; }
QPushButton#personSelect[selectedPerson="true"]:enabled { background: #E8EEF6; border-color: #91A8C0; }
QPushButton#personSelect:hover:enabled { background: #DCE7F3; border-color: #6787A7; }
QPushButton#personSelect:focus:enabled { border: 2px solid #526F92; }
QLabel#settlementStatus { background: #EEF3F8; color: #35516D; border: 1px solid #D4DFEA; border-radius: 7px; padding: 5px 8px; font-size: 13px; font-weight: 600; }
QLabel#settlementStatus[covered="true"] { background: #E7F5EF; color: #185B43; border-color: #B8DCCA; }
QPushButton#increase:enabled { background: #E4F3EB; color: #17684C; border-color: #B3D5C2; }
QPushButton#increase:hover:enabled { background: #D2EBDD; }
QMenu { background: white; color: #17263A; border: 1px solid #CBD6E2; padding: 5px; }
QMenu::item { padding: 9px 18px; border-radius: 5px; }
QMenu::item:selected { background: #E1F1EB; color: #17263A; }
QMenu::item:disabled { color: #8995A4; }
QMenu::separator { height: 1px; background: #CBD6E2; margin: 4px 8px; }
QPushButton#actionMenu { text-align: left; padding-right: 26px; }
QFrame#sessionPanel { background: #20364A; border: 1px solid #345267; border-radius: 10px; }
QFrame#sidebar QLabel#roleBadge { color: #91E2C9; font-size: 11px; font-weight: 700; }
QFrame#sidebar QLabel#username { color: white; font-size: 14px; font-weight: 600; }
QPushButton#logout { background: #20364A; color: white; border: 1px solid #587187; padding: 10px; }
QPushButton#logout:hover { background: #733E42; border-color: #D79595; }
QPushButton#rateEdit { background: #294E60; color: white; border: 1px solid #587187; padding: 5px 8px; font-size: 11px; }
QPushButton#rateEdit:disabled { background: #20364A; color: #9CB4C7; }
QFrame#themeSwitch { background: #132630; border: 1px solid #3A555F; border-radius: 11px; }
QPushButton#themeOption { background: transparent; border: 1px solid transparent; border-radius: 7px; color: #BFD3D7; font-size: 12px; padding: 1px 8px; }
QPushButton#themeOption:hover { background: #203B42; }
QPushButton#themeOption:checked { background: #31524F; border-color: #567870; color: #F3FCF8; }
QPushButton#themeOption:focus { border-color: #A6E0CC; }
QPushButton#rateUpdate { background: #0D8B78; color: white; border: none; padding: 9px 7px; font-size: 13px; }
QPushButton#rateUpdate:disabled { background: #294E60; color: #B2C9D6; }
QLabel#metricValue { font-size: 27px; font-weight: 700; color: #17263A; }
QFrame#metricCard { background: white; border: 1px solid #CBD6E2; border-radius: 12px; }
QLabel#muted, QLabel#subtitle { color: #405269; }
QFrame#loginForm { background: #FAFBFD; }
QLabel#loginBrandName { background: transparent; color: #F2FAF6; font-size: 30px; font-weight: 700; }
QLabel#loginBrandCaption { background: transparent; color: #C6E2D9; font-size: 14px; }
QFrame#loginForm QLabel#title { font-size: 33px; }
QFrame#loginForm QLineEdit { min-height: 23px; }
QFrame#loginForm QPushButton#primary:focus { border: 2px solid #9BDAC9; }
QTableView#cartTable { background: #FFFFFF; border: 1px solid #D6DFEA; border-radius: 10px; font-size: 16px; alternate-background-color: #F6F8FB; }
QTableView#cartTable:focus { border-color: #7794AF; }
QTableView#cartTable::item { padding: 8px 6px; border-bottom: 1px solid #E1E8EF; }
QTableView#cartTable::item:selected { background: #E1ECF7; color: #18334A; }
QLabel#selectionHint { color: #405269; font-size: 13px; padding: 0 2px 2px; }
QComboBox, QDateEdit { background: white; border: 1px solid #DDE4EB; border-radius: 8px; padding: 8px 10px; min-height: 20px; }
QComboBox:focus, QDateEdit:focus { border-color: #0D8B78; }
QComboBox#selectField, QDateEdit#dateField { padding-right: 33px; }
QComboBox#selectField::drop-down, QDateEdit#dateField::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 30px; border: none; border-left: 1px solid #E4E9EE; border-top-right-radius: 8px; border-bottom-right-radius: 8px; background: #F7F9FB; }
QComboBox#selectField::down-arrow, QDateEdit#dateField::down-arrow { image: none; }
QComboBox QAbstractItemView { background: white; selection-background-color: #DEF0E9; color: #17263A; }
QComboBox QAbstractItemView::item { padding: 7px 10px; min-height: 24px; }
QTableView { background: white; border: none; gridline-color: #EDF0F4; selection-background-color: #EAF5F0; selection-color: #17263A; outline: none; }
QTableView#dataTable { alternate-background-color: #F7F9FB; }
QTableView#dataTable::item { padding: 7px 10px; border-bottom: 1px solid #EDF0F4; }
QHeaderView::section { background: #F7F9FB; color: #405269; border: none; border-bottom: 1px solid #E2E7EE; padding: 10px; font-size: 13px; font-weight: 600; }
QCalendarWidget { background: white; border: 1px solid #DDE4EB; border-radius: 8px; }
QCalendarWidget QWidget#qt_calendar_navigationbar { background: #0D8B78; border-top-left-radius: 7px; border-top-right-radius: 7px; }
QCalendarWidget QToolButton { background: transparent; color: white; border: none; border-radius: 4px; padding: 6px; min-height: 22px; font-weight: 600; }
QCalendarWidget QToolButton:hover { background: #08725F; }
QCalendarWidget QMenu { background: white; color: #17263A; }
QCalendarWidget QSpinBox { background: white; color: #17263A; padding: 3px; border: 1px solid #DDE4EB; }
QCalendarWidget QAbstractItemView { background: white; color: #17263A; alternate-background-color: white; selection-background-color: #0D8B78; selection-color: white; font-size: 13px; outline: none; }
QCalendarWidget QTableView::item { padding: 0px; border: none; }
QCalendarWidget QHeaderView::section { padding: 2px; background: white; border: none; }
QListView { border: none; background: transparent; outline: none; }
QListWidget#familyList { background: white; border: 1px solid #E0E5EC; border-radius: 10px; }
QListWidget#familyList::item { padding: 12px; border-bottom: 1px solid #EDF0F4; }
QListWidget#familyList::item:selected { background: #DEF0E9; color: #17263A; }
QScrollBar:vertical { background: transparent; width: 7px; margin: 2px; }
QScrollBar::handle:vertical { background: #CBD4DE; min-height: 35px; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #17263A; color: white; border: none; padding: 6px; }
'''
