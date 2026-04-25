from fastapi import APIRouter
from app.api.v1.endpoints import supplier, auth, asset_groups, asset_group_assets, sanitation_orders, sanitation_trigger, wo_list, stats, work_orders, assets, erp_assets, boms, items

api_router = APIRouter()

api_router.include_router(supplier.router)
api_router.include_router(auth.router)
api_router.include_router(asset_groups.router)
api_router.include_router(asset_group_assets.router)
api_router.include_router(sanitation_orders.router)
api_router.include_router(sanitation_trigger.router)
api_router.include_router(wo_list.router)
api_router.include_router(stats.router)
api_router.include_router(work_orders.router)
api_router.include_router(assets.router)
api_router.include_router(items.router)
api_router.include_router(boms.router)
api_router.include_router(erp_assets.router)
