from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

CENT = Decimal("0.01")


class Coupon(models.Model):
    PERCENT = "percent"
    FIXED = "fixed"
    TYPE_CHOICES = [(PERCENT, "Процент (%)"), (FIXED, "Фиксированная сумма")]

    code = models.CharField("Код", max_length=40, unique=True)
    discount_type = models.CharField("Тип скидки", max_length=10, choices=TYPE_CHOICES, default=PERCENT)
    value = models.DecimalField("Размер скидки", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    valid_from = models.DateTimeField("Действует с", default=timezone.now)
    valid_to = models.DateTimeField("Действует до")
    max_uses = models.PositiveIntegerField("Максимум использований", null=True, blank=True,
                                           help_text="Пусто — без ограничений.")
    used_count = models.PositiveIntegerField("Использован раз", default=0, editable=False)
    min_order_amount = models.DecimalField("Минимальная сумма заказа", max_digits=10, decimal_places=2,
                                           default=Decimal("0"), validators=[MinValueValidator(Decimal("0"))])
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        verbose_name = "промокод"
        verbose_name_plural = "промокоды"
        ordering = ["-valid_to"]

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def clean(self):
        if self.discount_type == self.PERCENT and self.value is not None and self.value > 100:
            raise ValidationError({"value": "Процентная скидка не может превышать 100%."})
        if self.valid_from and self.valid_to and self.valid_to <= self.valid_from:
            raise ValidationError({"valid_to": "Дата окончания должна быть позже даты начала."})

    def error_for(self, subtotal):
        """Возвращает текст причины, по которой промокод нельзя применить, или None."""
        now = timezone.now()
        if not self.is_active:
            return "Промокод отключён."
        if now < self.valid_from:
            return "Промокод ещё не начал действовать."
        if now > self.valid_to:
            return "Срок действия промокода истёк."
        if self.max_uses is not None and self.used_count >= self.max_uses:
            return "Лимит использований промокода исчерпан."
        if subtotal < self.min_order_amount:
            return f"Минимальная сумма заказа для промокода — {self.min_order_amount:.0f}."
        return None

    def is_valid(self, subtotal=Decimal("0")):
        return self.error_for(subtotal) is None

    def discount_for(self, subtotal):
        """Сумма скидки (никогда не больше суммы заказа)."""
        if self.discount_type == self.PERCENT:
            amount = (subtotal * self.value / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            amount = self.value
        return min(amount, subtotal)
