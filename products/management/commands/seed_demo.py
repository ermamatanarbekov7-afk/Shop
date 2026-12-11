"""Заполняет магазин демо-данными: категории, товары с картинками, промокоды."""
import random
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from coupons.models import Coupon
from products.models import Category, Product, ProductImage

CATALOG = {
    "Электроника": ["Беспроводные наушники", "Умные часы", "Портативная колонка", "Powerbank 20000", "Веб-камера Full HD"],
    "Одежда": ["Худи оверсайз", "Футболка базовая", "Куртка демисезонная", "Джинсы прямые", "Кроссовки городские"],
    "Дом и кухня": ["Кофеварка", "Набор сковород", "Плед флисовый", "Настольная лампа", "Термокружка"],
    "Спорт": ["Коврик для йоги", "Гантели 2×5 кг", "Скакалка скоростная", "Фитнес-браслет", "Рюкзак спортивный"],
}
SLUGS = {"Электроника": "electronics", "Одежда": "clothing", "Дом и кухня": "home-kitchen", "Спорт": "sport"}
PALETTES = [("#6366f1", "#a5b4fc"), ("#0ea5e9", "#7dd3fc"), ("#10b981", "#6ee7b7"),
            ("#f59e0b", "#fcd34d"), ("#ec4899", "#f9a8d4"), ("#8b5cf6", "#c4b5fd")]


def make_image(rng, size=(800, 800)):
    """Простая градиентная картинка с геометрией (без текста, чтобы не зависеть от шрифтов)."""
    c1, c2 = rng.choice(PALETTES)
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    for y in range(size[1]):
        t = y / size[1]
        draw.line([(0, y), (size[0], y)], fill=tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3)))
    for _ in range(4):
        r = rng.randint(60, 220)
        x, y = rng.randint(0, size[0]), rng.randint(0, size[1])
        draw.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255), width=6)
    buf = BytesIO()
    img.save(buf, "JPEG", quality=82)
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = "Создаёт демо-категории, товары и промокоды."

    def handle(self, *args, **options):
        rng = random.Random(42)
        created = 0
        for cat_name, names in CATALOG.items():
            category, _ = Category.objects.get_or_create(
                slug=SLUGS[cat_name],
                defaults={"name": cat_name, "description": f"Лучшие товары: {cat_name.lower()}."},
            )
            if not category.image:
                category.image.save("cat.jpg", make_image(rng, (600, 400)), save=True)
            for idx, name in enumerate(names):
                slug = f"{category.slug}-{idx + 1}"
                if Product.objects.filter(slug=slug).exists():
                    continue
                price = Decimal(rng.randrange(5, 120)) * 100 + Decimal("90")
                has_discount = rng.random() < 0.4
                product = Product(
                    name=name, slug=slug, category=category,
                    description=f"{name} — отличное качество и доступная цена.\n\nГарантия 12 месяцев, быстрая доставка по городу.",
                    price=price,
                    old_price=(price * Decimal("1.25")).quantize(Decimal("1")) if has_discount else None,
                    stock=rng.choice([0, 3, 8, 15, 40, 100]) if idx else 25,
                    is_featured=rng.random() < 0.35,
                )
                product.image.save(f"{slug}.jpg", make_image(rng), save=False)
                product.save()
                for _ in range(rng.randint(1, 2)):
                    extra = ProductImage(product=product)
                    extra.image.save(f"{slug}-x.jpg", make_image(rng), save=True)
                created += 1
        now = timezone.now()
        Coupon.objects.get_or_create(code="WELCOME10", defaults={
            "discount_type": Coupon.PERCENT, "value": Decimal("10"),
            "valid_from": now - timedelta(days=1), "valid_to": now + timedelta(days=365)})
        Coupon.objects.get_or_create(code="MINUS500", defaults={
            "discount_type": Coupon.FIXED, "value": Decimal("500"), "min_order_amount": Decimal("3000"),
            "max_uses": 100, "valid_from": now - timedelta(days=1), "valid_to": now + timedelta(days=365)})
        self.stdout.write(self.style.SUCCESS(f"Готово: добавлено товаров — {created}. Промокоды: WELCOME10, MINUS500."))
