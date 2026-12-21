# Cantina Escolar R.R. — Desktop demo

A standalone, interactive demonstration of a school canteen management system, developed by Ángel Silva using Python and PySide6/Qt.

Explore the sales workflow, family accounts, product catalog, order history, payments, credit and balances, dashboard, cash closing and report exports. Includes light and dark themes. All initial records, prices and exchange rates are fictitious examples. Business data lives in memory and resets on exit; the theme preference may persist separately. CSV exports are saved only if you choose a destination. Do not enter real personal or payment data.

This is a demonstration edition, not the production system. It contains no production database adapter, SSH configuration, operational credentials, payment instructions or messaging integration. No server or internet connection is required to run it after installing dependencies.

## Run locally (Windows, Python 3.13)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe src\iniciar_demo.py
```

## Español

Edición autónoma de demostración del sistema de control de ventas, cuentas familiares, cobros y saldos de una cantina escolar. Permite explorar catálogo, pedidos, actividad, dashboard, cierre de caja y reportes con datos de ejemplo. Los datos de gestión se reinician al cerrar; se puede conservar la preferencia visual por separado. los CSV se guardan únicamente si eliges su destino. No requiere MariaDB, SSH ni acceso al servidor operativo. No se incluyen WhatsApp ni datos bancarios.

La aplicación de producción se mantiene separada de esta edición. No uses datos personales reales en las pruebas.

**Author / Autor:** Ángel Silva.
