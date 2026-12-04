from baumeister.errors import BaumeisterError


class RegistryError(BaumeisterError):
    """Something a blueprint asked for is not what the pinned drop has."""


class UnknownBlock(RegistryError):
    """No block of that name exists in the pinned drop."""


class UnknownProperty(RegistryError):
    """The block exists, but it carries no property of that name."""


class BadPropertyValue(RegistryError):
    """The block carries the property, but it does not accept that value."""


class RegistryTableInvalid(RegistryError):
    """The committed block table is missing, unreadable, or not for the pinned drop."""
