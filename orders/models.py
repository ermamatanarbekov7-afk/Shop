from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse

phone_validator = RegexValidator(r"^\+?[0-9\s\-()]{7,20}$", "Введите корректный номер телефона.")


class Order(models.Model):
    NEW, PROCESSING, SHIPPED, DELIVERED, CANCELLED = "new", "processing", "shipped", "delivered", "cancelled"
    STATUS_CHOICES = [
        (NEW, "Новый"),
        (PROCESSING, "В обработке"),
        (SHIPPED, "Отправлен"),
        (DELIVERED, "Доставлен"),
        (CANCELLED, "Отменён"),
    ]
    COD, CARD, TRANSFER = "cod", "card", "transfer"
    PAYMENT_CHOICES = [
        (COD, "Наличными при получении"),
        (CARD, "Картой при получении"),
        (TRANSFER, "Банковский перевод"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Пользователь", null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="orders")
    first_name = models.CharField("Имя", max_length=100)
    last_name = models.CharField("Фамилия", max_length=100)
    phone = models.CharField("Телефон", max_length=25, validators=[phone_validator])
    email = models.EmailField("Email")
    city = models.CharField("Город", max_length=100)
    address = models.CharField("Адрес доставки", max_length=255)
    comment = models.TextField("Комментарий", blank=True, max_length=1000)
    subtotal = models.DecimalField("Сумма товаров", max_digits=12, decimal_places=2, default=Decimal("0"))
    discount_amount = models.DecimalField("Скидка", max_digits=12, decimal_places=2, default=Decimal("0"))
    coupon = models.ForeignKey("coupons.Coupon", verbose_name="Промокод", null=True, blank=True,
                               on_delete=models.SET_NULL, related_name="orders")
    coupon_code = models.CharField("Код промокода", max_length=40, blank=True)
    total_price = models.DecimalField("Итого", max_digits=12, decimal_places=2,
                                      validators=[MinValueValidator(Decimal("0"))])
    status = models.CharField("Статус", max_length=15, choices=STATUS_CHOICES, default=NEW)
    payment_method = models.CharField("Способ оплаты", max_length=10, choices=PAYMENT_CHOICES, default=COD)
    # Токен защиты от повторной отправки формы (уникален в БД)
    checkout_token = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Заказ №{self.pk}"

    def get_absolute_url(self):
        return reverse("orders:detail", kwargs={"pk": self.pk})

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class OrderItem(models.Model):
    order = models.ForeignKey(Order, verbose_name="Заказ", on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("products.Product", verbose_name="Товар", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="order_items")
    product_name = models.CharField("Название на момент покупки", max_length=200)
    price = models.DecimalField("Цена на момент покупки", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField("Количество")

    class Meta:
        verbose_name = "позиция заказа"
        verbose_name_plural = "позиции заказа"

    def __str__(self):
        return f"{self.product_name} × {self.quantity}"

    @property
    def line_total(self):
        return self.price * self.quantity
