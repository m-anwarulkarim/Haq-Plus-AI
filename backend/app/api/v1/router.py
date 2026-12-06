from fastapi import APIRouter

from app.api.v1.endpoints import (
    access,
    admin,
    analytics,
    calls,
    chat,
    chat_image,
    health,
    integrations,
    integrations_orders,
    integrations_webhook,
    me,
    merchant_ai,
    orders,
    products,
    push,
    webhooks,
    widget,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(me.router)
api_router.include_router(integrations.router)
api_router.include_router(integrations_webhook.router)
api_router.include_router(integrations_orders.router)
api_router.include_router(webhooks.router)
api_router.include_router(products.router)
api_router.include_router(chat.router)
api_router.include_router(calls.router)
api_router.include_router(push.router)
api_router.include_router(merchant_ai.router)
api_router.include_router(chat_image.router)
api_router.include_router(orders.router)
api_router.include_router(analytics.router)
api_router.include_router(widget.router)
api_router.include_router(access.router)
api_router.include_router(admin.router)
