"""Saving and loading.

The app only depends on the DataStore interface (Dependency Inversion), so we
could swap the JSON file for SQLite later without touching the business rules.
"""
import json
import os
from abc import ABC, abstractmethod

from parking.models.enums import FineStatus, RequestStatus, UserCategory
from parking.models.error_log import ErrorLog
from parking.models.parking_data import ParkingData
from parking.models.permit import Permit, PermitRequest, TemporaryPermit
from parking.models.permit_rule import PermitRule, Term
from parking.models.user import Administrator, Driver, FacilitiesStaff, ITStaff, SecurityOfficer
from parking.models.vehicle import Vehicle
from parking.models.visitor_request import VisitorRequest
from parking.models.violation import Fine, Violation
from parking.models.zone import ParkingZone, ZoneClosure


class DataStore(ABC):
    @abstractmethod
    def load(self):
        """Returns ParkingData, or None if nothing is saved yet."""

    @abstractmethod
    def save(self, data):
        """Saves everything."""


class MemoryDataStore(DataStore):
    """Keeps nothing on disk. Used by the automated tests."""

    def load(self):
        return None

    def save(self, data):
        return True


class JsonDataStore(DataStore):
    """Saves all the records in one JSON file (data/parking_data.json)."""

    def __init__(self, folder="data"):
        self._path = os.path.join(folder, "parking_data.json")

    # ---------------------------------------------------------------
    def save(self, data):
        users = []
        for u in data.users:
            users.append({"role": u.role, "id": u.id, "name": u.name, "email": u.email,
                          "category": u.category.value, "extra": u.extra_info})
        permits = []
        for p in data.permits:
            permits.append({"kind": "Visitor" if isinstance(p, TemporaryPermit) else "Term",
                            "id": p.id, "owner": p.owner_id, "zone": p.zone_id, "plate": p.plate,
                            "region": p.region, "from": p.valid_from, "to": p.valid_to,
                            "cancelled": p.is_cancelled(),
                            "visitor": p.visitor_name if isinstance(p, TemporaryPermit) else ""})
        record = {
            "users": users,
            "vehicles": [{"id": v.id, "owner": v.owner_id, "plate": v.plate, "region": v.region, "type": v.type}
                         for v in data.vehicles],
            "zones": [{"id": z.id, "name": z.name, "capacity": z.capacity,
                       "allowed": [c.value for c in z.allowed_categories],
                       "occupied": z.occupied, "last_updated": z.last_updated} for z in data.zones],
            "closures": [{"id": c.id, "zone": c.zone_id, "reason": c.reason, "start": c.start, "end": c.end}
                         for c in data.closures],
            "terms": [{"id": t.id, "name": t.name, "start": t.start, "end": t.end} for t in data.terms],
            "rules": [{"zone": r.zone_id, "category": r.category.value, "term": r.term_id, "limit": r.limit,
                       "waiting_list": r.waiting_list.ids} for r in data.rules],
            "requests": [{"id": r.id, "driver": r.driver_id, "vehicle": r.vehicle_id, "zone": r.zone_id,
                          "term": r.term_id, "submitted_at": r.submitted_at, "status": r.status.value,
                          "reason": r.rejection_reason, "permit": r.permit_id} for r in data.requests],
            "permits": permits,
            "visitor_requests": [{"id": v.id, "host": v.host_id, "visitor": v.visitor_name, "plate": v.plate,
                                  "region": v.region, "zone": v.zone_id, "start": v.visit_start,
                                  "end": v.visit_end, "status": v.status.value, "reason": v.rejection_reason,
                                  "permit": v.permit_id} for v in data.visitor_requests],
            "violations": [{"id": v.id, "vehicle": v.vehicle_id, "officer": v.officer_id, "rule": v.rule_code,
                            "location": v.location, "time": v.incident_time, "evidence": v.evidence_ref}
                           for v in data.violations],
            "fines": [{"id": f.id, "violation": f.violation_id, "amount": f.amount, "status": f.status.value,
                       "ref": f.payment_ref} for f in data.fines],
            "error_logs": [{"id": e.id, "service": e.service_name, "time": e.time, "message": e.message}
                           for e in data.error_logs],
            "fine_amounts": data.fine_amounts,
            "next_ids": data.next_ids,
        }
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2)
        return True

    # ---------------------------------------------------------------
    def load(self):
        if not os.path.exists(self._path):
            return None
        with open(self._path, encoding="utf-8") as f:
            record = json.load(f)

        data = ParkingData()
        for u in record["users"]:
            data.users.append(_make_user(u))
        for v in record["vehicles"]:
            data.vehicles.append(Vehicle(v["id"], v["owner"], v["plate"], v["region"], v["type"]))
        for z in record["zones"]:
            zone = ParkingZone(z["id"], z["name"], z["capacity"], [UserCategory(c) for c in z["allowed"]])
            if z["last_updated"]:
                zone.restore_occupancy(z["occupied"], z["last_updated"])
            data.zones.append(zone)
        for c in record["closures"]:
            data.closures.append(ZoneClosure(c["id"], c["zone"], c["reason"], c["start"], c["end"]))
        for t in record["terms"]:
            data.terms.append(Term(t["id"], t["name"], t["start"], t["end"]))
        for r in record["rules"]:
            rule = PermitRule(r["zone"], UserCategory(r["category"]), r["term"], r["limit"])
            for request_id in r["waiting_list"]:
                rule.waiting_list.add(request_id)
            data.rules.append(rule)
        for r in record["requests"]:
            request = PermitRequest(r["id"], r["driver"], r["vehicle"], r["zone"], r["term"], r["submitted_at"])
            status = RequestStatus(r["status"])
            if status == RequestStatus.APPROVED:
                request.approve(r["permit"])
            elif status == RequestStatus.REJECTED:
                request.reject(r["reason"])
            else:
                request.set_status(status)
            data.requests.append(request)
        for p in record["permits"]:
            if p["kind"] == "Visitor":
                permit = TemporaryPermit(p["id"], p["owner"], p["zone"], p["plate"], p["region"], p["from"],
                                         p["to"], p["visitor"])
            else:
                permit = Permit(p["id"], p["owner"], p["zone"], p["plate"], p["region"], p["from"], p["to"])
            permit.restore_cancelled(p["cancelled"])
            data.permits.append(permit)
        for v in record["visitor_requests"]:
            vr = VisitorRequest(v["id"], v["host"], v["visitor"], v["plate"], v["region"], v["zone"],
                                v["start"], v["end"])
            vr.restore(RequestStatus(v["status"]), v["reason"], v["permit"])
            data.visitor_requests.append(vr)
        for v in record["violations"]:
            data.violations.append(Violation(v["id"], v["vehicle"], v["officer"], v["rule"], v["location"],
                                             v["time"], v["evidence"]))
        for f in record["fines"]:
            fine = Fine(f["id"], f["violation"], f["amount"])
            fine.restore(FineStatus(f["status"]), f["ref"])
            data.fines.append(fine)
        for e in record["error_logs"]:
            data.error_logs.append(ErrorLog(e["id"], e["service"], e["time"], e["message"]))
        data.fine_amounts = record["fine_amounts"]
        data.next_ids = record["next_ids"]
        return data


def _make_user(u):
    if u["role"] == "Driver":
        return Driver(u["id"], u["name"], u["email"], UserCategory(u["category"]), u["extra"])
    if u["role"] == "Administrator":
        return Administrator(u["id"], u["name"], u["email"], u["extra"])
    if u["role"] == "SecurityOfficer":
        return SecurityOfficer(u["id"], u["name"], u["email"], u["extra"])
    if u["role"] == "FacilitiesStaff":
        return FacilitiesStaff(u["id"], u["name"], u["email"], u["extra"])
    return ITStaff(u["id"], u["name"], u["email"], u["extra"])
