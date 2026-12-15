"""Connects the View (menus) with the ParkingSystem (rules).

It reads a choice, calls the system, shows the result, then saves.
"""
from parking.controllers.gate_controller import GateController
from parking.models.enums import RequestStatus, UserCategory
from parking.utils.result import Result


class AppController:
    def __init__(self, system, store, view):
        self._system = system
        self._store = store
        self._view = view
        # one gate per zone
        self._gates = {z.id: GateController(f"G-{z.id}", z.id, system) for z in system.data.zones}

    def _save(self):
        self._store.save(self._system.data)

    # =================================================================
    # Start screen
    # =================================================================
    def run(self):
        v = self._view
        v.title("Campus Parking Management System")
        v.line("Demo accounts: D1-D3 students, D4 staff driver, A1 admin, S1 security,")
        v.line("               F1 facilities, I1 IT staff")

        menus = {
            "Driver": self._driver_menu,
            "Administrator": self._admin_menu,
            "SecurityOfficer": self._security_menu,
            "FacilitiesStaff": self._facilities_menu,
            "ITStaff": self._it_menu,
        }
        while True:
            v.line()
            user_id = v.ask_text("Sign in with your user ID (or 0 to exit)")
            if v.input_ended or user_id == "0":
                break
            user = self._system.sign_in(user_id.strip())
            if user is None:
                v.result(Result.fail("No account with this ID"))
                continue
            v.line(f"Welcome, {user.name} ({user.role}, {user.category.value})")
            menus[user.role](user)  # polymorphism: each role gets its own menu

        self._save()
        v.line("Data saved. Goodbye!")

    def _menu_loop(self, heading, options, user):
        """Shows a menu again and again until the user picks 0."""
        while not self._view.input_ended:
            self._view.menu(heading, [label for label, _ in options])
            choice = self._view.ask_number("Choose")
            if choice == 0:
                return
            if 1 <= choice <= len(options):
                options[choice - 1][1](user)
            else:
                self._view.line("  Not an option.")
            self._save()

    # =================================================================
    # Menus for each role
    # =================================================================
    def _driver_menu(self, user):
        self._menu_loop("Driver menu", [
            ("Register a vehicle", self._register_vehicle),
            ("Apply for a permit", self._apply_for_permit),
            ("My requests (status / queue position)", self._show_my_requests),
            ("My permits (cancel)", self._show_my_permits),
            ("Parking information", lambda u: self._show_zones(u.category)),
            ("Request a visitor permit (host)", self._host_visitor),
            ("My visitor requests", self._show_my_visitor_requests),
            ("My fines", self._show_my_fines),
        ], user)

    def _admin_menu(self, user):
        self._menu_loop("Administrator menu", [
            ("Review pending permit requests", self._review_requests),
            ("Permit settings (terms and limits)", self._permit_settings),
            ("Review visitor requests", self._review_visitors),
            ("Fines and payments", self._fines),
            ("Parking information", lambda u: self._show_zones(UserCategory.STAFF)),
        ], user)

    def _security_menu(self, user):
        self._menu_loop("Security menu", [
            ("Record a violation", self._record_violation),
            ("Gate entry check", lambda u: self._gate_check()),
            ("Parking information", lambda u: self._show_zones(UserCategory.STAFF)),
        ], user)

    def _facilities_menu(self, user):
        self._menu_loop("Facilities menu", [
            ("Schedule a zone closure", self._schedule_closure),
            ("Parking information", lambda u: self._show_zones(UserCategory.STAFF)),
        ], user)

    def _it_menu(self, user):
        self._menu_loop("IT staff menu", [
            ("View error records", self._show_error_logs),
            ("Send an occupancy count (simulate occupancy service)", lambda u: self._send_occupancy()),
        ], user)

    # =================================================================
    # Driver screens
    # =================================================================
    def _register_vehicle(self, user):
        v = self._view
        v.title("Register a vehicle")
        plate = v.ask_text("Plate number")
        region = v.ask_text("Issuing country / region")
        vehicle_type = v.ask_text("Vehicle type (car, motorbike...)")
        v.result(self._system.register_vehicle(user.id, plate, region, vehicle_type))

    def _apply_for_permit(self, user):
        v = self._view
        v.title("Apply for a permit")
        vehicles = self._system.get_vehicles_of(user.id)
        if not vehicles:
            v.line("  Register a vehicle first.")
            return
        v.line("Your vehicles:")
        for car in vehicles:
            v.line(f"  #{car.id}  {car.plate} ({car.region})")
        v.line(f"Zones allowed for {user.category.value}:")
        for z in self._system.data.zones:
            if z.allows_category(user.category):
                v.line(f"  {z.id}  {z.name}")
        v.line("Terms:")
        for t in self._system.data.terms:
            v.line(f"  {t.id}  {t.name}")

        vehicle_id = v.ask_number("Vehicle #")
        zone_id = v.ask_text("Zone ID")
        term_id = v.ask_text("Term ID")
        v.result(self._system.submit_request(user.id, vehicle_id, zone_id, term_id))

    def _show_my_requests(self, user):
        v = self._view
        v.title("My permit requests")
        requests = self._system.get_requests_of(user.id)
        if not requests:
            v.line("  No requests yet.")
        for r in requests:
            extra = ""
            if r.status == RequestStatus.WAITLISTED:
                # only the position number, never other people's names or plates
                extra = f"  position {self._system.get_waiting_position(r.id)}"
            elif r.status == RequestStatus.REJECTED:
                extra = f"  reason: {r.rejection_reason}"
            elif r.status == RequestStatus.APPROVED:
                extra = f"  permit #{r.permit_id}"
            v.line(f"  Request #{r.id}  zone {r.zone_id}  {r.status.value}{extra}")

    def _show_my_permits(self, user):
        v = self._view
        v.title("My permits")
        permits = self._system.get_permits_of(user.id)
        if not permits:
            v.line("  No permits yet.")
            return
        for p in permits:
            v.line(f"  {p.describe()}  [{p.get_state(self._system.now()).value}]")
        if not v.ask_yes_no("Do you want to cancel one of them?"):
            return
        permit_id = v.ask_number("Permit #")
        sure = v.ask_yes_no("Are you sure? This can't be undone")
        v.result(self._system.cancel_permit(user.id, permit_id, sure))

    def _show_my_fines(self, user):
        v = self._view
        v.title("My fines")
        fines = self._system.get_fines_of(user.id)
        if not fines:
            v.line("  No fines. Good driving!")
        for f in fines:
            v.line(f"  Fine #{f.id}  {f.amount:g} EGP  {f.status.value}")

    # =================================================================
    # Shared screens
    # =================================================================
    def _show_zones(self, category):
        v = self._view
        v.title(f"Parking information  (now: {self._system.now()})")
        for z in self._system.data.zones:
            info = self._system.get_zone_info(z.id)
            v.line(f"  {z.id}  {info.text}")
            if info.status == "Closed":
                v.line("      Other open zones for you:")
                for alt in self._system.get_alternative_zones(category, z.id):
                    v.line(f"        - {alt.id} {alt.name}")
                v.line("      (you still need a valid permit for the zone you enter)")

    def _host_visitor(self, user):
        v = self._view
        v.title("Request a visitor permit")
        name = v.ask_text("Visitor name")
        plate = v.ask_text("Visitor plate")
        region = v.ask_text("Plate country / region")
        zone_id = v.ask_text("Zone ID")
        start = v.ask_text("Visit start (YYYY-MM-DD HH:MM)")
        end = v.ask_text("Visit end   (YYYY-MM-DD HH:MM)")
        v.result(self._system.submit_visitor_request(user.id, name, plate, region, zone_id, start, end))

    def _show_my_visitor_requests(self, user):
        v = self._view
        v.title("My visitor requests")
        requests = self._system.get_visitor_requests(user.id)
        if not requests:
            v.line("  None.")
            return
        for vr in requests:
            v.line(f"  #{vr.id}  {vr.visitor_name}  zone {vr.zone_id}  {vr.status.value}")
        request_id = v.ask_number("Request # to get the permit details (0 to skip)")
        if request_id != 0:
            v.result(self._system.retrieve_visitor_permit(user.id, request_id))

    # =================================================================
    # Administrator screens
    # =================================================================
    def _review_requests(self, user):
        v = self._view
        v.title("Pending permit requests")
        pending = self._system.get_pending_requests()
        if not pending:
            v.line("  Nothing to review.")
            return
        for r in pending:
            v.line(f"  #{r.id}  driver {r.driver_id}  zone {r.zone_id}  -> {self._system.check_eligibility(r.id)}")
        request_id = v.ask_number("Request # to decide (0 to skip)")
        if request_id == 0:
            return
        if v.ask_yes_no("Approve?"):
            v.result(self._system.approve_request(user.id, request_id))
        else:
            reason = v.ask_text("Reason for rejection")
            v.result(self._system.reject_request(user.id, request_id, reason))

    def _permit_settings(self, user):
        v = self._view
        v.title("Permit settings")
        for t in self._system.data.terms:
            v.line(f"  Term {t.id} {t.name}  {t.start} to {t.end}")
        for r in self._system.data.rules:
            v.line(f"  Zone {r.zone_id} / {r.category.value} / {r.term_id}  limit {r.limit}"
                   f"  waiting {len(r.waiting_list.ids)}")
        v.line("  1) Add a term   2) Set a permit limit")
        choice = v.ask_number("Choose")
        if choice == 1:
            term_id = v.ask_text("Term ID")
            name = v.ask_text("Name")
            start = v.ask_text("Start (YYYY-MM-DD HH:MM)")
            end = v.ask_text("End   (YYYY-MM-DD HH:MM)")
            v.result(self._system.add_term(user.id, term_id, name, start, end))
        elif choice == 2:
            zone_id = v.ask_text("Zone ID")
            category_text = v.ask_text("Category (Student / Staff)").strip().capitalize()
            term_id = v.ask_text("Term ID")
            limit = v.ask_number("Limit")
            try:
                category = UserCategory(category_text)
            except ValueError:
                v.result(Result.fail("Unknown category"))
                return
            v.result(self._system.configure_rule(user.id, zone_id, category, term_id, limit))

    def _review_visitors(self, user):
        v = self._view
        v.title("Visitor requests")
        pending = [vr for vr in self._system.get_visitor_requests() if vr.status == RequestStatus.PENDING]
        if not pending:
            v.line("  Nothing to review.")
            return
        for vr in pending:
            v.line(f"  #{vr.id}  {vr.visitor_name}  {vr.plate}  zone {vr.zone_id}  "
                   f"{vr.visit_start} to {vr.visit_end}  host {vr.host_id}")
        request_id = v.ask_number("Request # (0 to skip)")
        if request_id == 0:
            return
        approve = v.ask_yes_no("Approve?")
        reason = "" if approve else v.ask_text("Reason for rejection")
        v.result(self._system.review_visitor_request(user.id, request_id, approve, reason))

    def _fines(self, user):
        v = self._view
        v.title("Fines")
        fines = self._system.get_all_fines(user.id)
        if not fines:
            v.line("  No fines recorded.")
            return
        for f in fines:
            ref = f"  ref {f.payment_ref}" if f.payment_ref else ""
            v.line(f"  Fine #{f.id}  {f.amount:g} EGP  {f.status.value}{ref}")
        fine_id = v.ask_number("Fine # to mark as Paid (0 to skip)")
        if fine_id == 0:
            return
        ref = v.ask_text("External payment reference")
        v.result(self._system.record_payment(user.id, fine_id, ref))

    # =================================================================
    # Security, facilities and IT screens
    # =================================================================
    def _record_violation(self, user):
        v = self._view
        v.title("Record a violation")
        for code, amount in self._system.data.fine_amounts.items():
            v.line(f"  {code} = {amount:g} EGP")
        plate = v.ask_text("Plate")
        region = v.ask_text("Region")
        rule_code = v.ask_text("Rule code")
        location = v.ask_text("Location")
        time = v.ask_text("Incident time (YYYY-MM-DD HH:MM)")
        evidence = v.ask_text("Evidence reference (photo no.)")
        v.result(self._system.record_violation(user.id, plate, region, rule_code, location, time, evidence))

    def _gate_check(self):
        v = self._view
        v.title("Gate entry check")
        zone_id = v.ask_text("Gate of which zone (Z1 / Z2 / Z3)").strip()
        gate = self._gates.get(zone_id)
        if gate is None:
            v.line("  No gate for that zone.")
            return
        permit_id = v.ask_number("Permit #")
        plate = v.ask_text("Plate")
        region = v.ask_text("Region")
        online = not v.ask_yes_no("Simulate a connection failure?")
        gate.set_online(online)
        v.result(gate.check_entry(permit_id, plate, region))
        gate.set_online(True)

    def _schedule_closure(self, user):
        v = self._view
        v.title("Schedule a zone closure")
        zone_id = v.ask_text("Zone ID")
        reason = v.ask_text("Reason")
        start = v.ask_text("Start (YYYY-MM-DD HH:MM)")
        end = v.ask_text("End   (YYYY-MM-DD HH:MM)")
        v.result(self._system.schedule_closure(user.id, zone_id, reason, start, end))

    def _show_error_logs(self, user):
        v = self._view
        v.title("Error records")
        logs = self._system.get_error_logs(user.id)
        if not logs:
            v.line("  No errors recorded.")
        for e in logs:
            v.line(f"  {e.time}  {e.service_name}  {e.message}")

    def _send_occupancy(self):
        v = self._view
        v.title("Occupancy service (simulation)")
        zone_id = v.ask_text("Zone ID")
        count = v.ask_number("Occupied spaces")
        v.result(self._system.update_occupancy(zone_id, count, self._system.now()))
