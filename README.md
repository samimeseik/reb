<div align="center">

**English** · [العربية](https://github.com/samimeseik/reb/blob/main/README.ar.md)

# REB: Reverse Engineer any Business

### Evidence-graded reverse engineering of how an organization actually works — for AI agents (MCP) and the terminal.

**See a business you want to understand. Find out how it really runs — with the evidence, and with what is still unknown.**

</div>

---

REB is an independent project inspired by [REA — Reverse Engineer Anything](https://github.com/morluto/rea),
which reverse-engineers software. REB applies a similar discipline to
organizations: processes, machines, hiring, suppliers, systems, unit economics
and the know-how that lives only in people's heads. Its checklists (profiles)
are written for **companies, factories and workshops**, with a first profile for
**non-profits**. One of them, `sop-replication`, has a full worked example in this
repository (with invented data).

**The main use case:** checking a partner before you commit, with its consent. In the
[supplier check example](https://github.com/samimeseik/reb/tree/main/examples/supplier-check) an
Arabic-speaking buyer compares what a Turkish supplier says with its own order list and
e-invoices, and gets a report in [Arabic](https://github.com/samimeseik/reb/blob/main/examples/supplier-check/report.ar.md)
or [English](https://github.com/samimeseik/reb/blob/main/examples/supplier-check/report.en.md) (invented data).

Ministries, agencies, clubs and schools have
blueprint archetypes but no profile yet.

Give it whatever is available — a website, a name, social accounts, documents,
exports — and it produces the organization's **blueprint**: how it is built,
what is **known**, what is **inferred** (with computed confidence) and what is
**unknown**, how to rebuild it better, and the cheapest tests that would turn
inferences into facts.

The hard part of analysing a business is not producing a convincing story.
Consultants and language models do that too easily. A plausible but invented
process map reads perfectly well, while invented code at least fails to run.
REB is built to show where a story has no evidence behind it. It cannot prevent every error:

- **Every claim is tied to evidence** with a grade (A–E). The grade is computed from the origin and authority you declare for each source; REB cannot check those declarations.
- **Missing coverage is unknown, not absent.** Gaps become explicit Unknowns with the cheapest probe that would close them.
- **What people say is kept apart from what records show** (*stated vs enacted*). Gaps between the two are recorded as contradictions instead of being averaged away.
- **Quotes are checked.** Evidence that quotes a source must match the source text verbatim, and a fact that states numbers or claims its quote does not contain is graded down.
- **Copies are not corroboration.** A source that largely repeats another source's text counts as derived from it until you check otherwise.
- **Personal data is pseudonymized, not anonymized.** Phones, e-mails, ids and the names REB recognizes are replaced by salted tokens before text is stored. Name recognition is a heuristic and misses names; see [Privacy](#privacy).
- **Reconstructions close only when the record is complete.** A rebuilt process or SOP item is `ready` only with an owner, distinct evidence for every required case, a verification run recorded as evidence from an independent source, and no blocking unknown on its layer. `ready` means the record is complete and checked; it does not certify that the process will work. These are REA's reconstruction obligation ledgers, applied to organizations.
- **Copying has limits.** Each finding can be tagged as codifiable, needs a capability, needs an asset, or non-transferable (relationships, licences, location, timing, founder).

## Why not just ask an AI assistant?

Often that is enough. In the one blind comparison so far (one invented case, n = 1), an
assistant using REB and the same assistant without it **tied**, and REB took about 6× the
tool calls. Better answers have not been shown.

What REB adds is the record:
- It lasts between sessions. Sources, evidence and open questions are in a file on your computer, not in a chat.
- Each finding names its evidence: which source, and the exact words when a quote was recorded. Another person can check it.
- What nobody has answered stays on the list as unknown.

For a quick question, ask an assistant. For something you will come back to, hand over or
have to defend, a record helps.

## Install

REB needs Python 3.11 or newer. It is tested on Linux; Windows is untested (use WSL there).

```bash
python3 -m venv reb-env && source reb-env/bin/activate
pip install "reb-agents[mcp,excel,pdf]"
```

Or the newest code from GitHub:

```bash
pip install "reb-agents[mcp,excel,pdf] @ git+https://github.com/samimeseik/reb"
```

The package is called **`reb-agents`**. Do not run `pip install reb`: that is an
unrelated project by someone else. The command you type after installing is `reb`.

## First run: about a minute

Copy this whole block. It invents a one-line company document, records one fact
from it and writes a report.

<!-- first-run: tests/test_readme.py runs this block as written -->
```bash
mkdir first-run && cd first-run
echo "Every order is delivered within 10 days." > procedure.txt

reb init --name "First run" --subject "Sample workshop" --mode self \
  --authorization "owner" --profile sop-replication --language en
reb ingest procedure.txt --custody subject_held --origin "owner"
reb evidence --source src_af10ffaa3324 --authority governing_document \
  --fact "The written procedure promises delivery in 10 days." --quote "within 10 days"
reb claim --statement "The written procedure promises delivery in 10 days." \
  --layer operations --item ops.core-process --kind stated --evidence ev_1ebd6a28607e
reb report --lang en --out report.md
```

Open `report.md`. The claim has grade **C**, not A: the workshop wrote that document
itself, so it shows what the workshop says, not what happens. The question about the
core process is marked "below required grade", and the other ten are "not covered".
Now change the quote to `"within 3 days"` and run `reb evidence` again: REB refuses it,
because the document does not say that.

The ids (`src_…`, `ev_…`) are computed from the content. With your own files, copy
them from the output of the previous command.

For a complete case, see the [furniture workshop example](https://github.com/samimeseik/reb/tree/main/examples/furniture-workshop)
and its [finished report](https://github.com/samimeseik/reb/blob/main/examples/furniture-workshop/report.en.md).

## How it works: forward engineering, used in reverse

REB first knows how organizations are **built**, then reads their traces backwards.

| Layer | What it holds |
|---|---|
| **Design kernel** (`src/reb/kernel/`) | 10 building blocks every organization has — direction, demand, delivery, people, money, assets & equipment, information, control, support, improvement — each with its elements, design rules and the **traces it leaves** (strong / moderate / weak) |
| **Families** | how a business, a government body, a non-profit or international organization, and an industrial plant each build those blocks, and their specific traces (founding law, budget law, procurement awards, equipment nameplates…) |
| **Archetypes** (`src/reb/archetypes/`) | 17 composable modules on three axes (how value is created, how it is delivered, who pays) and 15 ready-made models: real-estate brokerage, consulting, marketing agency, recruitment, food factory, manufacturing workshop, retail/e-commerce, restaurant, clinic, charity, sports club, school, ministry, regulatory agency, international-organization office |
| **Equipment library** | 23 machine types with function, typical rate, inputs/outputs, operator skill and maintenance; plus an equipment register with routing and line capacity |

Applying an archetype seeds the full blueprint with **low-confidence hypotheses**.
Traces then raise, refute or promote them:

```
archetype pattern only        → low
one source (or one controller) → medium
two independent sources        → high
supported by stronger evidence → promoted to a graded claim
```

Consistency checks test that the parts fit together (revenue vs volume × price,
Little's law, headcount vs workload, stated output vs the slowest station's
capacity). The blueprint report has 7 sections — identity, the 12-component
operating model (with how each is built and the traces to look for), process
map, organization, numbers, redesign (copy / improve / cannot copy / build
recipe) and verification plan — as Markdown, an interactive HTML page (AR/EN)
and PDF.

## Three modes, enforced by the engine

| Mode | When | What is admissible |
|---|---|---|
| `self` | You own or run the organization | Everything, with consent for interviews and chats |
| `engaged` | You hold a written mandate from it (consulting, due diligence with consent) | Everything, with consent for interviews and chats |
| `public` | Public sources only | Public records and public signals. Internal documents, exports, chats and interviews are **rejected by the engine** |

REB is not a tool for obtaining someone else's trade secrets. Read [docs/LEGAL.md](https://github.com/samimeseik/reb/blob/main/docs/LEGAL.md).

## What it reads

| Source | Provider | What REB returns |
|---|---|---|
| Text, Markdown, DOCX, PDF (`[pdf]`) | `documents` | Text with line/page locations for quoting |
| Photos, scans, nameplates (`[ocr]`, Tesseract `ara+tur+eng`) | `ocr` | Recognized text, flagged as OCR |
| CSV / TSV / XLSX (`[excel]`) exports | `spreadsheet` | Columns, rows, date coverage; rows for process mining |
| WhatsApp chat exports (iOS / Android, AR/TR/EN) | `whatsapp` | Messages, participants, period. Senders are pseudonymized |
| UBL e-invoices (Turkish e-Fatura / e-Arşiv, UBL 2.1) | `efatura` | Invoice id, UUID, parties' tax ids, totals, lines |
| Interview audio (`[audio]`, faster-whisper) or transcripts | `whisper` | Time-stamped transcript, held as testimony |
| Site walks and time studies | `observation` | Direct-observation evidence (grade A only with a captured photo or count sheet; otherwise B) |

Analyses:
- **Process mining** from event tables or chat exports: variants, a directly-follows graph (exported as Mermaid), cycle times, rework.
- **Invoice concentration**: top counterparties and HHI.
- **Stated vs enacted** comparison.
- **Coverage** across 11 layers.
- **Obligation ledger** and a **Markdown report** in Arabic or English.

## Profiles: one engine, many questions

| Profile | Use | Modes |
|---|---|---|
| `sop-replication` | Capture your own operating system to scale, franchise, hand over or sell | self, engaged |
| `dd-evidence` | Evidence file before buying or partnering, with consent. No valuation | engaged, self |
| `factory-capacity` | Can this factory make what it claims? | engaged, self |
| `hiring-system` | How people are found, selected, onboarded, paid and kept | self, engaged |
| `month-end-close` | Monthly close: cut-off, reconciliations, late invoices, post-close edits and timeliness (no audit opinion) | self, engaged |
| `it-systems` | Systems and data map, manual hand-offs. Software internals go to REA | self, engaged |
| `ngo-funder` | Non-profit evidence file for a funder, partner or board: governance, money in and out, reach, impact evidence | engaged, self |
| `desk-scan` | Public records and signals only: observations and questions | public |
| `blueprint` | How an organization is built, component by component: known, inferred, unknown (exploratory) | self, engaged, public |

Profiles are plain-text checklists (YAML). If you know a trade, you can write one
without programming: see the [profile guide](https://github.com/samimeseik/reb/blob/main/docs/PROFILE_GUIDE.md).

## With your own files

Ingesting files is only the first half. A finding appears in the report once you record a
claim that cites evidence. This block runs as it is; then repeat it with your own exports.

<!-- walkthrough: tests/test_readme.py runs this block as written -->
```bash
mkdir my-workshop && cd my-workshop
# Two tiny files stand in for your own exports.
cat > orders.csv <<'CSV'
order,step,date
101,received,2026-10-01 09:00
101,delivered,2026-10-13 09:00
102,received,2026-10-03 09:00
102,delivered,2026-10-20 09:00
103,received,2026-10-06 09:00
103,delivered,2026-10-20 09:00
CSV
cat > "WhatsApp Chat - Orders.txt" <<'CHAT'
08.10.2026 09:15 - Layla: 101 is still waiting for paint
08.10.2026 09:20 - Samer: the booth is full until Monday
CHAT

reb init --name "Workshop capture" --subject "Our workshop" --mode self \
  --authorization "owner" --profile sop-replication --language en
reb ingest orders.csv --kind event_log --custody subject_held --origin "workshop office"
reb ingest "WhatsApp Chat - Orders.txt" --custody subject_held \
  --origin "orders group" --legal-basis "staff notice 2026-10"

# The path and time from order to delivery, measured from the table
reb eventlog src_8428409bc34e --case-column order --activity-column step --time-column date
# What somebody says about it, quoted from the chat
reb evidence --source src_d94d00487ea5 --authority testimony --quote "the booth is full until Monday" \
  --fact "The workshop says the paint booth was full, so orders waited."
reb claim --statement "Orders took a median of 14 days from receipt to delivery." \
  --layer operations --item ops.core-process --kind enacted --evidence ev_9943238d209e
reb claim --statement "Orders wait for the paint booth." \
  --layer operations --item ops.bottleneck --evidence ev_bae117e6c22a
reb unknown add --question "How long does one order spend in the paint booth?" --layer operations \
  --item ops.bottleneck --probe "Time ten orders at the booth."

reb coverage
reb report --lang en --out report.md
```

`report.md` now has two findings. The 14 days are grade **C**, a record the workshop handed
over. The booth is grade **D**, one person's word. Copy the ids of your own files from the
output of each command.

- **CSV from Excel on Windows** may not be UTF-8. REB recognizes the usual Turkish and Arabic
  encodings, says which one it used, and asks for `--encoding` when it cannot tell.
- **Workbooks** are read sheet by sheet, and the output names each one. `reb eventlog --sheet NAME` picks one.

## A blueprint from a public website (exploratory)

```bash
mkdir acme && cd acme
reb init --name "Acme blueprint" --subject "Acme" --mode public --profile blueprint --language en
reb blueprint start --url https://acme.example        # replace with a real public site
reb archetypes                                        # or choose one: reb blueprint apply food-factory
reb consistency
reb blueprint render --md blueprint.md --html blueprint.html --pdf blueprint.pdf
```

The PDF needs Chrome or Chromium on your computer.

## Use it from your agent (MCP)

```json
{
  "mcpServers": {
    "reb": {
      "command": "reb",
      "args": ["mcp"],
      "env": { "REB_WORKSPACE": "/absolute/path/to/engagement" }
    }
  }
}
```

For Claude Code:

```bash
claude mcp add reb -e REB_WORKSPACE=/absolute/path/to/engagement -- reb mcp
```

Then install the agent skill in [skills/reverse-engineer-business](https://github.com/samimeseik/reb/tree/main/skills/reverse-engineer-business) and ask:

```text
Build the blueprint of https://acme.example in public mode: how it works,
what we know, what we infer, what we don't know, and how to build a stronger one.
```

```text
Open a self-mode engagement for my workshop with the sop-replication profile,
ingest the files in ~/exports, map the order-to-delivery process from the
WhatsApp group, and tell me what is still unknown.
```

33 tools: evidence (`open_engagement`, `ingest_source`, `read_source`,
`record_observation`, `record_evidence`, `retract_evidence`, `declare_independent`, `record_claim`, `record_unknown`,
`update_unknown`, `search_evidence`), analyses (`analyze_event_log`,
`analyze_invoices`, `compare_stated_vs_enacted`, `check_consistency`),
blueprint (`show_kernel`, `list_archetypes`, `start_blueprint`,
`apply_archetype`, `add_hypothesis`, `update_hypothesis`, `promote_hypothesis`,
`grade_hypothesis`, `add_design_item`, `add_equipment`, `build_blueprint`,
`render_blueprint`) and reports (`list_profiles`, `inspect_coverage`,
`record_obligation`, `record_verification`, `build_obligation_ledger`, `render_report`).
See [docs/TOOLS.md](https://github.com/samimeseik/reb/blob/main/docs/TOOLS.md).

## Evidence grades

`grade = worst(authority base, custody cap, confidence cap)`:

| Authority | Base | | Custody | Cap |
|---|---|---|---|---|
| system record, direct observation | A | | captured live, issuer-verifiable | A |
| governing document, public record | B | | third party (independent channel) | A |
| testimony, public signal | D | | third party, public | B |
| analyst inference | E | | **held by the organization itself** | **C** |

A record handed over by the organization can be edited before handover, so it
caps at C until it is checked with its issuer (for example an e-invoice UUID
with the tax authority) or captured live. Two sources count as independent only
if they share no controller and no derivation ancestry. See
[docs/METHOD.md](https://github.com/samimeseik/reb/blob/main/docs/METHOD.md).

## Privacy

- **Local-first.** REB stores the ledger in `<workspace>/.reb/`, which is git-ignored automatically. It never copies original files.
- **Pseudonymized at ingest.** Chat senders, e-mails, phone numbers, IBANs and national ids (Turkish, Saudi, Emirati, Egyptian, Sudanese) are replaced with stable tokens before text is stored. The mapping stays local and never appears in reports. `.reb/` can be opened only by your user account.
- **Doubtful numbers are hidden.** A bare 10-digit number starting with 1, 2 or 5, or any bare 11-digit number, may be an id or a phone, so it is replaced. It is kept when its column says order, invoice or amount, or when it has a currency, decimals or a code such as `INV-`. Formats REB does not know can still get through.
- **Customer columns are not hidden.** Values in a column such as `customer_name` are kept, because they may be companies. If yours holds people, rename the column to `employee_name` or remove it before ingesting.
- **Other names can be missed.** Names inside ordinary text are found by a heuristic. Pass `--name "Full Name"` to `reb ingest` for each person you know is in the file (ingest it again if you notice one later: what is stored is cleaned too), and check the stored text with `reb read` before you share it or connect a hosted model.
- If your agent sends this data to a hosted model, that is a cross-border transfer under KVKK, GDPR or PDPL. See [docs/LEGAL.md](https://github.com/samimeseik/reb/blob/main/docs/LEGAL.md).

## Status

Alpha. Commands and the ledger format may still change.

- **0.2.0** is the first version prepared for PyPI. It has the evidence engine, the
  CLI, the MCP server, eight profiles and the blueprint layer. See the
  [changelog](https://github.com/samimeseik/reb/blob/main/CHANGELOG.md).
- **Mostly written with Claude.** Most of the code, tests and documentation was written with Claude, an AI model; the commit history marks it.
- **Audit: run by AI, not by an outside party.** In October 2026 Claude, an AI model,
  reviewed the code at the maintainer's request ([audit/](https://github.com/samimeseik/reb/tree/main/audit/)). It found 11 ways
  the grades and `ready` could overstate confidence. All 11 were fixed, also with
  Claude's help, and each has a counter-test that runs in CI. No outside person or firm
  has reviewed REB.
- **Value not yet measured.** The audit compared an agent using REB with the same agent
  without it, on one invented case (n = 1). It was a tie, and REB took about 6× the tool
  calls. Whether REB beats a careful agent with a plain evidence table is unknown.
- **The blueprint layer is exploratory.** It was tried on four organizations; the results,
  including what it got wrong, are in [docs/BENCHMARKS.md](https://github.com/samimeseik/reb/blob/main/docs/BENCHMARKS.md).

Planned:
- OCEL 2.0 / pm4py export
- ERP SQL templates (Logo, Netsis, Mikro, Odoo, ERPNext)
- Nameplate parser and OEE
- Speaker diarization
- Organizational network analysis

See [docs/ROADMAP.md](https://github.com/samimeseik/reb/blob/main/docs/ROADMAP.md).

## Contributing

The most useful contribution is knowledge of a trade: which questions matter and where
the evidence usually is. That needs no programming. Start with
[CONTRIBUTING.md](https://github.com/samimeseik/reb/blob/main/CONTRIBUTING.md) ([العربية](https://github.com/samimeseik/reb/blob/main/CONTRIBUTING.ar.md)).

## Credits

The evidence, unknown and reconstruction-obligation model is adapted from
[REA](https://github.com/morluto/rea) (MIT). See [THIRD_PARTY_NOTICES.md](https://github.com/samimeseik/reb/blob/main/THIRD_PARTY_NOTICES.md).

MIT licensed.
