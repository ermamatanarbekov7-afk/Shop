from django.db.models import Count, Q
from django.shortcuts import render

from products.models import Category, Product


def home(request):
    active = Product.objects.active().select_related("category")
    categories = Category.objects.annotate(
        product_count=Count("products", filter=Q(products__is_active=True))
    )
    context = {
        "categories": categories,
        "popular_products": active.popular()[:8],
        "new_products": active.order_by("-created_at")[:8],
        "featured_products": active.filter(is_featured=True)[:8],
    }
    return render(request, "core/home.html", context)


def page_not_found(request, exception):
    return render(request, "404.html", status=404)
