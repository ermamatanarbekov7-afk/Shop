from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cart.models import Cart
from coupons.models import Coupon
from orders.models import Order
from products.models import Category, Product

User = get_user_model()

ORDER_DATA = {"first_name": "Айбек", "last_name": "Эшматов", "phone": "+996 555 111 222",
              "email": "a@example.com", "city": "Ош", "address": "ул. Ленина 1", "comment": "",
              "payment_method": "cod"}


class ShopFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Category.objects.create(name="Тест", slug="test")
        cls.p1 = Product.objects.create(name="Чайник", slug="kettle", category=cls.cat, price=Decimal("1000"),
                                        old_price=Decimal("1500"), stock=5)
        cls.p2 = Product.objects.create(name="Лампа", slug="lamp", category=cls.cat, price=Decimal("250.50"),
                                        stock=1)
        cls.hidden = Product.objects.create(name="Скрыт", slug="hidden", category=cls.cat, price=10, stock=3,
                                            is_active=False)
        now = timezone.now()
        cls.coupon = Coupon.objects.create(code="TEN", discount_type="percent", value=10, max_uses=1,
                                           valid_from=now - timedelta(days=1), valid_to=now + timedelta(days=1))

    def add(self, product, qty=1):
        return self.client.post(reverse("cart:add", args=[product.pk]), {"quantity": qty})

    def checkout(self, **extra):
        self.client.get(reverse("orders:checkout"))
        token = self.client.session["checkout_token"]
        return self.client.post(reverse("orders:checkout"), {**ORDER_DATA, "checkout_token": token, **extra})

    def test_pages_render(self):
        for url in [reverse("core:home"), reverse("products:catalog"), self.p1.get_absolute_url(),
                    reverse("cart:detail"), reverse("accounts:login"), reverse("accounts:register")]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get(self.hidden.get_absolute_url()).status_code, 404)

    def test_catalog_filters_and_search(self):
        r = self.client.get(reverse("products:catalog"), {"q": "ЧАЙ"})
        self.assertEqual(r.context["total_found"], 1)
        r = self.client.get(reverse("products:catalog"), {"min_price": "500"})
        self.assertEqual(r.context["total_found"], 1)
        r = self.client.get(reverse("products:catalog"), {"sort": "price_asc", "category": "test"})
        self.assertEqual([p.slug for p in r.context["page"]], ["lamp", "kettle"])

    def test_cart_limits_and_validation(self):
        self.add(self.p1, 99)  # больше остатка -> урезается
        self.assertEqual(Cart.objects.get().items.get().quantity, 5)
        self.add(self.p1, -3)  # отрицательное количество отклоняется
        self.assertEqual(Cart.objects.get().items.get().quantity, 5)
        self.add(self.hidden)  # неактивный товар
        self.assertEqual(Cart.objects.get().items.count(), 1)

    def test_totals_and_coupon(self):
        self.add(self.p1, 2)
        self.add(self.p2, 1)
        self.client.post(reverse("cart:coupon_apply"), {"code": "ten"})
        cart = Cart.objects.get()
        self.assertEqual(cart.subtotal(), Decimal("2250.50"))
        self.assertEqual(cart.discount(), Decimal("225.05"))
        self.assertEqual(cart.total(), Decimal("2025.45"))

    def test_checkout_creates_order_and_protects_from_duplicates(self):
        self.add(self.p1, 2)
        self.client.post(reverse("cart:coupon_apply"), {"code": "TEN"})
        response = self.checkout()
        order = Order.objects.get()
        self.assertRedirects(response, reverse("orders:success", args=[order.pk]))
        self.assertEqual(order.total_price, Decimal("1800.00"))
        item = order.items.get()
        self.assertEqual((item.product_name, item.price, item.quantity), ("Чайник", Decimal("1000"), 2))
        self.p1.refresh_from_db(); self.coupon.refresh_from_db()
        self.assertEqual(self.p1.stock, 3)
        self.assertEqual(self.coupon.used_count, 1)
        self.assertFalse(Cart.objects.get().items.exists())
        # повторная отправка той же формы не создаёт второй заказ
        token = Order.objects.get().checkout_token
        self.client.post(reverse("orders:checkout"), {**ORDER_DATA, "checkout_token": str(token)})
        self.assertEqual(Order.objects.count(), 1)

    def test_price_change_after_adding_uses_current_price(self):
        self.add(self.p1, 1)
        Product.objects.filter(pk=self.p1.pk).update(price=Decimal("1200"))
        self.checkout()
        self.assertEqual(Order.objects.get().total_price, Decimal("1200"))

    def test_out_of_stock_blocks_checkout(self):
        self.add(self.p2, 1)
        Product.objects.filter(pk=self.p2.pk).update(stock=0)
        self.checkout()
        self.assertEqual(Order.objects.count(), 0)

    def test_orders_are_private(self):
        owner = User.objects.create_user("owner", "o@example.com", "pass12345!")
        other = User.objects.create_user("other", "x@example.com", "pass12345!")
        order = Order.objects.create(user=owner, total_price=1, **{k: v for k, v in ORDER_DATA.items()})
        self.client.force_login(other)
        self.assertEqual(self.client.get(order.get_absolute_url()).status_code, 404)
        self.client.force_login(owner)
        self.assertEqual(self.client.get(order.get_absolute_url()).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(order.get_absolute_url()).status_code, 302)

    def test_register_login_and_cart_merge(self):
        self.add(self.p1, 2)
        r = self.client.post(reverse("accounts:register"), {
            "username": "newuser", "email": "n@example.com", "password1": "Str0ng-pass!x",
            "password2": "Str0ng-pass!x"})
        self.assertEqual(r.status_code, 302)
        r = self.client.get(reverse("cart:detail"))
        self.assertEqual(r.context["cart"].count(), 2)
        self.assertEqual(Cart.objects.filter(user__username="newuser").count(), 1)
        r = self.client.post(reverse("accounts:profile"), {"first_name": "Н", "last_name": "У", "email": "n2@example.com"})
        self.assertEqual(User.objects.get(username="newuser").email, "n2@example.com")

    def test_no_javascript_in_pages(self):
        html = self.client.get(reverse("core:home")).content.decode().lower()
        self.assertNotIn("<script", html)
