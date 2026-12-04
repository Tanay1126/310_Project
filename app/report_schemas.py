from pydantic import BaseModel


class RestaurantRevenue(BaseModel):
    restaurant_id: int
    restaurant_name: str
    revenue: float


class MenuItemPopularity(BaseModel):
    item_id: int
    name: str
    quantity_ordered: int


class ReportSummary(BaseModel):
    revenue_by_restaurant: list[RestaurantRevenue]
    most_ordered_items: list[MenuItemPopularity]
    order_counts_by_status: dict[str, int]
