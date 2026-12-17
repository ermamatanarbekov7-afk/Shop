"""Заполняет магазин демо-данными: категории, товары с картинками, промокоды."""
import random
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from urllib.request import Request, urlopen

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from coupons.models import Coupon
from products.models import Category, Product, ProductImage

# (название, ключевое слово для поиска фото)
CATALOG = {
    "Электроника": [("Беспроводные наушники", "headphones"), ("Умные часы", "smartwatch"), ("Портативная колонка", "speaker"),
                    ("Powerbank 20000", "powerbank"), ("Веб-камера Full HD", "webcam"), ("Механическая клавиатура", "keyboard"),
                    ("Игровая мышь", "computer,mouse"), ("Монитор 27 дюймов", "monitor"), ("Планшет 10 дюймов", "tablet"),
                    ("Смартфон", "smartphone")],
    "Одежда": [("Худи оверсайз", "hoodie"), ("Футболка базовая", "tshirt"), ("Куртка демисезонная", "jacket"),
               ("Джинсы прямые", "jeans"), ("Кроссовки городские", "sneakers"), ("Рубашка классическая", "shirt"),
               ("Платье летнее", "dress"), ("Шапка вязаная", "beanie"), ("Шарф шерстяной", "scarf"), ("Кепка", "cap")],
    "Дом и кухня": [("Кофеварка", "coffee,machine"), ("Набор сковород", "frying,pan"), ("Плед флисовый", "blanket"),
                    ("Настольная лампа", "desk,lamp"), ("Термокружка", "thermos"), ("Набор ножей", "kitchen,knife"),
                    ("Блендер", "blender"), ("Набор посуды", "dishes"), ("Постельное бельё", "bedding"), ("Чайник электрический", "kettle")],
    "Спорт": [("Коврик для йоги", "yoga,mat"), ("Гантели 2×5 кг", "dumbbells"), ("Скакалка скоростная", "jump,rope"),
              ("Фитнес-браслет", "fitness,tracker"), ("Рюкзак спортивный", "backpack"), ("Футбольный мяч", "soccer,ball"),
              ("Беговые кроссовки", "running,shoes"), ("Эспандер", "resistance,band"), ("Бутылка для воды", "water,bottle"),
              ("Велосипедный шлем", "bicycle,helmet")],
}
PER_CATEGORY = 10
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


def fetch_photo(keyword, lock, size=(800, 800)):
    """Свободное фото по ключевому слову (loremflickr.com, фото Flickr под CC). Если не вышло — градиент."""
    url = f"https://loremflickr.com/{size[0]}/{size[1]}/{keyword}?lock={lock}"
    try:
        with urlopen(Request(url, headers={"User-Agent": "shop-seed/1.0"}), timeout=20) as resp:
            data = resp.read()
        Image.open(BytesIO(data)).verify()
        return ContentFile(data)
    except Exception:
        return None


class Command(BaseCommand):
    help = "Создаёт демо-категории, товары и промокоды."

    def handle(self, *args, **options):
        rng = random.Random(42)
        created = 0
        for cat_name in CATALOG:
            Category.objects.get_or_create(
                slug=SLUGS[cat_name],
                defaults={"name": cat_name, "description": f"Лучшие товары: {cat_name.lower()}."},
            )
        # Все категории из БД (в т.ч. созданные в админке) добираем до PER_CATEGORY товаров
        for category in Category.objects.all():
            if not category.image:
                category.image.save("cat.jpg", make_image(rng, (600, 400)), save=True)
            items = CATALOG.get(category.name) or [(f"{category.name}: товар {i}", "product") for i in range(1, PER_CATEGORY + 1)]
            have = set(category.products.values_list("name", flat=True))
            need = PER_CATEGORY - category.products.count()
            for name, keyword in [i for i in items if i[0] not in have][:max(need, 0)]:
                n = 1
                while Product.objects.filter(slug=f"{category.slug}-{n}").exists():
                    n += 1
                slug = f"{category.slug}-{n}"
                price = Decimal(rng.randrange(5, 120)) * 100 + Decimal("90")
                product = Product(
                    name=name, slug=slug, category=category,
                    description=f"{name} — отличное качество и доступная цена.\n\nГарантия 12 месяцев, быстрая доставка по городу.",
                    price=price,
                    old_price=(price * Decimal("1.25")).quantize(Decimal("1")) if rng.random() < 0.4 else None,
                    stock=rng.choice([3, 8, 15, 40, 100]),
                    is_featured=rng.random() < 0.35,
                )
                product.image.save(f"{slug}.jpg", fetch_photo(keyword, n) or make_image(rng), save=False)
                product.save()
                extra = ProductImage(product=product)
                extra.image.save(f"{slug}-x.jpg", fetch_photo(keyword, n + 100) or make_image(rng), save=True)
                created += 1
        now = timezone.now()
        Coupon.objects.get_or_create(code="WELCOME10", defaults={
            "discount_type": Coupon.PERCENT, "value": Decimal("10"),
            "valid_from": now - timedelta(days=1), "valid_to": now + timedelta(days=365)})
        Coupon.objects.get_or_create(code="MINUS500", defaults={
            "discount_type": Coupon.FIXED, "value": Decimal("500"), "min_order_amount": Decimal("3000"),
            "max_uses": 100, "valid_from": now - timedelta(days=1), "valid_to": now + timedelta(days=365)})
        self.stdout.write(self.style.SUCCESS(f"Готово: добавлено товаров — {created}. Промокоды: WELCOME10, MINUS500."))
