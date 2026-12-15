"""Every action in the system returns a Result.

If ok is False, message holds the reason (Phase 1 rule: "give a reason and
leave the records unchanged").
"""


class Result:
    def __init__(self, ok, message, record_id=0):
        self.ok = ok
        self.message = message
        self.id = record_id  # id of the created / affected record (0 if none)

    @staticmethod
    def success(message, record_id=0):
        return Result(True, message, record_id)

    @staticmethod
    def fail(reason):
        return Result(False, reason)

    def __repr__(self):
        return f"Result(ok={self.ok}, message={self.message!r}, id={self.id})"
