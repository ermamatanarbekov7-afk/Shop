"""Бизнес-логика оформления заказа (отдельно от views)."""
from decimal import Decimal

from django.db import transaction
from django.db.models import F

from coupons.models import Coupon
from products.models import Product

from .models import Order, OrderItem


class CheckoutError(Exception):
    def __init__(self, message, drop_coupon=False):
        super().__init__(message)
        self.message = message
        self.drop_coupon = drop_coupon


@transaction.atomic
def create_order(cart, user, form_data, token):
    """Создаёт заказ из корзины. Цены берутся только из БД, остатки списываются атомарно."""
    lines = list(cart.items.select_related("product"))
    if not lines:
        raise CheckoutError("Ваша корзина пуста.")

    subtotal = Decimal("0")
    for line in lines:
        product = line.product
        if not product.is_active or product.stock < line.quantity:
            available = product.stock if product.is_active else 0
            raise CheckoutError(f"«{product.name}»: доступно {available} шт., в корзине {line.quantity}. "
                                f"Измените количество.")
        subtotal += product.price * line.quantity

    discount = Decimal("0")
    coupon = None
    if cart.coupon_id:
        coupon = Coupon.objects.select_for_update().get(pk=cart.coupon_id)
        problem = coupon.error_for(subtotal)
        if problem:
            raise CheckoutError(f"Промокод не применён: {problem}", drop_coupon=True)
        discount = coupon.discount_for(subtotal)
        # атомарно увеличиваем счётчик, не превышая лимит
        limit_ok = Coupon.objects.filter(pk=coupon.pk)
        if coupon.max_uses is not None:
            limit_ok = limit_ok.filter(used_count__lt=coupon.max_uses)
        if not limit_ok.update(used_count=F("used_count") + 1):
            raise CheckoutError("Лимит использований промокода исчерпан.", drop_coupon=True)

    order = Order.objects.create(
        user=user if user.is_authenticated else None,
        subtotal=subtotal, discount_amount=discount, total_price=subtotal - discount,
        coupon=coupon, coupon_code=coupon.code if coupon else "",
        checkout_token=token, **form_data,
    )
    items = []
    for line in lines:
        updated = Product.objects.filter(pk=line.product_id, stock__gte=line.quantity).update(
            stock=F("stock") - line.quantity)
        if not updated:  # кто-то купил последние единицы между проверкой и списанием
            raise CheckoutError(f"«{line.product.name}» закончился на складе.")
        items.append(OrderItem(order=order, product=line.product, product_name=line.product.name,
                               price=line.product.price, quantity=line.quantity))
    OrderItem.objects.bulk_create(items)

    cart.items.all().delete()
    cart.coupon = None
    cart.save(update_fields=["coupon"])
    return order
