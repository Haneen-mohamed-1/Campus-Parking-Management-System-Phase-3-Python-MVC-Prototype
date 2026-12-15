"""Demo data used the first time the program runs (when there is no saved file).

In the real system the users would come from the university identity service.
"""
from parking.models.enums import UserCategory as C
from parking.models.parking_data import ParkingData
from parking.models.permit_rule import PermitRule, Term
from parking.models.user import Administrator, Driver, FacilitiesStaff, ITStaff, SecurityOfficer
from parking.models.zone import ParkingZone


def create_sample_data():
    data = ParkingData()
    data.users = [
        Driver("D1", "Ahmed Ali", "ahmed@uni.edu", C.STUDENT, "LIC-1001"),
        Driver("D2", "Sara Hassan", "sara@uni.edu", C.STUDENT, "LIC-1002"),
        Driver("D3", "Omar Nabil", "omar@uni.edu", C.STUDENT, "LIC-1003"),
        Driver("D4", "Dr. Mona Adel", "mona@uni.edu", C.STAFF, "LIC-2001"),
        Administrator("A1", "Karim Fawzy", "karim@uni.edu", "Parking Office"),
        SecurityOfficer("S1", "Hany Saeed", "hany@uni.edu", "B-77"),
        FacilitiesStaff("F1", "Nour Tarek", "nour@uni.edu", "Maintenance"),
        ITStaff("I1", "Youssef Samir", "youssef@uni.edu", "Level 2"),
    ]
    data.zones = [
        ParkingZone("Z1", "Zone A (Main gate)", 100, [C.STUDENT]),
        ParkingZone("Z2", "Zone B (Staff)", 50, [C.STAFF, C.VISITOR]),
        ParkingZone("Z3", "Zone C (Library)", 30, [C.STUDENT, C.STAFF, C.VISITOR]),
    ]
    data.terms = [Term("T1", "Fall 2026", "2026-09-01 00:00", "2027-01-31 00:00")]

    # small limits on purpose, so the waiting list is easy to show in the demo
    data.rules = [
        PermitRule("Z1", C.STUDENT, "T1", 2),
        PermitRule("Z3", C.STUDENT, "T1", 5),
        PermitRule("Z2", C.STAFF, "T1", 10),
        PermitRule("Z3", C.STAFF, "T1", 5),
    ]
    # university rule codes and fine amounts (assumption A5)
    data.fine_amounts = {
        "R01": 300,  # parking without a permit
        "R02": 200,  # parking in the wrong zone
        "R03": 150,  # blocking another car
    }
    return data
