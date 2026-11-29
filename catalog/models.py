from django.db import models
from django.db.models import Exists, OuterRef
from django.db.models.functions import Lower
from django.core.validators import MinValueValidator


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="category_name_unique_ci",
                violation_error_message="A category with this name already exists.",
            )
        ]

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField(max_length=50)
    slug = models.SlugField(max_length=50, unique=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="tag_name_unique_ci",
                violation_error_message="A tag with this name already exists.",
            )
        ]

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def with_tags(self, tags, match="any"):
        product_tags = Product.tags.through.objects
        if match == "all":
            products = self
            for tag in tags:
                products = products.filter(
                    Exists(product_tags.filter(product=OuterRef("pk"), tag=tag))
                )
            return products
        return self.filter(
            Exists(product_tags.filter(product=OuterRef("pk"), tag__in=tags))
        )


class Product(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(
        "price (GTA $)",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        help_text="Price in in-game dollars (GTA $) for the sample dataset.",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products"
    )
    tags = models.ManyToManyField(Tag, related_name="products", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name="product_price_non_negative",
            )
        ]

    def __str__(self):
        return self.name
