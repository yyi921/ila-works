# iLA How To

A practical guide to the iLA console: what each command is for, how to type it, and when to use it. For the
full list of parameters with examples, see [Command reference](Command%20reference.md), or type `/help <command>` in
the console.

_Last updated: 28 November 2026 (`/pl --event --L0`: the P&L by event at a high level; email routines and the journal file layout set up in admin)._

---

## 1. Getting started

1. Sign in at https://ila.works and open the **Console** (`/console/`).
2. Type `/orgs` to see your organisations. A `*` marks the one in use.
3. Switch with `/use <name>`, e.g. `/use TECC`.
4. If the organisation isn't connected to Xero yet, or iLA says it needs new permissions, type `/connect`.
5. Type `/status` for a first look at the business.

**Keyboard:** Enter runs a command · ↑ ↓ scroll through your command history · Tab completes a command name ·
`/clean` clears the screen (history is kept).

---

## 2. How commands are written

```
/command [text] [--parameter ...] [<< input file] [>> output file]
```

| Part | What it means | Example |
| --- | --- | --- |
| `/command` | Every native command starts with `/`. Most have short aliases. | `/debtors` or `/ar` |
| `text` | Free text straight after the command: a name, a number, a search. | `/inv INV-0042` |
| `--parameter` | Options, in any order. Values may contain spaces. | `/pl --September 2026 --ytd` |
| `<< file` | An input file. A file picker opens when you run it; the name after `<<` is optional. | `/createTag Event <<` |
| `>> file` | Save the result as Excel (`.xlsx`) or CSV (`.csv`) to your Downloads folder. | `/tb >> tb-sep.xlsx` |

Unknown parameters are errors, never silently ignored, so a typo won't give you a wrong report.

### Getting results into Excel

- **Download Excel** (button under a result): saves the whole result as an `.xlsx` file in your Downloads
  folder, with numbers as real numbers. Same as adding `>> name.xlsx` to the command, e.g.
  `/pl --event --2026-09 >> events-sep.xlsx`.
- **Copy table** (button beside each table): copies that table; paste it straight into an open spreadsheet
  (Ctrl+V). Brackets become minus signs, so the numbers add up in Excel.

Wide reports such as `/pl --event` are easier to read this way than scrolling left and right.

### Periods

Anywhere you see `--<period>`, you can write:

| Kind | Examples |
| --- | --- |
| Month | `--September 2026`, `--Sep 2026`, `--Sep-26`, `--2026-09`, `--09/2026` |
| Relative | `--this month`, `--last month`, `--this quarter`, `--last quarter`, `--this fy`, `--last fy`, `--today`, `--yesterday` |
| Quarter / year | `--Q1 FY2027`, `--FY2026` |
| Date | `--30/06/2026` (day first) |
| Range | `--Jul 2026 to Sep 2026` |

Quarters and financial years follow the year end set in Xero.

### To-date windows

`--mtd`, `--qtd` and `--ytd` mean month, quarter or financial year to date, ending at the period end (or today).

---

## 3. Everyday tasks: which command to use

| I want to… | Type |
| --- | --- |
| Get a start-of-day snapshot | `/status` |
| See revenue for a month against budget and last year | `/status --September 2026 --revenue --mtd` |
| Prepare a P&L for the month-end pack | `/pl --last month >> pl.xlsx` |
| See profit by event | `/pl --event --Sep 2026` (or `/pl --by event`) |
| Review the P&L by event at a high level (Revenue, Cost of sales, Labour, EBITDA, ratios) | `/pl --event --Oct 2026 --L0` |
| See the GL accounts behind one group by event | `/pl --event --Oct 2026 --L1 --lab` |
| Share a month's labour across events by its pay runs | `/splittag --labour --Oct 2026`, then `approve` |
| Review a month's labour against Xero | `/labour --Oct 2026` |
| Tag a payroll journal already in Xero by event | `/splittag --labour << breakdown by date.csv` |
| Split amounts across events by your own rules | `/splittag --Sep 2026 << rules.csv`, then `approve` |
| Do the same split again next month | `/splittag --wages --Oct 2026` (your rule's name) |
| Get a balance sheet at year end | `/bs --as at 30/06/2026` |
| Get a trial balance for the audit file | `/tb --as at 30/06/2026 >> tb.xlsx` |
| Check bank balances before a payment run | `/cash` |
| Plan the payment run | `/bills --due 14` |
| See only overdue bills | `/bills --overdue` |
| Chase debtors | `/debtors --top 10`, then `/debtors --detail` |
| Review what we owe suppliers | `/creditors --detail` |
| See which balance sheet accounts still need reconciling at month end | `/reconcile --Sep 2026` |
| Reconcile the bank account to the statement | `/reconcile 090 --Sep 2026`, then `statement 12,345.67` |
| Sign a reconciliation as prepared or reviewed | `prepared` / `reviewed` in its working paper |
| Save the reconciliation pack for the month-end file | `/reconcile --Sep 2026 >> reconciliations.xlsx` |
| Support prepayments, accruals or a loan with a schedule | `/reconcile --template`, then `/reconcile --Sep 2026 << schedules.csv` |
| Check how many Xero items are still unreconciled today | `/reconcile --bank` |
| Review last month's P&L by group against last month, last year or budget | `/review`, then `vs budget`, `L1 rev`, `note 4061 <text>`, `signoff rev` |
| Ask iLA to look at something every month, in your own words | Admin → Review → Review requests: write it, *Trial run*, *Confirm & save* |
| Bring a fortnight's pay run into iLA and check it against Xero | `/labour << TECC-employee breakdown 01.11.xlsx` |
| See which pay runs cover October | `/labour --Oct 2026` |
| Review the month's accruals and build the journal file | `/accrue --Sep 2026`, then `accept bills`, `why 8`, `build` |
| Let iLA read the PDFs of bills that came after month end | `/accrue --read --Sep 2026`, then `/accrue --refresh` |
| Spot unusual or missing supplier bills | `/compare --bill` |
| Look at one supplier over 12 months | `/compare --bill Origin Energy` |
| Watch consultancy spend | `/compare --bill --account Consulting --detail` |
| Check a single bill against its history | `/compare --bill OE-0912` |
| Trend revenue or expenses month by month | `/compare --revenue --expenses >> trend.xlsx` |
| Open an invoice, bill or credit note | `/inv INV-0042` |
| Find a contact or document | `/find smith` |
| See what I can tag transactions by | `/dim`, then `/dim event` |
| Give Xero's event codes (e.g. CCH1221) real names and details | `/createTag Event` |
| Add a new way to tag that Xero doesn't have | `/createTag Venue` |
| Tag March's bills and invoices to events | `/tag --dim event --bills --invoices --Mar 2026`, check, then `approve high` |
| Put everything mentioning ABBA on the ABBA event | `/tag --dim event --all --Mar 2026 --desc ABBA --to 260328ABB` |
| Build a customer invoice import file | `/_createInvoice` (if your organisation has one) |

---

## 4. Native commands

### Snapshot and reports

#### `/status` — the business at a glance
- **Purpose:** cash, revenue, debtors, bills due (including overdue), unreconciled items and where the last full
  month's `/review` stands; or chosen measures against budget and last year.
- **Syntax:** `/status [--<period>] [--revenue|--cos|--gp|--expenses|--profit] [--mtd|--qtd|--ytd]`
- **Use it:** first thing each day. Add a period and a measure to compare, e.g. `/status --FY2026 --profit`.

#### `/pl` (`/p&l`, `/profit`) — profit and loss
- **Purpose:** P&L by account against budget and last year.
- **Syntax:** `/pl [--<period>] [--mtd|--qtd|--ytd] [--vs lm|ly|budget] [--landing|--xero] [--by <dimension> | --<dimension>] [--L0|--L1] [--<group> ...] [>> file.xlsx]`
- **Use it:** defaults to this month to date. `/pl --ytd >> pl-ytd.xlsx` for a pack.
- **Against one comparison:** `/pl --Oct 2026 --vs lm` (last month), `--vs ly` (the same period last year) or
  `--vs budget` gives Actual, the comparison, **Var $** (actual less the comparison) and **Var %**. `--vs lm` needs
  one month; a part month is compared with the same days of the month before.
- **With your overlay journals on top:** add `--landing`: **Xero · To be posted · Draft · After**, and the
  variances are on After. It counts your own drafts, iLA's drafts and everything To be posted; rows a journal
  changes are shaded. The comparison is always Xero's own figure.
- **While `/OJ` is open** `/pl` is about the month you're composing with the journals on top, so `/pl --vs lm` is
  enough; `--xero` leaves the journals out. The panel steps aside for the report; **Show the OJ panel** (or any
  journal command) brings it back.
- **By event:** `/pl --event --Sep 2026` (or `/pl --by event`, or any other iLA dimension) gives the P&L
  with a column per event, then **Unassigned**, **Total in iLA**, **Xero P&L** and **Difference**.
  - **High level, by group (`--L0`):** `/pl --event --Oct 2026 --L0` gives one row per review group instead of
    every account, with the same columns:

    | Ref | Line |
    | --- | --- |
    | `rev` · `cogs` | Revenue · Cost of sales |
    | | Gross profit |
    | `oth` · `lab` · `opx` | Other income · Labour · Other operating costs |
    | | EBITDA |
    | `da` · `int` · `tax` | Depreciation & amortisation · Interest · Income tax |
    | | Net profit |
    | | The ratios, per event: Gross profit %, COGS %, Labour %, EBITDA %, Net profit % |

    The groups, the labour accounts and the ratios are the ones `/review` uses (Admin → Review → Review
    settings), so **Xero P&L** here ties to `/review` for the same month. An event with no revenue has no ratios.
  - **The accounts behind a group (`--L1`):** `/pl --event --Oct 2026 --L1` lists the GL accounts under each
    group; name groups to see only theirs, e.g. `--L1 --lab` or `--rev --cogs`.
  - **Labour by event** shows against events only for months where you ran `/splittag --labour` and approved;
    until then it's all under Unassigned, and the report says so.
  - **Every tag counts once:** Xero's own Event tracking and the tags you approved in `/tag` are one set.
    Where both exist on the same transaction, your iLA tag wins.
  - iLA first reads the period's transactions from Xero, so anything tagged in Xero since is included.
  - Amounts are net of tax, in Australian dollars, shown as Xero shows them (income and costs both
    positive). A bill split across events is divided to the cent.
  - **Difference** is what's in Xero's P&L but not in what iLA reads (invoices, bills, credit notes, bank
    transactions, manual journals): usually depreciation, payroll, expense claims or currency gains. The
    report names the largest. Those amounts can't be split by event yet.
  - Figures at the top show the share of income and costs that's tagged.
  - Add `>> events.xlsx` to save it.

#### `/bs` (`/balancesheet`) — balance sheet
- **Purpose:** balance sheet as at a date (default today).
- **Syntax:** `/bs [--as at <date>] [>> file.xlsx]`
- **Use it:** month or year end: `/bs --as at 30/06/2026`, or `/bs --FY2026` for the year's last day.

#### `/tb` — trial balance
- **Purpose:** trial balance as at a date (default today).
- **Syntax:** `/tb [--as at <date>] [>> file.xlsx]`
- **Use it:** tie-outs and audit files: `/tb --as at 30/09/2026 >> tb-sep.xlsx`.

### Cash, receivables and payables

#### `/cash` (`/bank`) — bank balances
- **Syntax:** `/cash [--as at <date>]`
- **Use it:** a quick check before approving payments.

#### `/debtors` (`/ar`) — receivables ageing
- **Purpose:** who owes what, aged by days past the due date.
- **Syntax:** `/debtors [--detail] [--top <n>] [>> file.xlsx]`
- **Use it:** before chasing calls. `--detail` lists each invoice; `--top 10` shows only the biggest customers.

#### `/creditors` (`/ap`) — payables ageing
- **Purpose:** what we owe suppliers, aged by days past the due date.
- **Syntax:** `/creditors [--detail] [--top <n>] [>> file.xlsx]`

#### `/bills` — bills to pay
- **Purpose:** bills due in the next 7 days, overdue ones first.
- **Syntax:** `/bills [--due <days>] [--overdue] [>> file.xlsx]`
- **Use it:** to plan the payment run. `--due 14` looks two weeks ahead; `--overdue` shows only overdue bills.

### Month-end review

#### `/review` — the month-end P&L review
- **Purpose:** the month's P&L at a glance, numbers only, for you to review, note and sign off line by line.
  **Xero isn't changed.** See docs/Month-end Review — Design.md for the whole cycle.
- **Syntax:** `/review [--<period>] [--vs lm|ly|budget] [--mtd|--ytd] [--L0|--L1] [--<group> ...] [--refresh]`.
  One whole, finished month (default: the last full month).
- **L0 (the default): one table of the P&L by group**, then the ratios:

  | Ref | Line |
  | --- | --- |
  | `rev` | Revenue |
  | `cogs` | Cost of sales |
  | | Gross profit |
  | `oth` | Other income |
  | `lab` | Labour |
  | `opx` | Other operating costs (every cost account in no other group) |
  | | EBITDA |
  | `da` · `int` · `tax` | Depreciation & amortisation · Interest · Income tax |
  | | Net profit (ties to Xero) |
  | | The ratios: by default Gross profit %, COGS %, Labour %, EBITDA %, Net profit % (of revenue) |

  Columns: Actual, the comparison, **Var $** (actual less comparison) and **Var %**; ratios move in points (pts).
  No materiality and no commentary: every movement is shown.
- **Compare with:** `--vs lm` last month (default), `--vs ly` the same month last year, `--vs budget`. `--ytd`
  shows the year to date against last year's YTD or the YTD budget.
- **L1: the GL accounts.** `/review --rev` (or `--rev --L1`, or `L1 rev` in the open review) shows the revenue
  accounts with the same columns, ending with the group total. `--L1` alone shows every group.
- **The groups** come from Admin → Review → Review settings: Cost of sales (default every Cost of sales account),
  Labour (default accounts named wages, salaries, super, payroll, leave, Workcover or staff), Depreciation &
  amortisation, Interest and Income tax, as codes and ranges, e.g. `6300-6380`. `/review` lists what it used.
- **The ratios** are set in Admin → Review → Review settings → *Review ratios*: a name and a formula
  `numerator / denominator`. Each side is a sum of account codes (`4005`, `GL4005`), ranges (`5110-5330`; `-` always
  means a range), groups (`rev`, `cogs`, `oth`, `lab`, `opx`, `da`, `int`, `tax`) and subtotals (`gp`, `ebitda`,
  `np`), joined with `+` or a comma; `less` takes a term away. Amounts are as the P&L shows them (income and costs
  both positive). Examples:

  | Name | Formula |
  | --- | --- |
  | COGS % | `5110-5330 / 4005 + 4810 + 4830` |
  | Labour % | `lab / rev` (the default) |
  | Event staff recovery % | `4061 / 6345` |
  | Net revenue margin % | `rev less cogs less 6345 / rev` |

  Every organisation starts with gross profit, COGS, labour, EBITDA and net profit % of revenue, worked out from the
  groups, so nothing changes until you edit them. Add, reorder (*Order*), switch off (*On*) or delete ratios; codes
  not in the chart of accounts are refused when you save.
- **Refer to a line** by its account code (`4061`, or a range `6300-6380`), its group (`rev`, `lab` …) or a review
  request (`RR-01`). A review point is the same whatever you're comparing with, MTD or YTD: a note on `4061` made
  while looking at budget shows against last month too.
- **In the open review, type:**

  | Type | What it does |
  | --- | --- |
  | `note 4061 <text>` | Add a review note to a line (several notes per line are fine; each is stamped with who and when) |
  | `signoff 4061 lab RR-01` | Sign off accounts, groups or requests. A group signs off every account in it |
  | `reopen lab` | Back to Open, e.g. new information. Reopening an account reopens its group |
  | `clear 4061` | Remove the notes on a line |
  | `notes`, `notes all` | This month's notes; every month's |
  | `vs lm` · `vs ly` · `vs budget` | Change the comparison |
  | `mtd` · `ytd` | Month or year to date |
  | `L1 rev cogs` · `L0` | GL accounts of groups; back to the group table |
  | `refresh` | Read Xero again; notes and sign-offs are kept |
  | `done` (or `/cancel`) | Close the review; notes and sign-offs are kept |

- **Signed-off rows are green**, with who and when. **Amber means the numbers have moved since sign-off**
  (e.g. a late bill): the status shows by how much. Check it and sign off again. The Notes column on L0 counts the
  notes on the group and its accounts; L1 shows them.
- **Review requests** (Admin → Review → Review requests): write what you want iLA to look at, e.g. *"iLA, please look
  at any revenue unassigned to any events."* Save, then **Trial run**: iLA reads Xero for the last 2 months (set in
  Review settings, or per request), works out the check and shows its result on the page. Reword and trial run
  again until it's right; then an admin clicks **Confirm & save**. `/review` then runs the confirmed check every
  month and shows its table after the P&L table, in the same layout as the trial run. The AI is used only at the
  trial run; the saved check is run by code. If part of a request can't be done (e.g. hours, rosters), the trial run
  says so. Change the wording any time: the confirmed check keeps running until the new one is confirmed. Switch a
  request off with *On*.
- **`/status`** shows where the last full month's review stands: groups and review requests signed off, anything
  changed since sign-off, and the number of notes.
- **Admin → Review → Review findings** lists every note and sign-off by month, with its history.

### Labour

#### `/labour` — bring in a pay run
- **Purpose:** read the payroll file for one pay run into iLA's labour ledger, the base for reviewing labour,
  accruing it and sharing it out by event. TECC: the Micropay **employee breakdown** for each fortnight.
- **Syntax:** `/labour [<< breakdown.xlsx] [--<period>]`
- **Steps:**
  1. `/labour << TECC-employee breakdown 01.11.xlsx` (or Admin → Labour → Pay runs → **Upload pay-run file**).
  2. iLA shows the days worked, pay date, employees, lines and total, and checks the total against the file's
     Summary sheet. Then the pay run **by cost account** (department, whether it can go to an event, hours and $),
     **by pay component** (with its GL account), and either **by GL account** (not in Xero yet) or **against the
     payroll journal in Xero** (e.g. *Ville for TECC Payroll Journal FNE: 18/10/2026*), GL by GL with the
     difference.
  3. The first time, set up what iLA hasn't seen (the link on the result):
     - **Cost accounts** (Admin → Labour → Cost accounts → *No department*): the cost account decides the **Xero
       department** and whether its cost **can go to an event**. TECC:

       | Cost account | Department | Can go to an event |
       | --- | --- | --- |
       | 700-3000 F&B Service | Food and Beverage Services | Yes |
       | 700-5000 Culinary and Stewarding | Food and Beverage Services | Yes |
       | 700-2600 Cleaner | Overhead & Venue Costs | Yes |
       | 700-2100 Fixed Wages | Overhead & Venue Costs | No |
       | 700-2000 Event Sales | Event Hire & Service Recoveries | No |

     - **Pay components** (Admin → Labour → Pay components → *No GL account*): the pay component (Micropay's *Pay
       Comp/Add Ded Code*, e.g. Normal, SAT50, Super) decides the **GL account**. iLA guesses super, sick leave,
       annual and long service leave and allowances from your chart; set the rest. TECC: Super 6370, Sick 6355,
       NAUS and TOOL 6312, everything else 6345.

     Both lists can be done at once from a CSV: on the page, **Download as CSV**, fill it in Excel, save as CSV and
     **Upload … (CSV)**. Cost accounts: Code, Name, Department, Can go to an event. Pay components: Code,
     Description, GL account. Every row is checked first (the department must be one of Xero's, the GL account must
     be in the chart, Can go to an event is yes or no); if any row has a problem, nothing is saved and the problems
     are listed. An empty cell keeps what's saved, and rows not in the file stay as they are.

- **Good to know:**
  - Only each employee's **code and name** are kept (and their employment type, e.g. Casual). Date of birth, super
    fund and the file's other personal details are never read.
  - Uploading the same pay run again **replaces** it; the same file again changes nothing.
  - **Labour settings** (Admin → Labour) are filled in from your chart the first time: the payroll clearing account
    (2350), Xero's Departments tracking and the Event dimension.
  - **On-costs** (payroll tax 6335, workcover 6380) are a rate of the pay run's total. iLA learns each rate from the
    payroll journal in Xero the first time it finds one, and says so; change them in Labour settings.
  - Every line, with its days worked, is under Admin → Labour → Pay lines (filter by pay run or cost account).
  - `/labour` lists the latest pay runs, whether each is in Xero yet and the difference; `/labour --Oct 2026` those
    with days in October.
  - After the upload iLA puts the pay run's **journal** in the bucket of overlay journals as its own draft and
    names it (e.g. *OJ-0004-d 31/10/2026 63,339.55, OJ-0005-d 01/11/2026 16,232.82*), with anything that would stop
    its import file. Work on it with `/OJ` (see *Overlay journals* below).
  - `/labour --Oct 2026` reviews the month (below); `/splittag --labour --Oct 2026` shares it out by event.

#### `/labour --<month>` — review a month's labour
- **What it shows** (figures only):

  | Line | |
  | --- | --- |
  | Labour per pay runs (October days) | the month's part of every pay run's journal, with on-costs |
  | Estimate, no pay run yet (e.g. 2/11–30/11) | days after the last pay run (see below) |
  | Labour for the month | the two together |
  | In Xero now | the month's lines on the labour accounts: journals, bills and bank |
  | Difference | of which: each pay run not in Xero yet, the estimate, and other (accruals, reversals, timing, mapping) |

  Then **by account** (pay-run journals against Xero), **by department**, **by event** (with shares) and **by pay
  run** (its days in the month, in Xero or not). The link opens the Labour view for employees and days.
- **Labour accounts:** Review settings → Labour accounts (TECC: set it to `6300-6380`). Blank: the accounts the
  pay-run journals post to (pay components' GL accounts and the on-costs).
- **Estimate for days with no pay run yet:** from the last two pay runs, iLA works out the cost per day on days with
  an event (event or bump day) and on days without, and applies them to the missing days by the event calendar. It's
  kept as one of iLA's draft overlay journals dated the month end, by account and department, credited to the
  clearing account, and rebuilt each time you look. When the pay run for those days is uploaded, the estimate leaves
  the bucket and the pay run's journal takes its place. No estimate when the last pay run ended more than a month
  before.

#### Labour view (Admin → Labour → Labour view) — labour by employee, day and event
- **Purpose:** see where each month's labour goes, why, and change it. It's the base for the pay-run journal and for
  sharing labour out by event.
- **Choose** the month (and the organisation if you have several), and whether to include on-costs. Every pay run
  with days in the month counts, but only its days in that month (FNE 1/11 gives October its 19–31 October).
- **How iLA decides** (shown as *Why* against each day):
  1. **Days:** each pay line is spread evenly over its days worked. Super follows the employee's wages, day by day;
     payroll tax and workcover follow the pay they're on.
  2. **Event:** for cost accounts that can go to an event, the first that applies: your change for that employee →
     your change for the whole day → an **event day** → a **bump day** (± bump days, set on the Event dimension or
     the event) → a **season** (e.g. 2627FIRE) → **No event** (Unassigned). Several events on one day share it
     equally. Fixed Wages, Event Sales and other cost accounts that can't go to an event are always Unassigned
     (*Not taggable*).
- **Tabs:**
  - **By employee:** one row per employee, a column per event, Unassigned and Total. Click a name to see their days
    (cost account, pay components, hours, $, where it went and why) and to **change** where a range of their days
    goes (an event, or Unassigned), with a note. Remove a change to go back to iLA's choice.
  - **By day:** one row per day with the calendar (event, bump and season days), $ per event, Unassigned and Not
    taggable. **Set whole days** to an event for everyone working them, e.g. a busy day with no event in the
    calendar. Better still, add the event's dates (Core → Dimension values) so iLA finds it itself.
  - **By event:** one row per event with its dates, employees, hours, wages, super, on-costs and total, then
    Unassigned (split into not taggable and no event).
  - **Journal:** each pay run with days in the month, as Xero manual journals (see below). Their import
    file is generated in the console with `/OJ`.
- The tabs add up to the same total (the Journal tab's month can differ by a cent of rounding). Every change is kept
  under Admin → Labour → Labour changes and in the audit log.

#### The pay-run journal (Labour view → Journal)
- **What it is:** the pay run as Xero manual journals, built from the Labour view: lines by **GL account ×
  department × event**, the on-costs (payroll tax, workcover) on the same department and events as the pay, and one
  credit to the payroll clearing account (2350). Narration from Labour settings, e.g. *Ville for TECC Payroll Journal
  FNE: 1/11/2026*.
- **One journal per month:** a pay run's days in an earlier month post on that month's last day, the rest on the
  pay-run end date. FNE 1/11/2026 (19 Oct – 1 Nov) gives **31/10/2026** and **1/11/2026**, both in one file.
- **Ties:** lines are rounded to the cent and any cent left over goes to the largest line, so the pay ties to the
  pay-run total and each on-cost to its rate × the pay-run total, exactly as `/labour` shows them.
- **In the bucket:** until the payroll journal is in Xero, each month's journal is one of iLA's **draft overlay
  journals** (OJ-nnnn), rebuilt whenever the pay run, the event dates or your labour changes move; its number stays
  the same. Change it, or generate its Xero import file, in the console with `/OJ` (below).
- **In Xero:** when the payroll journal for the pay run is in Xero (narration with FNE and the end date), iLA's
  drafts leave the bucket and the tab shows iLA against Xero **by account and department**. (Today TECC's journal
  puts all payroll tax and workcover on Overhead & Venue Costs; iLA's follows the pay.)
- The tab lists what would stop the import file: a cost account without a department in Xero, a pay component
  without a GL account, the clearing account or on-cost rates not set, the Event dimension not linked to Xero's Event
  tracking, or **an event that isn't an Event option in Xero** (add it in Xero first, then refresh).

### Overlay journals

An **overlay journal (OJ)** is the difference between what the accounts should be and what is in Xero. There is one
bucket of them, whoever made them (you, or iLA from labour), with two statuses:

| Status | Meaning |
| --- | --- |
| **Draft** (`OJ-0012-d`) | Being worked on. **Your drafts are private**: only you see them and their effect. iLA's drafts are seen by everyone. |
| **To be posted** (`OJ-0012-p1`) | Its Xero import file has been generated. Locked, and seen by everyone. |

Once a journal is in Xero it **leaves the bucket** (the audit log keeps what it was), so nothing is counted twice.
iLA never posts to Xero: you import the file yourself.

#### `/OJ` — compose journals and see the P&L with them on top
- **Syntax:** `/OJ [--<month>] [--refresh]`, then journal commands **without a slash**.
- **The screen:** a panel stays in place while `/OJ` is open. Along the top (frozen): the month and net profit as
  **Xero · To be posted · Draft · After**. Left: the journal you're on, or the month's bucket. Right: the P&L with the
  journals on top; rows a journal changes are shaded. Both update after every line you type. **Hide** shows the
  console behind it; **Show the OJ panel** brings it back. Everything is saved as you type.
- **Play (make a journal):**

  | Type | What happens |
  | --- | --- |
  | `new Wages accrual Oct` | A new draft dated the month end |
  | `dr 6345 1200 fb DYN stub wages` | Debit 6345 1,200.00; Departments = Food and Beverage Services; Event = …DYN; then the description |
  | `cr 2350` | No amount: the balancing figure |
  | `6345 1200 to 2350` | Debit and credit in one line |
  | `move 500 from 6345 to 6346` | A reclass |
  | `rev` · `rev 15/11` · `rev off` | Reverse on day 1 of next month, or that date; off again. Without it a journal doesn't reverse |
  | `copy 12` · `reverse 12` | A new draft with the same lines, or the opposite |

  Accounts by code or part of the name. Tracking by the start of the option's name, its initials (`fb`, `ov`) or part
  of an event code (`DYN`; events near the month are preferred). Put tracking before the description. Tax is BAS
  Excluded unless you add `gst`, `gstfree` or `bas`.
- **Or say it in plain English.** Anything that isn't one of the short commands is read by the language model
  (Claude) and turned into them; the message line shows the commands it ran, and `undo` steps back through them.

  | Say | What happens |
  | --- | --- |
  | `accrue audit fee for another 1200` | A new draft: debit the audit fee account, credit the accrual account |
  | `change the GL 6345 to 6400` | The line on 6345 moves to 6400 |
  | `make it 1500 and reverse it next month` | Both sides become 1,500.00 and the journal reverses on day 1 |
  | `put the expense on overhead and the Dynamic lunch` | Departments and Event set on that line |

  - **Accrue** credits your accrual account; **prepay** debits your prepayment account. Both are filled in from the
    chart the first time; change them in Admin → Console → **OJ settings**.
  - **Memory:** the first time, the accounts come from a similar journal already in Xero, or else from the chart (the
    message says which: check them). When you generate a journal's Xero file, iLA **remembers** it (its narration,
    your words, its accounts and tracking) and uses the same ones next time. See or delete what it remembers in
    Admin → Console → **OJ memory**.
  - If it isn't sure which account or line you mean, it asks instead of guessing. If one of its commands fails,
    nothing is changed.
  - It can compose and change journals only: generating the file, deleting and marking as posted stay yours.
  - The model is sent your sentence, the open journal, the chart of accounts, tracking option names, what iLA
    remembers and the narrations and lines of similar manual journals. Short commands never go to the model.
  - On ila.works this needs `ANTHROPIC_API_KEY` set (the same key that reads bills for `/accrue`).
- **Tweak:**

  | Type | What happens |
  | --- | --- |
  | `3 1500` | Line 3's amount |
  | `3 acc 6346` · `3 event TOW` · `3 dept ov` · `3 desc …` · `3 tax gst` · `3 cr` | Other parts of line 3 (`3 event none` clears it) |
  | `del 3` · `date 31/10` · `narr …` | Delete line 3; the journal's date; its narration |
  | `undo` · `redo` · `versions` · `restore 2` | Step through every change, or go back to a version |
  | `open 12` · `drop` | Work on another journal; delete this one |

  Changing one of **iLA's** drafts makes your own copy (a new number); the others keep seeing iLA's until yours is To
  be posted.
- **Listen:**

  | Type | What it shows |
  | --- | --- |
  | `pl` · `pl lab` | The P&L by group, or one group's accounts |
  | `bs` | The balance sheet accounts at month end, the ones the journals touch first |
  | `why 6345` | Xero's lines and the journal lines behind an account |
  | `list` | The month's bucket, with **Open**, **Generate Xero file** and **Back to draft** buttons |
  | `mute 12` · `solo 12` · `unmute` | Leave a journal out of the view, or see only one |
  | `refresh` | Read the month from Xero again |
  | `/pl --vs lm` · `/pl --vs ly` · `/pl --vs budget` | The month with your journals on top against last month, last year or budget, as a report in the console (see `/pl`) |

- **Finish:**

  | Type (or the button) | What happens |
  | --- | --- |
  | `file` · `file 12` · `file all` — **Generate Xero file** | Checks the journal (balanced, accounts and tracking exist in Xero), builds the import file and gives the download link. **That makes it To be posted.** `file all` puts all your drafts for the month in one file |
  | `back 12` — **Back to draft** | Unlocks it and cancels its file; generate again when ready (`-p2`) |
  | `posted 12` | Take it out of the bucket by hand, if iLA can't find it in Xero |
  | `done` | Close `/OJ` (nothing is lost) |

- **Importing:** in Xero, Accounting → Manual journals → Import. The narration ends with the journal's reference, e.g.
  `[OJ-0012-p1]`: leave it there. On the next `/OJ` (or `refresh`) iLA finds it in Xero and the journal leaves the
  bucket. If an older, cancelled file was imported, iLA says so.
- **Good to know:**
  - Numbers are never used again: after OJ-0012 is in Xero or deleted, the next is OJ-0013.
  - Only the person who made a journal To be posted can take it back or delete it.
  - Admin → Core → **Overlay journals** lists the bucket (read only).
  - Not built yet: the P&L by event and the trial balance in the panel, `--landing` on `/pl`, `/bs` and `/review`,
    and `/accrue`'s journal in the bucket.

### Month-end accruals

#### `/accrue` — the month-end accrual review
- **Purpose:** see what iLA proposes to accrue for the month, with the reason and evidence for each line; accept,
  adjust or reject each with a reason; then build the Xero manual journal file. **Xero isn't changed**: you stamp
  and import the file.
- **Syntax:** `/accrue [--<period>] [--read | --refresh]` (default: last month)
- **Set-up (once):** Admin → Accounting → Accruals: the organisation's accrual account (TECC 2000) and history, then
  *Copy history from Xero, then scan*. The scan learns one profile per cost account and department, with a memo and
  the judgement (e.g. "variable recurring: the bill when it's in, else the average of the last 3 months").
- **What you see:**
  - **Bills after month end:** the bill for the month, found by the supplier's usual billing lag or the event date on
    the bill line, or placed by its PDF once read. These match what an accountant accrues "based on invoice".
  - **Estimates (no bill yet):** from months before the one being accrued (never from what is already posted for
    it): the usual amount, the average of recent months, or events held × the usual cost per event.
  - **To review:** bills the rules can't place, e.g. an event supplier's bill with no event on it, or a supplier
    never accrued on that account before. Add them by hand (Admin → Expectation Ledger) if they're for the month.
  - Figures: proposed, accepted, to review, and what was accrued in Xero (for comparison only).
- **In the open review, type:**

  | Type | What it does |
  | --- | --- |
  | `accept 1-5`, `accept all`, `accept bills`, `accept estimates` | Accept lines (only accepted or adjusted lines go into the file) |
  | `adjust 3 1,200 <reason>` | Change the amount, with the reason (the proposed amount is kept) |
  | `reject 4 <reason>` | Leave a line out, with the reason |
  | `undo 2` | Back to a proposal |
  | `why 3` | The evidence: bills (and what the PDF says, with its words and page), what iLA learned, the rule, the history |
  | `read` | Read the PDFs of bills after month end, in the background (a few minutes) |
  | `refresh` | Work the proposals out again (after reading PDFs, or new bills); decided lines are kept |
  | `compare` | Expected vs accrued in Xero, by account |
  | `build` | Build and stamp the journal file (accrual at month end, reversal on day 1) to download and import |
  | `done` (or `/cancel`) | Close the review; decisions are kept |

- **Bill PDFs:** `read` (or `/accrue --read`) reads the attachments of bills dated after month end on accrued accounts.
  The AI records only what the bill states (service period, event and date, dated lines, PO) with its words and
  page; iLA's rules then decide the month: an event held by month end, or a service period ended by it, is the
  month's; one after isn't; a period across month end is split by days. Each file is read once; iLA keeps what was
  read, not the file. It needs Xero's attachments permission: reconnect once with `/connect`.
- **Admin → Expectation Ledger** shows the same journal: lines with their decision, *Compared with Xero*, *Accruals
  still open in Xero* at month end, and actions (accept all, build, mark posted).

### Month-end reconciliation

#### `/reconcile` (`/recon`, `/rec`) — balance sheet reconciliation
- **Purpose:** before the management accounts go out, check that every material balance sheet account is supported:
  the Xero balance against a bank statement, the debtors or creditors ledger, nil, or a schedule or third-party
  statement, with the reconciling items between them and a preparer and reviewer sign-off. **Xero isn't changed.**
- **Syntax:** `/reconcile [<account>] [--<period>] [<< schedule.csv] [>> file.xlsx]` · `/reconcile --template` · `/reconcile --bank`
- **Set-up (admin, once per organisation):** the chart of accounts is loaded from Xero when the organisation
  connects. In Admin → **Chart of accounts** (filter by organisation) set each balance sheet account's
  **reconciliation method** and **materiality threshold**; both can be edited straight in the list. iLA proposes a
  method for each new account: bank accounts → Bank statement, Xero's debtors and creditors → Debtors/creditors
  ledger, names with *clearing* or *suspense* → Should be nil, fixed assets → Fixed asset register, GST → GST
  return, *intercompany* → Intercompany, equity → Not reconciled, anything else → Schedule. A threshold of 0 means
  any balance needs a reconciliation. When accounts change in Xero, Admin → Organisations → tick the organisation
  → **Refresh chart of accounts from Xero**. Refreshing never changes the methods and thresholds you set.
- **The pack:** `/reconcile --Sep 2026` (default: last month) lists every balance sheet account with a balance at
  30 Sep (bank accounts always), with its method, Xero balance, supporting balance, reconciling items, difference,
  status and sign-off. Work to do comes first: Difference, No support, Not started, Method not set, Ready to sign,
  then Prepared, Reviewed, Nil and Below threshold. Add `>> reconciliations.xlsx` for the file.
- **A working paper:** `/reconcile 090 --Sep 2026` (code or name). While it's open, type plain answers:

  | Type | What it does |
  | --- | --- |
  | `statement 12,345.67` or `support 5,000` | The supporting balance: bank statement closing balance, lender statement, schedule total |
  | `<< schedule.csv` | The schedule for this account (see Schedules below); replaces any earlier one |
  | `add -250.00 Unpresented cheque 123` | A reconciling item; a date first is optional: `add 30/09/2026 1,200 Deposit in transit` |
  | `remove 2` (or `remove 1-3`) | Remove items you added or brought forward |
  | `note Per ANZ statement 30/09` | A note kept with the working paper (brought forward next month for schedules) |
  | `prepared` · `reviewed` · `reopen` | Sign-off; `reopen` clears it |
  | `next` | Move to the next account still to do |
  | `done` (or `/cancel`) | Close the working paper; everything entered is kept |

- **The rule:** the Xero balance = supporting balance + reconciling items. You can sign as prepared only when
  the difference is nil; an unexplained difference can be added as an item so it's visible. Reviewing needs a
  prepared working paper. Preparing and reviewing it yourself is allowed and shows as **self-reviewed**.
- **Sign-off is cleared automatically** when anything changes afterwards, including the Xero balance (e.g. a
  back-dated journal). Every sign-off and clearing is in the audit log.
- **By method:**
  - **Bank statement:** iLA lists Xero's unreconciled transactions and payments dated by the period end as items;
    you enter the statement balance. Xero doesn't say when an item was reconciled, so an item that was outstanding
    at month end but has been reconciled since (a deposit in transit that cleared on the 2nd) isn't listed: add it.
  - **Debtors/creditors ledger:** the ledger at the period end comes from Xero's invoices, bills, credit notes,
    overpayments and prepayments, worked back from today using what was paid or allocated after the period end.
    Tested to the cent against TECC and the Demo Company at three month ends.
  - **Should be nil:** the balance itself is the difference. A nil balance needs no sign-off.
  - **Schedule, Fixed asset register, GST return, Intercompany:** upload a schedule (below) or type the
    supporting balance with `support`. Automatic GST, fixed asset and intercompany checks are coming next.
- **Schedules** (prepayments, accruals, deferred income, loans, payroll liabilities, or anything listed line by
  line):
  1. `/reconcile --template` and download `schedule-template.csv`.

     | Column | What goes in it |
     | --- | --- |
     | Account | The account code, e.g. `1400`. Can be left out when the command names the account. |
     | Description | What the line is, e.g. Public liability insurance. |
     | Reference | Optional: invoice, contract or loan number. |
     | Amount | The line's balance at the period end, signed as Xero's balance sheet shows the account. |
     | From, To | Optional: the period the line covers. A line whose **To** date is on or before the period end is flagged, since a prepayment that has run out should be nil. |
     | Notes | Optional: how it was worked out, e.g. 9 of 12 months left. |

  2. One file for several accounts: `/reconcile --Sep 2026 << schedules.csv` shows each account's schedule total
     against Xero. One account: `/reconcile 1400 --Sep 2026 << prepayments.csv` opens its working paper with the
     lines. In an open working paper, `<< prepayments.csv` replaces its schedule.
  3. The schedule total becomes the supporting balance. Explain any difference with `add`, then `prepared`.
  - Every problem in the file is listed together (row by row) and **nothing is saved** until the file is right.
  - The file itself isn't kept: iLA keeps the lines, the file name, who uploaded it, when, and its SHA-256
    fingerprint (in the working paper and the audit log).
  - Uploading again replaces the schedule and clears any sign-off. Typing `support` instead removes the schedule.
  - A schedule is for one month: next month, upload next month's (reconciling items still roll forward).
- **Accruals from the Expectation Ledger:** the account accrual runs post to (the first code in Admin →
  Accounting → Accruals, e.g. TECC 2000) takes its schedule automatically from that month's accrual journal in the
  Expectation Ledger: the lines marked **posted** (or since **closed**), since those are the ones in Xero at month
  end. Lines still predicted or evidenced aren't counted; the working paper says how many and how much, so you can
  mark the journal posted in admin if it is in Xero. Until it's signed, the schedule follows changes in the ledger;
  once prepared, it's frozen. Uploading a schedule or typing `support` for the account replaces the link for that
  month. Accruals made outside the Expectation Ledger (e.g. a manual journal) show as a difference: explain them
  with `add`.
- **Roll forward:** opening a working paper for a new month brings forward last month's items you added (and for
  schedules, the note), marked "Brought forward"; remove the ones that have cleared.
- **`/reconcile --bank`:** today's unreconciled Xero items per bank account and the oldest date (what `/recon` used
  to show). Xero's dashboard counts unreconciled *statement lines*, which can be higher; iLA can't see statement
  lines (Xero restricts that API).

### Analysis

#### `/compare` — month-by-month comparison
- **Purpose:** spot unusual, new or missing amounts in bills, invoices or P&L measures.
- **Syntax:**
  - `/compare --bill|--invoice [<number or name>] [--supplier|--customer <name or code>] [--account <code or name>] [--by account] [--<period>] [--detail] [--min <amount>]`
  - `/compare --revenue|--cos|--gp|--expenses|--profit [--<period>]`
- **Two ways to use it:**
  1. **Scan** (no name): `/compare --bill` checks every supplier for last month against the 12 months before, and
     flags each one **High**, **Low**, **New** or **Missing**. `/compare --invoice` does the same for customers.
     Add `--by account` to scan by account instead.
  2. **One item over time** (with a name, code or number): `/compare --bill Origin Energy` shows that supplier
     month by month for the last 12 months plus this month to date. Give a range (up to 24 months) to look further
     back. A bill number compares that bill with the supplier's 12 months before it.
- **Tips:** `--detail` lists the documents behind each month, and `/inv <number>` opens any of them. `--min 500`
  ignores movements under $500 (default $100).

### Look-ups

#### `/inv` (`/invoice`, `/bill`) — open one document
- **Syntax:** `/inv <number>`
- **Use it:** opens an invoice, bill or credit note with its lines, payments and amount due.

#### `/find` (`/search`) — search
- **Syntax:** `/find <text>`
- **Use it:** searches contacts, and invoice and bill numbers and references, e.g. `/find INV-004`.

### Tagging

#### `/dim` (`/dimensions`, `/dims`) — what you can tag by
- **Purpose:** lists Xero tracking categories and iLA's own dimensions.
- **Syntax:** `/dim [<name>] [--archived]`
- **Use it:** before tagging. Xero allows 2 active tracking categories (4 in total); iLA dimensions have no limit
  and never change Xero. `/dim event` shows a category's options, or a dimension's values with their start and end
  dates and extra fields (e.g. venue). `--archived` includes archived items.

#### `/splittag` — split GL amounts across events
- **Purpose:** share out the amounts on chosen GL accounts across events (or any dimension), e.g. September's
  labour on 6300-6380, by fixed amounts, percentages or both. It's tagging, so **Xero isn't changed**. (Moving
  amounts between GL accounts, a reclassification, will be a separate `/split` command that builds a journal file.)
- **Syntax:** `/splittag [<< rules.csv | --labour << breakdown by date.csv] [--<rule name>|--labour] [--<period>] [--gl <accounts>] [--journals ...] [--template]`
- **Steps:**
  1. `/splittag --Sep 2026` (or just `/splittag`, or `/splittag --template`) and download the template from the
     link. It also lists your saved rules and the exact command to type next. One row per event; rows with the
     same **Rule** name form one rule.

     | Column | What goes in it |
     | --- | --- |
     | Rule | A name, e.g. `wages` (letters, digits, `-`, `_`; not `labour`, kept for `--labour`). Saved, so you can run it again. |
     | Accounts | `6300-6380`, `6355`, or a list: `6300-6380; 6400`. |
     | Types | `all`, or any of `invoices`, `bills`, `credits`, `bank`, `journals`, e.g. `journals` for only the journals in 6355. |
     | Contact, Description | Optional: only lines whose contact or description contains this. |
     | From, To | Optional: the period. Leave empty and give it in the command instead. |
     | Dimension | e.g. `Event` (can be empty if you have only one). |
     | Value | The event code, e.g. `260902MEC`. |
     | Amount **or** Percent | One of them per row. |

  2. `/splittag --Sep 2026 << rules.csv`. iLA reads September from Xero and shows each rule: the lines and total
     in scope, each event's amount and share, and what's left.
  3. `approve` tags the lines and saves the rules by name; `cancel` drops it.
- **How amounts work** (total $600 on the accounts in scope):
  - **Amounts** come first: A $100, B $300 → A 16.7%, B 50%, **$200 stays untagged** (Unassigned in reports).
  - **Percentages** apply to what's left after the amounts: A $100, then B 30% and C 70% of the $500 left → $150
    and $350. With no amounts, they're percentages of the whole total. Under 100% leaves the rest untagged.
  - **A group of accounts is pro-rated:** the same shares go on every line in scope, so each account carries its
    part. Amounts are exact to the cent in reports ($100 is $100.00).
  - **Different parts of one GL** can follow different rules (e.g. 6355 journals one way, 6355 bills another), but
    a line that falls into two rules is an error, so nothing is split twice.
- **Run a saved rule again:** `/splittag --wages --Oct 2026`, or `/splittag --rule wages --Oct 2026`. Change the
  scope for that run only with `--gl 6355`, `--journals`, `--contact` or `--desc`, e.g.
  `/splittag --gl 6300-6380 --sep-2026 --wages`. Running it again for the same period replaces the earlier split.
  A rule saved earlier under the name `labour` still runs with `--rule labour`.
- **Labour by its pay runs:** `/splittag --labour --Oct 2026`.
  1. **Variance first:** the pay-run journals for October against the actual labour in Xero on the same accounts
     (Review settings → Labour accounts), with the %. Days with no pay run yet are noted with their estimate.
  2. **Shares:** each event's share of October's labour from the Labour view (wages, super and on-costs, after your
     changes); Unassigned's share stays untagged.
  3. `approve` tags every line on the labour accounts in Xero for October (journals, bills, bank) pro-rated by those
     shares. Nothing is saved as a rule: the shares come from the month each time. Running it again replaces the
     split. If the variance is large, fix the cause first (a missing pay run, an accrual, the event calendar);
     there's no automatic threshold.
- **Tag a payroll journal already in Xero by event:** `/splittag --labour << breakdown by date.csv`.
  Choose the pay run's **breakdown by date** (a CSV with a work date on every row, starting *Employee code,
  Employee, Work date*). If the payroll journal isn't in Xero yet, choose its file as well (two files).
  1. **Days to events.** Each row goes to its work date's event by the Labour view's rule (event day, then bump
     day, then season; several events share equally), if its cost centre can go to an event (Admin → Labour → Cost
     accounts). A cost centre iLA doesn't have is treated as the one with the same first six characters (700-50ST
     as 700-5000). An event with no dates in iLA is dated from its code, as one day.
  2. **On-costs.** The fortnight's payroll tax and workcover (rows with no employee) follow all wages on each date.
  3. **The payroll journal's lines** (from its file, else from Xero by its narration and date) are each shared
     across events as their cost centre's rows are; by department when the journal carries no cost centres.
  4. **The journal built:** a credit per GL account and department for what goes to events, and a debit per
     department and event on the account in Labour settings → **Labour by event goes to** (TECC: `6345`). Blank:
     each line stays on its own account, tagged with the event. What can't be tagged stays where it is.
  - iLA shows the debits by department and event, each account before and after, the days and their events, and a
    tie-out of the breakdown against the journal, then notes anything it assumed (an event dated from its code, an
    event that isn't a Xero option yet, a cost centre it doesn't know).
  - The journal is saved as **iLA's draft overlay journal** (e.g. OJ-0007-d), replaced when you send the same pay
    run again. Open it with `/OJ`; generating its Xero file there makes it To be posted. The download on the result
    is a **draft copy** in the journal template: it changes nothing.
- **See saved rules:** `/splittag` on its own. Admin → Console → **Split rules** (delete one there) and **Split
  runs**. The tags themselves are under Core → Assignments (Rule "split:labour").
- Splits are line-level decisions by you, so they win over Xero tracking and over a whole-transaction `/tag`.
  `/pl --event` shows them straight away.

#### `/createTag` — set up a dimension from a values file
- **Purpose:** create a dimension to tag by, or give an existing Xero tracking category friendly names and
  details. Xero codes like `CCH1221` or `240525ISA` mean little on their own; iLA lets you name them (e.g.
  "Celtic Nights 2026") and add details (venue, event date) **without changing Xero**.
- **Syntax:** `/createTag [<name>] [--new] [<< values.csv]`
- **Quickest way:** `/createTag Event <<` picks Xero's Event category, keeps the name and opens the file picker,
  then shows the preview straight away.
- **Steps:**
  1. **What are you setting up?** iLA lists your Xero tracking categories and iLA dimensions. Pick one:
     - **Replace Xero's … tracking:** iLA shows your names and details instead of Xero's codes. Each Xero code stays
       linked, so tags still tie back to Xero.
     - **Update iLA dimension …:** refresh the values of a dimension you already have.
     - **A new dimension:** a way to tag that Xero doesn't have (no limit on how many).

     `/createTag Event` skips this step when the name matches.
  2. **Name:** type a name, or `ok` to keep the one suggested.
  3. **Values file:** download the starting file (when replacing a Xero category it already has every Xero code
     filled in), complete it in Excel, save it as CSV and choose it with `<<`.

     | Column | Required | What goes in it |
     | --- | --- | --- |
     | Code | Yes, or empty | The short code. When replacing a Xero category, the Xero option exactly as in Xero (e.g. `CCH1221`). Leave it empty and iLA makes one: the start date as YYMMDD plus the first three letters of the name (e.g. `261025FIR`), or the name's letters if there's no date (e.g. `ACRRM`). |
     | Name | Yes | The name people should see, e.g. Celtic Nights 2026. |
     | Description | No | Anything that helps people pick the right one. |
     | Active | No | `yes` or `no` (blank means yes). |
     | Start date, End date | No | The event's first and last day (`30/06/2026`). End can be empty for a one-day event. `Event date` or `Date` also works for the start. Used by `/tag` and to share out labour by event. |
     | Bump-in days, Bump-out days | No | Set-up and pack-down days around this event, if not the usual (2 each, set on the dimension in admin). |
     | Season | No | `yes` for something long-running, such as a sports season (e.g. 2627FIRE, 1 Oct – 28 Feb): it only takes a day when nothing else is on. Blank: anything longer than 7 days counts as a season. |
     | Any other column | No | Becomes an extra field, e.g. Venue, Capacity, Ticketed (`yes`/`no`). iLA works out the type from the values. |

  4. **Review:** iLA shows each value as New, Updated or No change, and lists any problems (empty or duplicate
     codes, missing names, wrong types) and warnings (codes not in Xero, Xero codes missing from the file). Fix the
     file and choose it again with `<<` if needed.
  5. **Approve:** type `approve` to save. Nothing is saved before this. Type `cancel` to drop it.
- **Good to know:**
  - Xero codes left out of the file are still added, named by their code, so every Xero code has a value.
  - Codes never repeat within a dimension, ignoring capitals (`ABC` and `abc` count as the same). A duplicate in
    the file is a problem to fix; a made code that's already taken gets a number added (`261025FIR2`). The
    same rule applies on the admin page, and dimension codes are unique within an organisation.
  - If a made code matches a Xero code, iLA links them and says so: check it's the right event.
  - Values already in iLA but not in the file stay as they are, and empty cells don't erase a saved detail.
  - Run `/createTag Event` again whenever you have new events: it updates what's there.
  - **A new Xero code tags what's already in iLA.** Transactions iLA copied from Xero with a code it didn't know
    yet (e.g. 2627FIRE) were Unassigned; approving `/createTag` with that code tags them straight away
    ("Transactions re-tagged"). No `/tag` needed.
  - The admin **Dimensions** page shows the same set-up, including "Replaces a category in the accounting
    system", "Name in the accounting system" (e.g. Events Department) and the default bump-in and bump-out days and
    season length. Its **values** link opens the **Dimension values** page.

#### Event dates in admin (Core → Dimension values)
- **Purpose:** see and change each event's dates, one row per event, without a values file.
- **Use it:** filter by dimension and by **Dates: No dates**; type Start, End and bump days straight into the list
  and **Save**. Open a value to change its name, Xero code, Season or extra fields. Adding a value here with a Xero
  code tags the transactions already copied with that code, as `/createTag` does.
- **Suggest dates:** tick the values (or select all), choose **Suggest dates for the selected values that have
  none** and **Go**. iLA suggests dates from the code (`261017TOW` → 17 Oct 2026) and from dates written on the
  event's sales invoices (`Venue Hire - Arena - 09.10.26`). Untick any that look wrong and **Save these dates**.
  Values that already have dates are never changed; ones with nothing to go on are counted, to type in yourself.

#### `/tag` — tag transactions to a dimension value
- **Purpose:** say which event (or other dimension value) each invoice, bill, credit note, bank transaction or
  manual journal belongs to, so you can report by event. Tags live in iLA; **Xero is never changed**.
- **Syntax:**
  `/tag --dim <dimension> --invoices|--bills|--credits|--bank|--journals|--all --<period> [filters] [--to <value>]`
- **What to tag** (any of them): `--invoices`, `--bills`, `--credits` (sales and supplier credit notes), `--bank`
  (spend and receive money; transfers are skipped), `--journals` (manual journals only), or `--all`.
- **Period:** any period format. **Both end dates are always included.**
- **Filters** (combine any; every one must match):

  | Filter | Keeps |
  | --- | --- |
  | `--desc ABBA` | Description, reference or number contains it. `--desc ABBA or Bjorn` for either. |
  | `--contact Ticketek` | The contact's name contains it. |
  | `--account 310` or `--account Consulting` | Only lines on those accounts. Without it, iLA looks at **P&L lines only**. |
  | `--amount >1000`, `<500`, `500 to 5000` | The P&L amount (for a journal, its debits). |
  | `--xero Event` or `--xero Event 260328ABB` | Only lines Xero already tracks in that category (and option). |
  | `--attachment` | Only transactions with a file attached in Xero. |
  | `--retag` | Also propose (and with `--to`, change) a value for transactions already tagged. Without it they're listed with no proposal, so `approve` leaves them alone. |

- **Tagged to what:**
  - `--to 260328ABB` (code or name) puts every match on that value.
  - Without `--to`, iLA **proposes** a value for each transaction, with a confidence and the reason:

    | Evidence | Confidence |
    | --- | --- |
    | Xero tracking already on the line | High |
    | The value's code in the text, e.g. 260328ABB in the reference | High |
    | The value's name, or a distinctive word of it (e.g. "Mecca" for MECCA Training), in the text **and** the date fits | High |
    | The name or distinctive word in the text, but the date doesn't fit | Medium |
    | Same contact as other transactions of that event, and the date fits (suppliers often work on many events) | Low |

    The date on its own never proposes an event, because overhead bills (power, cleaning) fall inside some
    event's dates. The Why column still says which events' dates fit.

    Generic words such as "training", "night", "graduation" or "formal" don't count on their own. When two events
    share a name (e.g. MECCA Training in August and September), the one with the nearer date is proposed.
    iLA reads each transaction's description, reference and number from Xero; it doesn't open attached files yet.

    "The date fits" means between the event's start and end date, give or take 3 days (`--window 7` to widen).
    When two events are equally likely, iLA proposes neither and says so.
- **Preview, then approve.** Nothing is tagged until you approve:

  | Type | Does |
  | --- | --- |
  | `approve` | Tags every row that has a proposal, **including low ones**. |
  | `approve high` or `approve high medium` | Tags only rows at those confidences. |
  | `approve 1-5,8` | Tags those rows (by the # column). |
  | `skip 3,4` | Leaves those rows out. |
  | `set 3,4 260328ABB` | Chooses the value yourself. |
  | `cancel` | Drops the preview. |

  Rows you don't approve stay untagged; run the same `/tag` again to review them.
- **The table** lists every match, already tagged ones included. **Tagged in Xero** shows Xero's tracking on the
  transaction (e.g. `260910COW`); **Tagged in iLA** shows its current iLA tag. To change an already-tagged one,
  `set` its row and approve it.
- **Where your decisions are saved:** admin → Core → **Assignments** (filter Method = Manual for the
  ones you approved; Tracking for those from Xero), and admin → Console → **Tag runs** for each
  `/tag` preview and how many rows were approved.
- **Good to know:**
  - `/tag` first reads the chosen transactions for the period from Xero (only approved or paid documents, bank
    transactions and posted manual journals). A month takes about 20 seconds the first time and is quicker after.
  - Whole transactions are tagged, so lines Xero adds later are covered too. Tagging single lines or splitting
    one bill across events comes later.
  - Xero tracking (e.g. TECC's Event tracking) becomes tags automatically when transactions are read. A tag you
    approve in `/tag` wins over Xero's tracking for that transaction.
  - `--dim` is always an iLA dimension. Xero's tracking is only read, with `--xero`.
  - Add `>> tagging.xlsx` to save the preview to Excel.

### Organisations and connection

| Command | Purpose | Syntax |
| --- | --- | --- |
| `/orgs` | List your organisations; `*` marks the current one | `/orgs` |
| `/use` | Switch organisation; later commands read that one | `/use <name>` |
| `/connect` | Connect or reconnect Xero, and grant any new permissions iLA needs | `/connect` |

### Screen and help

| Command | Also | Purpose | Syntax |
| --- | --- | --- | --- |
| `/clean` | `/clear`, `/cls` | Clear results on screen (history kept) | `/clean` |
| `/help` | `/?` | List all commands (including your organisation's built ones), or explain one | `/help [command]` |
| `/cancel` | | Drop your open `/splittag` or `/tag` preview, `/createTag` or `/_createInvoice` draft, or close a `/reconcile` working paper; nothing is saved | `/cancel` |

---

## 5. Built commands (names start with `_`)

Built commands belong to one organisation. Superusers (and users with the *build commands* permission) make them on
the **Builder** page (top bar). Run them as `/_name` or just `_name`. A built command can never replace a native
one, because native commands never start with `_`.

`/help` lists your organisation's built commands, and `/help _name` shows what one does.

### Template: Start from scratch (shortcuts)

Runs up to 10 native commands in order and shows them as one report. Good for a month-end pack or a weekly
supplier check.

- Type one command per line, without `<<` or `>>`.
- `{text}` passes on the text typed after the name; `{params}` passes on the `--` parameters.
- `/use`, `/connect` and `/clean` can't be steps, and built commands can't run other built commands.
- Add `>>` when you run it, to save every table: `/_monthend --last month >> pack.xlsx`.

Example `_monthend` steps:

```
/pl {params}
/bs
/debtors --top 10
/creditors --top 10
```

Then run `/_monthend --September 2026`.

### Template: createInvoice

A guided conversation that builds a customer invoice as a Xero import file. Each organisation needs an **invoice
set-up** first (admin → Organisation → Invoice set-ups): its items, revenue accounts, tax basis and tracking category.

**Steps:**

1. **Start:** `/_createInvoice` (or `/_createInvoice <customer>` to jump to the customer search). If there's an
   open draft, iLA picks it up. `--new` starts again.
2. **Set-up:** if the organisation has more than one, type its number.
3. **Customer:** type part of the name; iLA searches Xero. Pick a number, or choose "new customer" (Xero creates the
   contact on import).
4. **Event or job:** pick from recent references or the tracking options, or type a name.
5. **Billing information:** add files with `<<` (several at once: agreements, orders, supplier bills, timesheets,
   settlements), or type notes such as hours and rates. Type `done` or `go ahead` when ready.
6. **Review:** iLA shows the draft with its assumptions and questions. Type changes in plain English
   (e.g. "number INV-2189", "remove the cleaning line"), or add more files with `<<`.
7. **Approve:** type `approve`. iLA checks accounts, tax rates, tracking options and that the invoice number is unused,
   then saves the import file and offers a download link.
8. **Import into Xero:** Sales → Invoices → Import, choose the file and select the tax basis iLA tells you. It imports
   as a **draft** for the usual approval.

**While a draft is open,** anything typed without `/` goes to the draft. Type `cancel` or `/cancel` to drop it.

**Who does what:** the AI reads the documents and proposes lines and questions. iLA itself decides the account
codes and tax rates (from the set-up, past invoices and defaults), calculates every amount and checks the result.
Nothing is written to Xero; a person imports the file.

---

## 6. Email routines (set up in admin; sending and receiving not connected yet)

An **email routine** lets an authorised person email a command to `hello@ila.works` and get the result back, as if it
had been typed in the console. The settings are in admin now; iLA does not read or send mail yet (that is the next
step), so nothing happens if you email it today.

**Admin → Email routines** has three pages:

| Page | What you set |
| --- | --- |
| **Authorised senders** | The email address, the iLA user it acts as (must belong to the organisation), whether it may approve, and which routines it may run (none chosen: every active routine). Mail from any other address is ignored. |
| **Email routines** | One per kind of email: what comes in, what iLA runs, approval, and what goes back (below). |
| **Mail log** | Every email iLA looked at: who sent it, what ran, what went back, or why it was refused. Read only. |

#### An email routine

| Setting | Meaning |
| --- | --- |
| **Trigger** | What the email's first line (or subject) starts with: a command such as `/splittag --labour`, or words of your own such as `labour by event`. The longest trigger that fits wins. |
| **Steps** | The iLA commands to run, one per line, up to 10. `{text}` and `{params}` stand for whatever follows the trigger in the email, e.g. `/splittag --labour {params}`. Blank: the email's own command runs as typed (the trigger must then be a command). |
| **Approval** | *No approval*: run it and reply. *Preview first*: iLA replies with the preview and nothing is saved until the sender replies with the **approval word** (default `approve`). |
| **After approval** | Commands to run once it is approved, e.g. `/pl --event {params} --L0`; their results go back with the confirmation. |
| **Reply intro**, **Also send to** | A sentence at the top of the reply; authorised senders who get a copy. |
| **In words** | iLA's own description of the routine once saved: read it to check the routine does what you meant. |

#### What goes back (outputs)

Add one output per thing to send. With none, the results of the steps go in the email.

| Output | What you set |
| --- | --- |
| **Report** | The command whose result to send (blank: the results of the routine's steps), **In the email**, **As Excel**, or both. |
| **Journal file** | **Which journal**, its **import format**, and optionally the **dimension** (whose tags, e.g. Event) and the **GL accounts** to keep. |

Both take **When** (with the first reply, after approval, or both) and an attachment name (`{period}` and `{routine}`
are filled in).

| Which journal | Content |
| --- | --- |
| The journal the steps build | Whatever journal the routine's commands make, e.g. labour by event from `/splittag --labour` with the breakdown by date attached |
| Journals already in Xero, with the tags applied | The period's journals as they are in Xero, with the tags (e.g. events) on their lines |
| Labour pay-run journals | The period's pay runs by GL account × department × event |
| Overlay journals | The period's journals in the bucket: drafts, To be posted, or both |
| Accrual journal | The month's accrual journal with its reversal |

A journal file sent by email is always a **draft copy**: it is listed in Admin → Core → Import files with the status
*Draft copy*, its name starts with DRAFT, it is not stamped, and **the journal's status never changes**. Making a
journal To be posted stays a step in `/OJ`.

**To start from an example:** on the Email routines page, **Add example: labour by event (your organisation)** adds
the routine below, switched off. Change what you need, then tick *Is active*.

| | The labour by event example |
| --- | --- |
| What you email | `/splittag --labour`, with the pay run's breakdown by date attached (and the payroll journal's file, if it isn't in Xero yet) |
| Trigger | `/splittag --labour` |
| Steps | `/splittag --labour {params}`; attached files go to the command |
| Approval | None: nothing is posted or tagged, the journal is a draft |
| What goes back | The result in the email; the journal by event as a draft copy in the journal template |

#### Journal file layout (Admin → Core → Import formats)

Every journal file iLA writes (from `/OJ`, labour's pay-run journals, `/accrue`, and journals sent by email) follows
the first active **Manual journal** format for the system. *Xero manual journal CSV* is Xero's own template:
`*Narration, *Date, Description, *AccountCode, *TaxRate, *Amount, TrackingName1, TrackingOption1, TrackingName2,
TrackingOption2`. On the format you can change the headings, their order and how dates are written; the page lists
the fields a column can take.

---

## 7. Troubleshooting

| Message or problem | What to do |
| --- | --- |
| "There's no /x command" | Check the spelling, or type `/help`. |
| "… isn't an option" / unknown parameter | Type `/help <command>` to see its parameters. |
| iLA asks for new permissions, or Xero data won't load | Type `/connect` to reconnect Xero. |
| Results are for the wrong company | Type `/orgs`, then `/use <name>`. |
| `/tag` proposes nothing for most rows | Narrow with `--desc` or `--contact` and use `--to`, or `set` rows yourself. Make sure the dimension's values have start and end dates. |
| Plain text gives an error | Without an open `/tag` preview, `/createTag`, invoice draft, `/reconcile` working paper, `/accrue` or `/review`, every command must start with `/` (or `_` for built ones). |
| `/_createInvoice` says the model isn't set up | The AI key (`ANTHROPIC_API_KEY`) is missing on the server. Ask the administrator. |
| `/createTag` says the file needs fixing | Read the listed rows, correct the CSV and choose it again with `<<`. |
| `/createTag` file came from Excel and looks garbled | Save it as **CSV UTF-8** (File → Save As). |
| `/_createInvoice` says there's no invoice set-up | Add one in admin → Organisation → Invoice set-ups. |
| Figures look a few minutes old | Xero reads are cached for 5 minutes. |
| `/reconcile` says an account has no reconciliation method | An admin sets it in Admin → Chart of accounts. |
| A ratio formula won't save | Use one `/`; `-` only between two codes (a range); `less` to take away; codes must be in the chart of accounts. |
| `/review` puts an account in the wrong group | Set the group's codes and ranges in Admin → Review → Review settings (e.g. Labour `6300-6380`). |
| A signed-off line in `/review` turned amber | Its amount changed after sign-off (e.g. a late bill or journal). Check it, then `signoff` it again. |
| `/review` says a code isn't in the month | Only accounts with an amount in the month, last month, last year or budget can be referred to. |
| `/review` says the month hasn't finished | It reviews whole months only; use the last full month (the default). |
| A review request's trial run failed | The page says why. Reword the request (name the accounts, the dimension or the amount) and trial run again. |
| `/accrue` says there's no accrual set-up | Admin → Accounting → Accruals: add the organisation's accrual account, then *Copy history from Xero, then scan*. |
| `/accrue` `read` says Xero refused access | iLA needs Xero's attachments permission: type `/connect` and reconnect the organisation. |
| `build` says no line is accepted | Accept (or adjust) lines first, e.g. `accept bills`. |
| `/reconcile` lists accounts "not in iLA's chart of accounts yet" | Admin → Organisations → tick it → Refresh chart of accounts from Xero. |
| `prepared` says there's a difference | Explain it with `add <amount> <description>` (or correct the supporting balance) until the difference is nil. |
| A signed reconciliation is back to Difference | The Xero balance changed after sign-off (e.g. a back-dated entry). Check it, then prepare and review again. |

---

## 8. Coming next

Planned, not built yet:

- **Email routines, next:** iLA reading and replying through the `hello@ila.works` mailbox, running the routines set up in admin, approve by reply, and the mail log filling in.
- **`/reconcile` next steps:** GST against Xero's GST figures; fixed assets against Xero's asset register (needs a new
  Xero permission, so one reconnect); intercompany balances between two connected organisations; attaching
  evidence; stamping the signed pack.
- `/split`: reclassify amounts between GL accounts (e.g. COGS into food and beverage) as a Xero manual journal import file that you check, stamp and import, using the same CSV and rules as `/splittag`. Xero is never posted to directly.
- Plain-English corrections in a `/tag` preview, and `skip`/`set` by contact or text, `untag`.
- **`/accrue` next (agreed plan):** the accrual schedule with last month's items still owed, linked to
  `/reconcile 2000`, and a reasonableness check by account (Phase B); event costs: events held whose recovered
  costs (security, first aid, AV, cleaning) aren't billed yet (Phase C); learning from your decisions (Phase D).
- Purchase orders.
- `/_createInvoice` from timesheets (day lines, hours × rate, job codes).
- `_checkBill` and `_recFA` templates.
- `--last N months` period syntax.
- Plain-English input: type without `/` and iLA drafts the commands for you to approve.
- Exact bank reconciliation from a statement file, e.g. `/reconcile 090 << statement.csv`.

---

## Change log

| Date | Change |
| --- | --- |
| 28 Nov 2026 | `/splittag --labour << breakdown by date.csv`: builds the journal that tags a pay run's payroll journal by event (credit each account and department, debit by department and event, on the account in Labour settings → *Labour by event goes to*), saved as iLA's draft overlay journal with a draft copy to download. The console takes two files for it (the breakdown and the payroll journal). |
| 28 Nov 2026 | **Email routines in admin** (Admin → Email routines): authorised senders, routines (trigger, steps, approval, what goes back) and the mail log. Settings only: iLA doesn't read or send mail yet. **Journal file layout in admin** (Core → Import formats, *Manual journal*): `/OJ`, labour and `/accrue` journal files all follow it. Import files has a new status, *Draft copy*. |
| 28 Nov 2026 | `/pl --event --L0`: the P&L by event by review group (Revenue, Cost of sales, Gross profit, Other income, Labour, Other operating costs, EBITDA, Net profit) with the review's ratios per event; `--L1` (or a group, e.g. `--lab`) lists the GL accounts in each group. |
| 14 Nov 2026 | `/pl` reads a period typed without dashes (`/pl Oct 26 --by event`); anything else typed there (e.g. `/pl oc 26`) is an error instead of being ignored, which used to show this month to date. |
| 21 Nov 2026 | **Plain English in `/OJ`**: say "accrue audit fee for another 1200" or "change the GL 6345 to 6400" and iLA turns it into journal commands with the language model. Accrue credits and prepay debits the accounts in Admin → Console → OJ settings. iLA remembers each journal whose file you generate (OJ memory) and reuses its accounts next time. |
| 21 Nov 2026 | `/pl --vs lm|ly|budget` compares the P&L with one of last month, last year or budget (Var $ and Var %); `--landing` puts the overlay journals on top (Xero · To be posted · Draft · After). While `/OJ` is open, `/pl` uses the month being composed with the journals on top. |
| 21 Nov 2026 | Added **overlay journals** and `/OJ`: compose draft journals in the console with a panel that stays on screen (the journal on the left, the P&L with the journals on top on the right), undo and versions, and **Generate Xero file**, which makes a draft To be posted. One bucket with two statuses (Draft, To be posted); a journal leaves it once it's in Xero. Labour's pay-run journals and estimate are iLA's drafts in the same bucket (ADJ numbers became OJ; Expected and Superseded are gone), and the Labour view's *Download import file* moved to `/OJ`. Column headings now stay frozen while a table's rows scroll, in every console result. |
| 14 Nov 2026 | Added `/labour --<month>` (the month's labour from the pay runs plus an estimate for days with no pay run yet, against Xero; by account, department, event and pay run) and `/splittag --labour --<month>` (variance first, then tags the month's labour accounts by each event's share of the pay runs). The stub estimate is an Expected overlay journal, replaced when the pay run arrives. `labour` is no longer a name for your own split rules (an existing one runs with `--rule labour`); the template's sample rule is now `wages`. |
| 14 Nov 2026 | Added the **pay-run journal** (Labour view → Journal): one Xero manual journal per month a pay run covers, by account × department × event with on-costs, credited to 2350, rounded to tie; kept as overlay journals (ADJ-nnnn, Expected), superseded by the payroll journal posted in Xero with the difference by account and department; *Download import file* once the checks pass. `/labour << file` names the journals. |
| 14 Nov 2026 | Added the **Labour view** (Admin → Labour): the month's labour by employee, day and event, with why each day went where it did; change an employee's days or whole days to an event or Unassigned. |
| 14 Nov 2026 | The GL account now comes from the **pay component** (Micropay's Pay Comp/Add Ded Code), set in Admin → Labour → Pay components (with CSV upload and download); cost accounts set the department and whether the cost can go to an event. The pay-run summary shows a *By pay component* table. |
| 14 Nov 2026 | Cost accounts can be downloaded and uploaded as a CSV (Admin → Labour → Cost accounts), checked against Xero's departments and the chart before anything is saved. |
| 14 Nov 2026 | Added `/labour` and Admin → Labour: upload a pay-run file (Micropay employee breakdown), checked against its Summary total and the payroll journal in Xero; cost accounts mapped to department, GL and whether they can go to an event; on-cost rates learned from Xero. |
| 14 Nov 2026 | Event dates are each event's own Start, End, Bump-in days, Bump-out days and Season: `/createTag` columns, `/dim` columns, and the new admin **Dimension values** page (edit in the list, **Suggest dates** from codes and sales invoices). The Event page in admin no longer fails with Bad Request (400). Approving `/createTag` (or linking a Xero code in admin) tags transactions already copied with that code. |
| 8 Nov 2026 | `/review` ratios are defined in Admin → Review → Review settings as formulas of account codes, ranges and groups (e.g. `5110-5330 / 4005 + 4810 + 4830`); the defaults give the same figures as before. |
| 8 Nov 2026 | `/review` rebuilt: one P&L table by group (L0) with ratios, against last month, last year or budget, MTD or YTD; GL accounts per group (L1); notes, sign-off and reopen by account code, group or RR-01, with signed-off rows green and changes since sign-off amber. Materiality and iLA's readings removed for now. `/status` shows the review's progress. |
| 7 Nov 2026 | Added `/review`: the month-end P&L review with the core checks C1–C8 (materiality per check in admin) and review requests (prompt → trial run → confirm), worked with `why`, `note`, `ok`, `later` and `act`. |
| 25 Oct 2026 | Added `/accrue`: the month's proposed accruals by source with evidence; accept, adjust or reject each with a reason; `why`, `compare`, `build`. Reading bill PDFs (`read`) to place bills in their month (needs a reconnect for Xero's attachments permission). Accrual history now includes sales invoices. |
| 24 Oct 2026 | `/reconcile`: the accrual account (e.g. 2000) takes its schedule from the Expectation Ledger's posted accrual lines for the month. |
| 24 Oct 2026 | `/reconcile` schedules: `/reconcile --template`, and `<< schedule.csv` for one account or (with an Account column) several; the total is the supporting balance, lines with an ended period are flagged. |
| 24 Oct 2026 | Added `/reconcile` (balance sheet reconciliation with working papers and sign-off); `/recon` and `/rec` now open it and the old bank status is `/reconcile --bank`. Chart of accounts in admin, with reconciliation method and materiality per account. |
| 17 Oct 2026 | Guide created, covering all native commands, built commands and `/dim`. |
| 17 Oct 2026 | Added `/createTag` (replaces the planned `_createTag` template). |
| 18 Oct 2026 | **Download Excel** and **Copy table** buttons on results. `/pl --event` warns about previews not yet approved. `/splittag` with no rule shows the template. |
| 18 Oct 2026 | Added `/splittag`. |
| 17 Oct 2026 | Added `/pl --event` (`/pl --by <dimension>`). |
| 17 Oct 2026 | Added `/tag`. |
| 17 Oct 2026 | `/tag` lists already-tagged transactions too (Tagged in Xero / Tagged in iLA columns); a distinctive word of an event name counts as evidence; "same supplier" is now low confidence. |
| 17 Oct 2026 | `/createTag Event <<` takes the file in one go; a bare `<<` no longer needs a file name. |
| 17 Oct 2026 | `/createTag` makes a code when the Code cell is empty; codes are unique ignoring capitals. |
