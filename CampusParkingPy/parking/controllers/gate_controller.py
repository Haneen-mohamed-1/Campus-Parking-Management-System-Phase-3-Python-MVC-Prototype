from parking.utils.result import Result


class GateController:
    """A gate at the entrance of one zone (FR9).

    It sends each check to the ParkingSystem. If the connection is down,
    it NEVER opens by itself: it saves an error record and calls security.
    """

    def __init__(self, gate_id, zone_id, system):
        self._gate_id = gate_id
        self._zone_id = zone_id
        self._system = system
        self._online = True
        self._times_opened = 0

    @property
    def gate_id(self):
        return self._gate_id

    @property
    def zone_id(self):
        return self._zone_id

    @property
    def times_opened(self):
        return self._times_opened

    def set_online(self, online):
        """Used to simulate a connection failure in the demo and in the tests."""
        self._online = online

    def check_entry(self, permit_id, plate, region):
        if not self._online:
            self._system.log_error(f"ParkingSystem (from gate {self._gate_id})", "Entry check timed out, no answer")
            return Result.fail("Check failed: barrier stays closed, security officer notified")
        result = self._system.validate_entry(permit_id, plate, region, self._zone_id)
        if result.ok:
            self._open_barrier()
        return result

    def _open_barrier(self):
        self._times_opened += 1  # real hardware is out of scope
