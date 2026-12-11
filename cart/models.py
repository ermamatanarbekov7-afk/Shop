from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q


class Cart(models.Model):
    """Корзина: гостевая (id хранится в сессии) или привязанная к пользователю."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, verbose_name="Пользователь", null=True, blank=True,
                                on_delete=models.CASCADE, related_name="cart")
    coupon = models.ForeignKey("coupons.Coupon", verbose_name="Промокод", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="carts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "корзина"
        verbose_name_plural = "корзины"

    def __str__(self):
        return f"Корзина #{self.pk}" + (f" ({self.user})" if self.user_id else " (гость)")

    # --- расчёты (всегда на сервере, по актуальным ценам из БД) ---
    def lines(self):
        if not hasattr(self, "_lines"):
            self._lines = list(self.items.select_related("product", "product__category"))
        return self._lines

    def subtotal(self):
        return sum((line.line_total for line in self.lines()), Decimal("0"))

    def discount(self):
        if self.coupon_id and self.coupon.is_valid(self.subtotal()):
            return self.coupon.discount_for(self.subtotal())
        return Decimal("0")

    def total(self):
        return self.subtotal() - self.discount()

    def coupon_problem(self):
        """Текст проблемы с применённым промокодом (если он перестал действовать)."""
        if self.coupon_id:
            return self.coupon.error_for(self.subtotal())
        return None

    def count(self):
        return sum(line.quantity for line in self.lines())

    def merge_from(self, other):
        """Переносит позиции гостевой корзины в эту (с учётом остатков)."""
        for item in other.items.select_related("product"):
            if not item.product.is_active or item.product.stock < 1:
                continue
            mine, _ = CartItem.objects.get_or_create(cart=self, product=item.product, defaults={"quantity": 0})
            mine.quantity = min(mine.quantity + item.quantity, item.product.stock, settings.CART_MAX_QTY)
            mine.save(update_fields=["quantity"])
        if other.coupon_id and not self.coupon_id:
            self.coupon_id = other.coupon_id
            self.save(update_fields=["coupon"])
        other.delete()
        if hasattr(self, "_lines"):
            del self._lines


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("products.Product", verbose_name="Товар", on_delete=models.CASCADE,
                                related_name="cart_items")
    quantity = models.PositiveIntegerField("Количество", default=1)

    class Meta:
        verbose_name = "позиция корзины"
        verbose_name_plural = "позиции корзины"
        constraints = [
            models.UniqueConstraint(fields=["cart", "product"], name="unique_product_in_cart"),
            models.CheckConstraint(condition=Q(quantity__gte=0), name="cart_item_qty_non_negative"),
        ]

    def __str__(self):
        return f"{self.product} × {self.quantity}"

    @property
    def line_total(self):
        return self.product.price * self.quantity
