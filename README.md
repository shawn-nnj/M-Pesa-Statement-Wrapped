# M-Pesa Wrapped

Link: https://fedhawrap.streamlit.app

A Spotify Wrapped–style recap of your year in M-Pesa. Drop in your Safaricom M-Pesa statement PDF and get a set of tap-through story cards showing where your money went: your top places, the people you sent the most to, your biggest day, Fuliza, M-Pesa charges and your money personality.

The cards are styled after East African cloth (kanga, Maasai shuka, beadwork and mudcloth), and most of them carry a Swahili saying along the bottom, the way a kanga carries its *jina*.

## What's in the Wrapped

- How many transactions you made, and on how many days
- Total money out and money in
- Spending by category (Groceries, Eating out, Transport, Bills & utilities, and so on)
- Your number one spot and top 5 places
- The people you sent the most money to
- Your biggest single payment
- Your spending rhythm: busiest hour, busiest weekday, weekend share
- Your most expensive day, with the 5 biggest payments that made it up
- Spending month by month
- M-Pesa charges
- Fuliza: how often you used it, how much you borrowed and paid back, and roughly what it cost
- Airtime and data, cash withdrawals, agent visits
- Your money personality
- A summary card

## Files

| File | What it does |
|---|---|
| `mpesa_wrapped.py` | Reads the PDF, categorizes every transaction, works out the stats, and builds the Wrapped page. Can also be run from the command line. |
| `wrapped_template.html` | The design of the story cards. The script fills it with your numbers. |
| `app.py` | A Streamlit web app: drop a statement, type the password, and the Wrapped opens full screen. |
| `explore.ipynb` | A Jupyter notebook that walks through the data step by step. Useful for checking the numbers and fixing categories. |
| `requirements.txt` | The Python packages the project needs. |
| `fake_mpesa_statement.pdf` | A made-up statement for trying the project without your own. Password: `12345678`. |

Keep all of them in the same folder.

## Try it with the demo statement

No M-Pesa statement handy, or don't want to use your own? Use `fake_mpesa_statement.pdf`.

- **Password:** `12345678`
- **Customer:** Wanjiru Muthoni, a made-up person
- **Contents:** 791 invented transactions from January to November 2026, covering shops, paybills, transfers, airtime, cash withdrawals, Fuliza and M-Shwari

```
python mpesa_wrapped.py fake_mpesa_statement.pdf --password 12345678
```

Or drop it into the app and type `12345678` as the password.

It's safe for screenshots, screen recordings and demos. It's simpler than a real statement in one way: every transaction has its own receipt number, whereas on real statements a fee shares its transaction's receipt number (see [Checking the numbers](#checking-the-numbers)).

## Setup

You need Python 3.10 or newer.

```
pip install -r requirements.txt
```

In a Jupyter notebook, use `%pip install -r requirements.txt` instead, so the packages go into the same Python the notebook uses.

## Getting your statement

1. In the M-Pesa app, request a **full statement** for the year, or dial `*334#` and look under My Account.
2. Safaricom emails you the PDF and sends its password by SMS (usually your ID number).
3. Download the PDF from the email.

## Three ways to use it

### 1. The app (for anyone)

```
streamlit run app.py
```

Your browser opens at `http://localhost:8501`. Drop the statement, type the password and press Enter. The Wrapped opens full screen.

- Tap the right side of a card to go forward, the left side to go back, and hold to pause.
- Tap **×** in the corner, or **Done** on the last card, to get to the controls: year, *Hide people's names*, download, and a check of how transactions were categorized.
- Tap **Full screen** on the story to watch it again.

**On your phone:** with your phone and computer on the same Wi-Fi, open the **Network URL** that Streamlit prints (something like `http://192.168.1.23:8501`). If Windows asks about the firewall, allow Python on private networks. Stop the app with Ctrl+C when you're done, since anyone on the same Wi-Fi could open the page while it runs.

If `streamlit` isn't recognized as a command, use `python -m streamlit run app.py`.

### 2. The command line

```
python mpesa_wrapped.py statement.pdf
```

If the PDF is locked, you'll be asked for the password. This writes `mpesa_wrapped.html`, which you can open in any browser or send to your phone.

| Option | What it does |
|---|---|
| `--password 12345678` | Give the password instead of being asked |
| `--year 2025` | Wrap a different year (default: the year with the most transactions) |
| `--out my_wrapped.html` | Choose the output file name |
| `--hide-names` | Show people as initials, for sharing |
| `--csv transactions.csv` | Also save every transaction with its category |

### 3. The notebook (for checking and tuning)

Open `explore.ipynb` and use **Run → Run All Cells**. It asks for the password, then:

1. Reads the statement and prints the total paid in and paid out. **Compare these with the TOTAL row in the summary on page 1 of your PDF.** They should match.
2. Shows spending by category.
3. Lists payments that didn't get a category, by how often and by how much.
4. Writes `my_wrapped.html`.

After changing `mpesa_wrapped.py`, restart the kernel before running the cells again. Python only loads an imported file once per session.

## Checking the numbers

Before trusting the Wrapped, compare the parser's totals with the **TOTAL** row in the summary on page 1 of the statement. The notebook prints both.

This check caught a real bug during development. On a real statement, an M-Pesa fee appears on its own row with **the same receipt number** as the transaction it belongs to, and Fuliza top-ups share a receipt number with their payment too. The first version removed duplicate rows by receipt number alone, so it threw those rows away. Money in matched the statement, but money out was short by about KSh 537,000, roughly 30% of the rows.

The fix was to treat a row as a duplicate only if it's identical in every column:

```python
df = pd.DataFrame(rows).drop_duplicates(["receipt", "time", "details", "paid_in", "withdrawn"])
```

After that, both totals matched the statement to the cent.

## Making the categories fit your spending

Transactions are categorized from the **Details** column of the statement. Shop and paybill names are looked up in the `MERCHANTS` list at the top of `mpesa_wrapped.py`:

```python
"NAIVAS": ("Naivas", "Groceries"),
"GUIDERIG": ("Concert tickets", "Entertainment & events"),
"SALON": (None, "Personal care"),
```

- The text on the left is what to look for in the name. It's matched without caring about capitals.
- The first value is the name to show in the Wrapped. `None` keeps the name from the statement.
- The second value is the category. Spell it exactly like an existing category, or it becomes a new one.
- **The first match wins**, so put specific entries above general ones. For example, `"LESAN CATERERS"` sits above `"KCB"` because the statement shows it as *Lesan Caterers - KCB Kencom*.

To find what's missing, run the "uncategorized" cells in the notebook, or use `--csv` and filter the `category` column for *Other payments*.

### What counts as spending

Money moving between your own accounts isn't spending, so it's left out of the totals:

- **Bank & savings:** transfers to your bank, M-Shwari, money market funds, prepaid cards. Categories in the `NOT_SPENDING` set are excluded. Add to it if you need to.
- **Fuliza:** borrowing isn't counted as spending, because the money already shows up where you spent it. It gets its own card instead.

M-Pesa charges, airtime, cash withdrawals and money sent to people are all counted.

## Changing the design

In `wrapped_template.html`:

- **`THEMES`**: the colour and pattern of each card. `bg` is the background, `fg` the text colour, `accent` and `a2` the pattern colours, and `motif` is one of `kanga`, `shuka`, `beads` or `mud`.
- **`SAYINGS`**: the Swahili sayings shown on the cards. The English next to each one is a note for whoever reads the code and isn't shown on the page.
- **`PERSONAS`** (in `mpesa_wrapped.py`): the money personality for each top category.

The cards shrink their text to fit the screen, so long names and big numbers stay readable on small phones.

## Privacy

- Everything runs on your own computer. The Wrapped page makes no outside requests.
- The app reads the statement in memory and doesn't save it.
- Use **Hide people's names** (or `--hide-names`) before sharing your Wrapped. Phone numbers are always removed from names.
- **If you put the app online** (for example on Streamlit Community Cloud), people's statements are uploaded to that server to be read. Say so clearly on the page before sharing the link.
- Use the demo statement, never a real one, for screenshots, recordings and anything you post.

## Putting it on GitHub

Keep personal financial data out of the repository.

**Upload:** `README.md`, `app.py`, `mpesa_wrapped.py`, `wrapped_template.html`, `requirements.txt`, `explore.ipynb` (with outputs cleared) and `fake_mpesa_statement.pdf`.

**Never upload:** your real statement, any Wrapped page built from it (`my_wrapped.html`, `mpesa_wrapped.html`), or transaction CSVs.

**Clear the notebook first.** Saved notebook outputs include your real transactions and totals. In Jupyter, use **Edit → Clear All Outputs**, then save, before uploading `explore.ipynb`.

A `.gitignore` file stops Git from picking up personal files by accident. Save this as `.gitignore` in the project folder:

```
# Real statements and anything built from them
*.pdf
!fake_mpesa_statement.pdf
*.csv
*wrapped*.html
!wrapped_template.html

# Python and Jupyter
__pycache__/
.ipynb_checkpoints/
```

The `!` lines are exceptions. They let the demo statement and the template through, while every other PDF, CSV and Wrapped page stays out.

`MERCHANTS` in `mpesa_wrapped.py` lists shops and paybills, not people, but read through it before publishing in case you've added anything you'd rather keep private.

## Troubleshooting

| Problem | Fix |
|---|---|
| Demo statement won't open | The password is `12345678`. |
| Totals don't match the PDF | Check the statement is the **full** statement. If they're still off, the PDF layout may differ from what the parser expects. Look at the raw rows in the notebook. |
| "That password didn't work" | Use the password from the Safaricom SMS that came with this statement. |
| `streamlit is not recognized` | Run `python -m streamlit run app.py`. |
| Changes to `mpesa_wrapped.py` don't show in the notebook | Restart the kernel and run the cells from the top. |
| `NameError: name 'df' is not defined` | A cell above hasn't run. Use **Run → Run All Cells**. |
| App doesn't open on your phone | Check both devices are on the same Wi-Fi, try `streamlit run app.py --server.address 0.0.0.0`, and allow Python through the Windows firewall. |
| Story doesn't go full screen in the app | Some browsers block it. The story still plays inside the page. |

## Known limits

- Built and tested for Safaricom's full statement PDF. Other layouts may need parser changes.
- The Fuliza cost is an estimate (paid back minus borrowed). It can be slightly off at the edges of the year.
- Payments through processors like Tingg, iPay or Pesapal show up as *Online payments*, because the statement doesn't say what was bought.
- The Wrapped covers one calendar year. Use `--year` or the app's Year menu to pick which.
