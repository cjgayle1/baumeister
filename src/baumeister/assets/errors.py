from baumeister.errors import BaumeisterError


class AssetsError(BaumeisterError):
    """Something went wrong populating or reading the asset cache."""


class ChecksumMismatch(AssetsError):
    """A jar's sha1 is not the one the version manifest published for the pinned drop."""


class JarInvalid(AssetsError):
    """A jar is not a readable zip, or holds a member that would write outside the cache."""


class JarIncomplete(AssetsError):
    """A jar is readable but carries none of an asset tree the pinned drop needs."""


class ManifestUnreachable(AssetsError):
    """Mojang's version manifest, or the jar it names, could not be read over the network."""


class DropNotFound(AssetsError):
    """The version manifest does not publish the pinned drop."""
