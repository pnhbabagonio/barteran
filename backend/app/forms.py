"""Server-side forms. Templates render them; views validate them."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from app.models import Product, Review, UserRole

User = get_user_model()


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=UserRole.choices, initial=UserRole.CUSTOMER)
    company_name = forms.CharField(max_length=120, required=False)
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("role") == UserRole.VENDOR and not (cleaned.get("company_name") or "").strip():
            self.add_error("company_name", "Vendors must provide a company name.")
        return cleaned


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = (
            "name", "category", "description",
            "price", "stock_quantity", "low_stock_threshold", "is_active",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "price": forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
            "stock_quantity": forms.NumberInput(attrs={"min": "0"}),
            "low_stock_threshold": forms.NumberInput(attrs={"min": "0"}),
        }


class StockAdjustForm(forms.Form):
    delta = forms.IntegerField(
        help_text="Positive to restock, negative to reduce.",
    )
    note = forms.CharField(max_length=255, required=False)


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "body")
        widgets = {
            "rating": forms.NumberInput(attrs={"min": "1", "max": "5"}),
            "body": forms.Textarea(attrs={"rows": 3}),
        }
