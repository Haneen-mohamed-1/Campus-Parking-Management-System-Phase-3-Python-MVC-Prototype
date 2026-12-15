from enum import Enum


class UserCategory(Enum):
    STUDENT = "Student"
    STAFF = "Staff"
    VISITOR = "Visitor"


class RequestStatus(Enum):
    PENDING = "Pending"
    WAITLISTED = "Waitlisted"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class FineStatus(Enum):
    UNPAID = "Unpaid"
    PAID = "Paid"


class PermitState(Enum):
    """What a permit "looks like" at a given time (see the Permit state diagram)."""
    UPCOMING = "Upcoming"
    VALID = "Valid"
    EXPIRED = "Expired"
    CANCELLED = "Cancelled"
