from django import forms

from .models import Category, Tag


class ProductFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Description contains"
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        required=False,
        empty_label="All categories"
    )
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all(),
        required=False,
        label="Tags",
        widget=forms.CheckboxSelectMultiple,
    )
    tag_match = forms.ChoiceField(
        choices=[("any", "Any selected tag"), ("all", "All selected tags")],
        initial="any",
        required=False,
        label="Match",
        widget=forms.RadioSelect,
    )
