class Term:
    def __init__(self, term_id, name, start, end):
        self._id = term_id
        self._name = name
        self._start = start
        self._end = end

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    @property
    def start(self):
        return self._start

    @property
    def end(self):
        return self._end


class WaitingList:
    """Requests waiting for a permit, kept in submission order (FR4, assumption A3).

    It only stores request ids; the requests themselves live in the ParkingSystem.
    """

    def __init__(self):
        self._ids = []

    def add(self, request_id):
        self._ids.append(request_id)

    def get_position(self, request_id):
        """1-based position, or 0 if the request is not in the list."""
        if request_id in self._ids:
            return self._ids.index(request_id) + 1
        return 0

    def has_waiting(self):
        return len(self._ids) > 0

    def promote(self, free_slots):
        """Removes and returns the oldest requests, up to free_slots of them."""
        promoted = self._ids[:max(free_slots, 0)]
        self._ids = self._ids[len(promoted):]
        return promoted

    @property
    def ids(self):
        return list(self._ids)


class PermitRule:
    """The permit limit for one zone + category + term (FR2).

    Each rule owns its own waiting list (composition).
    """

    def __init__(self, zone_id, category, term_id, limit):
        self._zone_id = zone_id
        self._category = category
        self._term_id = term_id
        self._limit = limit
        self._waiting_list = WaitingList()

    @property
    def zone_id(self):
        return self._zone_id

    @property
    def category(self):
        return self._category

    @property
    def term_id(self):
        return self._term_id

    @property
    def limit(self):
        return self._limit

    def set_limit(self, limit):
        self._limit = limit  # the checks are done in ParkingSystem.configure_rule

    @property
    def waiting_list(self):
        return self._waiting_list

    def has_room(self, used):
        """used = approved + pending (FR3)."""
        return used < self._limit

    def same_as(self, zone_id, category, term_id):
        return self._zone_id == zone_id and self._category == category and self._term_id == term_id
