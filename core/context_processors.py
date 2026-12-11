from django.conf import settings
from django.utils.functional import SimpleLazyObject

from cart.services import get_cart
from products.models import Category


def shop(request):
    """Общие данные для всех шаблонов. Запросы к БД выполняются лениво — только если значение используется."""
    def cart_count():
        cart = get_cart(request, create=False)
        return cart.count() if cart else 0

    return {
        "SHOP_NAME": settings.SHOP_NAME,
        "SHOP_CURRENCY": settings.SHOP_CURRENCY,
        "SHOP_PHONE": settings.SHOP_PHONE,
        "SHOP_EMAIL": settings.SHOP_EMAIL,
        "SHOP_ADDRESS": settings.SHOP_ADDRESS,
        "nav_categories": SimpleLazyObject(lambda: list(Category.objects.all())),
        "cart_count": SimpleLazyObject(cart_count),
    }
