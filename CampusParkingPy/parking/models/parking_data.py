class ParkingData:
    """All the records of the system in one place.

    ParkingSystem works on it, and the data store saves / loads it.
    """

    def __init__(self):
        self.users = []
        self.vehicles = []
        self.zones = []
        self.closures = []
        self.terms = []
        self.rules = []
        self.requests = []
        self.permits = []            # Permit and TemporaryPermit objects together
        self.visitor_requests = []
        self.violations = []
        self.fines = []
        self.error_logs = []
        self.fine_amounts = {}       # university rule code -> fine amount (A5)
        # next free id for each kind of numbered record
        self.next_ids = {"vehicle": 1, "request": 1, "permit": 1, "closure": 1,
                         "visitor": 1, "violation": 1, "fine": 1, "error": 1}

    def new_id(self, kind):
        value = self.next_ids[kind]
        self.next_ids[kind] += 1
        return value
