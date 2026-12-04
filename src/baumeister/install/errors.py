"""Install errors: a message meant for the person who ran `baumeister init`."""

from baumeister.errors import BaumeisterError


class InstallError(BaumeisterError):
    """Anything `baumeister init` refuses or cannot do, said in one line."""


class BundleMissing(InstallError):
    """No packaged bundle inside the installed package and no checkout beside it."""


class InitRefused(InstallError):
    """The target directory cannot take the scaffold as it stands; nothing was written."""
