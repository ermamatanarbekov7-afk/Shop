from django import forms

from .models import Category


class CatalogFilterForm(forms.Form):
    SORT_CHOICES = [
        ("new", "Сначала новые"),
        ("price_asc", "Сначала дешёвые"),
        ("price_desc", "Сначала дорогие"),
    ]
    q = forms.CharField(label="Поиск", required=False, max_length=100)
    category = forms.ModelChoiceField(label="Категория", queryset=Category.objects.all(), required=False,
                                      to_field_name="slug", empty_label="Все категории")
    min_price = forms.DecimalField(label="Цена от", required=False, min_value=0, decimal_places=2, max_digits=10)
    max_price = forms.DecimalField(label="Цена до", required=False, min_value=0, decimal_places=2, max_digits=10)
    sort = forms.ChoiceField(label="Сортировка", choices=SORT_CHOICES, required=False)

    def clean(self):
        data = super().clean()
        low, high = data.get("min_price"), data.get("max_price")
        if low is not None and high is not None and low > high:
            self.add_error("max_price", "Максимальная цена меньше минимальной.")
        return data
