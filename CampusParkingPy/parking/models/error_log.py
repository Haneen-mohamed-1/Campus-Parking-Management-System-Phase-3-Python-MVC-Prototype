class ErrorLog:
    """NFR5: every connection failure is saved with the service, time and message."""

    def __init__(self, log_id, service_name, time, message):
        self._id = log_id
        self._service_name = service_name
        self._time = time
        self._message = message

    @property
    def id(self):
        return self._id

    @property
    def service_name(self):
        return self._service_name

    @property
    def time(self):
        return self._time

    @property
    def message(self):
        return self._message
