from fastapi import APIRouter
from app.api.v1.endpoints import supplier, auth, asset_groups, sanitation_orders, sanitation_trigger, wo_list, workstations, stats, work_orders, assets, asset_group_assets, boms, erp_assets, items

api_router = APIRouter()

api_router.include_router(supplier.router)
api_router.include_router(auth.router)
api_router.include_router(asset_groups.router)
api_router.include_router(asset_group_assets.router)
api_router.include_router(sanitation_orders.router)
api_router.include_router(sanitation_trigger.router)
api_router.include_router(wo_list.router)
api_router.include_router(workstations.router)
api_router.include_router(stats.router)
api_router.include_router(work_orders.router)
api_router.include_router(assets.router)
api_router.include_router(items.router)
api_router.include_router(boms.router)
api_router.include_router(erp_assets.router)
