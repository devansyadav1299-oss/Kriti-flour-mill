# WheatOps — Kriti Flour Mill

WheatOps is a local Streamlit app for flour-mill sales, customer relationships,
production, machine maintenance, utilities, and workforce records. It stores data
in a local SQLite database.

## 1. What you need

- Windows 10 or 11, 64-bit.
- Python 3.13, 64-bit.
- This project folder, including `App.py` and `requirement.txt`.
- For a fully offline setup, use the included `offline_wheels` folder or the
  `WheatOps_offline_bundle_py313_win64.zip` bundle. These wheels are for
  CPython 3.13 on Windows x64.

The offline bundle contains the app source, launch/setup scripts, requirements,
and Python packages. It does not contain `wheat_erp.db`, to avoid copying
business records unintentionally.

## 2. First-time setup while online

Open PowerShell and run:

```powershell
Set-Location "F:\Kriti Flour Mill"
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirement.txt
.\.venv\Scripts\python.exe -m pip check
```

If `.venv` already exists and uses Python 3.13, skip the `venv` creation step.
Once packages have been installed, the app can run without an internet
connection.

## 3. Install from the offline package bundle

1. Copy `WheatOps_offline_bundle_py313_win64.zip` to the Windows computer.
2. Extract the complete ZIP into a folder. Keep `App.py`, `requirement.txt`,
   `install_offline.bat`, `run_local.bat`, and `offline_wheels` together.
3. Install Python 3.13 x64 before disconnecting from the internet, if it is not
   already installed. Python itself is not included in the bundle.
4. Open the extracted folder in File Explorer and double-click
   `install_offline.bat`, or open PowerShell in that folder and run:

   ```powershell
   .\install_offline.bat
   ```

5. The script creates `.venv` if needed, installs packages from `offline_wheels`
   without contacting the internet, checks the installed dependencies, then
   starts the app.

The offline package cache can also be installed manually:

```powershell
Set-Location "F:\Kriti Flour Mill"
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links .\offline_wheels -r .\requirement.txt
.\.venv\Scripts\python.exe -m pip check
```

The `py -3.13 -m venv .venv` command is only needed if `.venv` does not already
exist.

## 4. Run and stop the app

From the project folder, run:

```powershell
.\run_local.bat
```

Keep the terminal window open while using the app. In a browser on the same
computer, open:

**http://127.0.0.1:8501**

To stop the app, focus the terminal window and press **Ctrl+C**. The app binds
to `127.0.0.1`, so it is intended for use on this computer and is not exposed
to your local network.

## 5. Where your data is stored

- By default, app data is stored in `wheat_erp.db` in the project folder.
- The database is created and demo data is seeded on first run if the database
  does not already contain the app's product data.
- Existing databases are retained and updated with schema migrations as the
  app is run.
- When moving to another computer, copy `wheat_erp.db` separately if you want
  to bring your existing records. Keep backups private and access-restricted.
- To use a different database path, set the `WHEAT_DB` environment variable
  before starting Streamlit. For example:

  ```powershell
  $env:WHEAT_DB = "D:\MillData\wheat_erp.db"
  .\.venv\Scripts\python.exe -m streamlit run App.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
  ```

## 6. How to use the app

Use the **Navigate** menu in the left sidebar to switch pages. The sidebar also
shows total sales revenue, number of clients, and number of products.

### Analysis Dashboard

Start here for a company-wide view. Choose a date range and trend interval to
review sales revenue and estimated gross profit, production versus shipped
volume, machine uptime, electricity, workers, leads, attendance, and maintenance
follow-ups. Use the tabs for business overview, sales/customer pipeline, and
mill/workforce analysis.

### Command Center

Review sales and margin indicators for a selected period, compare with the
previous period, inspect revenue trends and top products, and view live
business insights.

### Raw Materials

Review material prices, price summaries, wheat purchases versus estimated use,
and the available MSP benchmark. Use this view to monitor supplier price
changes.

### Products & BOM

Review product definitions, bills of materials, and estimated product cost
build-up.

### Sales Analytics

Explore sales trends and comparisons by time, product, customer, and geography.

### States & Clients

Review the client 360 and state/region views. Use its tabs to inspect client
records, calls/interactions, and product-demand feedback.

### Growth & Targets

Set and compare sales targets for the supported periods and scopes.

### Insights & Strategy

Review generated business insights and competitor information. Treat
recommendations as decision support and validate them against your actual
records.

### Data Entry

Use the tabs to enter:

- Sales invoices.
- Raw-material purchases and prices.
- Production output.
- Clients.
- Client interactions.
- Targets.
- Daily calls.
- Product-demand feedback by client, state, region, and product.

Add the product and client records before entering invoices that refer to them.

### CRM & Lead Intake

Add prospects and inquiries, record their source, requirements, product
interest, location and next follow-up, and track their pipeline status. Import
lead lists from CSV or XLSX using the on-screen template. Review invalid or
duplicate rows during import, then convert qualified prospects to clients from
the lead pipeline.

### Mill Operations

Use the operations dashboard to review production, machine hours and downtime,
capacity, electricity, and maintenance. Register machines before entering
machine shift logs. Record faults/stoppages with a description so a maintenance
work order can be followed. Enter plant utilities and legacy labour/contractor
logs in the Labour & utilities tab.

### Workforce & HR

1. Add each worker in **Employee directory**. Add a unique employee code to
   make the record easier to find.
2. Use **Workforce analysis dashboard** to filter by date range, interval,
   department, and worker. Review headcount, attendance, overtime, pay, leave,
   and wellbeing charts.
3. Record employee shifts and attendance in **Attendance & shifts**. Add
   overtime hours and a reason when requesting overtime review.
4. Enter leave requests and record the reviewer decision in
   **Leave & wellbeing**.
5. Record employee feedback, safety concerns, or support requests there, then
   assign and update follow-ups until resolved.
6. Enter salary, overtime pay, bonus, deductions, and net pay manually in
   **Salary, overtime & bonus**.
7. Use **Mill & workforce analysis** for production, machine reliability,
   utilities, employee hours, and contractor/labour hours over a selected
   period.

Attendance and pay information are only as complete as the entries provided.
The app does not calculate statutory payroll deductions or leave entitlements.
Government ID entry is limited to the ID type and last four digits; never enter
a complete government ID number.

### Export & Admin

Download CSV exports for app records. Employee information and pay are
sensitive; restrict access to exported files. Government ID values are masked
in the employee export.

The **Reset & re-seed** control deletes records and re-seeds demo data. Do not
use it on a database containing business records unless you intend to erase
those records. Back up `wheat_erp.db` before any reset or database migration.

## 7. Data security and limitations

- This app has no user login or HR role permissions. Anyone with access to the
  computer and project database may access the data.
- The SQLite database is local and is not encrypted by the app. Restrict
  Windows account, folder, and backup access.
- CSV exports can contain confidential business or workforce details. Store
  and share them carefully.
- Payroll is manual record-keeping, not accounting, tax, or legal advice.
- Back up the database regularly. To back up, stop the app and copy
  `wheat_erp.db` to a secure location.

## 8. Troubleshooting

### `py` is not recognized or Python is not found

Install **Python 3.13 x64** while online, then reopen PowerShell. Confirm it
with:

```powershell
py -3.13 --version
```

### A required package is missing

When online, install with:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirement.txt
```

When offline, confirm `offline_wheels` is beside `requirement.txt`, then use
`install_offline.bat`.

### Port 8501 is already in use

Stop the other Streamlit process or start this app on another port:

```powershell
.\.venv\Scripts\python.exe -m streamlit run App.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --browser.gatherUsageStats false
```

Then open **http://127.0.0.1:8502**.

### The browser cannot connect

Confirm the terminal still shows Streamlit running, then try
**http://127.0.0.1:8501**. If the process has stopped, run `.\run_local.bat`
again.

### Check the app or dependencies

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m py_compile App.py
```
