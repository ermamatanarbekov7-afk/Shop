from django.contrib import admin

from .models import Coupon


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ("code", "discount_type", "value", "valid_from", "valid_to", "used_count", "max_uses",
                    "min_order_amount", "is_active")
    list_filter = ("is_active", "discount_type", "valid_to")
    list_editable = ("is_active",)
    search_fields = ("code",)
    readonly_fields = ("used_count",)
