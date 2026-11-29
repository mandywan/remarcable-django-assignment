from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef
from django.shortcuts import render

from .forms import ProductFilterForm
from .models import Product

ProductTag = Product.tags.through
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
            if form.cleaned_data["tag_match"] == "all":
                for tag in tags:
                    products = products.filter(
                        Exists(
                            ProductTag.objects.filter(
                                product=OuterRef("pk"),
                                tag=tag
                            )
                        )
                    )
            else:
                products = products.filter(
                    Exists(
                        ProductTag.objects.filter(
                            product=OuterRef("pk"),
                            tag__in=tags
                        )
                    )
                )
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
