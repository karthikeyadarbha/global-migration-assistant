import importlib

import pytest

PACKAGES = [
    "app",
    "app.api",
    "app.web",
    "app.core",
    "app.data",
    "app.gateway",
    "app.monitor",
    "app.review",
]


@pytest.mark.parametrize("name", PACKAGES)
def test_import(name):
    importlib.import_module(name)
