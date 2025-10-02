from django import forms
import datetime
from .models import VendorProduct, Promotion, STOCK_NOT_AVAILABLE, STOCK_AVAILABLE


class VendorProductForm(forms.ModelForm):
    product_name = forms.CharField(label="Product Name", max_length=500)
    product_description = forms.CharField(
        label="Product Description", widget=forms.Textarea, required=False
    )
    product_image = forms.ImageField(label="Product Image", required=False)

    class Meta:
        model = VendorProduct
        fields = ["quantity", "price"]

    def __init__(self, *args, **kwargs):
        self.instance = kwargs.get("instance")
        super().__init__(*args, **kwargs)
        product = getattr(self.instance, "product", None)
        if product:
            self.fields["product_name"].initial = product.name
            self.fields["product_description"].initial = product.description

    def save(self, commit=True):
        vendor_product = super().save(commit=False)
        product = vendor_product.product

        product.name = self.cleaned_data.get("product_name")
        product.description = self.cleaned_data.get("product_description")

        if self.cleaned_data.get("product_image"):
            product.image = self.cleaned_data["product_image"]

        product.save()

        vendor_product.stock_date = datetime.date.today()

        if commit:
            vendor_product.save()
        return vendor_product


class PromotionForm(forms.ModelForm):
    class Meta:
        model = Promotion
        fields = [
            "promotion_title",
            "promotion_description",
            "start_date",
            "end_date",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make date fields optional in the form
        self.fields['start_date'].required = False
        self.fields['end_date'].required = False

    def save(self, commit=True):
        promotion = super().save(commit=False)
        # Set default dates if not provided
        if not promotion.start_date:
            promotion.start_date = datetime.date.today()
        if not promotion.end_date:
            promotion.end_date = promotion.start_date + datetime.timedelta(days=30)
        if commit:
            promotion.save()
        return promotion
