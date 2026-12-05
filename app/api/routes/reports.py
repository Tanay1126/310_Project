from fastapi import APIRouter, Depends

from app.auth import get_current_manager
from app.schemas.report_schemas import ReportSummary
from app.services.reports_service import get_report_summary


router = APIRouter(tags=["reports"])


@router.get(
    "/reports/summary",
    response_model=ReportSummary,
    summary="Get basic order and sales reports",
    description=(
        "Revenue includes delivered orders only. Popularity includes all "
        "non-cancelled orders. Ties are ordered by ascending item ID."
    ),
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Restaurant manager role required"},
    },
)
def read_report_summary(
    _: str = Depends(get_current_manager),
) -> ReportSummary:
    return get_report_summary()
