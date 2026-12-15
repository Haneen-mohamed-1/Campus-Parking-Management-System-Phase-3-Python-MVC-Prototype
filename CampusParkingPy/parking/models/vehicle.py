class Vehicle:
    def __init__(self, vehicle_id, owner_id, plate, region, vehicle_type):
        self._id = vehicle_id
        self._owner_id = owner_id
        self._plate = plate
        self._region = region
        self._type = vehicle_type

    @property
    def id(self):
        return self._id

    @property
    def owner_id(self):
        return self._owner_id

    @property
    def plate(self):
        return self._plate

    @property
    def region(self):
        return self._region

    @property
    def type(self):
        return self._type

    def matches(self, plate, region):
        """FR1: a vehicle is identified by its plate + issuing region together."""
        return self._plate == plate and self._region == region
