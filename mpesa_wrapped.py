#!/usr/bin/env python3
"""
M-Pesa Wrapped
==============
Turns a Safaricom M-Pesa statement PDF into a Spotify-Wrapped-style story page.

Usage:
    python mpesa_wrapped.py statement.pdf
    python mpesa_wrapped.py statement.pdf --password 12345678 --out my_wrapped.html
    python mpesa_wrapped.py statement.pdf --year 2026 --hide-names --csv transactions.csv

Requirements:  pip install pdfplumber pandas

The statement password is the one Safaricom sends by SMS (usually your ID number).
If you leave out --password and the PDF is locked, you'll be asked for it.

Everything runs on your own machine; the output is a single HTML file with
no external requests.
"""

from __future__ import annotations

import argparse
import getpass
import io
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

# ---------------------------------------------------------------------------
# 1. EDIT ME: merchant -> (display name, category)
#    Keys are matched case-insensitively against the merchant/paybill name;
#    the first key that matches wins. Add your own regulars here to make the
#    categories sharper. Use None as the display name to keep the original name.
# ---------------------------------------------------------------------------
MERCHANTS: dict[str, tuple[str | None, str]] = {
    # Your regulars (checked first)
    "BLAQ PAQ": ("Blaq Paq", "Eating out"),
    "TBC HUB": ("Text Book Centre", "Shopping"),
    "TEXT BOOK CENTRE": ("Text Book Centre", "Shopping"),
    "GUIDERIG": ("Concert tickets", "Entertainment & events"),
    "MOJA EXPRESSWAY": ("Nairobi Expressway", "Transport"),
    "CADILLAC": ("Cadillac Sports Bar", "Drinks & nights out"),
    "MICOS DRYCLEANERS": ("Micos Drycleaners", "Personal care"),
    "WOOLWORTH": ("Woolworths", "Shopping"),
    "TAM POP": ("Tam Pop and Pick", "Eating out"),
    "CHILDREN OF GOD": ("Children of God Relief Institute", "Giving"),
    "IM PREPAID": ("I&M prepaid card", "Bank & savings"),
    "OPTICA": ("Optica", "Health"),
    "CAVALLI": ("Cavalli at the Manor", "Drinks & nights out"),
    "QUICKET": ("Quicket", "Entertainment & events"),
    "TICKETYETU": ("Ticketyetu", "Entertainment & events"),
    "SOMETHING RANDOM": ("Something Random", "Entertainment & events"),
    "LVCT": ("LVCT", "Entertainment & events"),
    "VANTAGE SOLUTIONS": ("Vantage Solutions", "Entertainment & events"),
    "PEEKABOO": ("Peekaboo Karen", "Entertainment & events"),
    "PAPRIKA": ("Paprika", "Eating out"),
    "TAWAKAL": ("Tawakal", "Eating out"),
    "MEGA WINES": ("Mega Wines & Spirits", "Drinks & nights out"),
    "SAMSUNG": ("Samsung", "Shopping"),
    "FLOWER FACTORY": ("Flower Factory", "Shopping"),
    # Payment processors: the name doesn't say what was bought
    "TINGG": ("Tingg", "Online payments"),
    "IPAY": ("iPay", "Online payments"),
    "PESAPAL": ("Pesapal", "Online payments"),
    "PAYSTACK": ("Paystack", "Online payments"),
    "EVOPAY": ("Evopay", "Online payments"),
    "PAYTECH": ("Paytech", "Online payments"),
    "LESAN CATERERS": ("Lesan Caterers", "Eating out"),  # before "KCB", which is in its name
    "GALITOS": ("Galitos", "Eating out"),
    "BAR NEXT DOOR": ("Bar Next Door", "Drinks & nights out"),
    "ANCIENT CELLAR": ("Ancient Cellar", "Drinks & nights out"),
    "PARKNGO": ("ParkNGo", "Transport"),
    "EXTREME STYLING": ("Extreme Styling Studio", "Personal care"),
    "AVA APOTHEKE": ("Ava Apotheke", "Health"),
    "JAMII TELECOM": ("Faiba", "Bills & utilities"),
    "STARLINK": ("Starlink", "Bills & utilities"),
    "E- CITIZEN": ("eCitizen", "Bills & utilities"),
    "E-CITIZEN": ("eCitizen", "Bills & utilities"),
    "BRITAM": ("Britam", "Bank & savings"),
    "NCBA": ("NCBA", "Bank & savings"),
    "KCB": ("KCB", "Bank & savings"),
    "EQUITY": ("Equity", "Bank & savings"),
    "IM BANK": ("I&M Bank", "Bank & savings"),
    # Groceries & supermarkets
    "NAIVAS": ("Naivas", "Groceries"),
    "CARREFOUR": ("Carrefour", "Groceries"),
    "MAJID AL FUTTAIM": ("Carrefour", "Groceries"),
    "QUICK MART": ("Quickmart", "Groceries"),
    "QUICKMART": ("Quickmart", "Groceries"),
    "CHANDARANA": ("Chandarana", "Groceries"),
    "CLEANSHELF": ("Cleanshelf", "Groceries"),
    "MAGUNAS": ("Magunas", "Groceries"),
    # Eating out & delivery
    "JAVA": ("Java House", "Eating out"),
    "ARTCAFFE": ("Artcaffe", "Eating out"),
    "KFC": ("KFC", "Eating out"),
    "CHICKEN INN": ("Chicken Inn", "Eating out"),
    "PIZZA INN": ("Pizza Inn", "Eating out"),
    "DOMINO": ("Domino's", "Eating out"),
    "BURGER KING": ("Burger King", "Eating out"),
    "CAFE JAVERI": ("Cafe Javeri", "Eating out"),
    "GLOVO": ("Glovo", "Eating out"),
    "UBER EATS": ("Uber Eats", "Eating out"),
    "BOLT FOOD": ("Bolt Food", "Eating out"),
    # Transport & fuel
    "UBER": ("Uber", "Transport"),
    "BOLT": ("Bolt", "Transport"),
    "LITTLE": ("Little Cab", "Transport"),
    "FARAS": ("Faras", "Transport"),
    "SHELL": ("Shell", "Transport"),
    "TOTALENERGIES": ("TotalEnergies", "Transport"),
    "TOTAL ": ("TotalEnergies", "Transport"),
    "RUBIS": ("Rubis", "Transport"),
    "OLA ENERGY": ("Ola Energy", "Transport"),
    "SGR": ("Madaraka Express", "Transport"),
    "KENYA RAILWAYS": ("Madaraka Express", "Transport"),
    "KQ": ("Kenya Airways", "Transport"),
    "KENYA AIRWAYS": ("Kenya Airways", "Transport"),
    "JAMBOJET": ("Jambojet", "Transport"),
    # Bills & utilities
    "KPLC": ("KPLC", "Bills & utilities"),
    "KENYA POWER": ("KPLC", "Bills & utilities"),
    "NAIROBI WATER": ("Nairobi Water", "Bills & utilities"),
    "ZUKU": ("Zuku", "Bills & utilities"),
    "SAFARICOM HOME": ("Safaricom Home", "Bills & utilities"),
    "FAIBA": ("Faiba", "Bills & utilities"),
    "DSTV": ("DStv", "Bills & utilities"),
    "GOTV": ("GOtv", "Bills & utilities"),
    "STARTIMES": ("StarTimes", "Bills & utilities"),
    "KRA": ("KRA", "Bills & utilities"),
    "NHIF": ("SHA/NHIF", "Bills & utilities"),
    "SHA ": ("SHA/NHIF", "Bills & utilities"),
    "SOCIAL HEALTH": ("SHA/NHIF", "Bills & utilities"),
    "NSSF": ("NSSF", "Bills & utilities"),
    "ECITIZEN": ("eCitizen", "Bills & utilities"),
    # Shopping
    "JUMIA": ("Jumia", "Shopping"),
    "KILIMALL": ("Kilimall", "Shopping"),
    "TEMU": ("Temu", "Shopping"),
    "MR PRICE": ("Mr Price", "Shopping"),
    "LC WAIKIKI": ("LC Waikiki", "Shopping"),
    "DECATHLON": ("Decathlon", "Shopping"),
    "HOTPOINT": ("Hotpoint", "Shopping"),
    # Subscriptions & entertainment
    "NETFLIX": ("Netflix", "Entertainment & events"),
    "SPOTIFY": ("Spotify", "Entertainment & events"),
    "SHOWMAX": ("Showmax", "Entertainment & events"),
    "YOUTUBE": ("YouTube", "Entertainment & events"),
    "APPLE": ("Apple", "Entertainment & events"),
    "GOOGLE": ("Google", "Entertainment & events"),
    "CENTURY CINEMAX": ("Century Cinemax", "Entertainment & events"),
    "IMAX": ("IMAX", "Entertainment & events"),
    # Betting
    "SPORTPESA": ("SportPesa", "Betting"),
    "BETIKA": ("Betika", "Betting"),
    "ODIBETS": ("Odibets", "Betting"),
    "MOZZART": ("Mozzart", "Betting"),
    "BETWAY": ("Betway", "Betting"),
    "SHABIKI": ("Shabiki", "Betting"),
    # Health
    "GOODLIFE": ("Goodlife Pharmacy", "Health"),
    "PHARMACY": ("Pharmacy", "Health"),
    "CHEMIST": ("Chemist", "Health"),
    "HOSPITAL": ("Hospital", "Health"),
    "AGA KHAN": ("Aga Khan", "Health"),
    "NAIROBI HOSPITAL": ("Nairobi Hospital", "Health"),
    "MP SHAH": ("MP Shah", "Health"),
    # Education
    "HELB": ("HELB", "Education"),
    # Generic words: None keeps the merchant's own name, but still sets the category.
    # These are checked after the brands above.
    "SCHOOL": (None, "Education"),
    "ACADEMY": (None, "Education"),
    "UNIVERSITY": (None, "Education"),
    "COLLEGE": (None, "Education"),
    "SUPERMARKET": (None, "Groceries"),
    "MINIMART": (None, "Groceries"),
    "GROCER": (None, "Groceries"),
    "BUTCHERY": (None, "Groceries"),
    "MAMA MBOGA": (None, "Groceries"),
    "RESTAURANT": (None, "Eating out"),
    "CAFE": (None, "Eating out"),
    "HOTEL": (None, "Eating out"),
    "EATERY": (None, "Eating out"),
    "PETROL": (None, "Transport"),
    "SERVICE STATION": (None, "Transport"),
    "SACCO": (None, "Transport"),
    "BOUTIQUE": (None, "Shopping"),
    "SALON": (None, "Personal care"),
    "BARBER": (None, "Personal care"),
    "CLINIC": (None, "Health"),
    "MEDICAL": (None, "Health"),
    "WINES": (None, "Drinks & nights out"),
    "WINE AGENCIES": (None, "Drinks & nights out"),
    "SPIRITS": (None, "Drinks & nights out"),
    "LIQUOR": (None, "Drinks & nights out"),
    "LOUNGE": (None, "Drinks & nights out"),
    " PUB ": (None, "Drinks & nights out"),
    "GRILL": (None, "Eating out"),
    "OPTICIAN": (None, "Health"),
    "TICKET": (None, "Entertainment & events"),
    "BANK": (None, "Bank & savings"),
    "SACCO SOCIETY": (None, "Bank & savings"),
    "MONEY MARKET": (None, "Bank & savings"),
    "ASSET MANAGERS": (None, "Bank & savings"),
}

# Categories that move your own money around rather than spend it.
# They're left out of every spending stat in the Wrapped.
NOT_SPENDING = {"Bank & savings"}

# Spending personality for each top category
PERSONAS = {
    "Groceries": ("The Home Chef", "Supermarket aisles know you by name."),
    "Eating out": ("The Foodie", "Why cook when the city is your kitchen?"),
    "Transport": ("The Road Warrior", "Always on the move, never stuck in one place."),
    "Bills & utilities": ("The Responsible One", "Lights on, Wi-Fi strong, bills paid."),
    "Shopping": ("The Collector", "Add to cart was your cardio."),
    "Entertainment & events": ("The Entertainer", "Living for the next episode."),
    "Betting": ("The Risk Taker", "Every weekend is a cup final."),
    "Health": ("The Wellness Keeper", "Investing in the one body you've got."),
    "Education": ("The Investor in Minds", "Fees paid, futures funded."),
    "Sent to people": ("The Generous One", "Your people never had to ask twice."),
    "Cash": ("The Old-School One", "Notes in hand, always."),
    "Airtime & data": ("The Always-Online One", "Bundles never run out on your watch."),
    "Small businesses": ("The Local Champion", "Mama mboga's favourite customer."),
    "Other payments": ("The Mystery Spender", "Your spending keeps everyone guessing."),
    "M-Pesa charges": ("The Fee Payer", "Safaricom sends its thanks."),
    "Drinks & nights out": ("The Socialite", "If there's a plan, you're in it."),
    "Personal care": ("The Fresh One", "Always looking the part."),
    "Giving": ("The Big Heart", "You give where it counts."),
    "Online payments": ("The Digital Shopper", "Checkout pages know you well."),
}

RECEIPT_RE = re.compile(r"^[A-Z0-9]{10}$")
TIME_RE = re.compile(r"\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}(:\d{2})?")
AMOUNT_RE = re.compile(r"-?[\d,]+\.\d{2}")
TEXT_ROW_RE = re.compile(
    r"^(?P<receipt>[A-Z0-9]{10})\s+"
    r"(?P<time>\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}(?::\d{2})?)\s+"
    r"(?P<rest>.*)$"
)
STATUS_WORDS = r"(?:Completed|COMPLETED|Failed|FAILED|Cancelled|CANCELLED|Reversed|REVERSED|Expired|EXPIRED)"


# ---------------------------------------------------------------------------
# 2. Reading the PDF
# ---------------------------------------------------------------------------
def to_amount(value) -> float:
    if value is None:
        return 0.0
    s = str(value).replace(",", "").replace("Ksh", "").replace("KSh", "").strip()
    if not s or s in {"-", "--"}:
        return 0.0
    try:
        return float(s)
    except ValueError:
        m = AMOUNT_RE.search(str(value))
        return float(m.group().replace(",", "")) if m else 0.0


class WrappedError(Exception):
    """A problem worth showing to the person (bad password, not a statement, ...)."""


def _source(src):
    # bytes (from an upload) get a fresh stream for every attempt
    return io.BytesIO(src) if isinstance(src, (bytes, bytearray)) else src


def open_pdf(src: Path | bytes, password: str | None = None, interactive: bool = False):
    try:
        return pdfplumber.open(_source(src), password=password or "")
    except Exception:
        pass
    if password:
        raise WrappedError("That password didn't work. It's in the SMS Safaricom sent with the "
                           "statement (usually your ID number).")
    if interactive:
        pw = getpass.getpass("Statement is password-protected. Enter the password from the SMS: ")
        try:
            return pdfplumber.open(_source(src), password=pw)
        except Exception:
            raise WrappedError("That password didn't work. It's in the SMS Safaricom sent with the statement.")
    raise WrappedError("This statement is password-protected. Enter the password from the Safaricom SMS.")


def parse_header(text: str) -> dict:
    info = {}
    m = re.search(r"Customer Name:?\s*(.+)", text, re.I)
    if m:
        info["name"] = m.group(1).strip().split("  ")[0].strip()
    m = re.search(r"Statement Period:?\s*(.+)", text, re.I)
    if m:
        info["period"] = m.group(1).strip()
    return info


def rows_from_tables(pdf) -> list[dict]:
    """Primary path: pdfplumber table extraction (works on the ruled Safaricom layout)."""
    rows: list[dict] = []
    for page in pdf.pages:
        for table in page.extract_tables():
            for raw in table:
                cells = [(c or "").replace("\n", " ").strip() for c in raw]
                if len(cells) < 6:
                    continue
                receipt = cells[0].replace(" ", "")
                if RECEIPT_RE.match(receipt) and TIME_RE.search(cells[1]):
                    rows.append({
                        "receipt": receipt,
                        "time": cells[1],
                        "details": cells[2],
                        "status": cells[3],
                        "paid_in": to_amount(cells[4]),
                        "withdrawn": abs(to_amount(cells[5])),
                    })
                elif not receipt and rows and cells[2] and not any(cells[4:]):
                    # details that spilled over into a continuation row (page breaks)
                    rows[-1]["details"] += " " + cells[2]
    return rows


INFLOW_HINTS = ("received", "deposit of funds", "business payment from", "reversal",
                "overdraft of credit party", "funds received", "m-shwari withdraw",
                "from m-shwari", "salary", "b2c")


def rows_from_text(pdf) -> list[dict]:
    """Fallback path: line-by-line parsing when the tables don't come out cleanly."""
    rows: list[dict] = []
    for page in pdf.pages:
        for line in (page.extract_text() or "").splitlines():
            line = line.strip()
            m = TEXT_ROW_RE.match(line)
            if not m:
                # continuation of the previous row's details
                if rows and line and not AMOUNT_RE.fullmatch(line) and "Receipt No" not in line \
                        and not line.lower().startswith(("page ", "disclaimer")):
                    rows[-1]["details"] += " " + line
                continue
            rest = m.group("rest")
            amounts = AMOUNT_RE.findall(rest)
            sm = re.search(STATUS_WORDS, rest)
            details = rest[: sm.start()].strip() if sm else AMOUNT_RE.split(rest)[0].strip()
            status = sm.group() if sm else "Completed"
            paid_in = withdrawn = 0.0
            if len(amounts) >= 3:
                paid_in, withdrawn = to_amount(amounts[-3]), abs(to_amount(amounts[-2]))
            elif len(amounts) == 2:
                amt = amounts[0]
                if amt.startswith("-"):
                    withdrawn = abs(to_amount(amt))
                elif any(h in details.lower() for h in INFLOW_HINTS):
                    paid_in = to_amount(amt)
                else:
                    withdrawn = to_amount(amt)
            rows.append({"receipt": m.group("receipt"), "time": m.group("time"), "details": details,
                         "status": status, "paid_in": paid_in, "withdrawn": withdrawn})
    return rows


def read_statement(src: Path | bytes, password: str | None = None,
                   interactive: bool = False) -> tuple[pd.DataFrame, dict]:
    with open_pdf(src, password, interactive) as pdf:
        header = parse_header(pdf.pages[0].extract_text() or "")
        rows = rows_from_tables(pdf)
        if len(rows) < 5:
            rows = rows_from_text(pdf)
    if not rows:
        raise WrappedError("Couldn't find any transactions in that PDF. Is it an M-Pesa full statement?")
    # A charge (and a Fuliza top-up) shares its receipt number with the main
    # transaction, so only drop rows that are identical in every column.
    df = pd.DataFrame(rows).drop_duplicates(["receipt", "time", "details", "paid_in", "withdrawn"])
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    df = df.dropna(subset=["time"])
    df = df[df["status"].str.lower().str.startswith("complet")]
    df = df.sort_values("time").reset_index(drop=True)
    return df, header


# ---------------------------------------------------------------------------
# 3. Categorizing
# ---------------------------------------------------------------------------
PHONE_OR_TILL = re.compile(r"^\+?[\d*]{6,}$|\*")  # 254722***385, 0712***345, 5012345


def clean_name(s: str) -> str:
    s = re.split(r"\s+Acc\.?\s|\s+Account\s", s, maxsplit=1, flags=re.I)[0]
    # drop phone numbers and till numbers, keep the name
    s = " ".join(t for t in s.split() if not PHONE_OR_TILL.search(t))
    s = re.sub(r"\s+", " ", s).strip(" -.")
    return s.title() if s.isupper() else s


def counterparty(details: str) -> str:
    # "Merchant Payment to 5012345 - NAIVAS THIKA RD" -> "NAIVAS THIKA RD"
    # "Customer Transfer to 254722***385 Catherine Njoroge" -> "Catherine Njoroge"
    if " - " in details:
        return clean_name(details.split(" - ", 1)[1])
    m = re.search(r"\b(?:to|from)\s+(.+)", details, re.I)
    return clean_name(m.group(1)) if m else clean_name(details)


def match_merchant(name: str) -> tuple[str | None, str] | None:
    up = f" {name.upper()} "
    for key, val in MERCHANTS.items():
        if key.upper() in up:
            return val
    return None


def classify(details: str) -> tuple[str, str, str]:
    """Returns (kind, category, counterparty)."""
    d = details.lower()
    party = counterparty(details)

    if re.search(r"\bcharge\b", d):
        return "fee", "M-Pesa charges", "Safaricom"
    if "od loan repayment" in d or "overdraw" in d or ("fuliza" in d and "repay" in d):
        return "fuliza_repay", "Fuliza", "Fuliza"
    if "overdraft of credit party" in d or "fuliza" in d:
        return "fuliza_draw", "Fuliza", "Fuliza"
    if "m-shwari" in d or "kcb m-pesa" in d or "lock savings" in d:
        return ("savings_out" if "deposit" in d or "transfer to" in d else "savings_in"), "Bank & savings", "M-Shwari / savings"
    if "reversal" in d:
        return "reversal", "", party
    if "airtime" in d or "recharge for customer" in d:
        return "airtime", "Airtime & data", "Airtime"
    if "bundle" in d:
        return "airtime", "Airtime & data", "Data bundles"
    if "withdrawal" in d and "agent" in d or "customer withdrawal" in d or "atm" in d:
        return "cash", "Cash", "Agent withdrawal"
    if "deposit of funds" in d:
        return "deposit", "", "Agent deposit"
    if "funds received" in d or "received from" in d or "business payment from" in d \
            or "salary" in d or "promotion payment" in d:
        return "income", "", party
    if "small business" in d or "pochi" in d:
        # "Customer Payment to Small Business to 2547******914 - JANE DOE"
        name = details.split(" - ", 1)[1] if " - " in details else re.split(r"\bto\b", details, flags=re.I)[-1]
        name = " ".join(t for t in name.split() if not re.search(r"\d", t))  # drop the phone number
        return "spend", "Small businesses", clean_name(name) or "Small business"
    if "customer transfer" in d or "send money" in d or "customer send" in d:
        return "send", "Sent to people", party
    if "merchant payment" in d or "buy goods" in d or "pay bill" in d or "paybill" in d \
            or "pay merchant" in d or "till" in d:
        hit = match_merchant(party)
        if hit:
            return "spend", hit[1], hit[0] or party
        return "spend", "Other payments", party
    return "other", "Other payments", party


def nice_date(t, weekday: bool = False) -> str:
    """'7 March' or 'Saturday, 7 March'. Built by hand because the '%-d'
    shortcut for 'no leading zero' works on Linux and Mac but not Windows."""
    t = pd.Timestamp(t)
    text = f"{t.day} {t.strftime('%B')}"
    return f"{t.strftime('%A')}, {text}" if weekday else text


def mask_name(name: str) -> str:
    parts = [p for p in re.split(r"\s+", name) if p and not re.search(r"\d", p)]
    if not parts:
        return "Someone special"
    return " ".join(p[0].upper() + "." for p in parts[:2])


# ---------------------------------------------------------------------------
# 4. Stats
# ---------------------------------------------------------------------------
def build_stats(df: pd.DataFrame, header: dict, year: int | None,
                hide_names: bool) -> tuple[dict, pd.DataFrame]:
    if year is None:
        year = int(df["time"].dt.year.mode().iloc[0])
    df = df[df["time"].dt.year == year].copy()
    if df.empty:
        raise WrappedError(f"No completed transactions found in {year}.")

    parsed = df["details"].map(classify)
    df["kind"] = parsed.str[0]
    df["category"] = parsed.str[1]
    df["party"] = parsed.str[2]

    spend_kinds = {"spend", "send", "cash", "airtime", "fee", "other"}
    out = df[df["kind"].isin(spend_kinds) & (df["withdrawn"] > 0)
             & ~df["category"].isin(NOT_SPENDING)].copy()
    income = df[df["kind"].isin({"income", "deposit"}) & (df["paid_in"] > 0)]

    def r(x):
        return round(float(x), 2)

    stats: dict = {
        "year": year,
        "name": (header.get("name") or "").title().split(" ")[0] or "You",
        "period": header.get("period", ""),
        "transactions": int(len(df)),
        "days_active": int(df["time"].dt.date.nunique()),
        "total_out": r(out["withdrawn"].sum()),
        "total_in": r(income["paid_in"].sum()),
    }

    # categories
    cats = out.groupby("category")["withdrawn"].agg(["sum", "count"]).sort_values("sum", ascending=False)
    stats["categories"] = [{"name": k, "amount": r(v["sum"]), "count": int(v["count"])}
                           for k, v in cats.iterrows()]

    # merchants (shops + paybills)
    shops = out[out["kind"] == "spend"]
    if not shops.empty:
        g = shops.groupby("party")["withdrawn"].agg(["sum", "count"])
        g = g.sort_values(["count", "sum"], ascending=False).head(5)
        stats["top_merchants"] = [{"name": k, "amount": r(v["sum"]), "count": int(v["count"])}
                                  for k, v in g.iterrows()]

    # people
    sent = out[out["kind"] == "send"]
    if not sent.empty:
        g = sent.groupby("party")["withdrawn"].agg(["sum", "count"]).sort_values("sum", ascending=False).head(5)
        stats["top_people"] = [{"name": mask_name(k) if hide_names else k, "amount": r(v["sum"]),
                                "count": int(v["count"])} for k, v in g.iterrows()]
        stats["people_count"] = int(sent["party"].nunique())

    # biggest single spend (ignore cash and transfers to people for the "splurge" card)
    pool = out[out["kind"].isin({"spend", "other"})]
    if pool.empty:
        pool = out
    if not pool.empty:
        b = pool.loc[pool["withdrawn"].idxmax()]
        stats["biggest"] = {"amount": r(b["withdrawn"]), "where": b["party"], "category": b["category"],
                            "date": nice_date(b["time"])}

    # busiest spending day
    daily = out.groupby(out["time"].dt.date)["withdrawn"].agg(["sum", "count"])
    if not daily.empty:
        day = daily["sum"].idxmax()
        # the 5 biggest payments that made up that day
        rows = out[out["time"].dt.date == day].sort_values("withdrawn", ascending=False).head(5)
        top = []
        for _, row in rows.iterrows():
            name = row["party"]
            if row["kind"] == "fee":
                name = "M-Pesa charge"
            elif row["kind"] == "send" and hide_names:
                name = mask_name(name)
            top.append({"name": name, "category": row["category"], "amount": r(row["withdrawn"]),
                        "time": row["time"].strftime("%H:%M")})
        stats["biggest_day"] = {"date": nice_date(day, weekday=True),
                                "amount": r(daily.loc[day, "sum"]), "count": int(daily.loc[day, "count"]),
                                "top": top}

    # rhythm
    if not out.empty:
        wd = out["time"].dt.day_name().value_counts()
        hours = out["time"].dt.hour
        peak = int(hours.value_counts().idxmax())
        if peak >= 21 or peak < 4:
            vibe = ("Night Owl", "Your thumb gets busiest after dark.")
        elif peak < 9:
            vibe = ("Early Bird", "Spending before most people wake up.")
        elif 12 <= peak <= 14:
            vibe = ("Lunch-Hour Spender", "Midday is when the money moves.")
        elif 17 <= peak < 21:
            vibe = ("After-Work Spender", "Clock out, cash out.")
        else:
            vibe = ("9-to-5 Spender", "Business hours, business moves.")
        stats["rhythm"] = {"weekday": wd.index[0], "weekday_count": int(wd.iloc[0]),
                           "peak_hour": peak, "vibe": vibe[0], "vibe_line": vibe[1],
                           "weekend_share": round(float(out["time"].dt.dayofweek.ge(5).mean()) * 100)}

    # months
    months = out.groupby(out["time"].dt.month)["withdrawn"].sum()
    stats["months"] = [{"m": pd.Timestamp(year=year, month=m, day=1).strftime("%b"),
                        "amount": r(months.get(m, 0))} for m in range(1, 13)
                       if df["time"].dt.month.min() <= m <= df["time"].dt.month.max()]

    # fees
    fees = out[out["kind"] == "fee"]["withdrawn"].sum()
    stats["fees"] = {"amount": r(fees), "count": int((out["kind"] == "fee").sum()),
                     "share": round(float(fees / stats["total_out"] * 100), 1) if stats["total_out"] else 0}

    # fuliza: borrowing isn't spending (the money is counted where it was spent),
    # so it gets its own card instead of a spending category
    fz = df[df["kind"] == "fuliza_draw"]
    rp = df[df["kind"] == "fuliza_repay"]
    borrowed = float(fz["paid_in"].sum() or fz["withdrawn"].sum())
    repaid = float(rp["withdrawn"].sum())
    stats["fuliza"] = {
        "count": int(len(fz)),
        "borrowed": r(borrowed),
        "repaid": r(repaid),
        # repayments include Fuliza's fees, so paying back more than you borrowed is roughly the cost
        "cost": r(repaid - borrowed) if repaid > borrowed else 0,
        "biggest": r(fz["paid_in"].max()) if len(fz) else 0,
        "months": int(fz["time"].dt.month.nunique()),
    }

    # airtime & data, cash
    air = out[out["category"] == "Airtime & data"]
    if len(air):
        stats["airtime"] = {"amount": r(air["withdrawn"].sum()), "count": int(len(air))}
    cash = out[out["category"] == "Cash"]
    if len(cash):
        stats["cash"] = {"amount": r(cash["withdrawn"].sum()), "count": int(len(cash))}

    # persona from top real spending category (skip charges)
    top_cat = next((c["name"] for c in stats["categories"] if c["name"] != "M-Pesa charges"), "Other payments")
    p = PERSONAS.get(top_cat, PERSONAS["Other payments"])
    stats["persona"] = {"title": p[0], "line": p[1], "category": top_cat}

    df_out = df.copy()
    return stats, df_out


# ---------------------------------------------------------------------------
# 5. HTML
# ---------------------------------------------------------------------------
def build_html(stats: dict) -> str:
    template = (Path(__file__).with_name("wrapped_template.html")).read_text(encoding="utf-8")
    data = json.dumps(stats, ensure_ascii=False).replace("</", "<\\/")  # safe inside <script>
    return template.replace("/*__DATA__*/null", data)


def render(stats: dict, out_path: Path) -> None:
    out_path.write_text(build_html(stats), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Make a Wrapped-style recap from an M-Pesa statement PDF.")
    ap.add_argument("pdf", type=Path, help="M-Pesa full statement PDF")
    ap.add_argument("--password", help="PDF password (from the Safaricom SMS)")
    ap.add_argument("--year", type=int, help="Year to wrap (defaults to the year with most transactions)")
    ap.add_argument("--out", type=Path, default=Path("mpesa_wrapped.html"), help="Output HTML file")
    ap.add_argument("--hide-names", action="store_true", help="Show people as initials (for sharing)")
    ap.add_argument("--csv", type=Path, help="Also save the categorized transactions to this CSV")
    args = ap.parse_args()

    try:
        df, header = read_statement(args.pdf, args.password, interactive=True)
        stats, tagged = build_stats(df, header, args.year, args.hide_names)
    except WrappedError as e:
        sys.exit(str(e))
    render(stats, args.out)
    if args.csv:
        tagged.to_csv(args.csv, index=False)

    print(f"Parsed {len(df):,} completed transactions.")
    print(f"Money out in {stats['year']}: KSh {stats['total_out']:,.0f}")
    print(f"Top category: {stats['persona']['category']}  ->  {stats['persona']['title']}")
    uncategorized = [c for c in stats["categories"] if c["name"] == "Other payments"]
    if uncategorized and stats["total_out"] and uncategorized[0]["amount"] / stats["total_out"] > 0.2:
        print("Tip: a lot landed in 'Other payments'. Run with --csv, look at the names, "
              "and add your regulars to MERCHANTS at the top of this script.")
    print(f"Wrote {args.out.resolve()}")


if __name__ == "__main__":
    main()
