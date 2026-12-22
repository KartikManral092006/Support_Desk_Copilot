from functools import lru_cache

from app.config import get_config, repo_path
from app.orders.store import SQLiteOrderLookup


def orders_enabled() -> bool:
    return bool(get_config().get("orders", {}).get("enabled"))


@lru_cache
def default_lookup() -> SQLiteOrderLookup:
    paths = get_config()["paths"]
    return SQLiteOrderLookup(repo_path(paths["orders_db"]), repo_path(paths["orders_records"]))
