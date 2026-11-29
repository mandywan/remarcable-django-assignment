# Product Catalog

A small Django project that models **products, categories, and tags**, with a page where users can search product descriptions and filter by category and tags, combining all three at once.

## Setup

Requires Python 3.12 or newer (Django 6.1 needs it). Developed with Python 3.13 and Django 6.1.

Clone this repository to your machine and change to that directory.

Run these from the project folder (commands are for macOS and Linux):

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata sample_data
python manage.py createsuperuser   # optional, for /admin/
python manage.py runserver
```

In your browser:
- Search page: http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/ (sign in with your superuser)

Results are shown 25 per page, ordered by name with the primary key as a tie-breaker.

Run the tests with:
```bash
python manage.py test
```

## Sample data

`catalog/fixtures/sample_data.json` holds 5 categories (Vehicles, Grooming Services, Clothing, Consumables, Transport Services), 11 tags and 31 products, with prices in GTA $. Load it after `migrate`:

```bash
python manage.py loaddata sample_data
```

Loading is safe to repeat: each row has a fixed primary key, so running it again updates those rows instead of adding duplicates. It also resets any edits you made to those rows. To start over from a clean database, delete `db.sqlite3`, then run `migrate` and `loaddata` again.

The tests load the same file, and check it has at least 5 categories, 10 tags and 20 products, and that every row passes validation.

## Deploying

Settings default to local development (`DEBUG` on, a throwaway key, localhost only). For production, set these environment variables:

```bash
export DJANGO_DEBUG=0
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
export DJANGO_ALLOWED_HOSTS=market.example.com   # comma-separated
python manage.py check --deploy                  # reports no issues
```

With `DJANGO_DEBUG=0` the key is required, and HTTPS redirect, HSTS and secure cookies are switched on. The key that used to be committed in `settings.py` is in git history, so never use it anywhere real.

## Project layout

```
manage.py          Django command-line entry point
requirements.txt   Python dependencies
db.sqlite3         local database, created by `migrate` (not in git)
config/            project configuration
  settings.py      settings
  urls.py          routes "/" to the search page and "admin/" to the admin
  wsgi.py, asgi.py server entry points
catalog/           the app
  models.py        Category, Tag, Product
  admin.py         admin setup for all three models
  forms.py         validates the search and filter values, including the tag match mode
  views.py         builds the product queryset (description, category, tag filters)
  templates/catalog/product_list.html   the search page
  fixtures/sample_data.json             sample data
  migrations/      database schema
  tests.py         model, search page, admin and sample data tests
```


## Models

Defined in `catalog/models.py`. All three are ordered by name by default.

**Category** groups products. Each product belongs to exactly one.
- `name` (unique, case-insensitive), `slug` (unique), `description` (optional)

**Tag** is a short label a product can carry. Products can have many tags, and tags are shared across products.
- `name` (unique, case-insensitive), `slug` (unique)

**Product** is the item being searched and filtered.
- `name`, `description`
- `price`: decimal with 2 places, cannot be negative
- `category`: required foreign key to Category. Deleting a category that still has products is blocked (`PROTECT`). Reverse access: `category.products`
- `tags`: optional many-to-many to Tag. Reverse access: `tag.products`
- `created_at`, `updated_at`: set automatically

### Assumptions & additional notes

- **One category per product (foreign key), many tags (many-to-many).** A category is the single place a product lives, like a shelf. Tags are optional extra labels that cut across categories. Filtering by category narrows results, and tags narrow them further.
- **`PROTECT` on category deletion.** Removing a category that still has products would either delete those products or leave them uncategorised. Blocking the delete makes you move or remove the products first.
- **Tag filtering has two modes, "any" and "all".** The search page lets you match products with any selected tag (the default) or with all selected tags. Each tag is checked with its own `EXISTS` subquery, so a product never appears twice and no `distinct()` is needed.
- **An invalid filter shows an error, not results.** If the submitted values fail validation (for example a category that doesn't exist), the page shows the form errors and an empty list rather than silently ignoring the filter and listing everything.
- **Description search only.** The text box matches `description` (case-insensitive, substring), not `name`.
- **Tags are optional (`blank=True`).** A product doesn't need tags to be valid.
- **Separate `Category` and `Tag` models instead of text fields.** Names are stored once and kept unique ignoring case, so "Vehicles" and "vehicles" cannot both exist. Singular and plural forms ("Vehicle" and "Vehicles") count as different names, so those are left to whoever manages the data. Filter options come from the database, and renaming one updates every product.
- **Unique `name` and `slug` on both.** The name stops duplicates. The slug is a URL-safe form of the name, ready for use in URLs.
- **`DecimalField` for price, with a minimum of 0.** Decimals avoid the rounding errors of floats, and a validator plus a database `CheckConstraint` reject negative prices: the validator gives friendly errors in forms and the admin, and the constraint stops a raw `save()` or query. Prices are in-game dollars (GTA $) for the sample dataset, as the field's help text says.
- **`related_name` of `products`** on both relations, so `category.products` and `tag.products` read naturally.
- **Default ordering by name** on every model, so lists, filter dropdowns and results come out in a stable, alphabetical order without each query asking for it.
- **Timestamps.** `created_at` and `updated_at` are filled in automatically and need no input.


## AI use
I used Claude for setup help, debugging, code review. It provided an example model pattern, `admin.py`, `forms.py`, the view skeleton, URL routing, the HTML template and CSS, and tests. My own work: models, query logic.