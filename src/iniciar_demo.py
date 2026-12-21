"""Demostración independiente de Cantina Escolar R.R."""
import argparse
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true', help='Modo ficticio (único disponible)')
    parser.parse_args()
    from PySide6.QtWidgets import QApplication
    from qt_pos.theme import prepare_fonts, mark
    from qt_pos.demo import DemoRepository
    from qt_pos.window import PosWindow

    app = QApplication(sys.argv[:1])
    app.setStyle('Fusion')
    app.setApplicationName('Cantina R.R. Demo')
    app.setOrganizationName('CantinaRRDemo')
    prepare_fonts(app)
    app.setWindowIcon(mark())
    window = PosWindow(DemoRepository())
    window.logoutRequested.connect(window.close)
    window.show()
    return app.exec()

if __name__ == '__main__':
    raise SystemExit(main())
