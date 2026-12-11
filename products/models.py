import os
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.urls import reverse

IMAGE_EXTENSIONS = FileExtensionValidator(["jpg", "jpeg", "png", "webp"])


def _random_path(folder, filename):
    """Случайное имя файла: исключает перезапись и небезопасные имена."""
    ext = os.path.splitext(filename)[1].lower()
    return f"{folder}/{uuid.uuid4().hex}{ext}"


def category_image_path(instance, filename):
    return _random_path("categories", filename)


def product_image_path(instance, filename):
    return _random_path("products", filename)


def validate_image_size(image):
    limit = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    if image.size > limit:
        raise ValidationError(f"Размер изображения не должен превышать {settings.MAX_IMAGE_SIZE_MB} МБ.")


class Category(models.Model):
    name = models.CharField("Название", max_length=120, unique=True)
    slug = models.SlugField("Слаг", max_length=140, unique=True)
    description = models.TextField("Описание", blank=True)
    image = models.ImageField("Изображение", upload_to=category_image_path, blank=True,
                              validators=[IMAGE_EXTENSIONS, validate_image_size])

    class Meta:
        verbose_name = "категория"
        verbose_name_plural = "категории"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return f"{reverse('products:catalog')}?category={self.slug}"


class ProductQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def popular(self):
        """Самые продаваемые (по сумме проданных штук), затем самые свежие."""
        return self.annotate(sold=Sum("order_items__quantity")).order_by("-sold", "-created_at")


class Product(models.Model):
    name = models.CharField("Название", max_length=200)
    slug = models.SlugField("Слаг", max_length=220, unique=True)
    category = models.ForeignKey(Category, verbose_name="Категория", on_delete=models.PROTECT,
                                 related_name="products")
    description = models.TextField("Описание", blank=True)
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    old_price = models.DecimalField("Старая цена", max_digits=10, decimal_places=2, null=True, blank=True,
                                    validators=[MinValueValidator(Decimal("0.01"))])
    image = models.ImageField("Главное фото", upload_to=product_image_path, blank=True,
                              validators=[IMAGE_EXTENSIONS, validate_image_size])
    stock = models.PositiveIntegerField("Остаток на складе", default=0)
    is_active = models.BooleanField("Показывать на сайте", default=True)
    is_featured = models.BooleanField("Рекомендуемый", default=False)
    created_at = models.DateTimeField("Дата добавления", auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = "товар"
        verbose_name_plural = "товары"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["is_active", "-created_at"]),
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["price"]),
            models.Index(fields=["is_featured"]),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        if self.old_price is not None and self.price is not None and self.old_price <= self.price:
            raise ValidationError({"old_price": "Старая цена должна быть больше текущей."})

    def get_absolute_url(self):
        return reverse("products:detail", kwargs={"slug": self.slug})

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return int((self.old_price - self.price) / self.old_price * 100)
        return 0

    def gallery(self):
        """Все фото товара: главное + дополнительные (используйте prefetch_related('images'))."""
        urls = [self.image.url] if self.image else []
        urls += [img.image.url for img in self.images.all()]
        return urls


class ProductImage(models.Model):
    product = models.ForeignKey(Product, verbose_name="Товар", on_delete=models.CASCADE, related_name="images")
    image = models.ImageField("Фото", upload_to=product_image_path,
                              validators=[IMAGE_EXTENSIONS, validate_image_size])
    position = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "фото товара"
        verbose_name_plural = "фото товара"
        ordering = ["position", "id"]

    def __str__(self):
        return f"Фото #{self.pk} — {self.product}"
