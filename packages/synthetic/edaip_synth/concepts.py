"""Column concepts: what a column means, how its values are generated, and how people name it.

A concept is the ground truth behind a column. Two columns map to each other exactly when they
carry the same concept. Naming variants cover synonyms, abbreviations and word order; the
naming module adds case and prefix styles on top.
"""

from __future__ import annotations

from dataclasses import dataclass

# kind tells the quality injector which problems make sense for the column.
KINDS = ("id", "fk", "text", "email", "phone", "date", "amount", "int", "category", "postcode", "code")


@dataclass(frozen=True)
class Concept:
    name: str
    entity: str
    kind: str
    names: tuple[tuple[str, ...], ...]  # word lists; the first is the canonical (target) name


def _c(name: str, entity: str, kind: str, *names: str) -> Concept:
    return Concept(name, entity, kind, tuple(tuple(n.split()) for n in names))


CONCEPTS: tuple[Concept, ...] = (
    # customer
    _c(
        "customer_id",
        "customer",
        "id",
        "customer id",
        "customer number",
        "client id",
        "cust id",
        "customer key",
    ),
    _c(
        "first_name",
        "customer",
        "text",
        "first name",
        "given name",
        "forename",
        "fname",
        "customer first name",
    ),
    _c("last_name", "customer", "text", "last name", "surname", "family name", "lname", "customer last name"),
    _c("email", "customer", "email", "email address", "email", "e mail", "contact email", "customer email"),
    _c("phone", "customer", "phone", "phone number", "telephone", "mobile", "contact phone", "phone"),
    _c("city", "customer", "category", "city", "town", "city name", "customer city"),
    _c("postcode", "customer", "postcode", "postal code", "postcode", "zip code", "zip", "post code"),
    _c("signup_date", "customer", "date", "signup date", "registration date", "created date", "joined on"),
    _c(
        "customer_status",
        "customer",
        "category",
        "customer status",
        "status",
        "account status",
        "cust status",
    ),
    _c("birth_date", "customer", "date", "birth date", "date of birth", "dob", "birthday"),
    # order
    _c("order_id", "order", "id", "order id", "order number", "order no", "order key", "ord id"),
    _c(
        "order_customer_id",
        "order",
        "fk",
        "customer id",
        "customer number",
        "buyer id",
        "cust id",
        "client id",
    ),
    _c("order_date", "order", "date", "order date", "ordered at", "purchase date", "order timestamp"),
    _c("ship_date", "order", "date", "ship date", "shipped at", "dispatch date", "shipping date"),
    _c("net_amount", "order", "amount", "net amount", "net total", "amount excl tax", "net value"),
    _c("gross_amount", "order", "amount", "gross amount", "gross total", "amount incl tax", "total amount"),
    _c("currency", "order", "category", "currency code", "currency", "ccy", "currency iso"),
    _c(
        "billing_postcode",
        "order",
        "postcode",
        "billing postcode",
        "billing zip",
        "invoice postal code",
        "bill zip",
    ),
    _c(
        "shipping_postcode",
        "order",
        "postcode",
        "shipping postcode",
        "delivery zip",
        "ship to postal code",
        "ship zip",
    ),
    _c("order_status", "order", "category", "order status", "status", "fulfilment status", "state"),
    _c("quantity", "order", "int", "quantity", "qty", "item count", "units"),
    # product
    _c("product_id", "product", "id", "product id", "product number", "item id", "prod id", "article id"),
    _c("sku", "product", "code", "sku", "stock keeping unit", "item code", "product code"),
    _c(
        "product_name",
        "product",
        "text",
        "product name",
        "item name",
        "title",
        "product title",
        "description",
    ),
    _c(
        "product_category",
        "product",
        "category",
        "product category",
        "category",
        "item category",
        "product group",
    ),
    _c("unit_price", "product", "amount", "unit price", "price", "list price", "price per unit"),
    _c("weight_kg", "product", "amount", "weight kg", "weight", "mass kg", "product weight"),
    # payment
    _c("payment_id", "payment", "id", "payment id", "payment number", "transaction id", "pay id"),
    _c("payment_order_id", "payment", "fk", "order id", "order number", "order ref", "ord id"),
    _c("payment_type", "payment", "category", "payment type", "payment method", "pay method", "tender type"),
    _c(
        "installments",
        "payment",
        "int",
        "installments",
        "instalment count",
        "number of installments",
        "n instalments",
    ),
    _c("payment_value", "payment", "amount", "payment value", "amount paid", "paid amount", "payment amount"),
    _c("paid_at", "payment", "date", "paid at", "payment date", "paid on", "settlement date"),
)

BY_NAME = {c.name: c for c in CONCEPTS}
ENTITIES = ("customer", "order", "product", "payment")

# The ambiguous set (plan 5.1): concept groups whose columns look alike and share values, but mean
# different things. Source names are made uninformative, so only a person can tell them apart.
AMBIGUOUS_GROUPS: dict[str, tuple[str, ...]] = {
    "date": ("order_date", "ship_date"),
    "amount": ("net_amount", "gross_amount"),
    "postcode": ("billing_postcode", "shipping_postcode"),
}

# Columns that exist on one side only (no correct target / no source). Hard negatives.
SOURCE_ONLY = ("internal note", "legacy flag", "row checksum", "sync status")
TARGET_ONLY = ("load ts", "record source", "etl batch id", "is current")

TARGET_TABLES = {
    "customer": "dim_customer",
    "order": "fact_order",
    "product": "dim_product",
    "payment": "fact_payment",
}
SOURCE_TABLES = {
    "customer": ("crm_customers", "customer_master", "tbl_cust", "clients"),
    "order": ("sales_orders", "order_header", "tbl_orders", "orders"),
    "product": ("product_catalog", "items", "tbl_products", "article_master"),
    "payment": ("payments", "payment_txn", "tbl_payments", "settlements"),
}
