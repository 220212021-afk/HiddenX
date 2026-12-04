from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    discovery,
    health,
    notifications,
    posts,
    reports,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(posts.router)
api_router.include_router(discovery.router)
api_router.include_router(reports.router)
api_router.include_router(admin.router)
api_router.include_router(notifications.router)
