# Manual Testing Log

**Date:** 15 December 2026 · **Python:** 3.13 · **Data:** fresh `data/` folder with the demo accounts

We ran the program by hand through one full scenario that touches every functional requirement.
The exact keys we typed are in `manual_test_input.txt`, and the full screen output is in `manual_test_run.txt`.

| # | Requirement | Who | What we did | Expected | Result |
| --- | --- | --- | --- | --- | --- |
| M1 | FR1 | D1 | Registered ABC-123 (Egypt), then tried the same plate again | First saved with ID 1, second rejected | Pass |
| M2 | FR3 | D1, D2 | Each applied for zone Z1, term T1 | Both requests Pending | Pass |
| M3 | FR3, FR4 | D3 | Applied for Z1 when the limit (2) was already used | Waitlisted, position 1 | Pass |
| M4 | FR3 | A1 | Reviewed the pending list (eligibility shown), approved requests 1 and 2 | Permits #1 and #2 issued | Pass |
| M5 | FR5, FR4 | D1 | Cancelled permit #1 after confirming | Permit cancelled, D3's request moves to Pending | Pass |
| M6 | FR6 | I1, D2 | Sent occupancy 60 for Z1, then opened parking information | Z1 shows 40 spaces and the update time; zones with no data show Unavailable | Pass |
| M7 | FR7 | F1, D2 | Closed Z3 for resurfacing, then opened parking information | Z3 shows Closed, the reason, the reopening time and other open zones | Pass |
| M8 | FR9 | S1 | Gate check at Z1 with permit #2 and the right car | Entry approved | Pass |
| M9 | FR9, NFR5 | S1, I1 | Same check with "connection failure" turned on, then IT opened the error records | Barrier stays closed, security notified, error saved with service and time | Pass |
| M10 | FR10 | S1 | Recorded rule R02 for ABC-123 | Violation saved, 200 EGP fine Unpaid | Pass |
| M11 | FR10 | A1, D1 | Admin marked fine #1 Paid with ref BANK-7781, then D1 checked his fines | Fine shows Paid | Pass |
| M12 | FR8 | D4, A1 | D4 requested a visitor permit in Z2, admin approved it, D4 opened the details | Temporary permit #3 created; message ready to send to the visitor | Pass |
| M13 | Saving | D3 | Closed the program, opened it again and checked D3's requests | Request #3 still Pending (data loaded from the JSON file) | Pass |

**Found and fixed while testing:** none of the cases above failed. The automated tests caught one boundary we had to think about. Under FR9, entry is allowed *at* the start time and denied *at* the end time, so the expiry check in `Permit.get_state` uses `>=`. We confirmed AT-15 fails if this is changed to `>`.
