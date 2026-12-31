from typing import Iterator

from fastapi import Request
from sqlalchemy.orm import Session


def get_db(request: Request) -> Iterator[Session]:
    yield from request.app.state.db.get_session()


def get_settings_dep(request: Request):
    return request.app.state.settings
