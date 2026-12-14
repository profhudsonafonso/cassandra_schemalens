"""pytest plugin (machine D): redirects tests/test_unit_dl.py::CAPSULE, hard-coded to machine B's path
(/home/hudson_sudo/.../inbox/capsule/...), to the same capsule extracted on D (SHA256SUMS verified, identical archive
733a4de0…). The frozen test file is NOT modified (freeze_bundle.py verify still passes). Used only for the unit tests."""
from pathlib import Path

CAPSULE_D = Path('/home/hudson/schemalens/capsule/schemalens_env_capsule')


def pytest_collection_modifyitems(session, config, items):
    for it in items:
        mod = getattr(it, 'module', None)
        if mod is not None and hasattr(mod, 'CAPSULE'):
            mod.CAPSULE = CAPSULE_D
