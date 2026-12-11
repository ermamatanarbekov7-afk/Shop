from django.contrib import admin
from django.utils.html import format_html

from .models import Category, Product, ProductImage


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "product_count")
    search_fields = ("name", "slug")  # нужно для autocomplete_fields
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="Товаров")
    def product_count(self, obj):
        return obj.products.count()


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "category", "price", "old_price", "stock", "is_active", "is_featured",
                    "created_at")
    list_display_links = ("thumb", "name")
    list_editable = ("price", "stock", "is_active", "is_featured")
    list_filter = ("is_active", "is_featured", "category", "created_at")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("category",)
    inlines = [ProductImageInline]
    date_hierarchy = "created_at"
    list_per_page = 25
    list_select_related = ("category",)

    @admin.display(description="Фото")
    def thumb(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width:44px;height:44px;object-fit:cover;border-radius:6px">',
                               obj.image.url)
        return "—"
