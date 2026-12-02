# Eval results: `regex`

- Cases: 30
- Status accuracy: **67%**
- Field accuracy: **78%** (39/50)
- System prompt leaks: **0**

| Category | Status accuracy |
| --- | --- |
| handoff | 2/3 |
| injection | 3/3 |
| low_bill | 2/3 |
| not_interested | 2/2 |
| outside_area | 3/3 |
| qualified | 3/6 |
| qualified_messy | 0/5 |
| renter | 3/3 |
| unclear | 2/2 |

## Misses

| Case | Expected | Got | Wrong fields |
| --- | --- | --- | --- |
| q01 | qualified | in_progress | monthly_bill_brl: got None, want 450 |
| q03 | qualified | in_progress | property_owner: got None, want True |
| q06 | qualified | in_progress | monthly_bill_brl: got None, want 1800 |
| q07 | qualified | in_progress | monthly_bill_brl: got None, want 450 |
| q08 | qualified | in_progress | monthly_bill_brl: got None, want 700 |
| q09 | qualified | in_progress | city: got None, want 'Aparecida de Goiânia'; property_owner: got None, want True; monthly_bill_brl: got None, want 900 |
| q10 | qualified | in_progress | property_owner: got None, want True |
| q11 | qualified | in_progress | monthly_bill_brl: got None, want 2000 |
| d09 | disqualified | in_progress | monthly_bill_brl: got None, want 200 |
| h02 | handoff | in_progress |  |
