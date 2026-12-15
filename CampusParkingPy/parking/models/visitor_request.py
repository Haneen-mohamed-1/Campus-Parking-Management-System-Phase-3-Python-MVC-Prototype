from parking.models.enums import RequestStatus


class VisitorRequest:
    def __init__(self, request_id, host_id, visitor_name, plate, region, zone_id, visit_start, visit_end):
        self._id = request_id
        self._host_id = host_id
        self._visitor_name = visitor_name
        self._plate = plate
        self._region = region
        self._zone_id = zone_id
        self._visit_start = visit_start
        self._visit_end = visit_end
        self._status = RequestStatus.PENDING
        self._rejection_reason = ""
        self._permit_id = 0

    @property
    def id(self):
        return self._id

    @property
    def host_id(self):
        return self._host_id

    @property
    def visitor_name(self):
        return self._visitor_name

    @property
    def plate(self):
        return self._plate

    @property
    def region(self):
        return self._region

    @property
    def zone_id(self):
        return self._zone_id

    @property
    def visit_start(self):
        return self._visit_start

    @property
    def visit_end(self):
        return self._visit_end

    @property
    def status(self):
        return self._status

    @property
    def rejection_reason(self):
        return self._rejection_reason

    @property
    def permit_id(self):
        return self._permit_id

    def approve(self, permit_id):
        self._status = RequestStatus.APPROVED
        self._permit_id = permit_id

    def reject(self, reason):
        self._status = RequestStatus.REJECTED
        self._rejection_reason = reason

    def restore(self, status, reason, permit_id):
        self._status = status
        self._rejection_reason = reason
        self._permit_id = permit_id
