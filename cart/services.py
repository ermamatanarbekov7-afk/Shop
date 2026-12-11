from .models import Cart

SESSION_KEY = "cart_id"


def get_cart(request, create=True):
    """Возвращает корзину текущего посетителя.

    Гость: id корзины хранится в сессии. Авторизованный: корзина привязана к пользователю,
    а гостевая корзина (если была) автоматически сливается с ней.
    """
    if request.user.is_authenticated:
        if create:
            cart, _ = Cart.objects.select_related("coupon").get_or_create(user=request.user)
        else:
            cart = Cart.objects.select_related("coupon").filter(user=request.user).first()
        guest_id = request.session.get(SESSION_KEY)
        if guest_id:
            guest = Cart.objects.filter(pk=guest_id, user__isnull=True).first()
            if guest:
                if cart is None:
                    cart = Cart.objects.create(user=request.user)
                cart.merge_from(guest)
            request.session.pop(SESSION_KEY, None)
        return cart

    cart_id = request.session.get(SESSION_KEY)
    cart = Cart.objects.select_related("coupon").filter(pk=cart_id, user__isnull=True).first() if cart_id else None
    if cart is None and create:
        cart = Cart.objects.create()
        request.session[SESSION_KEY] = cart.pk
    return cart
