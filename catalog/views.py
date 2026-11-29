from django.core.paginator import Paginator
from django.shortcuts import render

from .forms import ProductFilterForm
from .models import Product

PAGE_SIZE = 25


def product_list(request):
    data = request.GET.copy()
    data.setdefault("tag_match", "any")
    form = ProductFilterForm(data)

    if form.is_valid():
        products = Product.objects.select_related(
            "category"
        ).prefetch_related("tags")

        query = form.cleaned_data["q"]
        category = form.cleaned_data["category"]
        tags = form.cleaned_data["tags"]

        if query:
            products = products.filter(description__icontains=query)
        if category:
            products = products.filter(category=category)
        if tags:
            products = products.with_tags(tags, form.cleaned_data["tag_match"])
    else:
        products = Product.objects.none()

    paginator = Paginator(products.order_by("name", "pk"), PAGE_SIZE)
    page = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "catalog/product_list.html",
        {"form": form, "products": page, "querystring": params.urlencode()},
    )
