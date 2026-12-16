"""FastAPI routers package."""

from app.routers.apartments import router as apartments_router
from app.routers.audit_logs import router as audit_logs_router
from app.routers.auth import router as auth_router
from app.routers.fee_exemptions import router as fee_exemptions_router
from app.routers.fee_types import router as fee_types_router
from app.routers.households import router as households_router
from app.routers.import_data import router as import_data_router
from app.routers.portal import router as portal_router
from app.routers.reports import router as reports_router
from app.routers.residents import router as residents_router
from app.routers.roles import router as roles_router
from app.routers.system import router as system_router
from app.routers.users import router as users_router
from app.routers.vehicles import router as vehicles_router
from app.routers.billing import router as billing_router
from app.routers.cashier import router as cashier_router
from app.routers.donations import router as donations_router
from app.routers.search import router as search_router
from app.routers.service_providers import router as service_providers_router
from app.routers.temporary_stays import router as temporary_stays_router
from app.routers.utilities import router as utilities_router

__all__ = [
    "auth_router",
    "roles_router",
    "users_router",
    "audit_logs_router",
    "apartments_router",
    "households_router",
    "import_data_router",
    "portal_router",
    "reports_router",
    "residents_router",
    "fee_types_router",
    "fee_exemptions_router",
    "vehicles_router",
    "billing_router",
    "cashier_router",
    "donations_router",
    "search_router",
    "service_providers_router",
    "utilities_router",
    "temporary_stays_router",
    "system_router",
]
