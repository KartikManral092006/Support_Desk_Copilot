import pytest

from app.config import get_config


@pytest.fixture(autouse=True)
def orders_off_unless_asked(request, monkeypatch):
    if "orders_on" not in request.keywords:
        monkeypatch.setitem(get_config().setdefault("orders", {}), "enabled", False)
