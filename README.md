<div align="center">
  <img src="src/qt_pos/assets/sistemacantinarr.png" width="104" alt="Cantina Escolar R.R. icon">
  <h1>Cantina Escolar R.R.</h1>
  <p><strong>School canteen management system · Interactive desktop demo</strong></p>
  <p>Python · PySide6 / Qt · Windows</p>
  <a href="#overview">Overview</a> · <a href="#getting-started">Getting started</a> · <a href="#architecture">Architecture</a> · <a href="#español">Español</a>
</div>

## Overview

Cantina Escolar R.R. is a desktop information system designed to digitize canteen sales, family accounts, payments and outstanding balances. This repository contains a standalone demonstration of the application, developed by Ángel Silva as part of his final academic project and subsequently refined into a working production system.

The demo provides an interactive way to explore the interface without connecting to the operational database or configuring a server.

## Features

| Module | What you can explore |
| --- | --- |
| Point of sale | Product selection, shopping cart, pricing, cash sales and credit orders |
| Family accounts | Profiles, grouped family balances and account management |
| Product catalog | Create, edit and manage available products |
| Payments and balances | Apply payments to outstanding debt, register advances and inspect account movements |
| Activity | Review orders and transaction history |
| Dashboard | Explore sales performance and financial summaries |
| Reports and cash closing | Filter records by period, review cash totals and export CSV reports |

The application includes light and dark themes. All example records, prices and exchange rates are fictitious.

## Getting started

**Requirements:** Python 3.13 on Windows and an internet connection to install Python dependencies. After dependency installation, the demo does not need internet access or a database server.

```powershell
git clone https://github.com/angeldjsv/cantina-rr-demo.git
cd cantina-rr-demo

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\iniciar_demo.py
```

Try selecting a fictional customer, adding products to the cart, registering a credit order and applying a payment from **Cobros y saldos**. The resulting balances and activity update within the current session.

## Architecture

```text
src/
├── iniciar_demo.py       # Standalone application entry point
├── text_utils.py         # Text utilities
└── qt_pos/
    ├── demo.py            # In-memory repository and simulated operations
    ├── domain.py          # Domain models and monetary calculations
    ├── window.py          # Application shell and point of sale
    ├── payments.py        # Payments and family balances
    ├── catalog.py         # Catalog and family management
    ├── dashboard.py       # Financial overview
    ├── reports.py         # Reporting and CSV exports
    ├── models.py          # Qt presentation models
    └── assets/           # Application icon
tests/
└── test_demo.py           # Automated demo and isolation checks
```

The interface uses Qt widgets and signals, with domain logic and an in-memory repository separated from presentation. The production application uses a MariaDB database on a Debian server and SSH connectivity, but those components are **not included** in this repository.

## Windows download

A portable Windows x64 package is published from the GitHub Releases page. Download and extract `CantinaRR-Demo-Windows-x64.zip`, then launch `CantinaRR-Demo.exe`. No Python installation or database setup is required.

The package is built by GitHub Actions from a version tag. To publish a new demo package, push a tag such as `v0.1.0-demo`. The build runs the tests, bundles the Qt application and assets, and attaches the ZIP to the release. You may see a Windows SmartScreen prompt because the executable is not code-signed.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The test suite covers fictional seed data, credit orders and payments, session reset, simulated exchange rates, fake contacts and permitted dependencies.

## Data and scope

- Business data is stored in memory and resets when the demo closes.
- Theme preferences may persist independently. CSV exports are saved only if the user chooses a destination.
- There is no production database adapter, SSH configuration, operational credentials, banking information or WhatsApp integration.
- Do not enter real personal or payment information in the demo.

## Español

**Cantina Escolar R.R.** es un sistema de información de escritorio desarrollado para digitalizar el control de ventas, cuentas familiares, cobros y saldos pendientes de una cantina escolar.

Esta edición pública es una demostración autónoma con datos ficticios. Permite explorar la interfaz, el catálogo, la gestión familiar, el registro de ventas, los pagos, el dashboard, los reportes y el cierre de caja. Mantiene el código y la infraestructura de producción separados.

Para ejecutarla, sigue los pasos de [Getting started](#getting-started). No necesitas configurar MariaDB, SSH ni un servidor externo.

---

**Developer / Desarrollador:** Ángel Silva  
[GitHub](https://github.com/angeldjsv) · [Portfolio](https://angeldjsv.github.io/)
