from fastapi import FastAPI

from app.routers import analytics, dataset, entities, export, schedule, validation


def register_routers(app: FastAPI, prefix: str) -> None:
    for module in (entities, schedule, validation, analytics, export, dataset):
        app.include_router(module.router, prefix=prefix)
