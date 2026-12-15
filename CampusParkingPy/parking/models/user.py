from abc import ABC, abstractmethod

from parking.models.enums import UserCategory


class User(ABC):
    """Abstract base class: nobody is "just a User" (see the class diagram).

    Abstraction + inheritance: every role below extends User and gives its own role.
    """

    def __init__(self, user_id, name, email, category):
        self._id = user_id
        self._name = name
        self._email = email
        self._category = category

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    @property
    def email(self):
        return self._email

    @property
    def category(self):
        # The category comes from the university account (assumption A1),
        # so there is no setter: a driver can't change it.
        return self._category

    @property
    @abstractmethod
    def role(self):
        """Polymorphism: each role class answers differently."""

    @property
    @abstractmethod
    def extra_info(self):
        """The one field each role adds (licence no., office...)."""

    def can_drive(self):
        return False  # only drivers apply for permits


class Driver(User):
    def __init__(self, user_id, name, email, category, license_no):
        super().__init__(user_id, name, email, category)
        self._license_no = license_no

    @property
    def role(self):
        return "Driver"

    @property
    def extra_info(self):
        return self._license_no

    def can_drive(self):
        return True


class Administrator(User):
    def __init__(self, user_id, name, email, office):
        super().__init__(user_id, name, email, UserCategory.STAFF)
        self._office = office

    @property
    def role(self):
        return "Administrator"

    @property
    def extra_info(self):
        return self._office


class SecurityOfficer(User):
    def __init__(self, user_id, name, email, badge_no):
        super().__init__(user_id, name, email, UserCategory.STAFF)
        self._badge_no = badge_no

    @property
    def role(self):
        return "SecurityOfficer"

    @property
    def extra_info(self):
        return self._badge_no


class FacilitiesStaff(User):
    def __init__(self, user_id, name, email, department):
        super().__init__(user_id, name, email, UserCategory.STAFF)
        self._department = department

    @property
    def role(self):
        return "FacilitiesStaff"

    @property
    def extra_info(self):
        return self._department


class ITStaff(User):
    def __init__(self, user_id, name, email, access_level):
        super().__init__(user_id, name, email, UserCategory.STAFF)
        self._access_level = access_level

    @property
    def role(self):
        return "ITStaff"

    @property
    def extra_info(self):
        return self._access_level
