"""Installing the product into a user's directory.

`baumeister init` is this package's one caller: it loads the bundle, plans the install against
the target directory, applies it and checks the three prerequisites. The package writes only in
`apply_install`, after the whole plan is known, and never runs an install on the user's behalf.

This is the import surface. Nothing outside the package reaches into its modules.
"""

from baumeister.install.bundle import (
    AGENTS_SOURCE,
    BUNDLE_PATH,
    SKILL_SOURCE,
    Bundle,
    bundle_root,
    load_bundle,
)
from baumeister.install.errors import BundleMissing, InitRefused, InstallError
from baumeister.install.plan import (
    Action,
    Change,
    Harness,
    InstallPlan,
    apply_install,
    plan_install,
)
from baumeister.install.prerequisites import Prerequisite, prerequisites

__all__ = [
    "AGENTS_SOURCE",
    "BUNDLE_PATH",
    "SKILL_SOURCE",
    "Action",
    "Bundle",
    "BundleMissing",
    "Change",
    "Harness",
    "InitRefused",
    "InstallError",
    "InstallPlan",
    "Prerequisite",
    "apply_install",
    "bundle_root",
    "load_bundle",
    "plan_install",
    "prerequisites",
]
