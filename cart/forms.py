from django import forms
from django.conf import settings


class AddToCartForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=settings.CART_MAX_QTY, initial=1)


class UpdateCartForm(forms.Form):
    quantity = forms.IntegerField(min_value=0, max_value=settings.CART_MAX_QTY)


class CouponForm(forms.Form):
    code = forms.CharField(max_length=40)
