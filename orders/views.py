import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render

from cart.services import get_cart

from .forms import CheckoutForm
from .models import Order
from .services import CheckoutError, create_order

TOKEN_KEY = "checkout_token"
LAST_ORDER_KEY = "last_order_id"


def _remember_and_redirect(request, order):
    request.session[LAST_ORDER_KEY] = order.pk
    return redirect("orders:success", pk=order.pk)


def checkout(request):
    cart = get_cart(request, create=False)
    token_from_post = request.POST.get("checkout_token", "")

    if request.method == "POST":
        # Повторная отправка той же формы (двойной клик / F5) -> показываем уже созданный заказ
        existing = None
        try:
            existing = Order.objects.filter(checkout_token=uuid.UUID(token_from_post)).first()
        except ValueError:
            pass
        if existing and (existing.pk == request.session.get(LAST_ORDER_KEY)
                         or (request.user.is_authenticated and existing.user_id == request.user.pk)):
            return _remember_and_redirect(request, existing)

    if cart is None or not cart.items.exists():
        messages.info(request, "Ваша корзина пуста.")
        return redirect("cart:detail")

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if token_from_post != request.session.get(TOKEN_KEY):
            messages.error(request, "Сессия оформления устарела. Проверьте данные и отправьте форму ещё раз.")
            request.session[TOKEN_KEY] = str(uuid.uuid4())
            return render(request, "orders/checkout.html",
                          {"form": form, "cart": cart, "token": request.session[TOKEN_KEY]})
        if form.is_valid():
            try:
                order = create_order(cart, request.user, form.cleaned_data, uuid.UUID(token_from_post))
            except CheckoutError as error:
                if error.drop_coupon:
                    cart.coupon = None
                    cart.save(update_fields=["coupon"])
                messages.error(request, error.message)
                return redirect("cart:detail")
            except IntegrityError:  # гонка: параллельный запрос с тем же токеном
                order = Order.objects.filter(checkout_token=uuid.UUID(token_from_post)).first()
                if order is None:
                    raise
            request.session.pop(TOKEN_KEY, None)
            return _remember_and_redirect(request, order)
        messages.error(request, "Проверьте правильность заполнения формы.")
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {"first_name": request.user.first_name, "last_name": request.user.last_name,
                       "email": request.user.email}
        form = CheckoutForm(initial=initial)
        request.session[TOKEN_KEY] = str(uuid.uuid4())

    return render(request, "orders/checkout.html",
                  {"form": form, "cart": cart, "token": request.session.get(TOKEN_KEY)})


def success(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items"), pk=pk)
    is_owner = request.user.is_authenticated and order.user_id == request.user.pk
    if not (is_owner or request.session.get(LAST_ORDER_KEY) == order.pk):
        return redirect("core:home")
    return render(request, "orders/success.html", {"order": order})


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")
    page = Paginator(orders, 10).get_page(request.GET.get("page"))
    return render(request, "orders/order_history.html", {"page": page})


@login_required
def order_detail(request, pk):
    # Доступ только к собственным заказам: чужой заказ -> 404
    order = get_object_or_404(Order.objects.prefetch_related("items"), pk=pk, user=request.user)
    return render(request, "orders/order_detail.html", {"order": order})
