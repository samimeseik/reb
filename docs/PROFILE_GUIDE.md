# Writing a profile

[العربية](PROFILE_GUIDE.ar.md)

A profile is a checklist for one kind of investigation: the questions a professional would
ask, how strong the evidence must be for each, and where that evidence usually is. REB uses
it to show what is answered and what is still unknown. You need to know the trade, not
programming.

## Steps

1. Look at one existing profile, for example
   [`hiring-system.yaml`](../src/reb/profiles/hiring-system.yaml).
2. Copy [`profile-template.yaml`](profile-template.yaml) and save it as
   `src/reb/profiles/<id>.yaml`. The file name must equal the `id` inside it.
3. Replace the text. Keep the spaces at the start of each line: they carry meaning.
4. Propose it as described in [CONTRIBUTING.md](../CONTRIBUTING.md). A check runs on your
   file and names the question to fix if something is wrong.

**Colons and quotation marks.** A colon followed by a space (`: `) breaks the file. This holds for every
text field: `name`, `name_ar`, `description`, `question`, `question_ar` and each hint. If your text contains
one, put the whole text in double quotes:

```yaml
question: "Month end: who closes the books?"
question_ar: "نهاية الشهر: من يقفل الدفاتر؟"
```

Text that begins with `[`, `{`, `*`, `&`, `#`, `@`, `%`, `!` or a quotation mark needs them too. Inside double quotes,
use single quotation marks.

Six to fifteen questions is a good size. Leave out questions that apply to every
organization; ask the ones that only someone from the trade would think of.

## Fields of the profile

| Field | What to write |
|---|---|
| `id` | Small English letters, digits and hyphens: `month-end-close` |
| `name`, `name_ar` | The title in English and in Arabic |
| `description` | One or two English sentences: who it is for and what it does not cover |
| `allowed_modes` | One or more of `self`, `engaged`, `public` (below) |
| `items` | The questions |

**Modes** say whose organization it is. `self`: your own. `engaged`: you have a written
mandate from it. `public`: only public sources. If the questions need internal documents,
use `[self, engaged]`.

## Fields of each question

| Field | Required | What to write |
|---|---|---|
| `id` | yes | A short group, a dot, a short name: `fin.bank-match`. Never repeated in the file |
| `layer` | yes | One word from the list below |
| `question` | yes | One English question ending in `?` |
| `question_ar` | yes | The same question in Arabic, ending in `؟` |
| `required_grade` | yes | `A`, `B`, `C`, `D` or `E` (below) |
| `hints` | no, but valuable | Where the evidence usually is. Plain text; put double quotes around a hint that contains `: ` or a comma |
| `obligation` | no | `true` if this must be written down and tested before someone else could run the business from it |
| `cases` | with `obligation: true` | The situations the answer must cover (below) |

**`layer`**: `strategy`, `revenue` (income and pricing), `customer`, `operations`,
`equipment`, `systems` (software and data), `people`, `supply` (suppliers), `finance`
(costs and cash), `regulation` (licences, legal status), `culture` (know-how in people's
heads).

**`required_grade`** is the weakest evidence you would accept as an answer. REB computes the
grade of the evidence; you only set the bar.

| Grade | Typical evidence |
|---|---|
| `A` | A record checked with its issuer or captured live, or from an independent third party |
| `B` | A governing document or public record not handed over by the organization, or a third party |
| `C` | A record or document the organization handed over itself |
| `D` | One person's account, or a public signal such as a job advert |
| `E` | The analyst's own inference |

If you ask for `A` or `B`, a file the organization sends you will not be enough. Use that
where it matters, such as ownership, debts and cash.

**`cases`**: `happy_path` (a normal day), `exception_rework` (something went wrong and was
redone), `peak_load` (the busiest time), `staff_absence` (the key person is away),
`supplier_failure` (a supplier does not deliver). Use only these five.

## Good questions

- They can be answered with evidence: "Which receipts match no invoice?", not "Is the accounting good?"
- They do not accuse anyone, and do not ask for private facts about a named person.
- They state no legal or tax rule unless you name the country in the description.
- They contain no real company, customer or employee.

## Trying it (optional, needs REB installed)

In a folder where you have run `reb init` with a mode your profile allows:

```bash
reb profile-check path/to/my-profile.yaml
reb coverage --profile path/to/my-profile.yaml
```

Programmers can run the same check as the project: `pytest tests/test_profiles.py`.
