# Task-Level Comparison — All 20 Matched Runs (`BM25` vs `GraphLox v3.3.0-rc1`)

| Split | Task ID | Arm | Live `FRec` | `CtxTok` (`/3700`) | `Att` | Valid | Applied | `MF` Comp | ExTest | Verdict | F2P | Regs | Cost (USD) | Wall (s) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|---:|---:|---:|
| DEV | `django__django-16256` | `bm25` | 0.50 | 1,860 | 3 | YES | YES | NO | FAIL | `UNRESOLVED` | `False` (`6/9`) | 0 | \$0.1601 | 87.5 |
| DEV | `django__django-16256` | `graphlox_v33` | **1.00** | 2,443 | 3 | YES | YES | **YES** | FAIL | **`RESOLVED`** | **`True` (`9/9`)** | 0 | **\$0.1452** | 90.0 |
| DEV | `matplotlib__matplotlib-24870` | `bm25` | 0.50 | 283 | 3 | **NO** | **NO** | NO | — | `UNRESOLVED` | `None` | 0 | \$0.1013 | 60.9 |
| DEV | `matplotlib__matplotlib-24870` | `graphlox_v33` | **1.00** | 3,323 | **1** | YES | YES | **YES** | **PASS** | **`RESOLVED`** | **`True`** | 0 | **\$0.0720** | **47.5** |
| DEV | `pydata__xarray-3993` | `bm25` | 1.00 | 2,466 | 3 | YES | YES | NO | FAIL | `RESOLVED` | `True` (`2/2`) | 0 | **\$0.0941** | **176.7** |
| DEV | `pydata__xarray-3993` | `graphlox_v33` | 1.00 | 3,183 | 3 | YES | YES | **YES** | FAIL | `RESOLVED` | `True` (`2/2`) | 0 | \$0.1234 | 258.5 |
| DEV | `pytest-dev__pytest-8399` | `bm25` | 1.00 | 3,438 | 1 | YES | YES | YES | PASS | `RESOLVED` | `True` | 0 | **\$0.0545** | **24.4** |
| DEV | `pytest-dev__pytest-8399` | `graphlox_v33` | 1.00 | 3,584 | 1 | YES | YES | YES | PASS | `RESOLVED` | `True` | 0 | \$0.0565 | 25.2 |
| DEV | `scikit-learn__scikit-learn-10297` | `bm25` | 1.00 | 2,408 | 1 | YES | YES | N/A | PASS | `RESOLVED` | `True` | 0 | **\$0.0569** | 28.8 |
| DEV | `scikit-learn__scikit-learn-10297` | `graphlox_v33` | 1.00 | 3,241 | 1 | YES | YES | N/A | PASS | `RESOLVED` | `True` | 0 | \$0.0580 | **26.1** |
| VAL | `astropy__astropy-8707` | `bm25` | 1.00 | 3,305 | 3 | YES | YES | YES | FAIL | `RESOLVED` | `True` (`1/1`) | 0 | \$0.1222 | 77.7 |
| VAL | `astropy__astropy-8707` | `graphlox_v33` | 1.00 | 3,511 | 3 | YES | YES | YES | FAIL | `RESOLVED` | `True` (`1/1`) | 0 | **\$0.1170** | **70.4** |
| VAL | `django__django-13512` | `bm25` | 0.50 | 2,344 | 1 | YES | YES | NO | PASS | `INCONCLUSIVE`* | `False` | 0 | **\$0.0358** | **20.6** |
| VAL | `django__django-13512` | `graphlox_v33` | **1.00** | 1,806 | 1 | YES | YES | **YES** | PASS | **`RESOLVED`** | **`True` (`3/3`)** | 0 | \$0.0419 | 25.2 |
| VAL | `matplotlib__matplotlib-25479` | `bm25` | 0.50 | 1,995 | 3 | YES | YES | NO | FAIL | `UNRESOLVED` | `False` | 1 | **\$0.0935** | **79.2** |
| VAL | `matplotlib__matplotlib-25479` | `graphlox_v33` | 0.50 | 2,666 | 3 | YES | YES | NO | FAIL | `UNRESOLVED` | `False` | 1 | \$0.1138 | 91.3 |
| VAL | `psf__requests-1766` | `bm25` | 1.00 | 3,083 | 3 | YES | YES | N/A | FAIL | `RESOLVED` | `True` | 0 | \$0.0592 | 177.5 |
| VAL | `psf__requests-1766` | `graphlox_v33` | 1.00 | 2,607 | 3 | YES | YES | N/A | FAIL | `RESOLVED` | `True` | 0 | **\$0.0551** | **177.2** |
| VAL | `pydata__xarray-3095` | `bm25` | 0.50 | 3,239 | 1 | YES | YES | NO | PASS | `RESOLVED` | `True` | 0 | \$0.0646 | **35.6** |
| VAL | `pydata__xarray-3095` | `graphlox_v33` | 0.50 | 3,556 | 1 | YES | YES | NO | PASS | `RESOLVED` | `True` | 0 | **\$0.0635** | 36.6 |

*\*On `django__django-13512` (`bm25`), the evaluator conservatively returned `INCONCLUSIVE` due to Django's concatenated subTest line (`BUG-V33-11`); inspection of the preserved raw Docker log confirms a genuine `AssertionError` failure on `test_json_display_for_field` (`Ran 35 tests ... FAILED (failures=1)`).*
