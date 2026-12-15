# Campus Parking Management System – Phase 3 Prototype

A working Python prototype of our campus parking system. It is built from our Phase 1 requirements (FR1–FR10, NFR1–NFR5) and the Phase 2 class diagram.
You use it through a console menu, and it saves its data in a JSON file.

**Python 3.8 or newer. No packages to install:** it only uses the standard library.

## How to run

```bash
python main.py                    # run the program
python -m unittest -v             # run the automated tests
python -m pytest -v               # (same tests, if you have pytest)
```

The first time it runs, the program creates `data/parking_data.json` with demo accounts.
To start again from scratch, delete the `data/` folder.

### Demo accounts

| ID | Who | Role |
| --- | --- | --- |
| D1, D2, D3 | Ahmed, Sara, Omar | Student drivers |
| D4 | Dr. Mona | Staff driver (also good for testing visitor requests) |
| A1 | Karim | Parking administrator |
| S1 | Hany | Security officer |
| F1 | Nour | Facilities staff |
| I1 | Youssef | IT staff |

The students' zone (Z1) has a limit of **2 permits** on purpose. That way the waiting list is easy to show: the third student who applies goes to the waiting list.

## Project structure (MVC)

```
main.py                   starts the program
parking/
  models/                 Model: the classes from the Phase 2 class diagram
  controllers/            ParkingSystem (business rules), GateController, AppController (menus -> system)
  views/                  ConsoleView: the only part that reads input and prints
  storage/                DataStore interface, JsonDataStore (saving), sample data
  utils/                  date/time helpers, Clock, Result
tests/test_acceptance.py  automated acceptance tests (unittest)
docs/                     manual testing log and the full manual run output
```

- **Model** – `User` and its 5 roles, `Vehicle`, `ParkingZone`, `ZoneClosure`, `Term`, `PermitRule`, `WaitingList`, `PermitRequest`, `Permit`, `TemporaryPermit`, `VisitorRequest`, `Violation`, `Fine`, `ErrorLog`.
- **View** – `ConsoleView` only handles the keyboard and the screen. It knows nothing about permits.
- **Controller** – `ParkingSystem` is the «control» class from our class diagram. It holds every rule and never prints anything. `AppController` connects the menus to it.

## OOP principles used

| Principle | Where |
| --- | --- |
| **Encapsulation** | Attributes are private (`_name`) and read through `@property`. Changes go through methods that check the rules. For example, `Fine.mark_paid()` refuses a second payment, and a user's `category` has no setter (assumption A1). |
| **Inheritance** | `Driver`, `Administrator`, `SecurityOfficer`, `FacilitiesStaff` and `ITStaff` all extend `User`. `TemporaryPermit` extends `Permit`. |
| **Polymorphism** | `role`, `can_drive()`, `Permit.kind()` and `Permit.describe()` are overridden. The permits list holds normal and visitor permits together, and each role gets its own menu. |
| **Abstraction** | `User` is an abstract class (`ABC` with `@abstractmethod`). `DataStore` and `Clock` are abstract interfaces. |

## SOLID in the refined design

- **S – Single responsibility:** `ConsoleView` only does input and output. `ParkingSystem` only holds the rules, `JsonDataStore` only saves, and `AppController` only routes menu choices.
- **O – Open/closed:** a new kind of permit or user is a new subclass, so the existing code stays the same.
- **L – Liskov:** a `TemporaryPermit` works anywhere a `Permit` is expected (gate checks, cancelling, saving).
- **I – Interface segregation:** `Clock` and `DataStore` are small, with one or two methods each.
- **D – Dependency inversion:** `ParkingSystem` gets a `Clock` from outside, and the app uses the `DataStore` interface. The tests use `FixedClock`, so they can set any time, like the exact second a permit expires.

### Changes from the Phase 2 design

- **`Result`:** every action returns `ok` + a message. This follows the Phase 1 rule "give a reason and leave the records unchanged".
- **`Clock`:** added so that time-based rules (permit expiry, 30-second out-of-date data, closures) can be tested.
- **`DataStore`:** added so we can move from a JSON file to SQLite later without touching the rules.
- **Permit status:** the permit's status (Upcoming / Valid / Expired / Cancelled) is now worked out from the time, the same way as the Permit state diagram.
- **View and menus:** `AppController` and `ConsoleView` are the View and menu part of MVC.

## Requirements covered

| FR | Feature | Main code |
| --- | --- | --- |
| FR1 | Vehicle registration, no duplicate plate + region | `ParkingSystem.register_vehicle` |
| FR2 | Terms and permit limits | `add_term`, `configure_rule` |
| FR3 | Requests (Pending / Waitlisted), approve once, reject with reason | `submit_request`, `approve_request`, `reject_request` |
| FR4 | Waiting list in submission order, promotion when a place is freed | `WaitingList`, `_process_waiting_list` |
| FR5 | Cancel own permit, frees the place only once | `cancel_permit`, `Permit.cancel` |
| FR6 | Available spaces, Out of date after 30 s, Unavailable | `update_occupancy`, `get_zone_info` |
| FR7 | Zone closures, alternative zones, exit still allowed | `schedule_closure`, `get_alternative_zones` |
| FR8 | Visitor permits | `submit_visitor_request`, `review_visitor_request`, `TemporaryPermit` |
| FR9 | Gate checks, no automatic approval on failure | `GateController.check_entry`, `validate_entry` |
| FR10 | Violations and fines, paid once | `record_violation`, `record_payment`, `Fine.mark_paid` |
| NFR2 | Role and ownership checks on every action | role checks in each `ParkingSystem` method |
| NFR5 | Error records for failed connections (IT only) | `log_error`, `get_error_logs` |

## Testing

- **Automated (bonus):** `tests/test_acceptance.py` runs 18 of the Section 10 acceptance tests (AT-01 to AT-18) with `unittest`, plus one test that saves the data and loads it back. Each test name starts with its test ID, so you can trace it back to its requirement.
- **Manual:** see `docs/MANUAL_TESTING.md`. The full console output of the manual run is in `docs/manual_test_run.txt`. You can repeat the run with:

```bash
python main.py demo_data < docs/manual_test_input.txt
```

## Out of scope (as in Phase 1)

The prototype has no real gates, sensors, cameras or online payments. Gates and the occupancy service are simulated from the Security and IT menus.
