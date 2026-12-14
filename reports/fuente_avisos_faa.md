**Yes.** The FAA ATCSCC Advisories Database serves historical US Ground Delay Program (GDP) and Ground Stop (GS) advisories across **2022-01 to 2026-05** as HTML pages (no bulk CSV/JSON download), despite the outdated footer on `/adv/advADB` claiming a 15-day window.

### Endpoints & Query Parameters
- **Daily index (`GET`):** `https://www.fly.faa.gov/adv/adv_list`
  - Parameters: `whichAdvisories=ATCSCC`, `advisoryCategory=NotAll` (or `All`), `date=YYYY-MM-DD`, `gStop=true`, `gDelay=true`, `airflow=false`, `ctop=false`, `route=false`, `other=false` (omitting `=false` flags leaves those categories enabled).
- **Single advisory (`GET`):** `https://www.fly.faa.gov/adv/adv_otherdis?adv_date=MMDDYYYY&advn=NNN`
  - **Quirk:** `advn` must be 3-digit zero-padded (`095`). Links in `adv_list` omit leading zeros (`advn=95`), returning `NO Advisory.`.

### Concrete Verified URL (2023-07-15) & Exact GDP Text
- **List:** `https://www.fly.faa.gov/adv/adv_list?whichAdvisories=ATCSCC&advisoryCategory=NotAll&date=2023-07-15&gStop=true&gDelay=true&airflow=false&ctop=false&route=false&other=false`
- **GDP advisory:** `https://www.fly.faa.gov/adv/adv_otherdis?adv_date=07152023&advn=095`

```text
ATCSCC ADVZY 095 JFK/ZNY 07/15/2023 CDM GROUND DELAY PROGRAM
MESSAGE:
CTL ELEMENT: JFK
ELEMENT TYPE: APT
ADL TIME: 1656Z
DELAY ASSIGNMENT MODE: UDP
ARRIVALS ESTIMATED FOR: 15/2000Z - 16/0259Z
CUMULATIVE PROGRAM PERIOD: 15/2000Z - 16/0259Z
PROGRAM RATE: 36/36/36/36/42/42/42
FLT INCL: ALL CONTIGUOUS US DEP
DEP SCOPE: (ALL+CZY_AP) ZLA ZAU ZLC ZTL ZDC ZNY ZHU ZJX ZFW ZOB ZDV
 ZOA ZSE ZBW ZMA ZKC ZME ZID ZAB ZMP 
CANADIAN DEP ARPTS INCLUDED: CYHZ CYOW CYUL CYYZ CYTZ CYQB
DELAY ASSIGNMENT TABLE APPLIES TO: ZNY
MAXIMUM DELAY: 195
AVERAGE DELAY: 117
IMPACTING CONDITION: STAFFING / STAFFING
COMMENTS: ARR 13L/22L DEP 13R. MED POP-UPS. TIME +45.
EFFECTIVE TIME: 151701-160359
SIGNATURE: 23/07/15 17:03
```

### Timestamps, Limits & Alternatives
- **Timestamps:** Issuance time is recorded as `SEND TIME` (list) and `SIGNATURE` (advisory), plus `ADL TIME`. Start/end times appear in `CUMULATIVE PROGRAM PERIOD` / `GROUND STOP PERIOD` and `EFFECTIVE TIME`; early terminations appear in separate `CNX` advisories.
- **Rate limits / ToU:** No rate-limit HTTP headers observed; `/robots.txt` redirects to `nasstatus.faa.gov`; footer links to `https://www.faa.gov/web_policies/` with no published scraping quota.
- **Other FAA sources:** `https://www.aspm.faa.gov/` exposes public aggregate ASPM/OPSNET modules, while non-public and detailed NTML/flight-level reports require a MyAccess login.

### Verified by Fetching vs. Inferred
- **Verified:** Live HTTP 200 fetches of `advADB`, `advAdvisoryForm` (`min="1980-01-01"`), `robots.txt`, `faa.gov/web_policies/`, `aspm.faa.gov`, daily lists for `2022-01-01`, `2022-01-15`, `2023-07-15`, `2026-05-15`, and `2026-05-31`, plus individual advisories (`01012022`/`104` DFW GDP, `07152023`/`095` JFK GDP, `07152023`/`130` CLT GDP, `07152023`/`165` ORD GS, and `07152023`/`95` failing).
- **Inferred:** Day-by-day completeness for unqueried intermediate dates in 2022-01–2026-05, and that `SIGNATURE`/`SEND TIME` are UTC (consistent with `ADL TIME: 1656Z` and `EFFECTIVE TIME: 151701`).
