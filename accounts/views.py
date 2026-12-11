from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render

from .forms import ProfileForm, RegisterForm


class ShopLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        return form

    def form_valid(self, form):
        messages.success(self.request, "Вы успешно вошли.")
        return super().form_valid(form)


def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)  # гостевая корзина сольётся с корзиной пользователя автоматически
        messages.success(request, "Регистрация прошла успешно. Добро пожаловать!")
        return redirect("core:home")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные профиля обновлены.")
        return redirect("accounts:profile")
    recent_orders = request.user.orders.prefetch_related("items")[:3]
    return render(request, "accounts/profile.html", {"form": form, "recent_orders": recent_orders})
