"""Automated versions of the acceptance tests from Section 10 (Phase 2).

Each test name starts with the test ID so it can be traced back to its requirement.
Run:  python -m unittest -v     (or: python -m pytest -v)
"""
import shutil
import tempfile
import unittest

from parking.controllers.gate_controller import GateController
from parking.controllers.parking_system import ParkingSystem
from parking.models.enums import FineStatus, RequestStatus, UserCategory
from parking.storage.data_store import JsonDataStore
from parking.storage.sample_data import create_sample_data
from parking.utils.clock import FixedClock


class ParkingTestCase(unittest.TestCase):
    """A fresh system with the demo data and a clock we control, for every test."""

    def setUp(self):
        self.data = create_sample_data()
        self.clock = FixedClock("2026-10-01 10:00:00")
        self.sys = ParkingSystem(self.data, self.clock)

    def car(self, driver, plate):
        return self.sys.register_vehicle(driver, plate, "Egypt", "Car").id

    def apply(self, driver, vehicle_id, zone="Z1"):
        return self.sys.submit_request(driver, vehicle_id, zone, "T1").id

    def status(self, request_id):
        return next(r.status for r in self.data.requests if r.id == request_id)


class TestFR1VehicleRegistration(ParkingTestCase):
    def test_AT01_register_new_vehicle(self):
        result = self.sys.register_vehicle("D1", "ABC-123", "Egypt", "Car")
        self.assertTrue(result.ok)
        self.assertGreater(result.id, 0)
        self.assertEqual(len(self.sys.get_vehicles_of("D1")), 1)

    def test_AT02_duplicate_or_incomplete_vehicle_rejected(self):
        self.sys.register_vehicle("D1", "ABC-123", "Egypt", "Car")
        self.assertFalse(self.sys.register_vehicle("D2", "ABC-123", "Egypt", "Car").ok)
        self.assertFalse(self.sys.register_vehicle("D1", "", "Egypt", "Car").ok)
        self.assertEqual(len(self.data.vehicles), 1)


class TestFR2PermitSettings(ParkingTestCase):
    def test_AT03_permit_settings_are_checked(self):
        self.assertTrue(self.sys.add_term("A1", "T2", "Spring 2027", "2027-02-01 00:00", "2027-06-30 00:00").ok)
        self.assertFalse(self.sys.add_term("A1", "T3", "Bad", "2027-02-01 00:00", "2027-02-01 00:00").ok)
        self.assertFalse(self.sys.configure_rule("A1", "Z1", UserCategory.STUDENT, "T1", -1).ok)
        self.assertFalse(self.sys.configure_rule("D1", "Z1", UserCategory.STUDENT, "T1", 9).ok)  # not admin

        r1 = self.apply("D1", self.car("D1", "AAA-1"))
        self.sys.approve_request("A1", r1)
        r2 = self.apply("D2", self.car("D2", "BBB-2"))
        self.sys.approve_request("A1", r2)
        # 2 permits are already approved, so the limit can't go down to 1
        self.assertFalse(self.sys.configure_rule("A1", "Z1", UserCategory.STUDENT, "T1", 1).ok)


class TestFR3PermitRequests(ParkingTestCase):
    def test_AT04_request_pending_when_room(self):
        request_id = self.apply("D1", self.car("D1", "AAA-1"))
        self.assertEqual(self.status(request_id), RequestStatus.PENDING)

    def test_AT05_duplicate_request_or_other_car_rejected(self):
        v1 = self.car("D1", "AAA-1")
        self.apply("D1", v1)
        self.assertFalse(self.sys.submit_request("D1", v1, "Z1", "T1").ok)  # same car, same term
        v2 = self.car("D2", "BBB-2")
        self.assertFalse(self.sys.submit_request("D1", v2, "Z1", "T1").ok)  # not D1's car
        self.assertFalse(self.sys.submit_request("D1", v1, "Z2", "T1").ok)  # Z2 is not for students

    def test_AT06_approval_issues_exactly_one_permit(self):
        request_id = self.apply("D1", self.car("D1", "AAA-1"))
        first = self.sys.approve_request("A1", request_id)
        again = self.sys.approve_request("A1", request_id)
        self.assertTrue(first.ok)
        self.assertEqual(again.id, first.id)  # same permit returned
        self.assertEqual(len(self.data.permits), 1)

    def test_AT07_rejection_needs_reason(self):
        request_id = self.apply("D1", self.car("D1", "AAA-1"))
        self.assertFalse(self.sys.reject_request("A1", request_id, "").ok)
        self.assertTrue(self.sys.reject_request("A1", request_id, "Not eligible").ok)
        self.assertEqual(self.status(request_id), RequestStatus.REJECTED)


class TestFR4FR5WaitingListAndCancellation(ParkingTestCase):
    def test_AT08_waiting_list_position(self):
        # Z1 students: limit 2
        self.apply("D1", self.car("D1", "AAA-1"))
        self.apply("D2", self.car("D2", "BBB-2"))
        a = self.apply("D3", self.car("D3", "CCC-1"))
        b = self.apply("D3", self.car("D3", "CCC-2"))
        c = self.apply("D3", self.car("D3", "CCC-3"))
        self.assertEqual(self.status(a), RequestStatus.WAITLISTED)
        self.assertEqual(self.sys.get_waiting_position(a), 1)
        self.assertEqual(self.sys.get_waiting_position(b), 2)
        self.assertEqual(self.sys.get_waiting_position(c), 3)

    def _two_approved_two_waiting(self):
        r1 = self.apply("D1", self.car("D1", "AAA-1"))
        r2 = self.apply("D2", self.car("D2", "BBB-2"))
        permit1 = self.sys.approve_request("A1", r1).id
        self.sys.approve_request("A1", r2)
        a = self.apply("D3", self.car("D3", "CCC-1"))
        b = self.apply("D3", self.car("D3", "CCC-2"))
        return permit1, a, b

    def test_AT09_cancel_moves_oldest_waiting_request(self):
        permit1, a, b = self._two_approved_two_waiting()
        self.assertTrue(self.sys.cancel_permit("D1", permit1, True).ok)
        self.assertEqual(self.status(a), RequestStatus.PENDING)
        self.assertEqual(self.status(b), RequestStatus.WAITLISTED)
        self.assertEqual(self.sys.get_waiting_position(b), 1)

    def test_AT10_cancelling_twice_changes_nothing(self):
        permit1, a, b = self._two_approved_two_waiting()
        self.assertFalse(self.sys.cancel_permit("D1", permit1, False).ok)  # not confirmed
        self.assertTrue(self.sys.cancel_permit("D1", permit1, True).ok)
        self.assertFalse(self.sys.cancel_permit("D1", permit1, True).ok)   # second time
        self.assertEqual(self.status(a), RequestStatus.PENDING)
        self.assertEqual(self.status(b), RequestStatus.WAITLISTED)          # no extra place freed


class TestFR6ParkingInformation(ParkingTestCase):
    def test_AT11_available_spaces_and_out_of_date(self):
        self.assertEqual(self.sys.get_zone_info("Z1").status, "Unavailable")
        self.assertTrue(self.sys.update_occupancy("Z1", 60, "2026-10-01 10:00:00").ok)
        self.assertFalse(self.sys.update_occupancy("Z1", -1, "2026-10-01 10:00:05").ok)
        self.assertFalse(self.sys.update_occupancy("Z1", 101, "2026-10-01 10:00:05").ok)
        self.assertFalse(self.sys.update_occupancy("Z1", 50, "2026-10-01 09:59:00").ok)  # older

        self.clock.set("2026-10-01 10:00:10")
        info = self.sys.get_zone_info("Z1")
        self.assertEqual(info.status, "Open")
        self.assertEqual(info.available, 40)
        self.clock.set("2026-10-01 10:00:31")
        self.assertEqual(self.sys.get_zone_info("Z1").status, "Out of date")


class TestFR7ZoneClosures(ParkingTestCase):
    def test_AT12_closure_blocks_entry_and_shows_other_zones(self):
        self.assertFalse(self.sys.schedule_closure("F1", "Z3", "Resurfacing",
                                                   "2026-10-02 08:00", "2026-10-02 07:00").ok)
        self.assertTrue(self.sys.schedule_closure("F1", "Z3", "Resurfacing",
                                                  "2026-10-02 08:00", "2026-10-02 12:00").ok)
        request_id = self.apply("D1", self.car("D1", "AAA-1"), "Z3")
        permit_id = self.sys.approve_request("A1", request_id).id
        gate = GateController("G-Z3", "Z3", self.sys)

        self.clock.set("2026-10-02 09:00:00")
        self.assertEqual(self.sys.get_zone_info("Z3").status, "Closed")
        self.assertFalse(gate.check_entry(permit_id, "AAA-1", "Egypt").ok)
        self.assertTrue(self.sys.get_alternative_zones(UserCategory.STUDENT, "Z3"))

        self.clock.set("2026-10-02 12:00:00")  # the closure is over
        self.assertTrue(gate.check_entry(permit_id, "AAA-1", "Egypt").ok)


class TestFR8VisitorAccess(ParkingTestCase):
    def test_AT13_visitor_permit_created_once_and_shared(self):
        vr = self.sys.submit_visitor_request("D4", "Laila", "VIS-9", "Egypt", "Z2",
                                             "2026-10-05 09:00", "2026-10-05 14:00").id
        self.assertGreater(vr, 0)
        first = self.sys.review_visitor_request("A1", vr, True)
        again = self.sys.review_visitor_request("A1", vr, True)
        self.assertTrue(first.ok)
        self.assertEqual(again.id, first.id)
        self.assertEqual(len(self.data.permits), 1)
        details = self.sys.retrieve_visitor_permit("D4", vr)
        self.assertTrue(details.ok)
        self.assertIn("Laila", details.message)

    def test_AT14_visitor_during_closure_or_students_zone_rejected(self):
        self.sys.schedule_closure("F1", "Z2", "Painting", "2026-10-05 08:00", "2026-10-05 12:00")
        self.assertFalse(self.sys.submit_visitor_request("D4", "Laila", "VIS-9", "Egypt", "Z2",
                                                         "2026-10-05 09:00", "2026-10-05 10:00").ok)
        self.assertFalse(self.sys.submit_visitor_request("D4", "Laila", "VIS-9", "Egypt", "Z1",
                                                         "2026-10-06 09:00", "2026-10-06 10:00").ok)


class TestFR9GateChecks(ParkingTestCase):
    def _approved_permit(self):
        request_id = self.apply("D1", self.car("D1", "AAA-1"))
        return self.sys.approve_request("A1", request_id).id

    def test_AT15_entry_allowed_at_start_denied_at_end(self):
        permit_id = self._approved_permit()
        gate = GateController("G-Z1", "Z1", self.sys)
        self.clock.set("2026-09-01 00:00:00")  # term start
        self.assertTrue(gate.check_entry(permit_id, "AAA-1", "Egypt").ok)
        self.clock.set("2027-01-31 00:00:00")  # term end
        self.assertFalse(gate.check_entry(permit_id, "AAA-1", "Egypt").ok)
        self.clock.set("2026-10-01 10:00:00")
        self.assertFalse(gate.check_entry(permit_id, "XYZ-000", "Egypt").ok)  # wrong car

    def test_AT16_no_automatic_entry_when_check_fails(self):
        permit_id = self._approved_permit()
        gate = GateController("G-Z1", "Z1", self.sys)
        gate.set_online(False)
        self.assertFalse(gate.check_entry(permit_id, "AAA-1", "Egypt").ok)
        self.assertEqual(gate.times_opened, 0)
        self.assertEqual(len(self.sys.get_error_logs("I1")), 1)  # IT staff can read it
        self.assertEqual(self.sys.get_error_logs("D1"), [])      # a driver can't


class TestFR10ViolationsAndFines(ParkingTestCase):
    def test_AT17_violation_creates_unpaid_fine(self):
        self.car("D1", "AAA-1")
        result = self.sys.record_violation("S1", "AAA-1", "Egypt", "R02", "Zone A", "2026-10-01 09:30", "IMG-55")
        self.assertTrue(result.ok)
        self.assertEqual(len(self.data.fines), 1)
        self.assertEqual(self.data.fines[0].amount, 200)
        self.assertEqual(self.data.fines[0].status, FineStatus.UNPAID)
        self.assertFalse(self.sys.record_violation("S1", "AAA-1", "Egypt", "R99", "Zone A",
                                                   "2026-10-01 09:30", "IMG-56").ok)
        self.assertFalse(self.sys.record_violation("S1", "AAA-1", "Egypt", "R01", "Zone A",
                                                   "2026-10-01 09:30", "").ok)

    def test_AT18_fine_paid_once_and_drivers_see_only_their_fines(self):
        self.car("D1", "AAA-1")
        self.sys.record_violation("S1", "AAA-1", "Egypt", "R01", "Zone A", "2026-10-01 09:30", "IMG-55")
        fine_id = self.data.fines[0].id
        self.assertFalse(self.sys.record_payment("A1", fine_id, "").ok)
        self.assertTrue(self.sys.record_payment("A1", fine_id, "BANK-7781").ok)
        self.assertFalse(self.sys.record_payment("A1", fine_id, "BANK-7782").ok)
        self.assertEqual(len(self.sys.get_fines_of("D1")), 1)
        self.assertEqual(self.sys.get_fines_of("D2"), [])


class TestDataSaving(ParkingTestCase):
    def test_data_is_saved_and_loaded_back(self):
        request_id = self.apply("D1", self.car("D1", "AAA-1"))
        self.sys.approve_request("A1", request_id)
        self.sys.submit_visitor_request("D4", "Laila", "VIS-9", "Egypt", "Z2", "2026-10-05 09:00", "2026-10-05 14:00")

        folder = tempfile.mkdtemp()
        try:
            store = JsonDataStore(folder)
            store.save(self.data)
            loaded = store.load()
            self.assertEqual(len(loaded.users), len(self.data.users))
            self.assertEqual(len(loaded.permits), 1)
            self.assertEqual(loaded.requests[0].status, RequestStatus.APPROVED)
            self.assertEqual(len(loaded.visitor_requests), 1)
            self.assertEqual(loaded.next_ids, self.data.next_ids)
        finally:
            shutil.rmtree(folder)


if __name__ == "__main__":
    unittest.main()
