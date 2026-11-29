from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Tag


class ProductQuerySetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Audio", slug="audio")
        cls.a = Tag.objects.create(name="a", slug="a")
        cls.b = Tag.objects.create(name="b", slug="b")
        cls.both = cls.make(category, "both", [cls.a, cls.b])
        cls.only_a = cls.make(category, "only_a", [cls.a])
        cls.none = cls.make(category, "none", [])

    @staticmethod
    def make(category, name, tags):
        product = Product.objects.create(
            name=name, description=name, price=1, category=category
        )
        product.tags.set(tags)
        return product

    def test_any_returns_each_product_once(self):
        found = Product.objects.with_tags([self.a, self.b])
        self.assertCountEqual(found, [self.both, self.only_a])

    def test_all_requires_every_tag(self):
        found = Product.objects.with_tags([self.a, self.b], "all")
        self.assertEqual(list(found), [self.both])


class ProductModelTests(TestCase):
    def test_category_in_use_cannot_be_deleted(self):
        category = Category.objects.create(name="Audio", slug="audio")
        Product.objects.create(
            name="Speaker",
            description="A speaker",
            price=10,
            category=category
        )

        with self.assertRaises(ProtectedError):
            category.delete()

    def assertInvalidField(self, field, **values):
        data = {
            "name": "Speaker",
            "description": "A speaker",
            "price": Decimal("10.00"),
            "category": Category.objects.create(name="Audio", slug="audio"),
            **values,
        }
        with self.assertRaises(ValidationError) as caught:
            Product(**data).full_clean()
        self.assertEqual(list(caught.exception.message_dict), [field])

    def test_description_is_required(self):
        self.assertInvalidField("description", description="")

    def test_price_is_required(self):
        self.assertInvalidField("price", price=None)

    def test_price_cannot_be_negative(self):
        self.assertInvalidField("price", price=Decimal("-0.01"))

    def test_database_rejects_negative_price_without_validation(self):
        category = Category.objects.create(name="Audio", slug="audio")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.create(
                name="Speaker", description="A speaker",
                price=Decimal("-1"), category=category,
            )


class UniqueNameTests(TestCase):
    def test_names_are_unique_ignoring_case(self):
        Category.objects.create(name="Vehicles", slug="vehicles")
        Tag.objects.create(name="Wireless", slug="wireless")
        for duplicate in (
            Category(name="vehicles", slug="other-vehicles"),
            Tag(name="WIRELESS", slug="other-wireless"),
        ):
            with self.subTest(model=type(duplicate).__name__):
                with self.assertRaises(ValidationError) as caught:
                    duplicate.full_clean()
                self.assertEqual(list(caught.exception.message_dict), ["__all__"])


class SampleDataTests(TestCase):
    fixtures = ["sample_data"]

    def test_fixture_meets_minimums_and_every_row_is_valid(self):
        for model, minimum in ((Category, 5), (Tag, 10), (Product, 20)):
            with self.subTest(model=model.__name__):
                self.assertGreaterEqual(model.objects.count(), minimum)
                for row in model.objects.all():
                    row.full_clean()


class ProductListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.audio = Category.objects.create(name="Audio", slug="audio")
        cls.kitchen = Category.objects.create(name="Kitchen", slug="kitchen")
        cls.wireless = Tag.objects.create(name="wireless", slug="cordless")
        cls.portable = Tag.objects.create(name="portable", slug="waterproof")

        cls.speaker = cls.make_product(
            "Speaker", "Compact Bluetooth speaker", cls.audio,
            [cls.wireless, cls.portable],
        )
        cls.headphones = cls.make_product(
            "Headphones", "Over-ear set with a cable", cls.audio, []
        )
        cls.blender = cls.make_product(
            "Blender", "Compact blender for smoothies", cls.kitchen,
            [cls.portable],
        )

    @staticmethod
    def make_product(name, description, category, tags):
        product = Product.objects.create(
            name=name,
            description=description,
            price=Decimal("19.50"),
            category=category,
        )
        product.tags.set(tags)
        return product

    def search(self, **params):
        return self.client.get(reverse("product_list"), params)

    def assertProducts(self, response, expected):
        # A list comparison, so a product returned twice fails the test.
        self.assertEqual(
            list(response.context["products"]),
            sorted(expected, key=lambda p: p.name),
        )

    def test_no_filters_lists_every_product(self):
        self.assertProducts(
            self.search(), [self.speaker, self.headphones, self.blender]
        )

    def test_search_matches_description_ignoring_case(self):
        self.assertProducts(
            self.search(q="COMPACT"), [self.speaker, self.blender]
        )

    def test_search_does_not_match_name_only(self):
        # "Headphones" is in that product's name but not in its description.
        self.assertProducts(self.search(q="Headphones"), [])

    def test_filter_by_category(self):
        self.assertProducts(
            self.search(category=self.audio.pk),
            [self.speaker, self.headphones],
        )

    def test_filter_by_one_tag(self):
        self.assertProducts(
            self.search(tags=[self.portable.pk]),
            [self.speaker, self.blender],
        )

    def test_several_tags_match_any_without_duplicates(self):
        self.assertProducts(
            self.search(tags=[self.wireless.pk, self.portable.pk]),
            [self.speaker, self.blender],
        )

    def test_several_tags_match_all(self):
        self.assertProducts(
            self.search(
                tags=[self.wireless.pk, self.portable.pk], tag_match="all"
            ),
            [self.speaker],
        )

    def test_tag_match_defaults_to_any_selected(self):
        response = self.search()

        self.assertContains(response, 'value="any" id="id_tag_match_0" checked')

    def test_search_category_and_tags_combine(self):
        # Together with the blender (wrong category), each product here fails
        # exactly one filter, so ignoring any filter adds a result.
        self.make_product("Radio", "Pocket radio", self.audio, [self.portable])
        self.make_product("Amplifier", "Compact amplifier", self.audio, [])

        response = self.search(
            q="compact", category=self.audio.pk, tags=[self.portable.pk]
        )

        self.assertProducts(response, [self.speaker])

    def test_no_match_shows_message(self):
        response = self.search(q="nothing like this")

        self.assertProducts(response, [])
        self.assertContains(response, "No products match")

    def test_invalid_filter_shows_error_instead_of_unfiltered_results(self):
        for params in ({"category": "999"}, {"category": "abc"}, {"tags": "abc"}):
            with self.subTest(params=params):
                response = self.search(**params)

                self.assertEqual(response.status_code, 200)
                self.assertProducts(response, [])
                self.assertTrue(response.context["form"].errors)

    def test_form_keeps_submitted_values(self):
        response = self.search(q="compact", tags=[self.portable.pk])

        self.assertContains(response, 'value="compact"')
        self.assertContains(
            response,
            f'<input type="checkbox" name="tags" value="{self.portable.pk}" '
            'id="id_tags_0" checked>',
            html=True,
        )

    def test_results_show_price_with_two_decimals(self):
        self.assertContains(self.search(q="blender"), "<td>$19.50</td>", html=True)

    def test_query_count_does_not_grow_with_products(self):
        # count, category choices, tag choices, products (+category join), tags prefetch
        with self.assertNumQueries(5):
            self.search()

    def test_results_are_paginated_and_links_keep_filters(self):
        with patch("catalog.views.PAGE_SIZE", 2):
            first = self.search(q="e")
            second = self.search(q="e", page=2)
            beyond = self.search(q="e", page=99)
        self.assertEqual(first.context["products"].paginator.count, 3)
        self.assertEqual(
            [p.name for p in first.context["products"]], ["Blender", "Headphones"]
        )
        self.assertContains(first, "q=e&amp;page=2")
        self.assertEqual([p.name for p in second.context["products"]], ["Speaker"])
        self.assertContains(second, "q=e&amp;page=1")
        # out-of-range pages clamp to the last page instead of erroring
        self.assertEqual([p.name for p in beyond.context["products"]], ["Speaker"])

    def test_invalid_page_numbers_do_not_error(self):
        # non-integers give the first page; out-of-range values the last
        expected = {"abc": 1, "": 1, "0": 2, "-1": 2}
        with patch("catalog.views.PAGE_SIZE", 2):
            for page, number in expected.items():
                with self.subTest(page=page):
                    response = self.search(q="e", page=page)

                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.context["products"].number, number)

    def test_no_pager_when_results_fit_on_one_page(self):
        response = self.search()

        self.assertNotContains(response, 'aria-label="Pagination"')

    def test_pager_links_keep_repeated_params_without_duplicating_page(self):
        with patch("catalog.views.PAGE_SIZE", 1):
            response = self.search(
                tags=[self.wireless.pk, self.portable.pk], page=1
            )

        self.assertContains(
            response,
            f"tags={self.wireless.pk}&amp;tags={self.portable.pk}&amp;page=2",
        )
        self.assertNotContains(response, "page=1&amp;page=2")

    def test_equal_names_keep_a_stable_order_across_pages(self):
        for _ in range(3):
            self.make_product("Twin", "Same name", self.audio, [])
        with patch("catalog.views.PAGE_SIZE", 2):
            seen = [
                p.pk
                for page in (1, 2)
                for p in self.search(q="same", page=page).context["products"]
            ]
        self.assertEqual(len(seen), len(set(seen)))

    def test_page_ordering_ends_with_pk(self):
        products = self.search().context["products"]
        self.assertEqual(products.paginator.object_list.query.order_by, ("name", "pk"))


class AdminTests(TestCase):
    def setUp(self):
        self.client.force_login(
            User.objects.create_superuser("admin-test", password=None)
        )

    def test_product_can_be_added_through_admin(self):
        category = Category.objects.create(name="Audio", slug="audio")
        tag = Tag.objects.create(name="portable")

        response = self.client.post(
            reverse("admin:catalog_product_add"),
            {
                "name": "Radio",
                "description": "A small radio",
                "price": "24.99",
                "category": category.pk,
                "tags": [tag.pk],
            },
        )

        self.assertRedirects(response,
                             reverse("admin:catalog_product_changelist"))
        product = Product.objects.get(name="Radio")
        self.assertEqual(product.price, Decimal("24.99"))
        self.assertEqual(list(product.tags.all()), [tag])

    def test_admin_product_list_shows_price(self):
        category = Category.objects.create(name="Audio", slug="audio")
        Product.objects.create(
            name="Radio",
            description="A small radio",
            price=24,
            category=category
        )

        response = self.client.get(reverse("admin:catalog_product_changelist"))

        self.assertContains(response, "column-price")
        self.assertContains(response, "column-updated_at")

    def test_admin_pages_load(self):
        for model in ("category", "tag", "product"):
            for page in ("changelist", "add"):
                with self.subTest(model=model, page=page):
                    url = reverse(f"admin:catalog_{model}_{page}")
                    self.assertEqual(self.client.get(url).status_code, 200)
