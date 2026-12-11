from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from coupons.models import Coupon
from products.models import Product

from .forms import AddToCartForm, CouponForm, UpdateCartForm
from .models import CartItem
from .services import get_cart


def _safe_next(request, default="cart:detail"):
    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()},
                                                  require_https=request.is_secure()):
        return redirect(target)
    return redirect(default)


def cart_detail(request):
    cart = get_cart(request, create=False)
    problem = cart.coupon_problem() if cart else None
    if problem:
        messages.warning(request, f"Промокод не применяется: {problem}")
    return render(request, "cart/cart_detail.html", {"cart": cart, "coupon_problem": problem})


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product.objects.active(), pk=product_id)
    form = AddToCartForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Укажите корректное количество (от 1).")
        return _safe_next(request)
    if product.stock < 1:
        messages.error(request, f"«{product.name}» нет в наличии.")
        return _safe_next(request)

    cart = get_cart(request)
    item, _ = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": 0})
    wanted = item.quantity + form.cleaned_data["quantity"]
    item.quantity = min(wanted, product.stock)
    item.save(update_fields=["quantity"])
    if wanted > product.stock:
        messages.warning(request, f"На складе только {product.stock} шт. «{product.name}» — количество скорректировано.")
    else:
        messages.success(request, f"«{product.name}» добавлен в корзину.")
    return _safe_next(request)


@require_POST
def cart_update(request, item_id):
    cart = get_cart(request, create=False)
    item = get_object_or_404(CartItem.objects.select_related("product"), pk=item_id, cart=cart)
    form = UpdateCartForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Некорректное количество.")
        return redirect("cart:detail")
    qty = form.cleaned_data["quantity"]
    if qty == 0:
        item.delete()
        messages.info(request, "Товар удалён из корзины.")
    else:
        if qty > item.product.stock:
            qty = item.product.stock
            messages.warning(request, f"Доступно только {qty} шт.")
        if qty == 0:
            item.delete()
        else:
            item.quantity = qty
            item.save(update_fields=["quantity"])
            messages.success(request, "Количество обновлено.")
    return redirect("cart:detail")


@require_POST
def cart_remove(request, item_id):
    cart = get_cart(request, create=False)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    item.delete()
    messages.info(request, "Товар удалён из корзины.")
    return redirect("cart:detail")


@require_POST
def coupon_apply(request):
    cart = get_cart(request, create=False)
    form = CouponForm(request.POST)
    if cart is None or not cart.items.exists():
        messages.error(request, "Сначала добавьте товары в корзину.")
    elif not form.is_valid():
        messages.error(request, "Введите промокод.")
    else:
        code = form.cleaned_data["code"].strip().upper()
        coupon = Coupon.objects.filter(code=code).first()
        if coupon is None:
            messages.error(request, "Такого промокода не существует.")
        elif (problem := coupon.error_for(cart.subtotal())):
            messages.error(request, problem)
        else:
            cart.coupon = coupon
            cart.save(update_fields=["coupon"])
            messages.success(request, f"Промокод {coupon.code} применён.")
    return redirect("cart:detail")


@require_POST
def coupon_remove(request):
    cart = get_cart(request, create=False)
    if cart and cart.coupon_id:
        cart.coupon = None
        cart.save(update_fields=["coupon"])
        messages.info(request, "Промокод удалён.")
    return redirect("cart:detail")
