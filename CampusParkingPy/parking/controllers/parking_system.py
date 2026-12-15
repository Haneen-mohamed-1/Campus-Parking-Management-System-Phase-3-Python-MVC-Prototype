"""The «control» class from the class diagram.

It holds the business rules (FR1-FR10). It never prints anything and never reads
the keyboard: that is the View's job. Every action returns a Result.
"""
from parking.models.enums import RequestStatus, UserCategory, PermitState
from parking.models.error_log import ErrorLog
from parking.models.permit import Permit, PermitRequest, TemporaryPermit
from parking.models.permit_rule import PermitRule, Term
from parking.models.vehicle import Vehicle
from parking.models.visitor_request import VisitorRequest
from parking.models.violation import Violation
from parking.models.zone import ZoneClosure
from parking.utils import date_time
from parking.utils.result import Result


def _blank(text):
    return text is None or text.strip() == ""


class ZoneStatusInfo:
    """What the driver sees for one zone (FR6)."""

    def __init__(self, status, text, available=0):
        self.status = status      # "Open", "Out of date", "Unavailable" or "Closed"
        self.text = text          # full line to show the user
        self.available = available


class ParkingSystem:
    def __init__(self, data, clock):
        self._data = data
        self._clock = clock

    @property
    def data(self):
        return self._data

    def now(self):
        return self._clock.now()

    # =================================================================
    # Small lookups
    # =================================================================
    def find_user(self, user_id):
        return next((u for u in self._data.users if u.id == user_id), None)

    def sign_in(self, user_id):
        """The identity service is simulated by the user list."""
        return self.find_user(user_id)

    def _has_role(self, user_id, role):
        user = self.find_user(user_id)
        return user is not None and user.role == role

    def _find_vehicle(self, vehicle_id):
        return next((v for v in self._data.vehicles if v.id == vehicle_id), None)

    def _find_zone(self, zone_id):
        return next((z for z in self._data.zones if z.id == zone_id), None)

    def _find_term(self, term_id):
        return next((t for t in self._data.terms if t.id == term_id), None)

    def _find_request(self, request_id):
        return next((r for r in self._data.requests if r.id == request_id), None)

    def _find_rule(self, zone_id, category, term_id):
        return next((r for r in self._data.rules if r.same_as(zone_id, category, term_id)), None)

    def _rule_for_request(self, request):
        driver = self.find_user(request.driver_id)
        if driver is None:
            return None
        return self._find_rule(request.zone_id, driver.category, request.term_id)

    def find_permit(self, permit_id):
        return next((p for p in self._data.permits if p.id == permit_id), None)

    def _active_closure(self, zone_id, at):
        return next((c for c in self._data.closures if c.zone_id == zone_id and c.is_active(at)), None)

    # =================================================================
    # Counting for the permit limit (FR3, FR4)
    # =================================================================
    def _same_rule(self, request, rule):
        driver = self.find_user(request.driver_id)
        return driver is not None and rule.same_as(request.zone_id, driver.category, request.term_id)

    def _count_approved(self, rule):
        count = 0
        for r in self._data.requests:
            if r.status == RequestStatus.APPROVED and self._same_rule(r, rule):
                permit = self.find_permit(r.permit_id)
                if permit and not permit.is_cancelled():  # a cancelled permit frees its place
                    count += 1
        return count

    def _count_pending(self, rule):
        return sum(1 for r in self._data.requests if r.status == RequestStatus.PENDING and self._same_rule(r, rule))

    def _process_waiting_list(self, rule):
        """FR4: move the oldest waiting requests to Pending, but only as many as
        there are free places after counting approved AND pending requests."""
        free = rule.limit - self._count_approved(rule) - self._count_pending(rule)
        if free <= 0:
            return
        for request_id in rule.waiting_list.promote(free):
            request = self._find_request(request_id)
            if request:
                request.set_status(RequestStatus.PENDING)

    # =================================================================
    # FR1 Vehicle registration
    # =================================================================
    def register_vehicle(self, driver_id, plate, region, vehicle_type):
        user = self.find_user(driver_id)
        if user is None or not user.can_drive():
            return Result.fail("Only a signed-in driver can register a vehicle")
        if _blank(plate) or _blank(region) or _blank(vehicle_type):
            return Result.fail("Plate, region and type are all required")
        if any(v.matches(plate, region) for v in self._data.vehicles):
            return Result.fail("This plate and region are already registered")

        vehicle_id = self._data.new_id("vehicle")
        self._data.vehicles.append(Vehicle(vehicle_id, driver_id, plate, region, vehicle_type))
        return Result.success(f"Vehicle registered with ID {vehicle_id}", vehicle_id)

    def get_vehicles_of(self, driver_id):
        return [v for v in self._data.vehicles if v.owner_id == driver_id]

    # =================================================================
    # FR2 Permit settings
    # =================================================================
    def add_term(self, admin_id, term_id, name, start, end):
        if not self._has_role(admin_id, "Administrator"):
            return Result.fail("Only an administrator can add terms")
        if _blank(term_id) or _blank(name):
            return Result.fail("Term ID and name are required")
        if self._find_term(term_id):
            return Result.fail("A term with this ID already exists")
        if not date_time.is_valid(start) or not date_time.is_valid(end):
            return Result.fail("Dates must look like YYYY-MM-DD HH:MM")
        if not date_time.before(start, end):
            return Result.fail("The end date must be after the start date")
        self._data.terms.append(Term(term_id, name, start, end))
        return Result.success(f"Term {term_id} added")

    def configure_rule(self, admin_id, zone_id, category, term_id, limit):
        if not self._has_role(admin_id, "Administrator"):
            return Result.fail("Only an administrator can change permit settings")
        zone = self._find_zone(zone_id)
        if zone is None:
            return Result.fail("Unknown zone")
        if self._find_term(term_id) is None:
            return Result.fail("Unknown term")
        if not zone.allows_category(category):
            return Result.fail("This category is not allowed in this zone")
        if not isinstance(limit, int) or limit < 0:
            return Result.fail("The limit must be a whole number, zero or more")

        rule = self._find_rule(zone_id, category, term_id)
        if rule is None:
            self._data.rules.append(PermitRule(zone_id, category, term_id, limit))
            return Result.success("Permit rule created")
        approved = self._count_approved(rule)
        if limit < approved:
            return Result.fail(f"The limit can't be below the {approved} permits already approved")

        increased = limit > rule.limit
        rule.set_limit(limit)
        if increased:
            self._process_waiting_list(rule)  # a limit increase lets waiting requests move up
        return Result.success(f"Permit limit set to {limit}")

    # =================================================================
    # FR3 Permit requests
    # =================================================================
    def submit_request(self, driver_id, vehicle_id, zone_id, term_id):
        driver = self.find_user(driver_id)
        if driver is None or not driver.can_drive():
            return Result.fail("Only a signed-in driver can apply for a permit")
        vehicle = self._find_vehicle(vehicle_id)
        if vehicle is None or vehicle.owner_id != driver_id:
            return Result.fail("You can only apply for your own vehicle")
        zone = self._find_zone(zone_id)
        if zone is None:
            return Result.fail("Unknown zone")
        if not zone.allows_category(driver.category):
            return Result.fail(f"Your category ({driver.category.value}) is not allowed in this zone")
        if self._find_term(term_id) is None:
            return Result.fail("This term is not configured")
        rule = self._find_rule(zone_id, driver.category, term_id)
        if rule is None:
            return Result.fail("No permit limit is set for this zone and term yet")

        # no duplicate undecided request, and no second approved permit for the same vehicle and term
        for r in self._data.requests:
            if r.vehicle_id != vehicle_id or r.term_id != term_id:
                continue
            if r.is_undecided():
                return Result.fail("This vehicle already has an undecided request for this term")
            if r.status == RequestStatus.APPROVED:
                permit = self.find_permit(r.permit_id)
                if permit and not permit.is_cancelled():
                    return Result.fail("This vehicle already has an approved permit for this term")

        used = self._count_approved(rule) + self._count_pending(rule)
        request_id = self._data.new_id("request")
        request = PermitRequest(request_id, driver_id, vehicle_id, zone_id, term_id, self._clock.now())
        self._data.requests.append(request)

        if rule.has_room(used) and not rule.waiting_list.has_waiting():
            request.set_status(RequestStatus.PENDING)
            return Result.success(f"Request #{request_id} is Pending review", request_id)

        request.set_status(RequestStatus.WAITLISTED)
        rule.waiting_list.add(request_id)
        position = rule.waiting_list.get_position(request_id)
        return Result.success(f"Limit reached: request #{request_id} is Waitlisted, position {position}", request_id)

    def check_eligibility(self, request_id):
        """Shown to the admin before approving (FR3)."""
        r = self._find_request(request_id)
        if r is None:
            return "Unknown request"
        driver = self.find_user(r.driver_id)
        vehicle = self._find_vehicle(r.vehicle_id)
        zone = self._find_zone(r.zone_id)
        rule = self._find_rule(r.zone_id, driver.category, r.term_id) if driver else None
        if not (driver and vehicle and zone and rule):
            return "NOT eligible: missing driver, vehicle, zone or rule"
        if vehicle.owner_id != driver.id:
            return "NOT eligible: vehicle is not the driver's"
        if not zone.allows_category(driver.category):
            return "NOT eligible: category not allowed in zone"
        return (f"Eligible: {driver.category.value} in {zone.name}, approved "
                f"{self._count_approved(rule)} of limit {rule.limit}")

    def approve_request(self, admin_id, request_id):
        if not self._has_role(admin_id, "Administrator"):
            return Result.fail("Only an administrator can approve requests")
        r = self._find_request(request_id)
        if r is None:
            return Result.fail("Unknown request")

        # repeating the approval must not create another permit
        if r.status == RequestStatus.APPROVED:
            return Result.success(f"Already approved, permit #{r.permit_id}", r.permit_id)
        if r.status != RequestStatus.PENDING:
            return Result.fail("Only a Pending request can be approved")

        # recheck eligibility and the limit right before issuing the permit
        eligibility = self.check_eligibility(request_id)
        if not eligibility.startswith("Eligible"):
            return Result.fail(eligibility)
        rule = self._rule_for_request(r)
        if self._count_approved(rule) >= rule.limit:
            return Result.fail("Permit limit reached, can't approve now")

        vehicle = self._find_vehicle(r.vehicle_id)
        term = self._find_term(r.term_id)
        permit_id = self._data.new_id("permit")
        self._data.permits.append(Permit(permit_id, r.driver_id, r.zone_id, vehicle.plate, vehicle.region,
                                         term.start, term.end))
        r.approve(permit_id)
        return Result.success(f"Request approved, permit #{permit_id} issued", permit_id)

    def reject_request(self, admin_id, request_id, reason):
        if not self._has_role(admin_id, "Administrator"):
            return Result.fail("Only an administrator can reject requests")
        r = self._find_request(request_id)
        if r is None:
            return Result.fail("Unknown request")
        if r.status != RequestStatus.PENDING:
            return Result.fail("Only a Pending request can be rejected")
        if _blank(reason):
            return Result.fail("A rejection needs a reason")

        r.reject(reason)
        rule = self._rule_for_request(r)
        if rule:
            self._process_waiting_list(rule)  # a place is free again
        return Result.success(f"Request #{request_id} rejected")

    def get_waiting_position(self, request_id):
        for rule in self._data.rules:
            position = rule.waiting_list.get_position(request_id)
            if position > 0:
                return position
        return 0

    def get_requests_of(self, driver_id):
        return [r for r in self._data.requests if r.driver_id == driver_id]

    def get_pending_requests(self):
        return [r for r in self._data.requests if r.status == RequestStatus.PENDING]

    # =================================================================
    # FR5 Cancellation
    # =================================================================
    def cancel_permit(self, user_id, permit_id, confirmed):
        permit = self.find_permit(permit_id)
        if permit is None or permit.owner_id != user_id:
            return Result.fail("You can only cancel your own permit")
        if not confirmed:
            return Result.fail("Cancellation not confirmed, nothing changed")
        if not permit.cancel():
            return Result.fail("This permit is already cancelled, nothing changed")

        # find the request behind this permit and let the waiting list move
        for r in self._data.requests:
            if r.permit_id == permit_id and r.status == RequestStatus.APPROVED:
                rule = self._rule_for_request(r)
                if rule:
                    self._process_waiting_list(rule)
                break
        return Result.success(f"Permit #{permit_id} cancelled")

    def get_permits_of(self, user_id):
        return [p for p in self._data.permits if p.owner_id == user_id]

    # =================================================================
    # FR6 Parking information
    # =================================================================
    def update_occupancy(self, zone_id, count, time):
        zone = self._find_zone(zone_id)
        if zone is None:
            return Result.fail("Unknown zone")
        return zone.update_occupancy(count, time)

    def get_zone_info(self, zone_id):
        zone = self._find_zone(zone_id)
        if zone is None:
            return ZoneStatusInfo("Unknown", "Unknown zone")
        now = self._clock.now()
        closure = self._active_closure(zone_id, now)
        if closure:
            return ZoneStatusInfo("Closed", f"{zone.name}: Closed ({closure.reason}), reopens at {closure.end}")
        if not zone.has_data():
            return ZoneStatusInfo("Unavailable", f"{zone.name}: Unavailable")

        available = zone.get_available_spaces()
        line = f"{zone.name}: {available} spaces available (updated {zone.last_updated})"
        if date_time.seconds_between(zone.last_updated, now) > 30:
            return ZoneStatusInfo("Out of date", line + " - Out of date", available)
        return ZoneStatusInfo("Open", line, available)

    # =================================================================
    # FR7 Zone closures
    # =================================================================
    def schedule_closure(self, staff_id, zone_id, reason, start, end):
        if not self._has_role(staff_id, "FacilitiesStaff"):
            return Result.fail("Only facilities staff can schedule closures")
        if self._find_zone(zone_id) is None:
            return Result.fail("Unknown zone")
        if _blank(reason):
            return Result.fail("A closure needs a reason")
        if not date_time.is_valid(start) or not date_time.is_valid(end):
            return Result.fail("Times must look like YYYY-MM-DD HH:MM")
        if not date_time.before(start, end):
            return Result.fail("The end time must be after the start time")

        closure_id = self._data.new_id("closure")
        self._data.closures.append(ZoneClosure(closure_id, zone_id, reason, start, end))
        return Result.success(f"Closure #{closure_id} scheduled", closure_id)

    def get_alternative_zones(self, category, closed_zone_id):
        now = self._clock.now()
        return [z for z in self._data.zones
                if z.id != closed_zone_id and z.allows_category(category) and not self._active_closure(z.id, now)]

    # =================================================================
    # FR8 Visitor access
    # =================================================================
    def submit_visitor_request(self, host_id, visitor_name, plate, region, zone_id, start, end):
        if self.find_user(host_id) is None:
            return Result.fail("Only a signed-in university member can host a visitor")
        if _blank(visitor_name) or _blank(plate) or _blank(region) or _blank(zone_id):
            return Result.fail("Visitor name, plate, region and zone are all required")
        if not date_time.is_valid(start) or not date_time.is_valid(end):
            return Result.fail("Times must look like YYYY-MM-DD HH:MM")
        if not date_time.before(start, end):
            return Result.fail("The visit end must be after the start")
        zone = self._find_zone(zone_id)
        if zone is None:
            return Result.fail("Unknown zone")
        if not zone.allows_category(UserCategory.VISITOR):
            return Result.fail("This zone does not accept visitors")
        for c in self._data.closures:
            if c.zone_id == zone_id and c.overlaps(start, end):
                return Result.fail(f"The visit overlaps a closure ({c.reason}, {c.start} to {c.end})")

        request_id = self._data.new_id("visitor")
        self._data.visitor_requests.append(
            VisitorRequest(request_id, host_id, visitor_name, plate, region, zone_id, start, end))
        return Result.success(f"Visitor request #{request_id} is Pending review", request_id)

    def review_visitor_request(self, admin_id, request_id, approve, reason=""):
        if not self._has_role(admin_id, "Administrator"):
            return Result.fail("Only an administrator can review visitor requests")
        vr = next((x for x in self._data.visitor_requests if x.id == request_id), None)
        if vr is None:
            return Result.fail("Unknown visitor request")

        if approve and vr.status == RequestStatus.APPROVED:  # no duplicate permit
            return Result.success(f"Already approved, permit #{vr.permit_id}", vr.permit_id)
        if vr.status != RequestStatus.PENDING:
            return Result.fail("Only a Pending request can be reviewed")

        if not approve:
            if _blank(reason):
                return Result.fail("A rejection needs a reason")
            vr.reject(reason)
            return Result.success("Visitor request rejected")

        permit_id = self._data.new_id("permit")
        self._data.permits.append(TemporaryPermit(permit_id, vr.host_id, vr.zone_id, vr.plate, vr.region,
                                                  vr.visit_start, vr.visit_end, vr.visitor_name))
        vr.approve(permit_id)
        return Result.success(f"Visitor request approved, temporary permit #{permit_id}", permit_id)

    def retrieve_visitor_permit(self, host_id, request_id):
        vr = next((x for x in self._data.visitor_requests if x.id == request_id), None)
        if vr is None:
            return Result.fail("Unknown visitor request")
        if vr.host_id != host_id:
            return Result.fail("This is not your visitor request")
        if vr.status == RequestStatus.REJECTED:
            return Result.fail("Rejected: " + vr.rejection_reason)
        if vr.status != RequestStatus.APPROVED:
            return Result.fail("Not approved yet")
        permit = self.find_permit(vr.permit_id)
        if not isinstance(permit, TemporaryPermit):
            return Result.fail("Permit not found")
        return Result.success(permit.get_share_details(), permit.id)

    def get_visitor_requests(self, host_id=None):
        return [vr for vr in self._data.visitor_requests if host_id is None or vr.host_id == host_id]

    # =================================================================
    # FR9 Gate checks (called by GateController)
    # =================================================================
    def validate_entry(self, permit_id, plate, region, zone_id):
        now = self._clock.now()
        permit = self.find_permit(permit_id)
        if permit is None:
            return Result.fail("Entry denied: no permit with this ID")
        if permit.is_cancelled():
            return Result.fail("Entry denied: permit is cancelled")
        if not permit.matches_vehicle(plate, region):
            return Result.fail("Entry denied: vehicle does not match the permit")
        if permit.zone_id != zone_id:
            return Result.fail(f"Entry denied: permit is for zone {permit.zone_id}")
        closure = self._active_closure(zone_id, now)
        if closure:
            return Result.fail(f"Entry denied: zone closed ({closure.reason}) until {closure.end}")

        state = permit.get_state(now)
        if state == PermitState.UPCOMING:
            return Result.fail("Entry denied: permit is not valid yet")
        if state == PermitState.EXPIRED:
            return Result.fail("Entry denied: permit expired")
        return Result.success("Entry approved, barrier opens")

    # =================================================================
    # FR10 Violations and fines
    # =================================================================
    def record_violation(self, officer_id, plate, region, rule_code, location, time, evidence_ref):
        if not self._has_role(officer_id, "SecurityOfficer"):
            return Result.fail("Only a security officer can record violations")
        if any(_blank(x) for x in (plate, region, rule_code, location, evidence_ref)):
            return Result.fail("All violation details are required")
        if not date_time.is_valid(time):
            return Result.fail("Incident time must look like YYYY-MM-DD HH:MM")
        if rule_code not in self._data.fine_amounts:
            return Result.fail(f"Unknown rule code {rule_code}")
        vehicle = next((v for v in self._data.vehicles if v.matches(plate, region)), None)
        if vehicle is None:
            return Result.fail("No registered vehicle with this plate and region")

        amount = self._data.fine_amounts[rule_code]
        violation = Violation(self._data.new_id("violation"), vehicle.id, officer_id, rule_code,
                              location, time, evidence_ref)
        self._data.violations.append(violation)
        self._data.fines.append(violation.create_fine(self._data.new_id("fine"), amount))
        return Result.success(f"Violation #{violation.id} recorded, fine of {amount:g} EGP is Unpaid", violation.id)

    def record_payment(self, admin_id, fine_id, ref):
        if not self._has_role(admin_id, "Administrator"):
            return Result.fail("Only an administrator can record payments")
        fine = next((f for f in self._data.fines if f.id == fine_id), None)
        if fine is None:
            return Result.fail("Unknown fine")
        return fine.mark_paid(ref)

    def get_fines_of(self, driver_id):
        """A driver only sees fines linked to their own vehicles (NFR2)."""
        my_vehicle_ids = {v.id for v in self.get_vehicles_of(driver_id)}
        my_violation_ids = {v.id for v in self._data.violations if v.vehicle_id in my_vehicle_ids}
        return [f for f in self._data.fines if f.violation_id in my_violation_ids]

    def get_all_fines(self, admin_id):
        if not self._has_role(admin_id, "Administrator"):
            return []
        return list(self._data.fines)

    # =================================================================
    # NFR5 Error records
    # =================================================================
    def log_error(self, service, message):
        self._data.error_logs.append(ErrorLog(self._data.new_id("error"), service, self._clock.now(), message))

    def get_error_logs(self, user_id):
        if not self._has_role(user_id, "ITStaff"):  # only authorized IT staff
            return []
        return list(self._data.error_logs)
