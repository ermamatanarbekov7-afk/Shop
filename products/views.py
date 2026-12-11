from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .forms import CatalogFilterForm
from .models import Product

SORTING = {"new": "-created_at", "price_asc": "price", "price_desc": "-price"}


def _search_q(text):
    """Поиск по названию. SQLite сравнивает регистр только для ASCII, поэтому перебираем варианты регистра."""
    variants = {text, text.lower(), text.upper(), text.capitalize(), text.title()}
    query = Q()
    for variant in variants:
        query |= Q(name__icontains=variant)
    return query


def catalog(request):
    form = CatalogFilterForm(request.GET)
    form.is_valid()
    data = form.cleaned_data  # содержит только корректные поля — некорректные просто игнорируются

    products = Product.objects.active().select_related("category")
    if data.get("q"):
        products = products.filter(_search_q(data["q"].strip()))
    if data.get("category"):
        products = products.filter(category=data["category"])
    if data.get("min_price") is not None:
        products = products.filter(price__gte=data["min_price"])
    if data.get("max_price") is not None:
        products = products.filter(price__lte=data["max_price"])
    products = products.order_by(SORTING.get(data.get("sort") or "new", "-created_at"), "-id")

    paginator = Paginator(products, settings.PAGINATE_BY)
    page = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "products/catalog.html", {
        "form": form,
        "page": page,
        "total_found": paginator.count,
        "querystring": params.urlencode(),
        "current_category": data.get("category"),
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.active().select_related("category").prefetch_related("images"), slug=slug
    )
    related = (Product.objects.active().select_related("category")
               .filter(category=product.category).exclude(pk=product.pk)[:4])
    return render(request, "products/product_detail.html", {
        "product": product,
        "gallery": product.gallery(),
        "related_products": related,
        "max_qty": min(product.stock, settings.CART_MAX_QTY),
    })
