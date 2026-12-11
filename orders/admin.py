from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ("product", "product_name", "price", "quantity")

    def has_add_permission(self, request, obj=None):
        return False


@admin.action(description="Статус → В обработке")
def mark_processing(modeladmin, request, queryset):
    queryset.update(status=Order.PROCESSING)


@admin.action(description="Статус → Отправлен")
def mark_shipped(modeladmin, request, queryset):
    queryset.update(status=Order.SHIPPED)


@admin.action(description="Статус → Доставлен")
def mark_delivered(modeladmin, request, queryset):
    queryset.update(status=Order.DELIVERED)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "full_name", "phone", "city", "total_price", "payment_method", "status", "created_at")
    list_editable = ("status",)
    list_filter = ("status", "payment_method", "created_at", "city")
    search_fields = ("id", "first_name", "last_name", "phone", "email", "user__username")
    date_hierarchy = "created_at"
    list_select_related = ("user",)
    readonly_fields = ("user", "subtotal", "discount_amount", "coupon", "coupon_code", "total_price", "created_at")
    inlines = [OrderItemInline]
    actions = [mark_processing, mark_shipped, mark_delivered]

    @admin.display(description="Клиент")
    def full_name(self, obj):
        return obj.full_name
