"""
WheatOps — Integrated Sales, Marketing & Business-Analytics Control Tower
for a wheat-product manufacturer.
"""

import os, sqlite3, datetime as dt
from contextlib import contextmanager
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# ─────────────────────────────────────────────────────────────────────────────
# 0. CONFIG
# ─────────────────────────────────────────────────────────────────────────────
DB_PATH = os.environ.get("WHEAT_DB", "wheat_erp.db")
st.set_page_config(page_title="WheatOps | Sales & Analytics", page_icon="🌾", layout="wide")

PERIODS = ["Daily", "Weekly", "Monthly", "Quarterly", "Half-Yearly", "Annually"]

# Indicative wheat MSP (₹/quintal) — UPDATE from CAC notifications each year
MSP_WHEAT = {2022: 2125, 2023: 2275, 2024: 2425, 2025: 2585, 2026: 2600}

# ─────────────────────────────────────────────────────────────────────────────
# 1. DB LAYER
# ─────────────────────────────────────────────────────────────────────────────
@contextmanager
def db():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def read_sql(sql, params=()):
    with db() as c:
        return pd.read_sql_query(sql, c, params=params)


def exec_sql(sql, params=()):
    with db() as c:
        c.execute(sql, params)


def govt_id_summary(row, include_last_four=True):
    id_type = row.get("govt_id_type")
    last_four = row.get("govt_id_last4")
    if pd.isna(id_type) or not str(id_type).strip() or pd.isna(last_four) or not str(last_four).strip():
        return "Not recorded"
    suffix = str(last_four) if include_last_four else ""
    return f"{id_type} ****{suffix}"


SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_materials(
  rm_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, grade TEXT,
  unit TEXT DEFAULT 'kg', supplier TEXT, safety_stock_units REAL DEFAULT 0,
  lead_time_days INTEGER DEFAULT 7);

CREATE TABLE IF NOT EXISTS rm_prices(
  price_id INTEGER PRIMARY KEY AUTOINCREMENT, rm_id INTEGER NOT NULL, date TEXT NOT NULL,
  price_per_unit REAL NOT NULL, qty_purchased REAL DEFAULT 0,
  supplier TEXT, moisture_pct REAL);

CREATE TABLE IF NOT EXISTS products(
  product_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT,
  pack_size_kg REAL NOT NULL, mrp REAL, active INTEGER DEFAULT 1);

CREATE TABLE IF NOT EXISTS bom(
  bom_id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER, rm_id INTEGER,
  qty_per_unit REAL NOT NULL, UNIQUE(product_id, rm_id));

CREATE TABLE IF NOT EXISTS production(
  prod_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, product_id INTEGER,
  qty_units REAL, plant TEXT, batch_no TEXT);

CREATE TABLE IF NOT EXISTS clients(
  client_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, type TEXT, state TEXT,
  city TEXT, contact_person TEXT, phone TEXT, since TEXT, credit_days INTEGER DEFAULT 0,
  region TEXT);

CREATE TABLE IF NOT EXISTS sales(
  sale_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, invoice_no TEXT,
  client_id INTEGER, product_id INTEGER, qty_units REAL, unit_price REAL,
  discount_pct REAL DEFAULT 0, state TEXT, channel TEXT, returns_units REAL DEFAULT 0);

CREATE TABLE IF NOT EXISTS interactions(
  int_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, client_id INTEGER, mode TEXT,
  topic TEXT, notes TEXT, sentiment TEXT, next_action TEXT, follow_up_date TEXT);

CREATE TABLE IF NOT EXISTS targets(
  target_id INTEGER PRIMARY KEY AUTOINCREMENT, period TEXT, scope TEXT,
  scope_value TEXT, metric TEXT, target_value REAL);

CREATE TABLE IF NOT EXISTS competitors(
  comp_id INTEGER PRIMARY KEY AUTOINCREMENT, company TEXT, brand TEXT, segment TEXT,
  est_market_share_pct REAL, price_index REAL, strength TEXT, threat_level TEXT);

CREATE TABLE IF NOT EXISTS daily_calls(
  call_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, client_id INTEGER,
  mode TEXT, call_status TEXT, notes TEXT, next_action TEXT, follow_up_date TEXT,
  contacted_person TEXT);

CREATE TABLE IF NOT EXISTS client_feedback(
  feedback_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, client_id INTEGER,
  product_id INTEGER, state TEXT, region TEXT, city TEXT, demand_units REAL DEFAULT 0,
  demand_level TEXT, feedback TEXT, competitor TEXT);

CREATE TABLE IF NOT EXISTS prospects(
  prospect_id INTEGER PRIMARY KEY AUTOINCREMENT, created_date TEXT NOT NULL,
  name TEXT NOT NULL, phone TEXT, contact_person TEXT, source TEXT,
  requirement TEXT, product_interest TEXT, expected_units REAL DEFAULT 0,
  state TEXT, region TEXT, city TEXT, status TEXT DEFAULT 'New',
  follow_up_date TEXT, notes TEXT, converted_client_id INTEGER);

CREATE TABLE IF NOT EXISTS machines(
  machine_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, machine_code TEXT,
  plant TEXT, capacity_per_hour REAL DEFAULT 0, unit TEXT DEFAULT 'units',
  status TEXT DEFAULT 'Operational', install_date TEXT, notes TEXT);

CREATE TABLE IF NOT EXISTS machine_logs(
  log_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, machine_id INTEGER,
  product_id INTEGER, shift TEXT, operator TEXT, run_hours REAL DEFAULT 0, downtime_hours REAL DEFAULT 0,
  output_units REAL DEFAULT 0, energy_kwh REAL DEFAULT 0, status TEXT,
  issue TEXT, action_taken TEXT);

CREATE TABLE IF NOT EXISTS maintenance_work_orders(
  work_order_id INTEGER PRIMARY KEY AUTOINCREMENT, machine_id INTEGER,
  reported_date TEXT NOT NULL, issue TEXT NOT NULL, priority TEXT DEFAULT 'Medium',
  status TEXT DEFAULT 'Open', assigned_to TEXT, target_date TEXT,
  completed_date TEXT, resolution TEXT);

CREATE TABLE IF NOT EXISTS labour_logs(
  labour_log_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, shift TEXT,
  department TEXT, employee_count INTEGER DEFAULT 0, contractor_count INTEGER DEFAULT 0,
  hours_per_person REAL DEFAULT 0, notes TEXT);

CREATE TABLE IF NOT EXISTS employees(
  employee_id INTEGER PRIMARY KEY AUTOINCREMENT, employee_code TEXT UNIQUE,
  name TEXT NOT NULL, phone TEXT, address TEXT, city TEXT, state TEXT,
  emergency_contact_name TEXT, emergency_contact_phone TEXT,
  govt_id_type TEXT, govt_id_last4 TEXT, govt_id_verified INTEGER DEFAULT 0,
  job_title TEXT, department TEXT, employment_type TEXT, hire_date TEXT,
  shift_preference TEXT, monthly_salary REAL DEFAULT 0, hourly_rate REAL DEFAULT 0,
  benefits_notes TEXT, notes TEXT, status TEXT DEFAULT 'Active');

CREATE TABLE IF NOT EXISTS employee_attendance(
  attendance_id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER NOT NULL,
  work_date TEXT NOT NULL, shift TEXT, attendance_status TEXT, check_in TEXT,
  check_out TEXT, regular_hours REAL DEFAULT 0, overtime_hours REAL DEFAULT 0,
  overtime_status TEXT DEFAULT 'Not submitted', overtime_reason TEXT,
  overtime_approved_by TEXT, notes TEXT,
  UNIQUE(employee_id, work_date, shift));

CREATE TABLE IF NOT EXISTS employee_leave(
  leave_id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER NOT NULL,
  leave_type TEXT, start_date TEXT NOT NULL, end_date TEXT NOT NULL,
  days REAL DEFAULT 0, reason TEXT, status TEXT DEFAULT 'Pending',
  approved_by TEXT, decision_date TEXT, notes TEXT);

CREATE TABLE IF NOT EXISTS employee_pay_records(
  pay_record_id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER NOT NULL,
  pay_period TEXT NOT NULL, base_pay REAL DEFAULT 0, overtime_pay REAL DEFAULT 0,
  bonus REAL DEFAULT 0, deductions REAL DEFAULT 0, net_pay REAL DEFAULT 0,
  payment_date TEXT, payment_status TEXT DEFAULT 'Pending',
  payment_reference TEXT, notes TEXT,
  UNIQUE(employee_id, pay_period));

CREATE TABLE IF NOT EXISTS employee_welfare(
  welfare_id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER NOT NULL,
  report_date TEXT NOT NULL, category TEXT, sentiment TEXT, details TEXT,
  assigned_to TEXT, follow_up_date TEXT, status TEXT DEFAULT 'Open', resolution TEXT);

CREATE TABLE IF NOT EXISTS utility_logs(
  utility_log_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, plant TEXT,
  electricity_kwh REAL DEFAULT 0, electricity_cost REAL DEFAULT 0,
  water_m3 REAL DEFAULT 0, diesel_liters REAL DEFAULT 0, notes TEXT);
"""


def init_db():
    with db() as c:
        c.executescript(SCHEMA)
        client_columns = {row["name"] for row in c.execute("PRAGMA table_info(clients)").fetchall()}
        if "region" not in client_columns:
            c.execute("ALTER TABLE clients ADD COLUMN region TEXT")
        c.execute("UPDATE clients SET region='North' WHERE state IN ('Uttar Pradesh','Rajasthan','Delhi NCR','Punjab') AND region IS NULL")
        c.execute("UPDATE clients SET region='South' WHERE state IN ('Karnataka','Telangana') AND region IS NULL")
        c.execute("UPDATE clients SET region='East' WHERE state='Bihar' AND region IS NULL")
        c.execute("UPDATE clients SET region='West' WHERE state IN ('Maharashtra','Gujarat') AND region IS NULL")
        c.execute("UPDATE clients SET region='Central' WHERE state='Madhya Pradesh' AND region IS NULL")
        machine_log_columns = {row["name"] for row in c.execute("PRAGMA table_info(machine_logs)").fetchall()}
        if "product_id" not in machine_log_columns:
            c.execute("ALTER TABLE machine_logs ADD COLUMN product_id INTEGER")
        attendance_columns = {
            row["name"] for row in c.execute("PRAGMA table_info(employee_attendance)").fetchall()
        }
        if "overtime_approved_by" not in attendance_columns:
            c.execute("ALTER TABLE employee_attendance ADD COLUMN overtime_approved_by TEXT")


# ─────────────────────────────────────────────────────────────────────────────
# 2. SEED DATA (demo — replace with your real master data)
# ─────────────────────────────────────────────────────────────────────────────
STATES = ["Maharashtra", "Madhya Pradesh", "Uttar Pradesh", "Gujarat", "Rajasthan",
          "Karnataka", "Delhi NCR", "Punjab", "Bihar", "Telangana"]
STATE_W = np.array([.20, .15, .13, .11, .09, .08, .08, .06, .05, .05])
REGIONS = ["North", "South", "East", "West", "Central"]
STATE_REGION = {
    "Maharashtra": "West", "Madhya Pradesh": "Central", "Uttar Pradesh": "North",
    "Gujarat": "West", "Rajasthan": "North", "Karnataka": "South",
    "Delhi NCR": "North", "Punjab": "North", "Bihar": "East", "Telangana": "South",
}

CLIENT_TYPES = ["Distributor", "Modern Trade", "Wholesaler", "HORECA", "Exporter", "Institution"]
LEAD_SOURCES = [
    "Referral", "Existing client referral", "Walk-in", "Phone inquiry", "WhatsApp",
    "Email", "Company website", "Google / online search", "Social media",
    "IndiaMART / marketplace", "Trade fair / exhibition", "Retailer / distributor visit",
    "Sales representative", "Advertisement", "Cold outreach", "Imported list", "Other",
]
EMPLOYMENT_TYPES = ["Permanent", "Contract", "Seasonal", "Trainee"]
EMPLOYEE_STATUSES = ["Active", "On leave", "Inactive", "Exited"]
EMPLOYEE_SHIFTS = ["A", "B", "C", "General", "Rotating"]
LEAVE_TYPES = ["Annual", "Sick", "Casual", "Unpaid", "Parental", "Bereavement", "Other"]

PRODUCTS = [
    # name,                  category,     pack_kg, mrp
    ("Chakki Fresh Atta 5kg", "Atta",       5.0,   275),
    ("Chakki Fresh Atta 10kg","Atta",      10.0,   530),
    ("Multigrain Atta 5kg",   "Atta",       5.0,   340),
    ("Maida 50kg",            "Maida",     50.0,  1900),
    ("Sooji 500g",            "Sooji",      0.5,    45),
    ("Dalia 1kg",             "Dalia",      1.0,    95),
    ("Bran (Chokar) 30kg",    "By-product",30.0,   480),
    ("Semolina Fine 25kg",    "Sooji",     25.0,   950),
]

RMS = [
    # name,                      grade,   unit, base price, supplier, lead days
    ("Wheat - Sharbati (MP)",    "A",     "kg", 26.50, "MP Mandi Aggregators", 5),
    ("Wheat - Lokwan (MH)",      "A",     "kg", 23.80, "Solapur Mandi",        4),
    ("Wheat - MP Sehore",        "B",     "kg", 25.20, "Sehore FPO",           6),
    ("Millets & Grains Mix",     "A",     "kg", 62.00, "Karnal Traders",      10),
    ("PP Woven Bag",             "-",     "pcs", 8.50, "PackWell Industries",  7),
    ("Laminated Pouch",          "-",     "pcs", 3.20, "FlexiPack",            7),
]

# BOM: product name -> [(rm name, qty_per_unit)]
BOM_MAP = {
    "Chakki Fresh Atta 5kg":  [("Wheat - Sharbati (MP)", 5.15), ("PP Woven Bag", 1)],
    "Chakki Fresh Atta 10kg": [("Wheat - MP Sehore", 10.30),    ("PP Woven Bag", 1)],
    "Multigrain Atta 5kg":    [("Wheat - Sharbati (MP)", 4.30), ("Millets & Grains Mix", 0.85), ("PP Woven Bag", 1)],
    "Maida 50kg":             [("Wheat - Lokwan (MH)", 68.00),  ("PP Woven Bag", 1)],
    "Sooji 500g":             [("Wheat - Lokwan (MH)", 0.78),   ("Laminated Pouch", 1)],
    "Dalia 1kg":              [("Wheat - MP Sehore", 1.05),     ("Laminated Pouch", 1)],
    "Bran (Chokar) 30kg":     [("PP Woven Bag", 1)],   # by-product, cost = packaging only
    "Semolina Fine 25kg":     [("Wheat - Lokwan (MH)", 34.00),  ("PP Woven Bag", 1)],
}

QTY_RANGE = {
    "Chakki Fresh Atta 5kg": (60, 260), "Chakki Fresh Atta 10kg": (40, 160),
    "Multigrain Atta 5kg": (25, 110),   "Maida 50kg": (25, 100),
    "Sooji 500g": (120, 460),          "Dalia 1kg": (40, 160),
    "Bran (Chokar) 30kg": (15, 70),    "Semolina Fine 25kg": (20, 80),
}
PROD_WEIGHT = np.array([.22, .16, .09, .13, .11, .08, .13, .08])


def seed_db():
    rng = np.random.default_rng(42)
    today = pd.Timestamp.today().normalize()

    with db() as c:
        # ---- raw materials
        for n, g, u, base, sup, lead in RMS:
            c.execute("INSERT INTO raw_materials(name,grade,unit,supplier,lead_time_days)"
                      " VALUES(?,?,?,?,?)", (n, g, u, sup, lead))
        rm = pd.read_sql_query("SELECT * FROM raw_materials", c)
        rm_id = dict(zip(rm.name, rm.rm_id))

        # ---- products + BOM
        for n, cat, pk, mrp in PRODUCTS:
            c.execute("INSERT INTO products(name,category,pack_size_kg,mrp) VALUES(?,?,?,?)",
                      (n, cat, pk, mrp))
        pr = pd.read_sql_query("SELECT * FROM products", c)
        pid = dict(zip(pr.name, pr.product_id))
        for pname, comps in BOM_MAP.items():
            for rname, q in comps:
                c.execute("INSERT INTO bom(product_id,rm_id,qty_per_unit) VALUES(?,?,?)",
                          (pid[pname], rm_id[rname], q))

        # ---- clients
        first = ["Shree", "Annapurna", "Sai", "Krishna", "Balaji", "Jai", "Om",
                 "Vishal", "Maa", "Ganesh", "Radhe", "Navkar"]
        last = ["Traders", "Distributors", "Foods", "Enterprises", "Agencies",
                "Mart", "Stores", "Kirana", "Cash & Carry", "Provisions"]
        for i in range(42):
            stt = rng.choice(STATES, p=STATE_W)
            c.execute("INSERT INTO clients(name,type,state,city,contact_person,phone,since,credit_days,region)"
                      " VALUES(?,?,?,?,?,?,?,?,?)",
                      (f"{rng.choice(first)} {rng.choice(last)} {i+1:02d}",
                       rng.choice(CLIENT_TYPES), stt, stt.split()[0],
                       rng.choice(["Mr. Sharma", "Ms. Iyer", "Mr. Patel", "Mr. Singh",
                                   "Ms. Rao", "Mr. Mehta"]),
                       f"98{rng.integers(10000000,99999999)}",
                       str((today - pd.Timedelta(days=int(rng.integers(120, 2000)))).date()),
                       int(rng.choice([0, 7, 15, 21, 30])), STATE_REGION[stt]))
        cl = pd.read_sql_query("SELECT * FROM clients", c)
        cl_w = np.where(cl.type.isin(["Distributor", "Wholesaler"]), 3.0, 1.0)
        cl_w = cl_w / cl_w.sum()

        # ---- RM prices (weekly, 18 months, with trend + seasonality + noise)
        weeks = pd.date_range(end=today, periods=79, freq="7D")
        for n, g, u, base, sup, lead in RMS:
            trend = 0.12 if u == "kg" else 0.06
            season_amp = 0.045 if u == "kg" else 0.02
            for i, wk in enumerate(weeks):
                seas = 1 + season_amp * np.sin(2 * np.pi * (wk.day_of_year / 365.0) - 1.1)
                px = base * (1 + trend * i / len(weeks)) * seas * (1 + rng.normal(0, 0.012))
                qty = rng.uniform(18000, 55000) if u == "kg" else rng.uniform(15000, 60000)
                c.execute("INSERT INTO rm_prices(rm_id,date,price_per_unit,qty_purchased,supplier,moisture_pct)"
                          " VALUES(?,?,?,?,?,?)",
                          (rm_id[n], str(wk.date()), round(float(px), 2), round(float(qty), 1),
                           sup, round(float(rng.uniform(10.5, 12.8)), 1) if u == "kg" else None))

        # ---- sales (18 months, daily invoices with festival seasonality)
        start = today - pd.DateOffset(months=18)
        days = pd.date_range(start, today, freq="D")
        fest = {10: 1.35, 11: 1.25, 3: 1.15, 4: 1.05}
        rows = []
        inv = 100000
        for d in days:
            mult = fest.get(d.month, 1.0) * (1 + 0.04 * np.sin(2 * np.pi * d.day_of_year / 365))
            n_inv = int(rng.integers(3, 8) * mult)
            for _ in range(n_inv):
                ci = int(rng.choice(len(cl), p=cl_w))
                pi = int(rng.choice(len(PRODUCTS), p=PROD_WEIGHT))
                pname = PRODUCTS[pi][0]
                lo, hi = QTY_RANGE[pname]
                qty = int(rng.integers(lo, hi) * mult)
                mrp = PRODUCTS[pi][3]
                price = round(mrp * rng.uniform(0.85, 0.98), 2)
                disc = float(rng.choice([0, 0, 0, 2, 3, 5, 7]))
                ret = float(rng.choice([0, 0, 0, 0, 1])) if rng.random() < 0.03 else 0.0
                inv += 1
                rows.append((str(d.date()), f"INV{inv}", int(cl.client_id.iloc[ci]),
                             pid[pname], qty, price, disc, cl.state.iloc[ci],
                             cl.type.iloc[ci], ret))
        c.executemany("INSERT INTO sales(date,invoice_no,client_id,product_id,qty_units,unit_price,"
                      "discount_pct,state,channel,returns_units) VALUES(?,?,?,?,?,?,?,?,?,?)", rows)

        # ---- production (≈ sales + 4% buffer, by day & product)
        s = pd.read_sql_query("SELECT date, product_id, SUM(qty_units) q FROM sales GROUP BY 1,2", c)
        prows = [(r.date, int(r.product_id), float(r.q * rng.uniform(1.01, 1.07)),
                  rng.choice(["Plant-A Nashik", "Plant-B Indore", "Plant-C Rajkot"]),
                  f"B{int(rng.integers(10000,99999))}") for r in s.itertuples()]
        c.executemany("INSERT INTO production(date,product_id,qty_units,plant,batch_no)"
                      " VALUES(?,?,?,?,?)", prows)

        # ---- interactions / CRM log
        topics = ["Price revision", "New SKU listing", "Scheme renewal", "Quality complaint",
                  "Q3 volume plan", "Packaging feedback", "Credit terms", "Festive stocking",
                  "Shelf-space expansion", "Competitor activity"]
        for _ in range(260):
            d = today - pd.Timedelta(days=int(rng.integers(0, 150)))
            c.execute("INSERT INTO interactions(date,client_id,mode,topic,notes,sentiment,"
                      "next_action,follow_up_date) VALUES(?,?,?,?,?,?,?,?)",
                      (str(d.date()), int(rng.choice(cl.client_id)),
                       rng.choice(["Call", "Visit", "Email", "WhatsApp", "Video"]),
                       rng.choice(topics),
                       "Discussed volumes, pricing and stock movement.",
                       rng.choice(["Positive", "Neutral", "Negative"], p=[.5, .35, .15]),
                       rng.choice(["Send revised price list", "Share samples",
                                   "Confirm PO", "Escalate to QA", "Plan joint business plan"]),
                       str((d + pd.Timedelta(days=int(rng.integers(3, 21)))).date())))

        # ---- targets (quarterly company revenue) — demo
        q = pd.read_sql_query("SELECT date, SUM(qty_units*unit_price*(1-discount_pct/100.0)) rev "
                              "FROM sales GROUP BY 1", c)
        q["date"] = pd.to_datetime(q.date)
        q["period"] = q.date.dt.to_period("Q").astype(str)
        for p, rev in q.groupby("period").rev.sum().items():
            c.execute("INSERT INTO targets(period,scope,scope_value,metric,target_value)"
                      " VALUES(?,?,?,?,?)",
                      (p, "Company", "All", "Revenue", round(float(rev) * rng.uniform(1.05, 1.18), 2)))

        # ---- competitor benchmark (illustrative — edit with your own intel)
        comp = [
            ("ITC Ltd", "Aashirvaad", "Atta", 32.0, 1.08, "Distribution depth, brand recall", "High"),
            ("Adani Wilmar", "Fortune", "Atta/Sooji/Maida", 12.0, 1.00, "Edible-oil bundling, pricing", "High"),
            ("Patanjali", "Patanjali Atta", "Atta", 9.0, 0.92, "Natural/ayurvedic positioning", "Medium"),
            ("General Mills", "Pillsbury", "Atta/Maida", 6.5, 1.12, "Premium quality perception", "Medium"),
            ("GRM Overseas", "10X / GRM", "Atta/Basmati", 4.0, 0.95, "Export network", "Low"),
            ("Regional mills", "Local brands", "Atta/Maida", 28.0, 0.82, "Price, local freshness", "Medium"),
            ("Our Company", "WheatOps Brand", "Atta/Maida/Sooji/Dalia", 2.5, 0.90, "Chakki-fresh, agility", "-"),
        ]
        c.executemany("INSERT INTO competitors(company,brand,segment,est_market_share_pct,"
                      "price_index,strength,threat_level) VALUES(?,?,?,?,?,?,?)", comp)


def ensure_db():
    init_db()
    with db() as c:
        n = c.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if n == 0:
        seed_db()


# ─────────────────────────────────────────────────────────────────────────────
# 3. LOADERS
# ─────────────────────────────────────────────────────────────────────────────
def load(t):
    return read_sql(f"SELECT * FROM {t}")


def build_cost_matrix():
    """dates × product_id matrix of unit RM cost, from BOM × daily ffill'd RM prices."""
    prices, bom = load("rm_prices"), load("bom")
    if prices.empty or bom.empty:
        return pd.DataFrame()
    prices["date"] = pd.to_datetime(prices.date)
    daily = prices.pivot_table(index="date", columns="rm_id", values="price_per_unit", aggfunc="mean")
    idx = pd.date_range(daily.index.min(), max(daily.index.max(), pd.Timestamp.today().normalize()), freq="D")
    daily = daily.reindex(idx).ffill().bfill()
    B = bom.pivot_table(index="product_id", columns="rm_id", values="qty_per_unit", aggfunc="sum").fillna(0)
    B = B.reindex(columns=daily.columns, fill_value=0)
    cost = pd.DataFrame(B.values @ daily.values.T, index=B.index, columns=daily.index).T
    cost.index.name, cost.columns.name = "date", "product_id"
    return cost


def load_sales():
    s, p, cl = load("sales"), load("products"), load("clients")
    if s.empty:
        return pd.DataFrame()
    df = (s.merge(p, on="product_id", how="left")
            .merge(cl.add_prefix("c_"), left_on="client_id", right_on="c_client_id", how="left"))
    df["date"] = pd.to_datetime(df.date)
    df["state"] = df["state"].fillna(df["c_state"])
    df["net_units"] = df.qty_units - df.returns_units
    df["revenue"] = df.net_units * df.unit_price * (1 - df.discount_pct / 100.0)
    df["volume_kg"] = df.net_units * df.pack_size_kg

    cm = build_cost_matrix()
    if not cm.empty:
        cost_long = cm.stack().rename("unit_cost").reset_index()
        df = df.merge(cost_long, on=["date", "product_id"], how="left")
    else:
        df["unit_cost"] = np.nan
    df["unit_cost"] = df.unit_cost.fillna(df.unit_cost.median() if df.unit_cost.notna().any() else 0)
    df["rm_cost"] = df.net_units * df.unit_cost
    df["gross_profit"] = df.revenue - df.rm_cost
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 4. ANALYTICS HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def add_period(df, freq, col="date"):
    d = pd.to_datetime(df[col])
    if freq == "Daily":
        return d.dt.strftime("%Y-%m-%d")
    if freq == "Weekly":
        return d.dt.to_period("W").astype(str)
    if freq == "Monthly":
        return d.dt.to_period("M").astype(str)
    if freq == "Quarterly":
        return d.dt.to_period("Q").astype(str)
    if freq == "Half-Yearly":
        return d.dt.year.astype(str) + "-H" + np.where(d.dt.month <= 6, "1", "2")
    return d.dt.year.astype(str)


def agg(df, by):
    if df.empty:
        return pd.DataFrame(columns=list(by) + ["revenue", "volume_kg", "units", "rm_cost", "gp", "gm_pct"])
    g = df.groupby(by, dropna=False).agg(
        revenue=("revenue", "sum"), volume_kg=("volume_kg", "sum"),
        units=("net_units", "sum"), rm_cost=("rm_cost", "sum"),
        gp=("gross_profit", "sum"), orders=("sale_id", "nunique")).reset_index()
    g["gm_pct"] = np.where(g.revenue > 0, g.gp / g.revenue * 100, 0)
    g["realisation_per_kg"] = np.where(g.volume_kg > 0, g.revenue / g.volume_kg, 0)
    return g


def growth(df, freq):
    if df.empty:
        return pd.DataFrame()
    d = df.copy()
    d["period"] = add_period(d, freq)
    g = agg(d, ["period"]).sort_values("period")
    g["rev_growth_%"] = g.revenue.pct_change() * 100
    g["vol_growth_%"] = g.volume_kg.pct_change() * 100
    lag = {"Daily": 1, "Weekly": 52, "Monthly": 12, "Quarterly": 4, "Half-Yearly": 2, "Annually": 1}[freq]
    g["yoy_%"] = (g.revenue / g.revenue.shift(lag) - 1) * 100 if len(g) > lag else np.nan
    return g


def inr(x):
    if x is None or pd.isna(x):
        return "—"
    ax = abs(x)
    if ax >= 1e7:
        return f"₹{x/1e7:,.2f} Cr"
    if ax >= 1e5:
        return f"₹{x/1e5:,.2f} L"
    if ax >= 1e3:
        return f"₹{x/1e3:,.1f} K"
    return f"₹{x:,.0f}"


def qty(x, unit="kg"):
    if pd.isna(x):
        return "—"
    if unit == "kg":
        return f"{x/1000:,.1f} MT" if abs(x) >= 1000 else f"{x:,.0f} kg"
    return f"{x:,.0f} u"


# ─────────────────────────────────────────────────────────────────────────────
# 5. INSIGHT / STRATEGY ENGINE
# ─────────────────────────────────────────────────────────────────────────────
def generate_insights(sales, rm_prices, clients, targets):
    out = []
    if sales.empty:
        return pd.DataFrame(columns=["Priority", "Area", "Finding", "Recommended Action", "Expected Impact"])

    today = sales.date.max()
    d90 = sales[sales.date > today - pd.Timedelta(days=90)]
    d_prev = sales[(sales.date <= today - pd.Timedelta(days=90)) &
                   (sales.date > today - pd.Timedelta(days=180))]

    # 1. RM inflation
    rp = rm_prices.copy()
    if not rp.empty:
        rp["date"] = pd.to_datetime(rp.date)
        for rmid, g in rp.groupby("rm_id"):
            g = g.sort_values("date")
            last30 = g[g.date > g.date.max() - pd.Timedelta(days=30)].price_per_unit.mean()
            prev30 = g[(g.date <= g.date.max() - pd.Timedelta(days=30)) &
                       (g.date > g.date.max() - pd.Timedelta(days=60))].price_per_unit.mean()
            if prev30 and last30 / prev30 - 1 > 0.03:
                nm = read_sql("SELECT name FROM raw_materials WHERE rm_id=?", (int(rmid),)).name.iloc[0]
                out.append({
                    "Priority": "🔴 High", "Area": "Raw Material Cost",
                    "Finding": f"{nm} up {((last30/prev30)-1)*100:.1f}% in last 30 days (₹{last30:.2f} vs ₹{prev30:.2f}).",
                    "Recommended Action": "Forward-contract 45–60 days of cover; trigger price-revision clause "
                                          "with top 10 B2B clients; evaluate 2nd-source mandi.",
                    "Expected Impact": "Protects 1.5–3.0 pts of gross margin"})

    # 2. Low-margin SKUs
    pm = agg(sales, ["name", "category"])
    for r in pm[pm.gm_pct < 12].itertuples():
        out.append({
            "Priority": "🟠 Medium", "Area": "Product Profitability",
            "Finding": f"{r.name} gross margin only {r.gm_pct:.1f}% (₹{r.revenue/1e5:,.1f} L revenue).",
            "Recommended Action": "Re-price by 3–5%, renegotiate wheat sourcing for this SKU, or shift "
                                  "push-mix to higher-margin SKUs.",
            "Expected Impact": f"+{inr(r.revenue*0.04)} if 4% price correction is absorbed"})

    # 3. Declining products QoQ
    if not d90.empty and not d_prev.empty:
        cur = d90.groupby("name").revenue.sum()
        pre = d_prev.groupby("name").revenue.sum()
        for nm in cur.index.intersection(pre.index):
            if pre[nm] > 0 and cur[nm] / pre[nm] - 1 < -0.08:
                out.append({
                    "Priority": "🟠 Medium", "Area": "Sales Decline",
                    "Finding": f"{nm} revenue down {(cur[nm]/pre[nm]-1)*100:.1f}% last 90d vs prior 90d.",
                    "Recommended Action": "Run channel audit: distributor stock, secondary sales, competitor "
                                          "price gap, shelf availability. Launch a targeted trade scheme.",
                    "Expected Impact": "Arrests decline; 5–8% volume recovery feasible"})

    # 4. State performance
    sm = agg(sales, ["state"])
    if not sm.empty:
        tot = sm.revenue.sum()
        sm["share"] = sm.revenue / tot * 100
        for r in sm[(sm.share < 3) & (sm.gm_pct > sm.gm_pct.median())].itertuples():
            out.append({
                "Priority": "🟢 Opportunity", "Area": "Geographic Expansion",
                "Finding": f"{r.state}: only {r.share:.1f}% of revenue but healthy {r.gm_pct:.1f}% GM.",
                "Recommended Action": "Appoint 1–2 focused distributors, add e-commerce/quick-commerce "
                                      "fulfilment, run a 90-day regional sampling campaign.",
                "Expected Impact": f"Realistic path to {r.share*2:.1f}% share = {inr(tot*r.share/100)}"})

    # 5. Client churn risk (top clients silent > 45 days)
    if not clients.empty:
        last_order = sales.groupby("client_id").date.max()
        top_clients = sales.groupby("client_id").revenue.sum().nlargest(15).index
        for cid in top_clients:
            gap = (today - last_order.get(cid, today - pd.Timedelta(days=365))).days
            if gap > 45:
                nm = clients.loc[clients.client_id == cid, "name"]
                nm = nm.iloc[0] if len(nm) else f"Client {cid}"
                out.append({
                    "Priority": "🔴 High", "Area": "Client Retention",
                    "Finding": f"Top-15 client '{nm}' has not ordered for {gap} days.",
                    "Recommended Action": "Schedule a visit/call this week; check competitor entry, "
                                          "credit issues, or stock pile-up at their end.",
                    "Expected Impact": "Protects a key revenue account from churn"})

    # 6. Concentration risk
    cc = sales.groupby("client_id").revenue.sum().sort_values(ascending=False)
    if len(cc) > 5:
        top5 = cc.head(5).sum() / cc.sum() * 100
        if top5 > 40:
            out.append({
                "Priority": "🟠 Medium", "Area": "Risk",
                "Finding": f"Top-5 clients contribute {top5:.1f}% of revenue — high concentration.",
                "Recommended Action": "Build a mid-tier client acquisition plan (20 new accounts/quarter) "
                                      "and grow modern-trade + e-commerce mix.",
                "Expected Impact": "Reduces revenue volatility and negotiating pressure"})

    # 7. Discount leakage
    if not d90.empty:
        disc = (d90.discount_pct * d90.revenue).sum() / max(d90.revenue.sum(), 1)
        if disc > 5:
            out.append({
                "Priority": "🟠 Medium", "Area": "Pricing Discipline",
                "Finding": f"Average effective discount is {disc:.1f}% — above the 5% guardrail.",
                "Recommended Action": "Move from flat discounts to performance-linked schemes "
                                      "(volume slabs, timely-payment rebate).",
                "Expected Impact": f"~{inr(d90.revenue.sum()*0.015)} margin recovery at 1.5 pt saving"})

    # 8. Returns / quality
    if not d90.empty:
        rr = d90.returns_units.sum() / max(d90.qty_units.sum(), 1) * 100
        if rr > 1.2:
            out.append({
                "Priority": "🔴 High", "Area": "Quality",
                "Finding": f"Return rate {rr:.2f}% in last 90 days.",
                "Recommended Action": "Trace batch numbers from production table, tighten moisture/sieving "
                                      "QC, and audit packaging seal integrity.",
                "Expected Impact": "Reduces returns cost and protects brand equity"})

    # 9. Target gap
    if not targets.empty:
        sales_q = sales.assign(q=sales.date.dt.to_period("Q").astype(str))
        last_q = sorted(sales_q.q.unique())[-1]
        act = sales_q[sales_q.q == last_q].revenue.sum()
        tgt = targets[(targets.period == last_q) & (targets.metric == "Revenue")]
        if len(tgt):
            tv = tgt.target_value.iloc[0]
            gap = (act / tv - 1) * 100
            if gap < 0:
                out.append({
                    "Priority": "🟠 Medium", "Area": "Targets",
                    "Finding": f"{last_q} revenue {inr(act)} vs target {inr(tv)} ({gap:+.1f}%).",
                    "Recommended Action": "Deploy last-mile push: distributor stock-loading scheme, "
                                          "modern-trade endcaps, and quick-commerce visibility ads.",
                    "Expected Impact": f"{inr(tv-act)} gap to close"})

    return pd.DataFrame(out)


PLAYBOOK = """
### 📈 Strategy Playbook — what the top wheat companies actually do

**1. Sourcing & Cost (protects 3–6 pts margin)**
- Track mandi prices *daily* vs MSP; buy in the harvest window (Mar–May) for the lean season (Aug–Oct).
- Maintain 45–60 days of wheat cover; use forward contracts with FPOs for Sharbati/Lokwan.
- Blend wheat grades (Sharbati + Lokwan) to hit target protein/gluten at lower cost — "least-cost formulation".

**2. Product & Portfolio**
- Anchor SKU (5 kg atta) for volume; premium SKUs (multigrain, millet, sugar-free) for margin.
- By-products (bran/chokar) are pure-margin — sell to feed mills on annual contracts.
- Introduce 1–2 SKUs per year per category (sooji/rawa/dalia) to raise per-outlet basket value.

**3. Pricing & Trade**
- Price ladder: MRP → trade price → distributor margin (6–8%) → retailer margin (12–18%).
- Shift from flat discount to **volume slabs + timely-payment rebate** (protects price image).
- Review pricing whenever wheat moves >3% in 30 days.

**4. Distribution**
- Deepen low-share/high-margin states (see Geographic Expansion insight above).
- Modern trade + e-commerce/quick-commerce = brand visibility; general trade = volume.
- 2 distributors per district minimum to avoid single-point dependency.

**5. Brand & Marketing**
- "Chakki-fresh" / "100% atta, no maida" messaging wins on trust — reinforce with pack copy + reels.
- Regional language packs and regional influencers outperform national spends in Tier-2/3.
- Sampling at modern-trade outlets converts 15–20% of trials into repeat.

**6. Customer & CRM**
- Joint Business Plans (JBP) with top-10 distributors: quarterly targets, shelf share, ROI.
- 45-day silence rule → auto-flag churn risk (built into this dashboard).
- Log every interaction and sentiment; negative sentiment must be escalated within 48 hours.

**7. Operations & Quality**
- Track moisture % of incoming wheat — >12% means yield loss and shorter shelf life.
- Measure conversion yield: wheat → maida (~70–72%), sooji (~8–10%), bran (~12–14%).
- Monitor returns rate — anything above 1.2% is a QC signal.
"""


# ─────────────────────────────────────────────────────────────────────────────
# 6. UI
# ─────────────────────────────────────────────────────────────────────────────
def page_command_center(sales, rm_prices, clients):
    st.title("🌾 Command Center")
    if sales.empty:
        st.warning("No sales data. Go to **Data Entry** or reset the DB from **Admin**.")
        return

    freq = st.selectbox("Aggregation view", PERIODS, index=2, key="cc_freq")
    periods = sorted(sales.assign(p=add_period(sales, freq)).p.unique())
    sel = st.select_slider("Period", options=periods, value=periods[-1], key="cc_period")
    view = sales[add_period(sales, freq) == sel]
    prev_idx = periods.index(sel) - 1
    prev = sales[add_period(sales, freq) == periods[prev_idx]] if prev_idx >= 0 else pd.DataFrame()

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    rev = view.revenue.sum()
    g = (rev / prev.revenue.sum() - 1) * 100 if len(prev) and prev.revenue.sum() else np.nan
    c1.metric("Revenue", inr(rev), f"{g:+.1f}%" if not pd.isna(g) else None)
    c2.metric("Volume", qty(view.volume_kg.sum()))
    gm = view.gross_profit.sum() / rev * 100 if rev else 0
    c3.metric("Gross Margin", f"{gm:.1f}%")
    c4.metric("Wheat consumed", qty(view.volume_kg.sum() * 1.03))
    c5.metric("Realisation", f"₹{view.revenue.sum()/max(view.volume_kg.sum(),1):.2f}/kg")
    c6.metric("Active clients", view.client_id.nunique())

    st.divider()
    left, right = st.columns([2, 1])
    with left:
        gdf = growth(sales, freq)
        fig = go.Figure()
        fig.add_bar(x=gdf.period, y=gdf.revenue, name="Revenue", marker_color="#c8a24a")
        fig.add_scatter(x=gdf.period, y=gdf.revenue.rolling(3, min_periods=1).mean(),
                        name="3-pt trend", line=dict(color="#2b6cb0", width=3))
        fig.update_layout(title=f"Revenue trend — {freq}", height=340,
                          margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
    with right:
        st.subheader("Top 5 products")
        st.dataframe(agg(view, ["name"]).nlargest(5, "revenue")[["name", "revenue", "gm_pct"]]
                     .assign(revenue=lambda d: d.revenue.map(inr)), width="stretch", hide_index=True)

    st.subheader("🚨 Live insights")
    ins = generate_insights(sales, rm_prices, clients, load("targets"))
    if ins.empty:
        st.success("No critical alerts — all key metrics within guardrails.")
    else:
        st.dataframe(ins, width="stretch", hide_index=True)


def page_raw_materials(rm_prices, rms):
    st.title("🌾 Raw Material & Price Tracker")
    if rms.empty:
        st.info("No raw materials defined.")
        return
    rp = rm_prices.copy()
    rp["date"] = pd.to_datetime(rp.date)
    rp = rp.merge(rms[["rm_id", "name", "unit", "supplier", "lead_time_days"]], on="rm_id")

    tabs = st.tabs(["Price trends", "Price summary", "Purchases vs consumption", "MSP benchmark"])

    with tabs[0]:
        sel = st.multiselect("Materials", sorted(rp.name.unique()), default=list(rp.name.unique())[:3])
        if sel:
            d = rp[rp.name.isin(sel)]
            fig = px.line(d, x="date", y="price_per_unit", color="name",
                          title="Raw material price movement (₹/unit)", markers=False)
            fig.update_layout(height=420, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, width="stretch")

    with tabs[1]:
        rows = []
        for nm, g in rp.groupby("name"):
            g = g.sort_values("date")
            last = g.price_per_unit.iloc[-1]
            a30 = g[g.date > g.date.max() - pd.Timedelta(days=30)].price_per_unit.mean()
            a90 = g[g.date > g.date.max() - pd.Timedelta(days=90)].price_per_unit.mean()
            unit = g.unit.iloc[0]
            rows.append({"Material": nm, "Unit": unit, "Latest": round(last, 2),
                         "30d avg": round(a30, 2), "90d avg": round(a90, 2),
                         "Δ vs 30d %": round((last / a30 - 1) * 100, 2) if a30 else None,
                         "Δ vs 90d %": round((last / a90 - 1) * 100, 2) if a90 else None,
                         "Volatility (30d σ%)": round(g.tail(6).price_per_unit.pct_change().std() * 100, 2),
                         "Lead time (d)": int(g.lead_time_days.iloc[0])})
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.caption("Rule of thumb: when Δ vs 30d > +3%, trigger a price-review and extend cover.")

    with tabs[2]:
        wheat_ids = rms[rms.unit == "kg"].rm_id.tolist()
        w = rp[rp.rm_id.isin(wheat_ids)].groupby("date").qty_purchased.sum().reset_index()
        sales = load_sales()
        cons = (sales.assign(date=sales.date.dt.to_period("W").dt.start_time)
                     .groupby("date").volume_kg.sum().reset_index()) if not sales.empty else pd.DataFrame()
        fig = go.Figure()
        fig.add_bar(x=w.date, y=w.qty_purchased, name="Purchased (kg)", marker_color="#9ec27a")
        if not cons.empty:
            fig.add_scatter(x=cons.date, y=cons.volume_kg * 1.03, name="Consumed (kg, est.)",
                            line=dict(color="#c0392b", width=3))
        fig.update_layout(title="Wheat purchased vs consumed", height=400,
                          margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")

    with tabs[3]:
        y = st.selectbox("Marketing year", sorted(MSP_WHEAT.keys(), reverse=True))
        msp = MSP_WHEAT[y]
        wheat = rp[rp.unit == "kg"]
        if wheat.empty:
            st.info("No wheat purchase records.")
        else:
            latest = wheat.sort_values("date").groupby("name").price_per_unit.last() * 100  # ₹/quintal
            cmp = pd.DataFrame({"Material": latest.index,
                                "Latest ₹/q": latest.values.round(0),
                                "MSP ₹/q": msp})
            cmp["vs MSP %"] = ((cmp["Latest ₹/q"] / msp - 1) * 100).round(1)
            st.dataframe(cmp, width="stretch", hide_index=True)
            st.caption(f"Indicative MSP {y}: ₹{msp}/quintal. Update `MSP_WHEAT` in code from CACP notifications.")


def page_products(sales, products, bom, rms):
    st.title("📦 Products, BOM & Cost Build-up")
    cm = build_cost_matrix()
    if cm.empty or products.empty:
        st.info("Add products and BOM to see cost build-up.")
        return

    latest_cost = cm.iloc[-1]
    rows = []
    for r in products.itertuples():
        uc = latest_cost.get(r.product_id, np.nan)
        margin = (r.mrp - uc) / r.mrp * 100 if r.mrp and not pd.isna(uc) else np.nan
        rows.append({"Product": r.name, "Category": r.category, "Pack (kg)": r.pack_size_kg,
                     "MRP": r.mrp, "RM cost/unit": round(uc, 2) if not pd.isna(uc) else None,
                     "Gross margin %": round(margin, 1) if not pd.isna(margin) else None,
                     "₹/kg cost": round(uc / r.pack_size_kg, 2) if r.pack_size_kg else None})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    st.divider()
    st.subheader("BOM explorer")
    prod = st.selectbox("Product", products.name.tolist())
    pid = int(products.loc[products.name == prod, "product_id"].iloc[0])
    b = bom[bom.product_id == pid].merge(rms[["rm_id", "name", "unit"]], on="rm_id")
    if b.empty:
        st.info("No BOM lines for this product.")
        return
    rm_prices = load("rm_prices")
    rm_prices["date"] = pd.to_datetime(rm_prices.date)
    latest_px = rm_prices.sort_values("date").groupby("rm_id").price_per_unit.last()
    b["₹/unit"] = b.rm_id.map(latest_px).round(2)
    b["Cost/unit"] = (b.qty_per_unit * b["₹/unit"]).round(2)
    b["% of cost"] = (b["Cost/unit"] / b["Cost/unit"].sum() * 100).round(1)
    c1, c2 = st.columns([1, 1])
    with c1:
        st.dataframe(b[["name", "qty_per_unit", "unit", "₹/unit", "Cost/unit", "% of cost"]]
                     .rename(columns={"name": "Material", "qty_per_unit": "Qty/unit",
                                      "unit": "UoM"}), width="stretch", hide_index=True)
        st.metric("Total RM cost / unit", f"₹{b['Cost/unit'].sum():,.2f}")
    with c2:
        fig = px.pie(b, names="name", values="Cost/unit", title="Cost composition", hole=0.45)
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")

    st.divider()
    st.subheader("Selling price vs RM cost — last 180 days")
    if not sales.empty:
        s = sales[sales.date > sales.date.max() - pd.Timedelta(days=180)]
        d = s.assign(p=s.date.dt.to_period("M").astype(str)).groupby(["p", "name"]).agg(
            real=("revenue", "sum"), vol=("volume_kg", "sum"),
            cost=("rm_cost", "sum")).reset_index()
        d["₹/kg realisation"] = d.real / d.vol.replace(0, np.nan)
        d["₹/kg cost"] = d.cost / d.vol.replace(0, np.nan)
        pick = st.selectbox("Product", sorted(d.name.unique()), key="pvcost")
        dd = d[d.name == pick]
        fig = go.Figure()
        fig.add_scatter(x=dd.p, y=dd["₹/kg realisation"], name="Realisation", line=dict(color="#2b6cb0", width=3))
        fig.add_scatter(x=dd.p, y=dd["₹/kg cost"], name="RM cost", line=dict(color="#c0392b", width=3))
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, width="stretch")


def page_sales(sales):
    st.title("📊 Sales Analytics")
    if sales.empty:
        return
    freq = st.selectbox("View by", PERIODS, index=2, key="sa_freq")
    g = growth(sales, freq)
    st.dataframe(g.assign(revenue=lambda d: d.revenue.map(inr),
                          gp=lambda d: d.gp.map(inr),
                          gm_pct=lambda d: d.gm_pct.round(1),
                          **{"rev_growth_%": lambda d: d["rev_growth_%"].round(1),
                             "vol_growth_%": lambda d: d["vol_growth_%"].round(1),
                             "yoy_%": lambda d: d["yoy_%"].round(1)}),
                 width="stretch", hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(g, x="period", y="revenue", title=f"Revenue — {freq}", color="gm_pct",
                     color_continuous_scale="YlOrBr")
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
    with c2:
        fig = px.line(g, x="period", y="realisation_per_kg", markers=True,
                      title="Realisation (₹/kg)")
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")

    st.subheader("Product × Period matrix (revenue)")
    sales["p"] = add_period(sales, freq)
    pv = sales.pivot_table(index="name", columns="p", values="revenue", aggfunc="sum").fillna(0)
    st.dataframe(pv.map(lambda v: inr(v)), width="stretch")

    st.subheader("Channel mix")
    ch = agg(sales, ["channel"])
    c1, c2 = st.columns([1, 1])
    with c1:
        st.plotly_chart(px.pie(ch, names="channel", values="revenue", hole=0.45),
                        width="stretch")
    with c2:
        st.dataframe(ch[["channel", "revenue", "gm_pct", "orders"]]
                     .assign(revenue=lambda d: d.revenue.map(inr),
                             gm_pct=lambda d: d.gm_pct.round(1)),
                     width="stretch", hide_index=True)


def page_states_clients(sales, clients, inter, calls, feedback, products):
    st.title("🗺️ State & Client 360")
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "State performance", "Client 360", "Interaction log",
        "Daily call tracker", "Demand by region"])

    with tab1:
        sm = agg(sales, ["state"]).sort_values("revenue", ascending=False)
        sm["share_%"] = (sm.revenue / sm.revenue.sum() * 100).round(1)
        c1, c2 = st.columns([1.2, 1])
        with c1:
            fig = px.bar(sm, x="state", y="revenue", color="gm_pct",
                         color_continuous_scale="Teal", title="Revenue by state")
            fig.update_layout(height=380, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, width="stretch")
        with c2:
            st.dataframe(sm[["state", "revenue", "share_%", "gm_pct", "orders"]]
                         .assign(revenue=lambda d: d.revenue.map(inr),
                                 gm_pct=lambda d: d.gm_pct.round(1)),
                         width="stretch", hide_index=True)

        st.subheader("State × Month heatmap")
        sales["m"] = sales.date.dt.to_period("M").astype(str)
        hm = sales.pivot_table(index="state", columns="m", values="revenue", aggfunc="sum").fillna(0)
        st.plotly_chart(px.imshow(hm, aspect="auto", color_continuous_scale="YlGnBu",
                                  labels=dict(color="Revenue")), width="stretch")

    with tab2:
        last = sales.groupby("client_id").date.max()
        rev = sales.groupby("client_id").agg(revenue=("revenue", "sum"),
                                             orders=("sale_id", "nunique"),
                                             gp=("gross_profit", "sum"))
        d = clients.merge(rev, left_on="client_id", right_index=True, how="left")
        d["revenue"] = d.revenue.fillna(0)
        d["last_order"] = d.client_id.map(last)
        d["days_silent"] = d.last_order.apply(
            lambda value: (sales.date.max() - pd.to_datetime(value)).days
            if pd.notna(value) else 365
        )
        d["gm_%"] = np.where(d.revenue > 0, d.gp.fillna(0) / d.revenue * 100, 0).round(1)
        d["avg_order"] = (d.revenue / d.orders.replace(0, np.nan)).fillna(0)
        d["share_%"] = (d.revenue / d.revenue.sum() * 100).round(1)
        d["risk"] = np.where(d.days_silent > 45, "🔴 Churn risk",
                             np.where(d.days_silent > 25, "🟠 Watch", "🟢 Active"))
        show = d[["name", "type", "state", "revenue", "share_%", "orders", "avg_order",
                  "gm_%", "days_silent", "risk"]].sort_values("revenue", ascending=False)
        st.dataframe(show.assign(revenue=lambda x: x.revenue.map(inr),
                                 avg_order=lambda x: x.avg_order.map(inr)),
                     width="stretch", hide_index=True)
        st.download_button("⬇️ Download client 360 (CSV)", show.to_csv(index=False).encode(),
                           "client_360.csv", "text/csv")

    with tab3:
        if inter.empty:
            st.info("No interactions logged yet.")
        else:
            i = inter.merge(clients[["client_id", "name", "state"]], on="client_id", how="left")
            i = i.sort_values("date", ascending=False)
            f1, f2 = st.columns(2)
            sent = f1.multiselect("Sentiment", sorted(i.sentiment.dropna().unique()),
                                  default=list(i.sentiment.dropna().unique()))
            mode = f2.multiselect("Mode", sorted(i["mode"].dropna().unique()),
                                  default=list(i["mode"].dropna().unique()))
            st.dataframe(i[i.sentiment.isin(sent) & i["mode"].isin(mode)]
                         [["date", "name", "state", "mode", "topic", "sentiment", "next_action", "follow_up_date"]],
                         width="stretch", hide_index=True)
            st.plotly_chart(px.histogram(i, x="sentiment", color="sentiment",
                                         title="Sentiment distribution"),
                            width="stretch")

    with tab4:
        if calls.empty:
            st.info("No daily calls recorded yet.")
        else:
            call_log = calls.merge(
                clients[["client_id", "name", "state", "city", "region", "phone"]],
                on="client_id", how="left"
            ).sort_values(["follow_up_date", "date"], ascending=[True, False])
            today = dt.date.today()
            call_log["follow_up_date"] = pd.to_datetime(call_log.follow_up_date, errors="coerce")
            due = call_log[
                (call_log.call_status != "Completed") &
                (call_log.follow_up_date.dt.date <= today)
            ]
            c1, c2, c3 = st.columns(3)
            c1.metric("Calls due today / overdue", len(due))
            c2.metric("Calls scheduled", len(call_log[call_log.call_status != "Completed"]))
            c3.metric("Completed calls", len(call_log[call_log.call_status == "Completed"]))
            st.subheader("Today's and overdue call list")
            if due.empty:
                st.success("No calls are overdue.")
            else:
                st.dataframe(due[["follow_up_date", "name", "contacted_person", "phone", "state",
                                  "city", "mode", "call_status", "next_action", "notes"]],
                             width="stretch", hide_index=True)
            st.subheader("Recent call history")
            st.dataframe(call_log[["date", "name", "state", "city", "mode", "contacted_person",
                                   "call_status", "next_action", "follow_up_date", "notes"]],
                         width="stretch", hide_index=True)

    with tab5:
        if feedback.empty:
            st.info("No daily demand feedback recorded yet.")
        else:
            demand = feedback.merge(
                clients[["client_id", "name", "state", "region", "city"]],
                on="client_id", how="left", suffixes=("", "_client")
            ).merge(products[["product_id", "name"]], on="product_id", how="left")
            demand["state"] = demand["state"].fillna(demand["state_client"])
            demand["region"] = demand["region"].fillna(demand["region_client"])
            demand["city"] = demand["city"].fillna(demand["city_client"])
            demand["date"] = pd.to_datetime(demand.date)
            c1, c2, c3 = st.columns(3)
            c1.metric("Demand units reported", f"{demand.demand_units.sum():,.0f}")
            c2.metric("Active feedback states", demand.state.nunique())
            c3.metric("Most active region",
                      demand.groupby("region").demand_units.sum().idxmax()
                      if demand.region.notna().any() else "—")

            region_product = demand.groupby(["region", "name"], dropna=False).demand_units.sum().reset_index()
            chart_state = demand.groupby("state").demand_units.sum().reset_index()
            chart_region = demand.groupby("region").demand_units.sum().reset_index()

            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(px.bar(chart_state, x="state", y="demand_units",
                                       title="Demand units reported by state"),
                                width="stretch")
            with c2:
                st.plotly_chart(px.bar(chart_region, x="region", y="demand_units",
                                       title="Demand units reported by region"),
                                width="stretch")

            st.subheader("Product demand by region")
            st.plotly_chart(px.bar(region_product, x="region", y="demand_units", color="name",
                                   barmode="group", title="Demand by region and product"),
                            width="stretch")
            st.dataframe(demand[["date", "name", "state", "region", "city", "demand_units",
                                 "demand_level", "feedback", "competitor"]]
                         .sort_values("date", ascending=False),
                         width="stretch", hide_index=True)


def page_crm(products):
    st.title("📇 Lead Intake & CRM Pipeline")
    st.caption("Capture every inquiry, keep its original source, set follow-ups, and convert qualified leads into clients.")
    prospects = load("prospects")
    source_tab, import_tab, pipeline_tab = st.tabs(["Add inquiry", "Import leads", "Lead pipeline"])
    product_names = products.name.tolist() if not products.empty else ["—"]

    with source_tab:
        with st.form("f_prospect", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            name = c1.text_input("Client / business name *")
            phone = c2.text_input("Phone number")
            contact = c3.text_input("Contact person")
            c4, c5, c6 = st.columns(3)
            source = c4.selectbox("How did this lead reach you?", LEAD_SOURCES)
            product = c5.selectbox("Product interest", product_names)
            requirement = c6.text_input("Requirement / inquiry *")
            c7, c8, c9 = st.columns(3)
            state = c7.selectbox("State", STATES, key="lead_state")
            region = c8.selectbox("Region", REGIONS,
                                  index=REGIONS.index(STATE_REGION.get(state, "North")))
            city = c9.text_input("City / market")
            c10, c11, c12 = st.columns(3)
            expected_units = c10.number_input("Expected quantity (units)", min_value=0.0, step=1.0)
            follow_up = c11.date_input("Next follow-up", dt.date.today(), key="lead_follow_up")
            status = c12.selectbox("Lead status", ["New", "Contacted", "Qualified", "Proposal sent", "Won", "Lost"])
            notes = st.text_area("Additional notes")
            if st.form_submit_button("Save inquiry"):
                if not name.strip() or not requirement.strip():
                    st.error("Enter both a client name and requirement.")
                else:
                    with db() as c:
                        c.execute(
                            "INSERT INTO prospects(created_date,name,phone,contact_person,source,requirement,"
                            "product_interest,expected_units,state,region,city,status,follow_up_date,notes) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (str(dt.date.today()), name.strip(), phone.strip(), contact.strip(), source,
                             requirement.strip(), product if product != "—" else "", expected_units,
                             state, region, city.strip(), status, str(follow_up), notes.strip())
                        )
                    st.success("Inquiry saved to the CRM pipeline.")

    with import_tab:
        st.write("Upload a CSV or Excel workbook from a referral partner, trade fair, marketplace, website export, or another system.")
        st.caption("Required: client_name/name and requirement. Optional: phone/phone_no, source, contact_person, product/product_demanded, expected_units, state, region, city, status, follow_up_date, notes. Keep phone numbers as text to preserve leading zeroes.")
        template = pd.DataFrame(columns=[
            "client_name", "phone", "contact_person", "source", "requirement",
            "product_demanded", "expected_units", "state", "region", "city",
            "status", "follow_up_date", "notes",
        ])
        st.download_button("Download lead import template", template.to_csv(index=False).encode("utf-8"),
                           "lead_import_template.csv", "text/csv")
        uploaded = st.file_uploader("Lead list (.csv, .xlsx)", type=["csv", "xlsx"], key="lead_upload")
        if uploaded is not None:
            try:
                imported = (pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv")
                            else pd.read_excel(uploaded))
                imported.columns = [str(column).strip().lower().replace(" ", "_") for column in imported.columns]
                aliases = {
                    "client_name": "name", "business_name": "name", "phone_no": "phone",
                    "mobile": "phone", "mobile_no": "phone", "product": "product_interest",
                    "product_demanded": "product_interest", "requirement_details": "requirement",
                    "quantity": "expected_units", "demand": "requirement", "lead_source": "source",
                    "contact": "contact_person", "followup_date": "follow_up_date",
                }
                imported = imported.rename(columns={key: value for key, value in aliases.items()
                                                    if key in imported.columns and value not in imported.columns})
                st.dataframe(imported.head(20), width="stretch", hide_index=True)
                if "name" not in imported.columns or "requirement" not in imported.columns:
                    st.error("The file must contain client_name (or name) and requirement columns.")
                elif st.button("Import valid leads", key="import_leads"):
                    def text_value(row, column, default=""):
                        value = row.get(column, default)
                        return default if pd.isna(value) else str(value).strip()

                    clients_now = load("clients")
                    prospects_now = load("prospects")
                    known_phones = {
                        "".join(ch for ch in str(value) if ch.isdigit())
                        for value in list(clients_now.phone.dropna()) +
                                     list(prospects_now.phone.dropna())
                        if str(value).strip()
                    }
                    inserted, skipped = 0, 0
                    with db() as c:
                        for row in imported.to_dict("records"):
                            lead_name = text_value(row, "name")
                            requirement_value = text_value(row, "requirement")
                            phone_value = text_value(row, "phone")
                            digits = "".join(ch for ch in phone_value if ch.isdigit())
                            if not lead_name or not requirement_value or (digits and digits in known_phones):
                                skipped += 1
                                continue
                            state_value = text_value(row, "state")
                            source_value = text_value(row, "source", "Imported list") or "Imported list"
                            if source_value not in LEAD_SOURCES:
                                source_value = f"Other: {source_value}"[:100]
                            expected = pd.to_numeric(row.get("expected_units", 0), errors="coerce")
                            followup_value = text_value(row, "follow_up_date")
                            if followup_value:
                                parsed_date = pd.to_datetime(followup_value, errors="coerce")
                                followup_value = str(parsed_date.date()) if pd.notna(parsed_date) else ""
                            c.execute(
                                "INSERT INTO prospects(created_date,name,phone,contact_person,source,requirement,"
                                "product_interest,expected_units,state,region,city,status,follow_up_date,notes) "
                                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                (str(dt.date.today()), lead_name, phone_value,
                                 text_value(row, "contact_person"), source_value, requirement_value,
                                 text_value(row, "product_interest"),
                                 float(expected) if pd.notna(expected) else 0,
                                 state_value, text_value(row, "region"),
                                 text_value(row, "city"),
                                 text_value(row, "status", "New") or "New",
                                 followup_value, text_value(row, "notes"))
                            )
                            if digits:
                                known_phones.add(digits)
                            inserted += 1
                    st.success(f"Imported {inserted} leads; skipped {skipped} rows (missing required fields or duplicate phone).")
            except (ValueError, OSError, pd.errors.ParserError) as error:
                st.error(f"Could not read the uploaded file: {error}")

    with pipeline_tab:
        if prospects.empty:
            st.info("No leads yet. Add an inquiry or import a CSV/Excel lead list.")
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Total leads", len(prospects))
            c2.metric("Open leads", int((~prospects.status.isin(["Won", "Lost"])).sum()))
            c3.metric("Follow-ups due", int(
                ((pd.to_datetime(prospects.follow_up_date, errors="coerce").dt.date <= dt.date.today()) &
                 (~prospects.status.isin(["Won", "Lost"]))).sum()
            ))
            source_counts = prospects.groupby("source", dropna=False).size().reset_index(name="leads")
            st.plotly_chart(px.bar(source_counts, x="source", y="leads", title="Lead source performance"),
                            width="stretch")
            st.dataframe(prospects.sort_values(["follow_up_date", "created_date"], ascending=[True, False]),
                         width="stretch", hide_index=True)

            convertible = prospects[prospects.converted_client_id.isna()]
            lead_choices = {
                f"{row['name']} | {row['phone'] or 'no phone'} | {row['requirement'][:50]}":
                int(row["prospect_id"])
                for _, row in prospects.iterrows()
            }
            with st.form("f_update_lead"):
                selected_lead_label = st.selectbox("Update lead record", list(lead_choices))
                lead_row = prospects[prospects.prospect_id == lead_choices[selected_lead_label]].iloc[0]
                c1, c2 = st.columns(2)
                updated_status = c1.selectbox(
                    "Pipeline status",
                    ["New", "Contacted", "Qualified", "Proposal sent", "Won", "Lost"],
                    index=(["New", "Contacted", "Qualified", "Proposal sent", "Won", "Lost"]
                           .index(lead_row.status)
                           if lead_row.status in ["New", "Contacted", "Qualified", "Proposal sent", "Won", "Lost"]
                           else 0)
                )
                updated_follow_up = c2.date_input(
                    "Next follow-up",
                    value=(pd.to_datetime(lead_row.follow_up_date).date()
                           if pd.notna(lead_row.follow_up_date) and str(lead_row.follow_up_date).strip()
                           else dt.date.today()),
                    key="update_lead_followup"
                )
                updated_notes = st.text_area("Update notes", value=str(lead_row.notes or ""),
                                             key="update_lead_notes")
                if st.form_submit_button("Save lead update"):
                    with db() as c:
                        c.execute("UPDATE prospects SET status=?,follow_up_date=?,notes=? WHERE prospect_id=?",
                                  (updated_status, str(updated_follow_up), updated_notes.strip(),
                                   lead_choices[selected_lead_label]))
                    st.success("Lead status and follow-up updated.")

            if not convertible.empty:
                choices = {
                    f"{row['name']} | {row['phone'] or 'no phone'} | {row['requirement'][:50]}":
                    int(row["prospect_id"])
                    for _, row in convertible.iterrows()
                }
                with st.form("f_convert_lead"):
                    selected = st.selectbox("Convert qualified lead to client", list(choices))
                    client_type = st.selectbox("Client type", CLIENT_TYPES, key="lead_client_type")
                    if st.form_submit_button("Convert to client"):
                        lead = convertible[convertible.prospect_id == choices[selected]].iloc[0]
                        with db() as c:
                            cursor = c.execute(
                                "INSERT INTO clients(name,type,state,city,contact_person,phone,since,credit_days,region) "
                                "VALUES(?,?,?,?,?,?,?,?,?)",
                                (lead["name"], client_type, lead["state"], lead["city"],
                                 lead["contact_person"], lead["phone"], str(dt.date.today()), 0, lead["region"])
                            )
                            c.execute("UPDATE prospects SET converted_client_id=?,status='Won' WHERE prospect_id=?",
                                      (cursor.lastrowid, int(lead["prospect_id"])))
                        st.success("Lead converted to a client.")


def page_operations(products):
    st.title("🏭 Mill Operations & Maintenance")
    machines = load("machines")
    machine_logs = load("machine_logs")
    work_orders = load("maintenance_work_orders")
    labour = load("labour_logs")
    utilities = load("utility_logs")
    production = load("production")

    tabs = st.tabs(["Operations dashboard", "Machine register", "Shift / production log",
                    "Maintenance", "Labour & utilities"])

    with tabs[0]:
        open_orders = work_orders[~work_orders.status.isin(["Completed", "Cancelled"])] \
            if not work_orders.empty else work_orders
        start_col, end_col = st.columns(2)
        default_end = dt.date.today()
        default_start = default_end - dt.timedelta(days=29)
        start_date = start_col.date_input("Analysis from", default_start, key="ops_analysis_start")
        end_date = end_col.date_input("Analysis to", default_end, key="ops_analysis_end")
        if start_date > end_date:
            st.error("The start date must be on or before the end date.")

        def filter_period(frame, date_column):
            if frame.empty:
                return frame.copy()
            dates = pd.to_datetime(frame[date_column], errors="coerce")
            return frame.loc[dates.between(pd.Timestamp(start_date), pd.Timestamp(end_date))].copy()

        period_logs = filter_period(machine_logs, "date")
        period_production = filter_period(production, "date")
        period_utilities = filter_period(utilities, "date")
        period_labour = filter_period(labour, "date")
        machine_hours = period_logs.run_hours.sum() if not period_logs.empty else 0
        downtime_hours = period_logs.downtime_hours.sum() if not period_logs.empty else 0
        output_units = period_production.qty_units.sum() if not period_production.empty else 0
        electricity = period_utilities.electricity_kwh.sum() if not period_utilities.empty else 0
        labour_hours = (
            ((period_labour.employee_count + period_labour.contractor_count) *
             period_labour.hours_per_person).sum()
            if not period_labour.empty else 0
        )
        observed_hours = machine_hours + downtime_hours
        availability = machine_hours / observed_hours * 100 if observed_hours else None
        energy_per_unit = electricity / output_units if output_units else None
        overdue_orders = (
            open_orders[pd.to_datetime(open_orders.target_date, errors="coerce").dt.date < dt.date.today()]
            if not open_orders.empty else open_orders
        )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Production output (units)", f"{output_units:,.0f}")
        c2.metric("Machine run hours", f"{machine_hours:,.1f}")
        c3.metric("Logged uptime", f"{availability:.1f}%" if availability is not None else "—")
        c4.metric("Electricity (kWh)", f"{electricity:,.1f}")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Downtime hours", f"{downtime_hours:,.1f}")
        c2.metric("Labour-hours", f"{labour_hours:,.1f}")
        c3.metric("Energy per unit", f"{energy_per_unit:.3f} kWh/unit"
                  if energy_per_unit is not None else "—")
        c4.metric("Open / overdue work orders", f"{len(open_orders)} / {len(overdue_orders)}")
        st.caption("Logged uptime = recorded running hours ÷ (running + downtime hours). Energy intensity uses the plant meter and total produced units.")

        if start_date <= end_date:
            if not period_production.empty:
                product_output = period_production.merge(
                    products[["product_id", "name"]], on="product_id", how="left"
                )
                product_output = product_output.groupby("name", dropna=False).qty_units.sum() \
                    .reset_index().sort_values("qty_units", ascending=False)
                st.plotly_chart(px.bar(product_output, x="qty_units", y="name", orientation="h",
                                       title="Production output by product"),
                                width="stretch")

            if not period_logs.empty:
                log_machine = period_logs.merge(
                    machines[["machine_id", "name", "plant", "capacity_per_hour"]],
                    on="machine_id", how="left"
                )
                machine_summary = log_machine.groupby(
                    ["machine_id", "name", "plant", "capacity_per_hour"], dropna=False
                ).agg(
                    run_hours=("run_hours", "sum"),
                    downtime_hours=("downtime_hours", "sum"),
                    output_units=("output_units", "sum"),
                    machine_energy_kwh=("energy_kwh", "sum"),
                ).reset_index()
                observed = machine_summary.run_hours + machine_summary.downtime_hours
                machine_summary["uptime_%"] = np.where(
                    observed > 0, machine_summary.run_hours / observed * 100, np.nan
                )
                rated_output = machine_summary.run_hours * machine_summary.capacity_per_hour
                machine_summary["capacity_utilization_%"] = np.where(
                    rated_output > 0, machine_summary.output_units / rated_output * 100, np.nan
                )
                st.subheader("Machine performance")
                st.plotly_chart(px.bar(
                    machine_summary, x="name", y=["run_hours", "downtime_hours"],
                    barmode="group", title="Run hours vs downtime by machine"
                ), width="stretch")
                st.dataframe(machine_summary, width="stretch", hide_index=True)

                daily_machine = period_logs.assign(
                    log_date=pd.to_datetime(period_logs.date, errors="coerce")
                ).groupby("log_date").agg(
                    run_hours=("run_hours", "sum"),
                    downtime_hours=("downtime_hours", "sum"),
                    output_units=("output_units", "sum"),
                ).reset_index().sort_values("log_date")
                st.plotly_chart(px.line(
                    daily_machine, x="log_date", y=["run_hours", "downtime_hours"],
                    title="Daily machine run hours and downtime"
                ), width="stretch")
            else:
                st.info("No machine shift logs in this date range. Add shift logs to analyze uptime and machine performance.")

            if not period_production.empty:
                production_frequency = st.selectbox(
                    "Production trend interval", PERIODS, index=0, key="operations_production_frequency"
                )
                production_trend = period_production.assign(
                    period=add_period(period_production, production_frequency)
                ).groupby("period").qty_units.sum().reset_index()
                st.plotly_chart(px.line(production_trend, x="period", y="qty_units", markers=True,
                                       title=f"Production output — {production_frequency}"),
                                width="stretch")
            else:
                st.info("No production records in this date range.")

            if not period_utilities.empty:
                daily_energy = period_utilities.assign(
                    utility_date=pd.to_datetime(period_utilities.date, errors="coerce")
                ).groupby("utility_date").agg(
                    electricity_kwh=("electricity_kwh", "sum"),
                    electricity_cost=("electricity_cost", "sum"),
                    water_m3=("water_m3", "sum"),
                    diesel_liters=("diesel_liters", "sum"),
                ).reset_index().sort_values("utility_date")
                c1, c2 = st.columns(2)
                with c1:
                    st.plotly_chart(px.bar(daily_energy, x="utility_date", y="electricity_kwh",
                                           title="Daily plant electricity use (kWh)"),
                                    width="stretch")
                with c2:
                    st.plotly_chart(px.line(daily_energy, x="utility_date",
                                            y=["water_m3", "diesel_liters"],
                                            title="Daily water and diesel use"),
                                    width="stretch")
                st.metric("Electricity cost in selected period",
                          f"₹{period_utilities.electricity_cost.sum():,.2f}")
            else:
                st.info("No plant utility readings in this date range.")

            if not period_labour.empty:
                labour_summary = period_labour.copy()
                labour_summary["worker_count"] = (
                    labour_summary.employee_count + labour_summary.contractor_count
                )
                labour_summary["labour_hours"] = (
                    labour_summary.worker_count * labour_summary.hours_per_person
                )
                by_department = labour_summary.groupby(
                    "department", dropna=False
                ).agg(
                    labour_hours=("labour_hours", "sum"),
                    worker_shifts=("worker_count", "sum"),
                ).reset_index().sort_values("labour_hours", ascending=False)
                c1, c2 = st.columns(2)
                with c1:
                    st.plotly_chart(px.bar(by_department, x="department", y="labour_hours",
                                           title="Labour-hours by department"),
                                    width="stretch")
                with c2:
                    productivity = output_units / labour_hours if labour_hours else 0
                    st.metric("Output per labour-hour", f"{productivity:,.2f} units/hour")
                    st.dataframe(by_department, width="stretch", hide_index=True)
            else:
                st.info("No labour attendance in this date range.")

        if not machines.empty:
            machine_status = machines[["machine_id", "name", "machine_code", "plant", "status"]].copy()
            if not machine_logs.empty:
                latest = machine_logs.sort_values("date").groupby("machine_id").tail(1)
                latest = latest[["machine_id", "date", "status", "issue"]].rename(
                    columns={"date": "last_log_date", "status": "last_logged_status",
                             "issue": "latest_issue"}
                )
                machine_status = machine_status.merge(latest, on="machine_id", how="left")
            st.subheader("Current machine status")
            st.dataframe(machine_status, width="stretch", hide_index=True)

        if not open_orders.empty:
            st.warning(f"{len(open_orders)} open maintenance work order(s); {len(overdue_orders)} overdue.")
            st.dataframe(open_orders.merge(machines[["machine_id", "name"]], on="machine_id", how="left")
                         [["work_order_id", "name", "reported_date", "issue", "priority",
                           "status", "assigned_to", "target_date"]],
                         width="stretch", hide_index=True)

    with tabs[1]:
        with st.form("f_machine", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            machine_name = c1.text_input("Machine name *")
            machine_code = c2.text_input("Asset / machine code")
            plant = c3.text_input("Plant / location")
            c4, c5, c6 = st.columns(3)
            capacity = c4.number_input("Rated capacity per hour", min_value=0.0, step=1.0)
            unit = c5.selectbox("Capacity unit", ["units", "kg", "tonnes"])
            install_date = c6.date_input("Installation date", dt.date.today())
            machine_notes = st.text_area("Machine details / notes")
            if st.form_submit_button("Register machine"):
                if not machine_name.strip():
                    st.error("Machine name is required.")
                else:
                    with db() as c:
                        c.execute("INSERT INTO machines(name,machine_code,plant,capacity_per_hour,unit,"
                                  "status,install_date,notes) VALUES(?,?,?,?,?,'Operational',?,?)",
                                  (machine_name.strip(), machine_code.strip(), plant.strip(),
                                   capacity, unit, str(install_date), machine_notes.strip()))
                    st.success("Machine registered.")
        if not machines.empty:
            st.dataframe(machines, width="stretch", hide_index=True)

    with tabs[2]:
        if machines.empty:
            st.info("Register at least one machine before entering shift logs.")
        else:
            machine_options = {
                f"{row.name} [{row.machine_code or row.machine_id}] — {row.plant or 'No plant'}":
                int(row.machine_id)
                for row in machines.itertuples()
            }
            product_names = products.name.tolist() if not products.empty else ["—"]
            with st.form("f_machine_log", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                log_date = c1.date_input("Log date", dt.date.today(), key="machine_log_date")
                machine_label = c2.selectbox("Machine", list(machine_options))
                product_name = c3.selectbox("Product made", product_names, key="machine_product")
                c4, c5, c6, c7 = st.columns(4)
                shift = c4.selectbox("Shift", ["A", "B", "C", "General"])
                operator = c5.text_input("Operator / supervisor")
                run_hours = c6.number_input("Running hours", min_value=0.0, max_value=24.0, step=0.5)
                downtime_hours = c7.number_input("Downtime hours", min_value=0.0, max_value=24.0, step=0.5)
                c8, c9, c10 = st.columns(3)
                output_units = c8.number_input("Good output (units)", min_value=0.0, step=1.0)
                energy_kwh = c9.number_input("Machine electricity (kWh)", min_value=0.0, step=1.0)
                status = c10.selectbox("Machine status", ["Operational", "Reduced capacity", "Stopped", "Fault"])
                issue = st.text_area("Fault / stoppage description")
                action = st.text_input("Immediate action taken")
                if st.form_submit_button("Save shift log"):
                    if status in ["Stopped", "Fault"] and not issue.strip():
                        st.error("Describe the fault or stoppage so maintenance can track it.")
                    elif run_hours + downtime_hours > 24:
                        st.error("Running hours plus downtime cannot exceed 24 hours.")
                    else:
                        machine_id = machine_options[machine_label]
                        product_id = (int(products.loc[products.name == product_name, "product_id"].iloc[0])
                                      if not products.empty and product_name != "—" else None)
                        with db() as c:
                            c.execute(
                                "INSERT INTO machine_logs(date,machine_id,product_id,shift,operator,run_hours,"
                                "downtime_hours,output_units,energy_kwh,status,issue,action_taken) "
                                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                                (str(log_date), machine_id, product_id, shift, operator.strip(),
                                 run_hours, downtime_hours, output_units, energy_kwh,
                                 status, issue.strip(), action.strip())
                            )
                            if output_units > 0 and product_id is not None:
                                machine = machines[machines.machine_id == machine_id].iloc[0]
                                c.execute("INSERT INTO production(date,product_id,qty_units,plant,batch_no) "
                                          "VALUES(?,?,?,?,?)",
                                          (str(log_date), product_id, output_units,
                                           machine.plant, f"SHIFT-{shift}-{log_date}"))
                            if status in ["Stopped", "Fault"] or issue.strip():
                                if issue.strip():
                                    c.execute(
                                        "INSERT INTO maintenance_work_orders(machine_id,reported_date,issue,priority,"
                                        "status,target_date) VALUES(?,?,?,?,?,?)",
                                        (machine_id, str(log_date), issue.strip(),
                                         "High" if status in ["Stopped", "Fault"] else "Medium",
                                         "Open", str(dt.date.today()))
                                    )
                            c.execute("UPDATE machines SET status=? WHERE machine_id=?",
                                      (status, machine_id))
                        st.success("Shift log saved.")
            if not machine_logs.empty:
                log_view = machine_logs.merge(machines[["machine_id", "name"]], on="machine_id", how="left")
                st.dataframe(log_view.sort_values(["date", "log_id"], ascending=False),
                             width="stretch", hide_index=True)

    with tabs[3]:
        if work_orders.empty:
            st.info("No maintenance work orders. Faults reported in shift logs appear here.")
        else:
            order_view = work_orders.merge(machines[["machine_id", "name"]], on="machine_id", how="left")
            st.dataframe(order_view.sort_values(["status", "target_date"]),
                         width="stretch", hide_index=True)
            order_ids = order_view[~order_view.status.isin(["Completed", "Cancelled"])]
            if not order_ids.empty:
                work_order_choices = {
                    f"WO-{row.work_order_id} | {row.name} | {row.issue[:55]}": int(row.work_order_id)
                    for row in order_ids.itertuples()
                }
                with st.form("f_work_order_update"):
                    selected_order = st.selectbox(
                        "Work order",
                        list(work_order_choices)
                    )
                    new_status = st.selectbox("Update status", ["Open", "In progress", "Waiting for parts", "Completed"])
                    assigned = st.text_input("Assigned technician")
                    resolution = st.text_area("Repair / resolution notes")
                    if st.form_submit_button("Update work order"):
                        work_order_id = work_order_choices[selected_order]
                        with db() as c:
                            c.execute("UPDATE maintenance_work_orders SET status=?,assigned_to=?,resolution=?,"
                                      "completed_date=? WHERE work_order_id=?",
                                      (new_status, assigned.strip(), resolution.strip(),
                                       str(dt.date.today()) if new_status == "Completed" else None,
                                       work_order_id))
                            if new_status == "Completed":
                                machine_id = int(order_view.loc[
                                    order_view.work_order_id == work_order_id, "machine_id"
                                ].iloc[0])
                                remaining = c.execute(
                                    "SELECT COUNT(*) FROM maintenance_work_orders WHERE machine_id=? "
                                    "AND status NOT IN ('Completed','Cancelled')",
                                    (machine_id,)
                                ).fetchone()[0]
                                if remaining == 0:
                                    c.execute("UPDATE machines SET status='Operational' WHERE machine_id=?",
                                              (machine_id,))
                        st.success("Work order updated.")

    with tabs[4]:
        st.subheader("Daily labour attendance")
        with st.form("f_labour", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            labour_date = c1.date_input("Attendance date", dt.date.today(), key="labour_date")
            labour_shift = c2.selectbox("Shift", ["A", "B", "C", "General"], key="labour_shift")
            department = c3.text_input("Department")
            c4, c5, c6 = st.columns(3)
            employee_count = c4.number_input("Employees present", min_value=0, step=1)
            contractor_count = c5.number_input("Contract workers", min_value=0, step=1)
            hours_per_person = c6.number_input("Hours per person", min_value=0.0, max_value=24.0, step=0.5)
            labour_notes = st.text_input("Attendance / safety notes")
            if st.form_submit_button("Save labour attendance"):
                with db() as c:
                    c.execute("INSERT INTO labour_logs(date,shift,department,employee_count,contractor_count,"
                              "hours_per_person,notes) VALUES(?,?,?,?,?,?,?)",
                              (str(labour_date), labour_shift, department.strip(),
                               employee_count, contractor_count, hours_per_person, labour_notes.strip()))
                st.success("Labour attendance saved.")

        st.subheader("Daily plant electricity and utilities")
        with st.form("f_utility", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            utility_date = c1.date_input("Utility date", dt.date.today(), key="utility_date")
            plant = c2.text_input("Plant / meter")
            electricity_kwh = c3.number_input("Electricity consumption (kWh)", min_value=0.0, step=1.0)
            c4, c5, c6 = st.columns(3)
            electricity_cost = c4.number_input("Electricity cost (₹)", min_value=0.0, step=100.0)
            water_m3 = c5.number_input("Water consumption (m³)", min_value=0.0, step=1.0)
            diesel_liters = c6.number_input("Diesel (litres)", min_value=0.0, step=1.0)
            utility_notes = st.text_input("Meter / utility notes")
            if st.form_submit_button("Save utility reading"):
                with db() as c:
                    c.execute("INSERT INTO utility_logs(date,plant,electricity_kwh,electricity_cost,"
                              "water_m3,diesel_liters,notes) VALUES(?,?,?,?,?,?,?)",
                              (str(utility_date), plant.strip(), electricity_kwh, electricity_cost,
                               water_m3, diesel_liters, utility_notes.strip()))
                st.success("Utility reading saved.")

        if not labour.empty:
            st.subheader("Labour history")
            st.dataframe(labour.sort_values("date", ascending=False), width="stretch", hide_index=True)
        if not utilities.empty:
            st.subheader("Utility history")
            st.dataframe(utilities.sort_values("date", ascending=False), width="stretch", hide_index=True)


def page_workforce_hr():
    st.title("👷 Workforce & HR")
    st.caption("Employee directory, time and attendance, leave, manual pay records, and worker wellbeing.")
    st.warning(
        "This app has no user login or HR role permissions. Keep the SQLite file and exports restricted. "
        "Government IDs are limited to ID type and last four digits; do not enter a full ID number."
    )

    employees = load("employees")
    attendance = load("employee_attendance")
    leave_records = load("employee_leave")
    pay_records = load("employee_pay_records")
    welfare = load("employee_welfare")
    tabs = st.tabs([
        "Workforce analysis dashboard", "Employee directory", "Attendance & shifts",
        "Leave & wellbeing", "Salary, overtime & bonus", "Mill & workforce analysis",
    ])

    def employee_options(active_only=False):
        people = employees[employees.status == "Active"] if active_only else employees
        choices = {}
        for _, row in people.iterrows():
            code = row["employee_code"]
            identifier = str(code) if pd.notna(code) and str(code).strip() else int(row["employee_id"])
            choices[f"{row['name']} [{identifier}]"] = int(row["employee_id"])
        return choices

    def employee_validation_error(fields):
        if not fields["name"]:
            return "Employee name is required."
        last_four = fields["govt_id_last4"]
        if last_four and (len(last_four) != 4 or not last_four.isdigit()):
            return "Enter exactly four numeric ID digits, or leave the ID field blank."
        if last_four and not fields["govt_id_type"]:
            return "Select the government ID type when recording its last four digits."
        if fields["govt_id_verified"] and not last_four:
            return "Enter the last four digits before marking the ID as checked."
        return None

    def employee_fields(prefix, existing=None):
        def value(column, default=""):
            if existing is None:
                return default
            result = existing.get(column, default)
            return default if pd.isna(result) else result

        c1, c2, c3 = st.columns(3)
        code = c1.text_input("Employee code", value(value("employee_code")), key=f"{prefix}_code")
        name = c2.text_input("Full name *", value(value("name")), key=f"{prefix}_name")
        phone = c3.text_input("Phone number", value(value("phone")), key=f"{prefix}_phone")
        c4, c5, c6 = st.columns(3)
        job_title = c4.text_input("Job title", value(value("job_title")), key=f"{prefix}_job")
        department = c5.text_input("Department", value(value("department")), key=f"{prefix}_department")
        employment_type = c6.selectbox(
            "Employment type", EMPLOYMENT_TYPES,
            index=(EMPLOYMENT_TYPES.index(value("employment_type"))
                   if value("employment_type") in EMPLOYMENT_TYPES else 0),
            key=f"{prefix}_employment_type"
        )
        c7, c8, c9 = st.columns(3)
        hire_date_value = pd.to_datetime(value("hire_date", str(dt.date.today()))).date()
        hire_date = c7.date_input("Hire date", value=hire_date_value, key=f"{prefix}_hire_date")
        shift_preference = c8.selectbox(
            "Preferred shift", EMPLOYEE_SHIFTS,
            index=(EMPLOYEE_SHIFTS.index(value("shift_preference"))
                   if value("shift_preference") in EMPLOYEE_SHIFTS else 0),
            key=f"{prefix}_shift"
        )
        status_value = c9.selectbox(
            "Employment status", EMPLOYEE_STATUSES,
            index=(EMPLOYEE_STATUSES.index(value("status", "Active"))
                   if value("status", "Active") in EMPLOYEE_STATUSES else 0),
            key=f"{prefix}_status"
        )
        c10, c11, c12 = st.columns(3)
        city = c10.text_input("City", value(value("city")), key=f"{prefix}_city")
        state = c11.text_input("State / province", value(value("state")), key=f"{prefix}_state")
        emergency_name = c12.text_input(
            "Emergency contact name", value(value("emergency_contact_name")),
            key=f"{prefix}_emergency_name"
        )
        address = st.text_area("Home address", value(value("address")), key=f"{prefix}_address")
        c13, c14, c15 = st.columns(3)
        emergency_phone = c13.text_input(
            "Emergency contact phone", value(value("emergency_contact_phone")),
            key=f"{prefix}_emergency_phone"
        )
        id_types = ["Not recorded", "Aadhaar", "PAN", "Voter ID", "Passport", "Other"]
        id_type_value = value("govt_id_type", "Not recorded")
        govt_id_type = c14.selectbox(
            "Government ID type (optional)", id_types,
            index=id_types.index(id_type_value) if id_type_value in id_types else 0,
            key=f"{prefix}_id_type"
        )
        govt_id_last4 = c15.text_input(
            "ID last 4 digits only", value(value("govt_id_last4")), max_chars=4,
            type="password", key=f"{prefix}_id_last4"
        )
        verified = st.checkbox(
            "ID checked against original document",
            value=bool(value("govt_id_verified", 0)),
            key=f"{prefix}_id_verified"
        )
        c16, c17 = st.columns(2)
        monthly_salary = c16.number_input(
            "Monthly base salary (₹)", min_value=0.0,
            value=float(value("monthly_salary", 0) or 0), step=1000.0,
            key=f"{prefix}_salary"
        )
        hourly_rate = c17.number_input(
            "Hourly rate (₹, if applicable)", min_value=0.0,
            value=float(value("hourly_rate", 0) or 0), step=10.0,
            key=f"{prefix}_hourly"
        )
        benefits_notes = st.text_area(
            "Benefits / support notes", value=value("benefits_notes"),
            key=f"{prefix}_benefits"
        )
        notes = st.text_area("HR notes", value=value("notes"), key=f"{prefix}_notes")
        return {
            "employee_code": code.strip() or None, "name": name.strip(), "phone": phone.strip(),
            "address": address.strip(), "city": city.strip(), "state": state.strip(),
            "emergency_contact_name": emergency_name.strip(),
            "emergency_contact_phone": emergency_phone.strip(),
            "govt_id_type": govt_id_type if govt_id_type != "Not recorded" else "",
            "govt_id_last4": govt_id_last4.strip(), "govt_id_verified": int(verified),
            "job_title": job_title.strip(), "department": department.strip(),
            "employment_type": employment_type, "hire_date": str(hire_date),
            "shift_preference": shift_preference, "monthly_salary": monthly_salary,
            "hourly_rate": hourly_rate, "benefits_notes": benefits_notes.strip(),
            "notes": notes.strip(), "status": status_value,
        }

    with tabs[0]:
        st.subheader("Workforce analysis dashboard")
        today = dt.date.today()
        c1, c2, c3 = st.columns(3)
        start_date = c1.date_input("Dashboard from", today.replace(day=1), key="hr_start")
        end_date = c2.date_input("Dashboard to", today, key="hr_end")
        analysis_interval = c3.selectbox(
            "Analysis interval", PERIODS, index=2, key="hr_dash_interval"
        )
        departments = ["All departments"] + sorted(
            employees.department.dropna().astype(str).unique()
        )
        c1, c2 = st.columns(2)
        department_filter = c1.selectbox(
            "Filter department", departments, key="hr_dash_department"
        )
        scoped_employees = employees.copy()
        if department_filter != "All departments":
            scoped_employees = scoped_employees[
                scoped_employees.department == department_filter
            ]
        scoped_ids = set(scoped_employees.employee_id.astype(int))
        all_employee_options = employee_options()
        filtered_employee_options = {
            label: employee_id for label, employee_id in all_employee_options.items()
            if employee_id in scoped_ids
        }
        worker_options = {"All workers": None}
        worker_options.update(filtered_employee_options)
        selected_worker = c2.selectbox(
            "Filter worker", list(worker_options), key="hr_dash_worker"
        )
        if selected_worker != "All workers":
            selected_id = worker_options[selected_worker]
            scoped_employees = scoped_employees[
                scoped_employees.employee_id == selected_id
            ]
        apply_employee_filter = (
            department_filter != "All departments" or selected_worker != "All workers"
        )
        if apply_employee_filter:
            selected_ids = set(scoped_employees.employee_id.astype(int))

        if start_date > end_date:
            st.error("The start date must be on or before the end date.")

        def within_period(frame, date_column):
            if frame.empty:
                return frame.copy()
            dates = pd.to_datetime(frame[date_column], errors="coerce")
            return frame.loc[dates.between(pd.Timestamp(start_date), pd.Timestamp(end_date))].copy()

        period_attendance = within_period(attendance, "work_date")
        period_leave = within_period(leave_records, "start_date")
        if pay_records.empty:
            period_pay = pay_records.copy()
        else:
            period_pay = pay_records[
                pay_records.pay_period.between(start_date.strftime("%Y-%m"), end_date.strftime("%Y-%m"))
            ].copy()
        period_welfare = within_period(welfare, "report_date")
        if apply_employee_filter:
            period_attendance = period_attendance[
                period_attendance.employee_id.isin(selected_ids)
            ]
            period_leave = period_leave[period_leave.employee_id.isin(selected_ids)]
            period_pay = period_pay[period_pay.employee_id.isin(selected_ids)]
            period_welfare = period_welfare[period_welfare.employee_id.isin(selected_ids)]

        active_count = (
            int((scoped_employees.status == "Active").sum())
            if not scoped_employees.empty else 0
        )
        valid_attendance = period_attendance[
            period_attendance.attendance_status.isin(["Present", "Absent", "Half day"])
        ] if not period_attendance.empty else period_attendance
        marked_days = len(valid_attendance)
        attended_days = (
            (valid_attendance.attendance_status == "Present").sum()
            + (valid_attendance.attendance_status == "Half day").sum() * 0.5
            if marked_days else 0
        )
        attendance_rate = attended_days / marked_days * 100 if marked_days else None
        total_hours = (period_attendance.regular_hours.sum()
                       if not period_attendance.empty else 0)
        overtime_hours = (period_attendance.overtime_hours.sum()
                          if not period_attendance.empty else 0)
        pending_overtime = int(
            (period_attendance.overtime_status == "Pending").sum()
        ) if not period_attendance.empty else 0
        pending_leave = int((period_leave.status == "Pending").sum()) if not period_leave.empty else 0
        pending_welfare = int(
            (period_welfare.status == "Open").sum()
        ) if not period_welfare.empty else 0
        payroll_amount = period_pay.net_pay.sum() if not period_pay.empty else 0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Active workers", active_count)
        c2.metric("Recorded attendance", f"{attendance_rate:.1f}%" if attendance_rate is not None else "—")
        c3.metric("Regular hours recorded", f"{total_hours:,.1f}")
        c4.metric("Overtime hours", f"{overtime_hours:,.1f}")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Overtime awaiting review", pending_overtime)
        c2.metric("Leave awaiting decision", pending_leave)
        c3.metric("Open welfare items", pending_welfare)
        c4.metric("Recorded net pay (selected months)", f"₹{payroll_amount:,.2f}")

        st.caption(
            "Attendance rate is calculated only from shifts marked Present, Absent, or Half day. "
            "Payroll figures are manual records, not statutory payroll calculations."
        )
        if not scoped_employees.empty:
            headcount = scoped_employees.assign(
                department=scoped_employees.department.fillna("Not assigned")
            ).groupby(["department", "status"], dropna=False).size() \
                .reset_index(name="workers")
            st.plotly_chart(px.bar(
                headcount, x="department", y="workers", color="status",
                barmode="stack", title="Workforce by department and employment status"
            ), width="stretch")

        if not period_attendance.empty:
            attendance_people = period_attendance.merge(
                employees[["employee_id", "name", "department"]],
                on="employee_id", how="left"
            )
            attendance_by_department = attendance_people.groupby(
                "department", dropna=False
            ).agg(
                regular_hours=("regular_hours", "sum"),
                overtime_hours=("overtime_hours", "sum"),
            ).reset_index()
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(px.bar(
                    attendance_by_department, x="department",
                    y=["regular_hours", "overtime_hours"], barmode="group",
                    title="Recorded work hours by department"
                ), width="stretch")
            with c2:
                status_counts = period_attendance.groupby("attendance_status").size() \
                    .reset_index(name="shifts")
                st.plotly_chart(px.pie(
                    status_counts, names="attendance_status", values="shifts",
                    title="Attendance status mix"
                ), width="stretch")
            attendance_trend = period_attendance.assign(
                period=add_period(period_attendance, analysis_interval, col="work_date")
            ).groupby(["period", "attendance_status"], dropna=False).size() \
                .reset_index(name="shifts")
            st.plotly_chart(px.line(
                attendance_trend, x="period", y="shifts", color="attendance_status",
                markers=True, title=f"Attendance status trend — {analysis_interval}"
            ), width="stretch")
            overtime_entries = period_attendance[period_attendance.overtime_hours > 0]
            if not overtime_entries.empty:
                overtime_trend = overtime_entries.assign(
                    period=add_period(overtime_entries, analysis_interval, col="work_date")
                ).groupby(["period", "overtime_status"], dropna=False).overtime_hours.sum() \
                    .reset_index()
                st.plotly_chart(px.bar(
                    overtime_trend, x="period", y="overtime_hours",
                    color="overtime_status", barmode="stack",
                    title=f"Overtime hours by approval status — {analysis_interval}"
                ), width="stretch")

        if not period_pay.empty:
            payroll_trend = period_pay.groupby("pay_period").agg(
                net_pay=("net_pay", "sum"), bonuses=("bonus", "sum"),
                overtime_pay=("overtime_pay", "sum"),
            ).reset_index().sort_values("pay_period")
            st.plotly_chart(px.bar(
                payroll_trend, x="pay_period", y=["net_pay", "bonuses", "overtime_pay"],
                barmode="group", title="Recorded payroll, bonuses and overtime pay"
            ), width="stretch")
        if not period_leave.empty:
            leave_summary = period_leave.groupby(["leave_type", "status"]).days.sum() \
                .reset_index()
            st.plotly_chart(px.bar(
                leave_summary, x="leave_type", y="days", color="status", barmode="group",
                title="Leave days requested and decision status"
            ), width="stretch")
        if not period_welfare.empty:
            welfare_summary = period_welfare.groupby(
                ["category", "sentiment"], dropna=False
            ).size().reset_index(name="items")
            st.plotly_chart(px.bar(
                welfare_summary, x="category", y="items", color="sentiment",
                barmode="group", title="Worker feedback and wellbeing themes"
            ), width="stretch")

    with tabs[1]:
        st.subheader("Add employee")
        with st.form("f_employee_add", clear_on_submit=True):
            fields = employee_fields("new_employee")
            if st.form_submit_button("Save employee"):
                validation_error = employee_validation_error(fields)
                if validation_error:
                    st.error(validation_error)
                else:
                    with db() as c:
                        duplicate = (
                            c.execute("SELECT COUNT(*) FROM employees WHERE employee_code=?",
                                      (fields["employee_code"],)).fetchone()[0]
                            if fields["employee_code"] else 0
                        )
                        if duplicate:
                            st.error("That employee code is already in use.")
                        else:
                            columns = list(fields)
                            c.execute(
                                f"INSERT INTO employees({','.join(columns)}) "
                                f"VALUES({','.join('?' for _ in columns)})",
                                tuple(fields[column] for column in columns)
                            )
                            st.success("Employee record saved.")

        if not employees.empty:
            st.subheader("Search and filter workforce")
            f1, f2, f3 = st.columns(3)
            search_text = f1.text_input("Search name, code, phone, title or department")
            departments = ["All"] + sorted(employees.department.dropna().astype(str).unique())
            selected_department = f2.selectbox("Department filter", departments)
            selected_status = f3.selectbox(
                "Employment status filter", ["All"] + EMPLOYEE_STATUSES
            )
            filtered = employees.copy()
            if search_text.strip():
                haystack = filtered.fillna("").astype(str).apply(
                    lambda column: column.str.contains(search_text.strip(), case=False, regex=False)
                ).any(axis=1)
                filtered = filtered[haystack]
            if selected_department != "All":
                filtered = filtered[filtered.department == selected_department]
            if selected_status != "All":
                filtered = filtered[filtered.status == selected_status]
            filtered["government_id"] = filtered.apply(govt_id_summary, axis=1)
            display_columns = [
                "employee_code", "name", "phone", "job_title", "department",
                "employment_type", "shift_preference", "hire_date", "status",
                "city", "state", "government_id", "govt_id_verified",
                "monthly_salary", "hourly_rate", "benefits_notes",
            ]
            st.dataframe(filtered[display_columns], width="stretch", hide_index=True)
            st.download_button(
                "Download filtered employee directory (CSV)",
                filtered[display_columns].to_csv(index=False).encode("utf-8"),
                "employee_directory.csv", "text/csv"
            )

            choices = employee_options()
            with st.form("f_employee_edit"):
                selected_label = st.selectbox("Edit employee profile", list(choices))
                selected_employee = employees[
                    employees.employee_id == choices[selected_label]
                ].iloc[0]
                edited_fields = employee_fields(f"edit_{choices[selected_label]}", selected_employee)
                if st.form_submit_button("Update employee profile"):
                    validation_error = employee_validation_error(edited_fields)
                    if validation_error:
                        st.error(validation_error)
                    else:
                        employee_id = choices[selected_label]
                        with db() as c:
                            duplicate = (
                                c.execute("SELECT COUNT(*) FROM employees "
                                          "WHERE employee_code=? AND employee_id!=?",
                                          (edited_fields["employee_code"], employee_id)).fetchone()[0]
                                if edited_fields["employee_code"] else 0
                            )
                            if duplicate:
                                st.error("That employee code is already in use.")
                            else:
                                assignments = ",".join(f"{column}=?" for column in edited_fields)
                                c.execute(
                                    f"UPDATE employees SET {assignments} WHERE employee_id=?",
                                    tuple(edited_fields.values()) + (employee_id,)
                                )
                                st.success("Employee profile updated.")
        else:
            st.info("No employee records yet. Add your first employee above.")

    with tabs[2]:
        choices = employee_options(active_only=True)
        if not choices:
            st.info("Add an active employee before entering individual attendance.")
        else:
            with st.form("f_employee_attendance", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                selected_employee = c1.selectbox("Employee", list(choices), key="attendance_employee")
                work_date = c2.date_input("Work date", dt.date.today(), key="attendance_date")
                shift = c3.selectbox("Shift worked", EMPLOYEE_SHIFTS, key="attendance_shift")
                c4, c5, c6 = st.columns(3)
                attendance_status = c4.selectbox(
                    "Attendance status", ["Present", "Absent", "Half day", "Leave", "Holiday"]
                )
                check_in = c5.time_input("Check-in time", dt.time(8, 0))
                check_out = c6.time_input("Check-out time", dt.time(17, 0))
                c7, c8, c9 = st.columns(3)
                regular_hours = c7.number_input("Regular hours", min_value=0.0, max_value=24.0, step=0.5)
                overtime_hours = c8.number_input("Overtime hours", min_value=0.0, max_value=24.0, step=0.5)
                overtime_status = c9.selectbox(
                    "Overtime approval", ["Not submitted", "Pending", "Approved", "Rejected"],
                    index=1 if overtime_hours > 0 else 0
                )
                overtime_reason = st.text_input("Overtime reason")
                attendance_notes = st.text_input("Attendance notes")
                if st.form_submit_button("Save attendance / shift"):
                    if regular_hours + overtime_hours > 24:
                        st.error("Regular hours plus overtime cannot exceed 24 hours per day.")
                    elif overtime_hours > 0 and not overtime_reason.strip():
                        st.error("Add a reason before submitting overtime for review.")
                    else:
                        employee_id = choices[selected_employee]
                        with db() as c:
                            existing_id = c.execute(
                                "SELECT attendance_id FROM employee_attendance "
                                "WHERE employee_id=? AND work_date=? AND shift=?",
                                (employee_id, str(work_date), shift)
                            ).fetchone()
                            values = (
                                attendance_status, check_in.strftime("%H:%M"),
                                check_out.strftime("%H:%M"), regular_hours, overtime_hours,
                                overtime_status, overtime_reason.strip(), attendance_notes.strip()
                            )
                            if existing_id:
                                c.execute(
                                    "UPDATE employee_attendance SET attendance_status=?,check_in=?,check_out=?,"
                                    "regular_hours=?,overtime_hours=?,overtime_status=?,overtime_reason=?,notes=? "
                                    "WHERE attendance_id=?",
                                    values + (existing_id["attendance_id"],)
                                )
                            else:
                                c.execute(
                                    "INSERT INTO employee_attendance(employee_id,work_date,shift,attendance_status,"
                                    "check_in,check_out,regular_hours,overtime_hours,overtime_status,"
                                    "overtime_reason,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                    (employee_id, str(work_date), shift, attendance_status,
                                     check_in.strftime("%H:%M"), check_out.strftime("%H:%M"),
                                     regular_hours, overtime_hours, overtime_status,
                                     overtime_reason.strip(), attendance_notes.strip())
                                )
                        st.success("Attendance record saved.")

            if not attendance.empty:
                attendance_view = attendance.merge(
                    employees[["employee_id", "employee_code", "name", "department"]],
                    on="employee_id", how="left"
                ).sort_values(["work_date", "shift"], ascending=[False, True])
                attendance_filters = employee_options()
                f1, f2, f3 = st.columns(3)
                attendance_worker = f1.selectbox(
                    "Filter attendance by worker",
                    ["All workers"] + list(attendance_filters), key="attendance_worker_filter"
                )
                shift_filter = f2.selectbox(
                    "Filter attendance by shift", ["All shifts"] + EMPLOYEE_SHIFTS,
                    key="attendance_shift_filter"
                )
                status_filter = f3.selectbox(
                    "Filter attendance by status",
                    ["All statuses", "Present", "Absent", "Half day", "Leave", "Holiday"],
                    key="attendance_status_filter"
                )
                if attendance_worker != "All workers":
                    attendance_view = attendance_view[
                        attendance_view.employee_id == attendance_filters[attendance_worker]
                    ]
                if shift_filter != "All shifts":
                    attendance_view = attendance_view[attendance_view.shift == shift_filter]
                if status_filter != "All statuses":
                    attendance_view = attendance_view[
                        attendance_view.attendance_status == status_filter
                    ]
                st.dataframe(attendance_view, width="stretch", hide_index=True)
                overtime_due = attendance_view[attendance_view.overtime_status == "Pending"]
                if not overtime_due.empty:
                    st.subheader("Review overtime")
                    overtime_choices = {
                        f"{row.name} | {row.work_date} {row.shift} | {row.overtime_hours:g}h":
                        int(row.attendance_id)
                        for row in overtime_due.itertuples()
                    }
                    with st.form("f_overtime_review"):
                        selected_overtime = st.selectbox("Overtime request", list(overtime_choices))
                        decision = st.selectbox("Decision", ["Approved", "Rejected"])
                        reviewer = st.text_input("Reviewed by")
                        if st.form_submit_button("Save overtime decision"):
                            with db() as c:
                                c.execute(
                                    "UPDATE employee_attendance SET overtime_status=?,"
                                    "overtime_approved_by=? WHERE attendance_id=?",
                                    (decision, reviewer.strip(), overtime_choices[selected_overtime])
                                )
                            st.success("Overtime decision recorded.")

    with tabs[3]:
        choices = employee_options()
        if not choices:
            st.info("Add an employee before recording leave or wellbeing feedback.")
        else:
            st.subheader("Leave request")
            with st.form("f_employee_leave", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                selected_employee = c1.selectbox("Employee", list(choices), key="leave_employee")
                leave_type = c2.selectbox("Leave type", LEAVE_TYPES)
                start_date = c3.date_input("Leave starts", dt.date.today(), key="leave_start")
                c4, c5 = st.columns(2)
                end_date = c4.date_input("Leave ends", start_date, key="leave_end")
                leave_days = c5.number_input("Leave days requested", min_value=0.0, step=0.5)
                reason = st.text_area("Reason / handover notes")
                if st.form_submit_button("Submit leave request"):
                    if end_date < start_date or leave_days <= 0:
                        st.error("Enter a valid date range and a leave duration greater than zero.")
                    else:
                        with db() as c:
                            c.execute(
                                "INSERT INTO employee_leave(employee_id,leave_type,start_date,end_date,days,reason) "
                                "VALUES(?,?,?,?,?,?)",
                                (choices[selected_employee], leave_type, str(start_date),
                                 str(end_date), leave_days, reason.strip())
                            )
                        st.success("Leave request recorded as pending.")

            if not leave_records.empty:
                leave_view = leave_records.merge(
                    employees[["employee_id", "employee_code", "name", "department"]],
                    on="employee_id", how="left"
                ).sort_values("start_date", ascending=False)
                st.subheader("Leave requests and decisions")
                leave_filters = employee_options()
                f1, f2 = st.columns(2)
                leave_worker = f1.selectbox(
                    "Filter leave by worker", ["All workers"] + list(leave_filters),
                    key="leave_worker_filter"
                )
                leave_status_filter = f2.selectbox(
                    "Filter leave by status",
                    ["All statuses", "Pending", "Approved", "Rejected"],
                    key="leave_status_filter"
                )
                if leave_worker != "All workers":
                    leave_view = leave_view[leave_view.employee_id == leave_filters[leave_worker]]
                if leave_status_filter != "All statuses":
                    leave_view = leave_view[leave_view.status == leave_status_filter]
                st.dataframe(leave_view, width="stretch", hide_index=True)
                pending = leave_view[leave_view.status == "Pending"]
                if not pending.empty:
                    leave_choices = {
                        f"{row.name} | {row.leave_type} | {row.start_date}–{row.end_date}":
                        int(row.leave_id)
                        for row in pending.itertuples()
                    }
                    with st.form("f_leave_decision"):
                        selected_leave = st.selectbox("Request", list(leave_choices))
                        leave_decision = st.selectbox("Decision", ["Approved", "Rejected"])
                        approver = st.text_input("Approved / reviewed by")
                        if st.form_submit_button("Save leave decision"):
                            with db() as c:
                                c.execute(
                                    "UPDATE employee_leave SET status=?,approved_by=?,decision_date=? "
                                    "WHERE leave_id=?",
                                    (leave_decision, approver.strip(), str(dt.date.today()),
                                     leave_choices[selected_leave])
                                )
                            st.success("Leave decision recorded.")

            st.subheader("Worker feedback, safety and wellbeing")
            with st.form("f_employee_welfare", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                selected_employee = c1.selectbox("Employee", list(choices), key="welfare_employee")
                report_date = c2.date_input("Report date", dt.date.today(), key="welfare_date")
                category = c3.selectbox(
                    "Topic", ["Safety", "Workload", "Facilities", "Pay / benefits", "Training",
                              "Recognition", "Grievance", "Suggestion", "Other"]
                )
                c4, c5, c6 = st.columns(3)
                sentiment = c4.selectbox("Feedback", ["Positive", "Neutral", "Concern"])
                assigned_to = c5.text_input("Owner for follow-up")
                follow_up = c6.date_input("Follow-up date", dt.date.today(), key="welfare_followup")
                details = st.text_area("Details / requested support")
                if st.form_submit_button("Record feedback / support item"):
                    if not details.strip():
                        st.error("Add details so the support item can be followed up.")
                    else:
                        with db() as c:
                            c.execute(
                                "INSERT INTO employee_welfare(employee_id,report_date,category,sentiment,"
                                "details,assigned_to,follow_up_date) VALUES(?,?,?,?,?,?,?)",
                                (choices[selected_employee], str(report_date), category, sentiment,
                                 details.strip(), assigned_to.strip(), str(follow_up))
                            )
                        st.success("Worker feedback recorded.")

            if not welfare.empty:
                welfare_view = welfare.merge(
                    employees[["employee_id", "employee_code", "name", "department"]],
                    on="employee_id", how="left"
                ).sort_values(["status", "follow_up_date"])
                st.subheader("Open support and safety follow-ups")
                welfare_filters = employee_options()
                f1, f2 = st.columns(2)
                welfare_worker = f1.selectbox(
                    "Filter support by worker", ["All workers"] + list(welfare_filters),
                    key="welfare_worker_filter"
                )
                welfare_status_filter = f2.selectbox(
                    "Filter support by status",
                    ["All statuses", "Open", "In progress", "Resolved", "Closed"],
                    key="welfare_status_filter"
                )
                if welfare_worker != "All workers":
                    welfare_view = welfare_view[
                        welfare_view.employee_id == welfare_filters[welfare_worker]
                    ]
                if welfare_status_filter != "All statuses":
                    welfare_view = welfare_view[welfare_view.status == welfare_status_filter]
                st.dataframe(welfare_view, width="stretch", hide_index=True)
                open_items = welfare_view[welfare_view.status == "Open"]
                if not open_items.empty:
                    welfare_choices = {
                        f"{row.name} | {row.category} | {row.report_date}":
                        int(row.welfare_id)
                        for row in open_items.itertuples()
                    }
                    with st.form("f_welfare_close"):
                        selected_item = st.selectbox("Support item", list(welfare_choices))
                        item_status = st.selectbox("Update status", ["In progress", "Resolved", "Closed"])
                        resolution = st.text_area("Action taken / resolution")
                        if st.form_submit_button("Update support item"):
                            with db() as c:
                                c.execute(
                                    "UPDATE employee_welfare SET status=?,resolution=? WHERE welfare_id=?",
                                    (item_status, resolution.strip(), welfare_choices[selected_item])
                                )
                            st.success("Worker support item updated.")

    with tabs[4]:
        choices = employee_options()
        if not choices:
            st.info("Add an employee before recording pay, overtime payments, or bonuses.")
        else:
            st.caption(
                "Enter pay components as your company records them. Net pay is an entered value; "
                "this app does not calculate tax, statutory deductions, or legal payroll."
            )
            with st.form("f_employee_pay", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                selected_employee = c1.selectbox("Employee", list(choices), key="pay_employee")
                pay_period_date = c2.date_input("Pay period month", dt.date.today(), key="pay_period")
                employee_record = employees[
                    employees.employee_id == choices[selected_employee]
                ].iloc[0]
                base_pay = c3.number_input(
                    "Base pay (₹)", min_value=0.0,
                    value=float(employee_record.monthly_salary or 0), step=1000.0
                )
                c4, c5, c6, c7 = st.columns(4)
                overtime_pay = c4.number_input("Overtime pay (₹)", min_value=0.0, step=100.0)
                bonus = c5.number_input("Bonus / incentive (₹)", min_value=0.0, step=100.0)
                deductions = c6.number_input("Deductions entered (₹)", min_value=0.0, step=100.0)
                net_pay = c7.number_input("Net pay entered (₹)", min_value=0.0, step=100.0)
                c8, c9, c10 = st.columns(3)
                payment_status = c8.selectbox(
                    "Payment status", ["Pending", "Paid", "Partial", "On hold"]
                )
                payment_date = c9.date_input("Payment date", dt.date.today(), key="payment_date")
                payment_reference = c10.text_input("Payment reference")
                pay_notes = st.text_area("Pay record notes")
                if st.form_submit_button("Save pay / bonus record"):
                    employee_id = choices[selected_employee]
                    pay_period = pay_period_date.strftime("%Y-%m")
                    with db() as c:
                        existing_pay = c.execute(
                            "SELECT pay_record_id FROM employee_pay_records "
                            "WHERE employee_id=? AND pay_period=?",
                            (employee_id, pay_period)
                        ).fetchone()
                        values = (
                            base_pay, overtime_pay, bonus, deductions, net_pay,
                            str(payment_date), payment_status, payment_reference.strip(), pay_notes.strip()
                        )
                        if existing_pay:
                            c.execute(
                                "UPDATE employee_pay_records SET base_pay=?,overtime_pay=?,bonus=?,"
                                "deductions=?,net_pay=?,payment_date=?,payment_status=?,"
                                "payment_reference=?,notes=? WHERE pay_record_id=?",
                                values + (existing_pay["pay_record_id"],)
                            )
                        else:
                            c.execute(
                                "INSERT INTO employee_pay_records(employee_id,pay_period,base_pay,overtime_pay,"
                                "bonus,deductions,net_pay,payment_date,payment_status,payment_reference,notes) "
                                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                (employee_id, pay_period) + values
                            )
                    st.success(f"Manual pay record saved for {pay_period}.")

            if not pay_records.empty:
                pay_view = pay_records.merge(
                    employees[["employee_id", "employee_code", "name", "department"]],
                    on="employee_id", how="left"
                ).sort_values(["pay_period", "name"], ascending=[False, True])
                pay_filters = employee_options()
                f1, f2 = st.columns(2)
                pay_worker = f1.selectbox(
                    "Filter pay by worker", ["All workers"] + list(pay_filters),
                    key="pay_worker_filter"
                )
                periods = ["All months"] + sorted(pay_view.pay_period.dropna().unique(), reverse=True)
                pay_month = f2.selectbox("Filter pay period", periods, key="pay_period_filter")
                if pay_worker != "All workers":
                    pay_view = pay_view[pay_view.employee_id == pay_filters[pay_worker]]
                if pay_month != "All months":
                    pay_view = pay_view[pay_view.pay_period == pay_month]
                st.dataframe(pay_view, width="stretch", hide_index=True)
                st.download_button(
                    "Download pay records (CSV)", pay_view.to_csv(index=False).encode("utf-8"),
                    "employee_pay_records.csv", "text/csv"
                )

    with tabs[5]:
        st.subheader("Mill & workforce analysis")
        st.caption(
            "Analyze production, machine reliability, utilities, employee attendance, and legacy "
            "contractor/labour logs over the same date range."
        )
        today = dt.date.today()
        controls = st.columns(3)
        analysis_start = controls[0].date_input(
            "Analysis from", today - dt.timedelta(days=29), key="hr_ops_start"
        )
        analysis_end = controls[1].date_input(
            "Analysis to", today, key="hr_ops_end"
        )
        interval = controls[2].selectbox(
            "Trend interval", PERIODS, key="hr_ops_interval"
        )
        if analysis_start > analysis_end:
            st.error("The start date must be on or before the end date.")
        else:
            def period_filter(frame, date_column):
                if frame.empty:
                    return frame.copy()
                dates = pd.to_datetime(frame[date_column], errors="coerce").dt.date
                return frame.loc[dates.between(analysis_start, analysis_end)].copy()

            production = period_filter(load("production"), "date")
            machine_logs = period_filter(load("machine_logs"), "date")
            utilities = period_filter(load("utility_logs"), "date")
            attendance = period_filter(load("employee_attendance"), "work_date")
            labour_logs = period_filter(load("labour_logs"), "date")
            machines = load("machines")
            work_orders = load("maintenance_work_orders")
            product_catalog = load("products")

            production_detail = production.copy()
            if not production_detail.empty:
                production_detail = production_detail.merge(
                    product_catalog[["product_id", "name", "pack_size_kg"]],
                    on="product_id", how="left"
                )
                production_detail["output_kg"] = (
                    production_detail.qty_units * production_detail.pack_size_kg.fillna(0)
                )

            output_units = production.qty_units.sum() if not production.empty else 0
            output_kg = production_detail.output_kg.sum() if not production_detail.empty else 0
            run_hours = machine_logs.run_hours.sum() if not machine_logs.empty else 0
            downtime_hours = (
                machine_logs.downtime_hours.sum() if not machine_logs.empty else 0
            )
            total_observed = run_hours + downtime_hours
            uptime = run_hours / total_observed * 100 if total_observed else None
            electricity = utilities.electricity_kwh.sum() if not utilities.empty else 0
            electricity_cost = utilities.electricity_cost.sum() if not utilities.empty else 0
            energy_per_tonne = (
                electricity / (output_kg / 1000)
                if output_kg and not utilities.empty else None
            )
            employee_hours = (
                attendance.regular_hours.sum() + attendance.overtime_hours.sum()
                if not attendance.empty else 0
            )
            legacy_labour_hours = (
                ((labour_logs.employee_count + labour_logs.contractor_count)
                 * labour_logs.hours_per_person).sum()
                if not labour_logs.empty else 0
            )
            open_orders = (
                work_orders[~work_orders.status.isin(["Completed", "Cancelled"])]
                if not work_orders.empty else work_orders
            )
            fault_statuses = ["Fault", "Stopped", "Reduced capacity", "Down", "At risk"]
            registry_faults = machines[
                machines.status.isin(fault_statuses)
            ][["machine_id", "name", "machine_code", "plant", "status", "notes"]] \
                .rename(columns={"notes": "issue"})
            latest_machine_logs = (
                machine_logs.sort_values("date").groupby("machine_id").tail(1)
                if not machine_logs.empty else machine_logs
            )
            latest_faults = latest_machine_logs[
                latest_machine_logs.status.isin(fault_statuses)
            ][["machine_id", "status", "issue"]]
            latest_faults = latest_faults.merge(
                machines[["machine_id", "name", "machine_code", "plant"]],
                on="machine_id", how="left"
            )[["machine_id", "name", "machine_code", "plant", "status", "issue"]]
            faulted_machines = pd.concat(
                [registry_faults, latest_faults], ignore_index=True
            ).drop_duplicates("machine_id", keep="last")
            valid_attendance = attendance[
                attendance.attendance_status.isin(["Present", "Absent", "Half day"])
            ] if not attendance.empty else attendance
            marked_shifts = len(valid_attendance)
            attended_shifts = (
                (valid_attendance.attendance_status == "Present").sum()
                + (valid_attendance.attendance_status == "Half day").sum() * 0.5
                if marked_shifts else 0
            )
            attendance_rate = attended_shifts / marked_shifts * 100 if marked_shifts else None

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Production units", f"{output_units:,.0f}" if not production.empty else "—")
            c2.metric(
                "Production weight",
                f"{output_kg / 1000:,.1f} tonnes" if not production_detail.empty else "—"
            )
            c3.metric("Machine run hours", f"{run_hours:,.1f}" if not machine_logs.empty else "—")
            c4.metric("Logged uptime", f"{uptime:.1f}%" if uptime is not None else "—")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Downtime hours", f"{downtime_hours:,.1f}" if not machine_logs.empty else "—")
            c2.metric("Electricity used", f"{electricity:,.0f} kWh" if not utilities.empty else "—")
            c3.metric("Electricity cost", f"₹{electricity_cost:,.0f}" if not utilities.empty else "—")
            c4.metric(
                "Energy per tonne",
                f"{energy_per_tonne:,.1f} kWh/tonne" if energy_per_tonne is not None else "—"
            )
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric(
                "Attendance rate",
                f"{attendance_rate:.1f}%" if attendance_rate is not None else "—"
            )
            c2.metric(
                "Individual employee hours",
                f"{employee_hours:,.1f}" if not attendance.empty else "—"
            )
            c3.metric(
                "Legacy labour / contractor hours",
                f"{legacy_labour_hours:,.1f}" if not labour_logs.empty else "—"
            )
            c4.metric("Faulted machines", len(faulted_machines))
            c5.metric("Open maintenance orders", len(open_orders))
            st.caption(
                f"{analysis_start.isoformat()} through {analysis_end.isoformat()}. "
                "Employee attendance hours and legacy labour-log hours are reported separately "
                "to avoid double counting."
            )

            left, right = st.columns(2)
            with left:
                if not production_detail.empty:
                    production_trend = production_detail.assign(
                        period=add_period(production_detail, interval)
                    ).groupby("period").output_kg.sum().reset_index()
                    st.plotly_chart(px.line(
                        production_trend, x="period", y="output_kg", markers=True,
                        title=f"Production output — {interval}"
                    ), width="stretch")
                else:
                    st.info("No production records in the selected date range.")
            with right:
                if not production_detail.empty:
                    output_by_product = production_detail.groupby("name", dropna=False) \
                        .agg(units=("qty_units", "sum"), output_kg=("output_kg", "sum")) \
                        .reset_index().sort_values("output_kg", ascending=False)
                    st.plotly_chart(px.bar(
                        output_by_product, x="output_kg", y="name", orientation="h",
                        title="Output by product (kg)"
                    ), width="stretch")

            left, right = st.columns(2)
            with left:
                if not machine_logs.empty:
                    machine_summary = machine_logs.merge(
                        machines[["machine_id", "name"]], on="machine_id", how="left"
                    ).groupby("name", dropna=False).agg(
                        run_hours=("run_hours", "sum"),
                        downtime_hours=("downtime_hours", "sum"),
                        machine_output=("output_units", "sum"),
                    ).reset_index()
                    st.plotly_chart(px.bar(
                        machine_summary, x="name", y=["run_hours", "downtime_hours"],
                        barmode="group", title="Machine run hours vs downtime"
                    ), width="stretch")
                else:
                    st.info("No machine logs in the selected date range.")
            with right:
                if not utilities.empty:
                    utility_trend = utilities.assign(
                        period=add_period(utilities, interval)
                    ).groupby("period").agg(
                        electricity_kwh=("electricity_kwh", "sum"),
                        electricity_cost=("electricity_cost", "sum"),
                    ).reset_index()
                    st.plotly_chart(px.bar(
                        utility_trend, x="period", y="electricity_kwh",
                        title=f"Electricity consumption — {interval}"
                    ), width="stretch")
                else:
                    st.info("No utility readings in the selected date range.")

            st.subheader("Attendance and labour")
            left, right = st.columns(2)
            with left:
                if not attendance.empty:
                    attendance_by_status = attendance.groupby(
                        "attendance_status", dropna=False
                    ).size().reset_index(name="shifts")
                    st.plotly_chart(px.pie(
                        attendance_by_status, names="attendance_status", values="shifts",
                        title="Employee attendance status"
                    ), width="stretch")
                else:
                    st.info("No individual attendance records in the selected date range.")
            with right:
                labour_summaries = []
                if not attendance.empty:
                    employee_summary = attendance.merge(
                        employees[["employee_id", "department"]],
                        on="employee_id", how="left"
                    ).groupby("department", dropna=False).agg(
                        hours=("regular_hours", "sum"),
                        overtime_hours=("overtime_hours", "sum"),
                    ).reset_index()
                    employee_summary["record_type"] = "Employee"
                    labour_summaries.append(employee_summary)
                if not labour_logs.empty:
                    legacy_summary = labour_logs.assign(
                        hours=(
                            (labour_logs.employee_count + labour_logs.contractor_count)
                            * labour_logs.hours_per_person
                        ),
                        overtime_hours=0,
                        department=labour_logs.department.fillna("Not recorded"),
                    ).groupby("department", dropna=False).agg(
                        hours=("hours", "sum"),
                        overtime_hours=("overtime_hours", "sum"),
                    ).reset_index()
                    legacy_summary["record_type"] = "Legacy labour / contractor"
                    labour_summaries.append(legacy_summary)
                if labour_summaries:
                    workforce_hours = pd.concat(labour_summaries, ignore_index=True)
                    st.plotly_chart(px.bar(
                        workforce_hours, x="department", y="hours",
                        color="record_type", barmode="group",
                        title="Recorded work hours by department and record source"
                    ), width="stretch")
                else:
                    st.info("No employee or legacy labour hours are recorded for this period.")

            st.subheader("Equipment status and maintenance follow-up")
            if not faulted_machines.empty:
                st.write("Faults reported in the selected period or machine register")
                st.dataframe(
                    faulted_machines[["name", "machine_code", "plant", "status", "issue"]],
                    width="stretch", hide_index=True
                )
            if not open_orders.empty:
                order_view = open_orders.merge(
                    machines[["machine_id", "name"]], on="machine_id", how="left"
                ).sort_values(["priority", "target_date"])
                st.dataframe(
                    order_view[["name", "reported_date", "issue", "priority",
                                "status", "assigned_to", "target_date"]],
                    width="stretch", hide_index=True
                )
            if faulted_machines.empty and open_orders.empty:
                st.success("No current machine faults or open maintenance orders are recorded.")


def page_analysis_dashboard(sales, products):
    st.title("📊 Company Analysis Dashboard")
    st.caption(
        "A consolidated view of commercial performance, mill output, utilities, and workforce activity."
    )
    st.warning(
        "Gross profit uses the app's estimated raw-material cost model. Payroll is manually entered; "
        "this dashboard is an operational summary, not statutory accounting."
    )

    today = dt.date.today()
    controls = st.columns(3)
    start_date = controls[0].date_input(
        "Analysis from", today - dt.timedelta(days=89), key="company_analysis_start"
    )
    end_date = controls[1].date_input("Analysis to", today, key="company_analysis_end")
    frequency = controls[2].selectbox(
        "Trend interval", PERIODS, index=2, key="company_analysis_frequency"
    )
    if start_date > end_date:
        st.error("The start date must be on or before the end date.")
        return

    def in_range(frame, date_column):
        if frame.empty:
            return frame.copy()
        dates = pd.to_datetime(frame[date_column], errors="coerce").dt.date
        return frame.loc[dates.between(start_date, end_date)].copy()

    production = in_range(load("production"), "date")
    machine_logs = in_range(load("machine_logs"), "date")
    utilities = in_range(load("utility_logs"), "date")
    attendance = in_range(load("employee_attendance"), "work_date")
    prospects = in_range(load("prospects"), "created_date")
    calls = in_range(load("daily_calls"), "date")
    sales_range = in_range(sales, "date")

    machines = load("machines")
    work_orders = load("maintenance_work_orders")
    employees = load("employees")
    leave_records = load("employee_leave")
    welfare = load("employee_welfare")

    days_in_period = (end_date - start_date).days + 1
    previous_start = start_date - dt.timedelta(days=days_in_period)
    previous_end = start_date - dt.timedelta(days=1)
    previous_sales = sales.copy()
    if not previous_sales.empty:
        previous_dates = pd.to_datetime(previous_sales.date, errors="coerce").dt.date
        previous_sales = previous_sales.loc[
            previous_dates.between(previous_start, previous_end)
        ]

    revenue = sales_range.revenue.sum() if not sales_range.empty else 0
    gross_profit = sales_range.gross_profit.sum() if not sales_range.empty else 0
    margin = gross_profit / revenue * 100 if revenue else 0
    prior_revenue = previous_sales.revenue.sum() if not previous_sales.empty else 0
    revenue_delta = (
        f"{(revenue / prior_revenue - 1) * 100:+.1f}% vs previous period"
        if prior_revenue else None
    )

    production_kg = 0.0
    production_detail = production.copy()
    if not production_detail.empty:
        production_detail = production_detail.merge(
            products[["product_id", "pack_size_kg"]], on="product_id", how="left"
        )
        production_detail["output_kg"] = (
            production_detail.qty_units * production_detail.pack_size_kg.fillna(0)
        )
        production_kg = production_detail.output_kg.sum()

    run_hours = machine_logs.run_hours.sum() if not machine_logs.empty else 0
    downtime_hours = machine_logs.downtime_hours.sum() if not machine_logs.empty else 0
    observed_hours = run_hours + downtime_hours
    uptime = run_hours / observed_hours * 100 if observed_hours else None
    electricity = utilities.electricity_kwh.sum() if not utilities.empty else 0
    electricity_cost = utilities.electricity_cost.sum() if not utilities.empty else 0

    open_orders = (
        work_orders[~work_orders.status.isin(["Completed", "Cancelled"])]
        if not work_orders.empty else work_orders
    )
    active_workers = int((employees.status == "Active").sum()) if not employees.empty else 0
    valid_attendance = attendance[
        attendance.attendance_status.isin(["Present", "Absent", "Half day"])
    ] if not attendance.empty else attendance
    marked_shifts = len(valid_attendance)
    attended_shifts = (
        (valid_attendance.attendance_status == "Present").sum()
        + (valid_attendance.attendance_status == "Half day").sum() * 0.5
        if marked_shifts else 0
    )
    attendance_rate = attended_shifts / marked_shifts * 100 if marked_shifts else None

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sales revenue", inr(revenue), revenue_delta)
    c2.metric("Estimated gross profit", inr(gross_profit), f"{margin:.1f}% margin")
    c3.metric("Volume shipped", f"{(sales_range.volume_kg.sum() / 1000):,.1f} tonnes"
              if not sales_range.empty else "0 tonnes")
    c4.metric("Production output", f"{production_kg / 1000:,.1f} tonnes")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Machine uptime", f"{uptime:.1f}%" if uptime is not None else "—")
    c2.metric("Electricity consumed", f"{electricity:,.0f} kWh")
    c3.metric("Electricity cost", f"₹{electricity_cost:,.0f}")
    c4.metric("Active workers", active_workers)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Clients with sales", sales_range.client_id.nunique() if not sales_range.empty else 0)
    c2.metric("New leads in period", len(prospects))
    c3.metric("Attendance rate", f"{attendance_rate:.1f}%" if attendance_rate is not None else "—")
    c4.metric("Open maintenance orders", len(open_orders))
    st.caption(
        f"Attendance rate includes only shifts marked Present, Absent, or Half day. "
        f"Period: {start_date.isoformat()} through {end_date.isoformat()}."
    )

    overview_tab, commercial_tab, operations_tab = st.tabs(
        ["Business overview", "Sales & customer pipeline", "Mill & workforce"]
    )
    with overview_tab:
        if not sales_range.empty:
            revenue_trend = sales_range.assign(
                period=add_period(sales_range, frequency)
            ).groupby("period").agg(
                revenue=("revenue", "sum"),
                gross_profit=("gross_profit", "sum"),
            ).reset_index()
            st.plotly_chart(px.bar(
                revenue_trend, x="period", y=["revenue", "gross_profit"],
                barmode="group", title=f"Revenue and estimated gross profit — {frequency}"
            ), width="stretch")
        else:
            st.info("No sales records in this period.")

        volume_trends = []
        if not sales_range.empty:
            shipped = sales_range.assign(
                period=add_period(sales_range, frequency)
            ).groupby("period").volume_kg.sum().rename("Shipped volume (kg)")
            volume_trends.append(shipped)
        if not production_detail.empty:
            produced = production_detail.assign(
                period=add_period(production_detail, frequency)
            ).groupby("period").output_kg.sum().rename("Produced volume (kg)")
            volume_trends.append(produced)
        if volume_trends:
            volume_comparison = pd.concat(volume_trends, axis=1).fillna(0).reset_index()
            st.plotly_chart(px.bar(
                volume_comparison, x="period", y=list(volume_comparison.columns[1:]),
                barmode="group", title=f"Production and shipped volume — {frequency}"
            ), width="stretch")
        else:
            st.info("No production or shipment records in this period.")

    with commercial_tab:
        if not sales_range.empty:
            c1, c2 = st.columns(2)
            with c1:
                product_sales = sales_range.groupby("name").revenue.sum() \
                    .nlargest(10).reset_index()
                st.plotly_chart(px.bar(
                    product_sales, x="revenue", y="name", orientation="h",
                    title="Top products by revenue"
                ), width="stretch")
            with c2:
                state_sales = sales_range.assign(
                    state=sales_range.state.fillna("Not recorded")
                ).groupby("state").revenue.sum().nlargest(10).reset_index()
                st.plotly_chart(px.bar(
                    state_sales, x="state", y="revenue",
                    title="Revenue by state"
                ), width="stretch")
        else:
            st.info("Add sales to analyze product and state performance.")

        c1, c2 = st.columns(2)
        with c1:
            if not prospects.empty:
                lead_summary = prospects.assign(
                    source=prospects.source.fillna("Not recorded"),
                    status=prospects.status.fillna("Unspecified"),
                ).groupby(["source", "status"]).size().reset_index(name="leads")
                st.plotly_chart(px.bar(
                    lead_summary, x="source", y="leads", color="status", barmode="stack",
                    title="New leads by source and pipeline status"
                ), width="stretch")
            else:
                st.info("No new leads were recorded in this period.")
        with c2:
            if not calls.empty:
                call_summary = calls.assign(
                    call_date=pd.to_datetime(calls.date, errors="coerce")
                ).groupby("call_status", dropna=False).size().reset_index(name="calls")
                st.plotly_chart(px.pie(
                    call_summary, names="call_status", values="calls",
                    title="Client call outcomes"
                ), width="stretch")
            else:
                st.info("No client calls were recorded in this period.")

    with operations_tab:
        c1, c2 = st.columns(2)
        with c1:
            if not machine_logs.empty:
                machine_view = machine_logs.merge(
                    machines[["machine_id", "name"]], on="machine_id", how="left"
                )
                machine_summary = machine_view.groupby("name", dropna=False).agg(
                    run_hours=("run_hours", "sum"),
                    downtime_hours=("downtime_hours", "sum"),
                ).reset_index()
                st.plotly_chart(px.bar(
                    machine_summary, x="name", y=["run_hours", "downtime_hours"],
                    barmode="group", title="Machine run time and downtime"
                ), width="stretch")
            else:
                st.info("No machine logs in this period.")
        with c2:
            if not utilities.empty:
                energy_summary = utilities.assign(
                    period=add_period(utilities, frequency)
                ).groupby("period").agg(
                    electricity_kwh=("electricity_kwh", "sum"),
                    electricity_cost=("electricity_cost", "sum"),
                ).reset_index()
                st.plotly_chart(px.bar(
                    energy_summary, x="period", y="electricity_kwh",
                    title=f"Electricity consumption — {frequency}"
                ), width="stretch")
            else:
                st.info("No utility readings in this period.")

        if not attendance.empty:
            attendance_view = attendance.merge(
                employees[["employee_id", "name", "department"]],
                on="employee_id", how="left"
            )
            people_summary = attendance_view.groupby("department", dropna=False).agg(
                regular_hours=("regular_hours", "sum"),
                overtime_hours=("overtime_hours", "sum"),
            ).reset_index()
            st.plotly_chart(px.bar(
                people_summary, x="department", y=["regular_hours", "overtime_hours"],
                barmode="group", title="Recorded workforce hours by department"
            ), width="stretch")
        else:
            st.info("No individual attendance records in this period.")

        alert_counts = {
            "Overtime awaiting approval": int((attendance.overtime_status == "Pending").sum())
            if not attendance.empty else 0,
            "Leave awaiting decision": int((leave_records.status == "Pending").sum())
            if not leave_records.empty else 0,
            "Open worker support items": int((welfare.status == "Open").sum())
            if not welfare.empty else 0,
        }
        st.subheader("Open follow-ups")
        st.dataframe(
            pd.DataFrame([{"Follow-up": label, "Items": count}
                          for label, count in alert_counts.items()]),
            width="stretch", hide_index=True
        )


def page_growth(sales, targets):
    st.title("🚀 Growth & Targets")
    if sales.empty:
        return
    c1, c2, c3, c4 = st.columns(4)
    m = growth(sales, "Monthly")
    q = growth(sales, "Quarterly")
    y = growth(sales, "Annually")

    def pct(s):
        v = s.dropna()
        return f"{v.iloc[-1]:+.1f}%" if len(v) else "—"

    c1.metric("Latest MoM", pct(m["rev_growth_%"]))
    c2.metric("Latest QoQ", pct(q["rev_growth_%"]))
    c3.metric("Latest YoY", pct(m["yoy_%"]))
    tot = y.revenue.dropna()
    cagr = ((tot.iloc[-1] / tot.iloc[0]) ** (1 / max(len(tot) - 1, 1)) - 1) * 100 if len(tot) > 1 else np.nan
    c4.metric("CAGR (annual)", f"{cagr:.1f}%" if not pd.isna(cagr) else "—")

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        fig = go.Figure()
        fig.add_bar(x=q.period, y=q.revenue, name="Revenue", marker_color="#c8a24a")
        fig.add_scatter(x=q.period, y=q.gm_pct * q.revenue / 100, name="Gross profit",
                        line=dict(color="#2b6cb0", width=3))
        fig.update_layout(title="Quarterly revenue vs gross profit", height=360,
                          margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
    with c2:
        fig = px.line(m, x="period", y=["rev_growth_%", "vol_growth_%", "yoy_%"], markers=True,
                      title="Monthly growth (%)")
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")

    st.subheader("🎯 Target vs Actual (Revenue)")
    if targets.empty:
        st.info("No targets set. Add them in Data Entry → Targets.")
    else:
        t = targets[targets.metric == "Revenue"].copy()
        qa = q.copy()
        qa["period_short"] = qa.period  # e.g. 2025Q1
        mrg = qa.merge(t, left_on="period_short", right_on="period", how="left")
        mrg["achievement_%"] = (mrg.revenue / mrg.target_value * 100).round(1)
        fig = go.Figure()
        fig.add_bar(x=mrg.period_short, y=mrg.revenue, name="Actual", marker_color="#9ec27a")
        fig.add_bar(x=mrg.period_short, y=mrg.target_value, name="Target", marker_color="#d9d9d9")
        fig.update_layout(barmode="group", height=360, title="Quarterly target vs actual",
                          margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
        st.dataframe(mrg[["period_short", "revenue", "target_value", "achievement_%"]]
                     .rename(columns={"period_short": "Quarter", "revenue": "Actual",
                                      "target_value": "Target"}),
                     width="stretch", hide_index=True)

    st.subheader("📈 Run-rate projection (next 3 months)")
    last6 = m.tail(6)
    if len(last6) >= 3:
        slope = np.polyfit(range(len(last6)), last6.revenue.values, 1)[0]
        proj = [last6.revenue.iloc[-1] + slope * (i + 1) for i in range(3)]
        proj_df = pd.DataFrame({"Month": [f"M+{i+1}" for i in range(3)],
                                "Projected revenue": [inr(p) for p in proj]})
        st.dataframe(proj_df, width="stretch", hide_index=True)
        st.caption("Linear trend on last 6 months. Use with the seasonality insight before committing budgets.")


def page_insights(sales, rm_prices, clients, targets, comp):
    st.title("🧠 Insights & Strategy")
    ins = generate_insights(sales, rm_prices, clients, targets)
    st.subheader("Auto-generated action list")
    if ins.empty:
        st.success("No alerts — business is within guardrails.")
    else:
        for p in ["🔴 High", "🟠 Medium", "🟢 Opportunity"]:
            sub = ins[ins.Priority == p]
            if len(sub):
                st.markdown(f"**{p} — {len(sub)} item(s)**")
                for _, r in sub.iterrows():
                    with st.expander(f"{r.Area} → {r.Finding}"):
                        st.write(f"**Recommended action:** {r['Recommended Action']}")
                        st.write(f"**Expected impact:** {r['Expected Impact']}")

    st.divider()
    st.markdown(PLAYBOOK)

    st.divider()
    st.subheader("🏁 Competitive benchmark (illustrative — edit in DB)")
    if comp.empty:
        return
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(px.bar(comp.sort_values("est_market_share_pct"), x="est_market_share_pct",
                               y="brand", orientation="h", color="threat_level",
                               title="Estimated market share (%)"), width="stretch")
    with c2:
        st.plotly_chart(px.scatter(comp, x="price_index", y="est_market_share_pct",
                                   size="est_market_share_pct", color="company", text="brand",
                                   title="Price index vs share (1.0 = our price)"),
                        width="stretch")
    st.dataframe(comp, width="stretch", hide_index=True)
    st.caption("Price index: >1 = priced above us, <1 = priced below us. Update with your own trade intel.")


def page_data_entry(rms, products, clients):
    st.title("✍️ Data Entry")
    tabs = st.tabs(["Sales invoice", "RM purchase / price", "Production",
                    "Client", "Interaction", "Target", "Daily call", "Demand feedback"])

    with tabs[0]:
        with st.form("f_sales", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            d = c1.date_input("Date", dt.date.today())
            cli = c2.selectbox("Client", clients.name if not clients.empty else ["—"])
            prd = c3.selectbox("Product", products.name if not products.empty else ["—"])
            c4, c5, c6 = st.columns(3)
            q = c4.number_input("Qty (units)", 1.0, step=1.0)
            price = c5.number_input("Unit price ₹", 0.0, step=1.0)
            disc = c6.number_input("Discount %", 0.0, step=0.5)
            c7, c8 = st.columns(2)
            ret = c7.number_input("Returns (units)", 0.0, step=1.0)
            stt = c8.selectbox("State", STATES)
            if st.form_submit_button("Save invoice") and not clients.empty and not products.empty:
                cid = int(clients.loc[clients.name == cli, "client_id"].iloc[0])
                pid = int(products.loc[products.name == prd, "product_id"].iloc[0])
                ch = clients.loc[clients.client_id == cid, "type"].iloc[0]
                with db() as c:
                    n = c.execute("SELECT COUNT(*) FROM sales").fetchone()[0] + 1
                    c.execute("INSERT INTO sales(date,invoice_no,client_id,product_id,qty_units,"
                              "unit_price,discount_pct,state,channel,returns_units) VALUES(?,?,?,?,?,?,?,?,?,?)",
                              (str(d), f"INV{n+100000:06d}", cid, pid, q, price, disc, stt, ch, ret))
                st.success("Invoice saved.")

    with tabs[1]:
        with st.form("f_rm", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            d = c1.date_input("Date", dt.date.today(), key="rmd")
            rm = c2.selectbox("Material", rms.name if not rms.empty else ["—"])
            px_ = c3.number_input("Price ₹/unit", 0.0, step=0.1)
            c4, c5 = st.columns(2)
            qty_ = c4.number_input("Qty purchased", 0.0, step=100.0)
            mois = c5.number_input("Moisture % (wheat only)", 0.0, step=0.1)
            if st.form_submit_button("Save price") and not rms.empty:
                rid = int(rms.loc[rms.name == rm, "rm_id"].iloc[0])
                sup = rms.loc[rms.rm_id == rid, "supplier"].iloc[0]
                with db() as c:
                    c.execute("INSERT INTO rm_prices(rm_id,date,price_per_unit,qty_purchased,"
                              "supplier,moisture_pct) VALUES(?,?,?,?,?,?)",
                              (rid, str(d), px_, qty_, sup, mois or None))
                st.success("Price recorded.")

    with tabs[2]:
        with st.form("f_prod", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            d = c1.date_input("Date", dt.date.today(), key="pd")
            prd = c2.selectbox("Product", products.name if not products.empty else ["—"], key="pdp")
            q = c3.number_input("Units produced", 0.0, step=1.0)
            c4, c5 = st.columns(2)
            plant = c4.selectbox("Plant", ["Plant-A Nashik", "Plant-B Indore", "Plant-C Rajkot"])
            batch = c5.text_input("Batch no.", "")
            if st.form_submit_button("Save production") and not products.empty:
                pid = int(products.loc[products.name == prd, "product_id"].iloc[0])
                with db() as c:
                    c.execute("INSERT INTO production(date,product_id,qty_units,plant,batch_no)"
                              " VALUES(?,?,?,?,?)", (str(d), pid, q, plant, batch))
                st.success("Production logged.")

    with tabs[3]:
        with st.form("f_client", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            nm = c1.text_input("Client name")
            ty = c2.selectbox("Type", CLIENT_TYPES)
            stt = c3.selectbox("State", STATES, key="cst")
            c4, c5, c6 = st.columns(3)
            city = c4.text_input("City")
            cp = c5.text_input("Contact person")
            ph = c6.text_input("Phone")
            c7, c8 = st.columns(2)
            region = c7.selectbox("Region", REGIONS,
                                  index=REGIONS.index(STATE_REGION.get(stt, "North")))
            cd = c8.number_input("Credit days", 0, step=1)
            if st.form_submit_button("Add client") and nm:
                with db() as c:
                    c.execute("INSERT INTO clients(name,type,state,city,contact_person,phone,since,credit_days,region)"
                              " VALUES(?,?,?,?,?,?,?,?,?)",
                              (nm, ty, stt, city, cp, ph, str(dt.date.today()), cd, region))
                st.success("Client added.")

    with tabs[4]:
        with st.form("f_int", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            d = c1.date_input("Date", dt.date.today(), key="id")
            cli = c2.selectbox("Client", clients.name if not clients.empty else ["—"], key="icl")
            mode = c3.selectbox("Mode", ["Call", "Visit", "Email", "WhatsApp", "Video"])
            c4, c5, c6 = st.columns(3)
            topic = c4.text_input("Topic")
            sent = c5.selectbox("Sentiment", ["Positive", "Neutral", "Negative"])
            fu = c6.date_input("Follow-up date", dt.date.today())
            notes = st.text_area("Notes")
            na = st.text_input("Next action")
            if st.form_submit_button("Log interaction") and not clients.empty:
                cid = int(clients.loc[clients.name == cli, "client_id"].iloc[0])
                with db() as c:
                    c.execute("INSERT INTO interactions(date,client_id,mode,topic,notes,sentiment,"
                              "next_action,follow_up_date) VALUES(?,?,?,?,?,?,?,?)",
                              (str(d), cid, mode, topic, notes, sent, na, str(fu)))
                st.success("Interaction logged.")

    with tabs[5]:
        with st.form("f_target", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            per = c1.text_input("Period (e.g. 2025Q1 or 2025-06)")
            scope = c2.selectbox("Scope", ["Company", "State", "Product", "Client"])
            sv = c3.text_input("Scope value", "All")
            c4, c5 = st.columns(2)
            metric = c4.selectbox("Metric", ["Revenue", "Volume_kg", "GrossProfit"])
            val = c5.number_input("Target value", 0.0, step=1000.0)
            if st.form_submit_button("Save target") and per:
                with db() as c:
                    c.execute("INSERT INTO targets(period,scope,scope_value,metric,target_value)"
                              " VALUES(?,?,?,?,?)", (per, scope, sv, metric, val))
                st.success("Target saved.")

    with tabs[6]:
        with st.form("f_daily_call", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            call_date = c1.date_input("Call date", dt.date.today(), key="call_date")
            cli = c2.selectbox("Client", clients.name if not clients.empty else ["—"], key="daily_call_client")
            mode = c3.selectbox("Call mode", ["Phone", "Visit", "WhatsApp", "Video", "Email"], key="call_mode")
            c4, c5, c6 = st.columns(3)
            person = c4.text_input("Person contacted")
            status = c5.selectbox("Call status", ["Called", "Not reachable", "Follow-up needed", "Completed"],
                                  key="call_status")
            follow_up = c6.date_input("Follow-up date", dt.date.today(), key="call_follow_up")
            notes = st.text_area("Call notes / customer feedback")
            next_action = st.text_input("Next action")
            if st.form_submit_button("Save daily call") and not clients.empty:
                cid = int(clients.loc[clients.name == cli, "client_id"].iloc[0])
                with db() as c:
                    c.execute("INSERT INTO daily_calls(date,client_id,mode,call_status,notes,"
                              "next_action,follow_up_date,contacted_person) "
                              "VALUES(?,?,?,?,?,?,?,?)",
                              (str(call_date), cid, mode, status, notes, next_action,
                               str(follow_up), person))
                st.success("Daily call saved.")

    with tabs[7]:
        with st.form("f_daily_demand", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            feedback_date = c1.date_input("Feedback date", dt.date.today(), key="feedback_date")
            cli = c2.selectbox("Client", clients.name if not clients.empty else ["—"], key="feedback_client")
            prd = c3.selectbox("Product", products.name if not products.empty else ["—"], key="feedback_product")
            c4, c5, c6 = st.columns(3)
            state_value = c4.selectbox("State", STATES, key="feedback_state")
            region_value = c5.selectbox("Region", REGIONS,
                                        index=REGIONS.index(STATE_REGION.get(state_value, "North")))
            city_value = c6.text_input("City / market")
            c7, c8 = st.columns(2)
            demand_units = c7.number_input("Demand expected (units)", 0.0, step=1.0)
            demand_level = c8.selectbox("Demand level", ["Low", "Medium", "High", "Urgent"])
            competitor = st.text_input("Competitor / alternative mentioned")
            feedback_text = st.text_area("Customer feedback")
            if (st.form_submit_button("Save daily feedback")
                    and not clients.empty and not products.empty):
                cid = int(clients.loc[clients.name == cli, "client_id"].iloc[0])
                pid = int(products.loc[products.name == prd, "product_id"].iloc[0])
                with db() as c:
                    c.execute("INSERT INTO client_feedback(date,client_id,product_id,state,region,city,"
                              "demand_units,demand_level,feedback,competitor) "
                              "VALUES(?,?,?,?,?,?,?,?,?,?)",
                              (str(feedback_date), cid, pid, state_value, region_value, city_value,
                               demand_units, demand_level, feedback_text, competitor))
                st.success("Daily demand feedback saved.")


def page_admin():
    st.title("⚙️ Export & Admin")
    st.warning(
        "Exports may contain confidential employee contact, address, and pay data. "
        "Restrict access to downloaded files. Government ID last digits are masked in employee exports."
    )
    st.subheader("Download data")
    for t in ["sales", "rm_prices", "production", "clients", "interactions", "daily_calls",
              "client_feedback", "prospects", "machines", "machine_logs",
              "maintenance_work_orders", "labour_logs", "employees", "employee_attendance",
              "employee_leave", "employee_pay_records", "employee_welfare",
              "utility_logs", "products", "bom", "targets"]:
        df = load(t)
        if t == "employees":
            df["government_id"] = df.apply(
                lambda row: govt_id_summary(row, include_last_four=False), axis=1
            )
            df = df.drop(columns=["govt_id_type", "govt_id_last4"])
        c1, c2 = st.columns([3, 1])
        c1.write(f"**{t}** — {len(df):,} rows")
        c2.download_button(f"⬇️ {t}.csv", df.to_csv(index=False).encode(),
                           f"{t}.csv", "text/csv", key=f"dl_{t}")

    st.divider()
    st.subheader("Reset demo database")
    st.warning("This deletes ALL data in this SQLite file and re-seeds demo data.")
    if st.button("🗑️ Reset & re-seed"):
        with db() as c:
            for t in ["sales", "rm_prices", "production", "clients", "interactions", "daily_calls",
                      "client_feedback", "prospects", "machine_logs", "maintenance_work_orders",
                      "employee_attendance", "employee_leave", "employee_pay_records",
                      "employee_welfare", "employees", "labour_logs", "utility_logs",
                      "products", "bom", "targets", "raw_materials", "competitors"]:
                c.execute(f"DELETE FROM {t}")
            c.execute("DELETE FROM machines")
        seed_db()
        st.success("Database reset.")
        st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# 7. MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    ensure_db()

    sales = load_sales()
    rm_prices = load("rm_prices")
    rms = load("raw_materials")
    products = load("products")
    clients = load("clients")
    inter = load("interactions")
    targets = load("targets")
    comp = load("competitors")
    bom = load("bom")
    calls = load("daily_calls")
    feedback = load("client_feedback")
    st.sidebar.title("🌾 WheatOps")
    st.sidebar.caption("Sales & Marketing + Business Analytics cockpit")
    page = st.sidebar.radio("Navigate", [
        "Analysis Dashboard", "Command Center", "Raw Materials", "Products & BOM", "Sales Analytics",
        "States & Clients", "Growth & Targets", "Insights & Strategy",
        "Data Entry", "CRM & Lead Intake", "Mill Operations", "Workforce & HR", "Export & Admin"])

    st.sidebar.divider()
    st.sidebar.metric("Total revenue", inr(sales.revenue.sum()) if not sales.empty else "—")
    st.sidebar.metric("Clients", f"{len(clients)}")
    st.sidebar.metric("Products", f"{len(products)}")
    st.sidebar.caption("Data: SQLite `wheat_erp.db`")

    if page == "Analysis Dashboard":
        page_analysis_dashboard(sales, products)
    elif page == "Command Center":
        page_command_center(sales, rm_prices, clients)
    elif page == "Raw Materials":
        page_raw_materials(rm_prices, rms)
    elif page == "Products & BOM":
        page_products(sales, products, bom, rms)
    elif page == "Sales Analytics":
        page_sales(sales)
    elif page == "States & Clients":
        page_states_clients(sales, clients, inter, calls, feedback, products)
    elif page == "Growth & Targets":
        page_growth(sales, targets)
    elif page == "Insights & Strategy":
        page_insights(sales, rm_prices, clients, targets, comp)
    elif page == "Data Entry":
        page_data_entry(rms, products, clients)
    elif page == "CRM & Lead Intake":
        page_crm(products)
    elif page == "Mill Operations":
        page_operations(products)
    elif page == "Workforce & HR":
        page_workforce_hr()
    elif page == "Export & Admin":
        page_admin()


if __name__ == "__main__":
    main()
