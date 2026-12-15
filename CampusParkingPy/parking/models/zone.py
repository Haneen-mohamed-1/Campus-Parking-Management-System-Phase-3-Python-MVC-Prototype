from parking.utils import date_time
from parking.utils.result import Result


class ParkingZone:
    def __init__(self, zone_id, name, capacity, allowed_categories):
        self._id = zone_id
        self._name = name
        self._capacity = capacity
        self._allowed = list(allowed_categories)
        self._occupied = 0
        self._last_updated = ""  # empty = no data yet ("Unavailable")

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    @property
    def capacity(self):
        return self._capacity

    @property
    def occupied(self):
        return self._occupied

    @property
    def last_updated(self):
        return self._last_updated

    @property
    def allowed_categories(self):
        return list(self._allowed)

    def has_data(self):
        return self._last_updated != ""

    def get_available_spaces(self):
        return self._capacity - self._occupied

    def allows_category(self, category):
        return category in self._allowed

    def update_occupancy(self, count, time):
        """FR6: reject counts below zero, above capacity, or older than the last accepted one."""
        if not date_time.is_valid(time):
            return Result.fail("Invalid update time")
        if count < 0:
            return Result.fail("Count can't be below zero")
        if count > self._capacity:
            return Result.fail("Count is above the zone capacity")
        if self.has_data() and not date_time.before(self._last_updated, time):
            return Result.fail("Count is older than the last accepted update")
        self._occupied = count
        self._last_updated = time
        return Result.success("Occupancy updated")

    def restore_occupancy(self, count, time):
        """Used when loading saved data."""
        self._occupied = count
        self._last_updated = time


class ZoneClosure:
    """A maintenance closure always belongs to one zone (composition in the class diagram)."""

    def __init__(self, closure_id, zone_id, reason, start, end):
        self._id = closure_id
        self._zone_id = zone_id
        self._reason = reason
        self._start = start
        self._end = end

    @property
    def id(self):
        return self._id

    @property
    def zone_id(self):
        return self._zone_id

    @property
    def reason(self):
        return self._reason

    @property
    def start(self):
        return self._start

    @property
    def end(self):
        return self._end

    def is_active(self, at):
        """Closed from the start time until (not including) the end time."""
        t = date_time.parse(at)
        return date_time.parse(self._start) <= t < date_time.parse(self._end)

    def overlaps(self, start, end):
        return date_time.before(start, self._end) and date_time.before(self._start, end)
