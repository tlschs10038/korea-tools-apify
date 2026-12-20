# Korea Tools — Grant Deadlines & Salary/Tax Calculators

**Korean grant, contest and scholarship deadlines — plus 2026 net salary (take-home pay), income tax and automobile tax calculators — in one Actor, as clean JSON rows. Free to use — no per-run or per-result Actor charge.**

Built for people who deal with Korea from outside or at scale: HR and payroll teams with Korean staff, relocation and immigration consultants, researchers and students applying for Korean funding, and AI agents that need reliable Korea-specific numbers. Choose one **task**, run the Actor, and read flat rows from the dataset (CSV, Excel, JSON, API).

- 🗓️ **Deadlines** — upcoming Korean grants, contests, scholarships, cloud/AI credits and developer benefits, with source links and days left.
- 🎯 **Benefit match** — describe a profile (student, graduate student, developer, founder, youth; interests; age) and get matched items with a match score.
- 📬 **Deadline digest** — one row grouping deadlines by urgency (`<=7d`, `8–14d`, `15–30d`, rolling).
- 💰 **Net salary** — Korean monthly take-home pay from gross pay: national pension, health insurance, long-term care, employment insurance, income tax and local income tax (2026 rates). Single salary or a **batch of up to 500 rows**.
- 🧾 **Income tax** — year-end settlement estimate from annual gross salary, or comprehensive income tax from taxable income (with local income tax and prepaid tax balance).
- 🚗 **Car tax** — annual Korean automobile tax for private cars: displacement brackets, vehicle-age reduction, local education tax, January prepayment discount, and the flat EV/hydrogen rate.

No scraping of third-party websites: the data and calculations come from our own curated Korea Tools service. No API key or login is needed.

## How it works

1. Pick a **Task** in the input (default: `deadlines`).
2. Fill in the fields for that task (the other sections are ignored).
3. Click **Start** (or call the Actor API). Results are written to the default dataset, one row per result.
4. Read the rows in the **Output** tab, export them as CSV/Excel/JSON, or pull them with the Apify API. Schedule the Actor to get a recurring deadline digest or re-run a salary batch whenever you need it.

All date calculations use **Asia/Seoul (KST)**.

## Input

Only fields for the selected task are used. **Privacy: input values are not written to the run log (only the tool name and progress are logged). Use a pseudonym (e.g. Employee A) or employee code for labels — never a real name or other identifying details, because labels are copied to the output dataset.**

| Field | Type | Used by | Description |
| --- | --- | --- | --- |
| `task` | string (select) | all | `deadlines` (default), `deadline_digest`, `benefit_match`, `net_salary`, `income_tax`, `car_tax` |
| `keyword` | string | deadlines, deadline_digest | Keyword in title, organizer or eligibility (e.g. 장학금, AI) |
| `category` | string | deadlines | `grants`, `research`, `ai-credits`, `cloud`, `dev-tools`, `oss`, `credits` |
| `within_days` | integer 0–365 | deadlines, benefit_match | Only items closing within N days (excludes rolling items) |
| `include_rolling` | boolean | deadlines | Include items without a deadline (default `true`) |
| `limit` | integer | deadlines (1–50, default 20), benefit_match (1–30, default 10) | Max result rows |
| `days` | integer 1–90 | deadline_digest | Look-ahead window (default 30) |
| `limit_per_bucket` | integer 1–20 | deadline_digest | Items listed per urgency bucket (default 5) |
| `profile` | string | benefit_match | e.g. 대학원생, 대학생, 개발자, 창업자, 청년, 소상공인, 연구자 |
| `interests` | array of strings | benefit_match | e.g. `["AI", "장학금", "클라우드"]` |
| `age` | integer 0–150 | benefit_match | Compared with age conditions in the eligibility text |
| `monthly_gross_krw` | number | net_salary | Monthly gross pay in KRW (single calculation) |
| `dependents` | integer | net_salary, income_tax (year_end) | Dependents including yourself (default 1) |
| `tax_free_meal_krw` | number 0–200000 | net_salary | Monthly tax-free meal allowance (default 0) |
| `label` | string | net_salary | Copied to the output row. **Use a pseudonym (e.g. Employee A) or employee code — never a real name** |
| `salary_batch` | array of objects | net_salary | Batch instead of `monthly_gross_krw`: `[{ "label", "monthly_gross_krw", "dependents", "tax_free_meal_krw" }]`, up to 500 rows. **Use pseudonyms (e.g. Employee A) or employee codes for labels — never real names** |
| `income_tax_mode` | string | income_tax | `year_end` or `comprehensive` |
| `annual_gross_krw` | number | income_tax (year_end) | Annual gross salary in KRW |
| `taxable_income_krw` | number | income_tax (comprehensive) | Tax base **after deductions** (not total income) |
| `tax_credit_krw` | number | income_tax (comprehensive) | Tax credits and reductions (default 0) |
| `prepaid_tax_krw` | number | income_tax | Tax already paid; if omitted, `balance_krw` is `null` |
| `vehicle_type` | string | car_tax | `ice` (default) or `ev` |
| `displacement_cc` | number | car_tax (ice) | Engine displacement in cc |
| `first_registered_year` | integer | car_tax | First registration year, for the age reduction |
| `basis_year` | integer | car_tax | Tax year (default 2026) |

### Example input — deadline search

```json
{
  "task": "deadlines",
  "keyword": "장학금",
  "within_days": 60,
  "limit": 10
}
```

### Example input — batch net salary

```json
{
  "task": "net_salary",
  "salary_batch": [
    { "label": "Junior", "monthly_gross_krw": 3200000, "dependents": 1, "tax_free_meal_krw": 200000 },
    { "label": "Senior", "monthly_gross_krw": 7000000, "dependents": 2, "tax_free_meal_krw": 200000 }
  ]
}
```

### Example input — year-end settlement

```json
{
  "task": "income_tax",
  "income_tax_mode": "year_end",
  "annual_gross_krw": 60000000,
  "prepaid_tax_krw": 3000000
}
```

### Example input — car tax

```json
{
  "task": "car_tax",
  "displacement_cc": 1598,
  "first_registered_year": 2020
}
```

## Output

Every row has a `kind` field (`deadline`, `benefit_match`, `deadline_digest`, `net_salary`, `income_tax`, `car_tax`) so you can filter rows in one table. The **Overview**, **Deadlines & benefits**, **Salary & tax results** and **Deadline digest** views in the Output tab show the relevant columns for each task.

### Example row — deadline

```json
{
  "kind": "deadline",
  "as_of": "2026-12-19",
  "title": "운해장학재단 2027년 제2기 학술연구지원사업",
  "organizer": "운해장학재단",
  "category": "research",
  "deadline": "2026-12-28",
  "days_left": 9,
  "amount": "과제당 1억 원(제세공과금 8.8% 공제 후, 선정 시 50%·완료 시 50%)",
  "eligibility": "국내 대학원에 재학 중인 대학원생(전공 제한 없음)",
  "url": "http://woonhaefoundation.org/…",
  "verified_at": "2026-12-16"
}
```

### Example row — net salary (monthly gross 4,000,000 KRW, meal allowance 200,000 KRW, 1 dependent)

```json
{
  "kind": "net_salary",
  "label": "Sample",
  "basis_year": 2026,
  "monthly_gross_krw": 4000000,
  "dependents": 1,
  "tax_free_meal_krw": 200000,
  "taxable_monthly_krw": 3800000,
  "pension_krw": 180500,
  "health_krw": 136610,
  "long_term_care_krw": 17950,
  "employment_krw": 34200,
  "insurance_total_krw": 369260,
  "income_tax_monthly_krw": 188990,
  "local_tax_monthly_krw": 18890,
  "total_deduction_monthly_krw": 577140,
  "net_monthly_krw": 3422860,
  "net_annual_krw": 41074320,
  "note": "간이세액표가 아닌 연 환산 모의계산. 실제 원천징수와 다를 수 있음."
}
```

### Example row — income tax (year-end settlement, annual gross 60,000,000 KRW)

```json
{
  "kind": "income_tax",
  "basis_year": 2026,
  "mode": "year_end",
  "annual_gross_krw": 60000000,
  "dependents": 1,
  "tax_base_krw": 40329680,
  "calculated_tax_krw": 4789452,
  "wage_tax_credit_krw": 660000,
  "determined_tax_krw": 4129452,
  "local_tax_krw": 412945,
  "total_tax_krw": 4542397,
  "prepaid_tax_krw": null,
  "balance_krw": null,
  "balance_meaning": "기납부세액(prepaid_tax_krw) 미입력이라 추가납부/환급 잔액을 계산할 수 없습니다. prepaid_tax_krw를 넣으면 balance_krw가 계산됩니다.",
  "warnings": ["prepaid_tax_krw 미입력: balance_krw는 null입니다 (기납부 0원으로 간주하지 않음). total_tax_krw는 결정세액 총액입니다."],
  "note": "카드·의료비·연금저축 등 특별공제 미반영 간이 추정. 실제 연말정산과 다름."
}
```

### Example row — car tax (1598 cc, first registered 2020)

```json
{
  "kind": "car_tax",
  "basis_year": 2026,
  "vehicle_type": "ice",
  "displacement_cc": 1598,
  "first_registered_year": 2020,
  "vehicle_age_years": 7,
  "rate_per_cc_krw": 140,
  "age_discount_rate": 0.25,
  "base_tax_krw": 167790,
  "local_education_tax_krw": 50337,
  "annual_total_krw": 218127,
  "installment_each_krw": 109064,
  "january_prepay_krw": 208147,
  "january_prepay_discount_krw": 9980,
  "note": "비영업용 승용 기준. 1기분 6월·2기분 12월, 1월 연납 공제 약 4.58%. 실제 고지서는 위택스 확인.",
  "source_page": "https://tlschs10038.github.io/calc/car-tax.html"
}
```

## Use cases

- **HR & payroll teams** — run a salary batch and export net pay for every Korean employee or contractor in one CSV.
- **Relocation & immigration consultants** — compare take-home pay offers in Korea and explain deductions to clients.
- **Researchers, students and founders** — find Korean grants, scholarships and contests still open, matched to a profile.
- **AI agents & automations** — call the Actor from Apify MCP, Make, Zapier or n8n to answer Korea-specific questions with structured JSON.
- **Anyone filing or checking Korean taxes** — estimate year-end settlement or comprehensive income tax and the balance still due.

## Pricing — Free

This Actor is **free to use**. There is no per-run, per-result or per-event Actor charge:

- **Result rows** written to the dataset — free, however many rows a run saves.
- **Run start** — free. Standard Apify platform usage for your own runs may still apply.

Examples:

| Run | Rows | Actor cost |
| --- | --- | --- |
| One net salary or income tax calculation | 1 | Free |
| Car tax calculation | 1 | Free |
| Deadline search, 10 items | 10 | Free |
| Deadline search, 20 items (default) | 20 | Free |
| Deadline digest | 1 | Free |
| Salary batch, 100 rows | 100 | Free |

No matches means no result rows — and still no Actor charge. Because this Actor is free, any Apify plan usage you spend on it only needs to cover your standard platform usage for running it.

## FAQ

**Is this scraping Korean government websites?**
No. The Actor does not scrape any third-party site. It serves a curated, source-linked dataset and deterministic calculators from our own Korea Tools service.

**How accurate are the calculators?**
They follow 2026 Korean rates: national pension 4.75%, health insurance 3.595%, long-term care, employment insurance 0.9%, progressive income tax, local income tax 10%, car tax brackets and age reductions. They are general estimates; the year-end settlement does not include card, medical or pension-savings deductions, and net salary is an annualized simulation rather than the official withholding table. Verify amounts against NTS (홈택스), the National Pension Service and your local government (위택스) before acting.

**Why is `days_left` null or `deadline` null?**
Those are rolling items without a deadline. Set `within_days` to exclude them, or `include_rolling: false` when browsing.

**Why is `balance_krw` null for income tax?**
Because `prepaid_tax_krw` was not supplied. The Actor never assumes zero prepaid tax; add `prepaid_tax_krw` to get the balance due or refund.

**Can I get results by API or on a schedule?**
Yes. Use the Apify API or integrations, or schedule the Actor with a saved input (for example a weekly `deadline_digest` or a monthly salary batch). Every row is plain JSON.

**Deadlines change — how fresh is the data?**
Each deadline row carries `verified_at` and each run reports `as_of`; always confirm on the linked source (`url`) before applying.

## Data source & disclaimer

Data and calculations: [Korea Tools](https://github.com/tlschs10038/korea-tools) (MCP server at `https://korea-tools.tlschs10038.workers.dev/mcp`). This Actor provides general informational estimates only and is **not legal, tax, or financial advice**. Verify amounts, eligibility and deadlines against official Korean sources before acting.

## Changelog

- **0.1** — First release: deadlines, deadline digest, benefit match, net salary (single & batch), income tax, car tax.
