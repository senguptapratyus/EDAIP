"""Schema pairs with answer keys (docs/DQ_IMAP_PLAN.md section 5.1).

``schema_pair(seed, kind)`` returns source tables, target tables (warehouse naming, a sample of
rows already loaded) and the answer key. Source and target rows are drawn from one entity
universe, so value overlap is realistic: partial, never identical.

* ``kind="clean"``: informative but different names on each side, decoy columns on both sides.
* ``kind="ambiguous"``: for the groups in ``AMBIGUOUS_GROUPS`` the source names carry no meaning
  (``date_1``, ``amount_2`` ...) while the values overlap. Correct routing is *to a person*.
* ``naming="opaque"``: every other source column is a coded field name too (``FLD_017``), like a
  legacy export. The prior corpus never uses it: it is a client the prior has to learn about.

Everything is a deterministic function of the seed (numpy Generator + Faker seeded per call).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd
from faker import Faker

from .concepts import (
    AMBIGUOUS_GROUPS,
    BY_NAME,
    CONCEPTS,
    ENTITIES,
    SOURCE_ONLY,
    SOURCE_TABLES,
    TARGET_ONLY,
    TARGET_TABLES,
    Concept,
)
from .naming import source_name, target_name

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d.%m.%Y")
CITIES_PER_UNIVERSE = 12
VAT_RATES = (0.05, 0.1, 0.2)


@dataclass
class SchemaPair:
    seed: int
    kind: str
    source: dict[str, pd.DataFrame]
    target: dict[str, pd.DataFrame]
    answer_key: (
        pd.DataFrame
    )  # source_table, source_column, target_table, target_column|None, concept, ambiguous
    concepts: dict[tuple[str, str], str] = field(default_factory=dict)  # (table, column) -> concept kind

    def correct_target(self, table: str, column: str) -> tuple[str, str] | None:
        row = self.answer_key[
            (self.answer_key.source_table == table) & (self.answer_key.source_column == column)
        ]
        if row.empty or pd.isna(row.iloc[0].target_column):
            return None
        return str(row.iloc[0].target_table), str(row.iloc[0].target_column)


# ----------------------------------------------------------------------------- universe


def _universe(fake: Faker, rng: np.random.Generator, n: int) -> dict[str, pd.DataFrame]:
    """Entity rows with every concept's value (python objects; formatted later per table)."""
    cities = [fake.city() for _ in range(CITIES_PER_UNIVERSE)]
    postcodes = [fake.postcode() for _ in range(n)]
    start = date(2021, 1, 1)
    customers = pd.DataFrame(
        {
            "customer_id": np.arange(100_000, 100_000 + n),
            "first_name": [fake.first_name() for _ in range(n)],
            "last_name": [fake.last_name() for _ in range(n)],
            "email": [fake.unique.email() for _ in range(n)],
            "phone": [fake.phone_number() for _ in range(n)],
            "city": [cities[i] for i in rng.integers(0, len(cities), n)],
            "postcode": postcodes,
            "signup_date": [start + timedelta(days=int(d)) for d in rng.integers(0, 1000, n)],
            "customer_status": rng.choice(["active", "inactive", "suspended"], n, p=[0.7, 0.2, 0.1]),
            "birth_date": [date(1950, 1, 1) + timedelta(days=int(d)) for d in rng.integers(0, 18000, n)],
        }
    )
    m = n * 2
    order_dates = [start + timedelta(days=int(d)) for d in rng.integers(0, 1000, m)]
    net = np.round(rng.lognormal(3.5, 0.8, m), 2)
    vat = rng.choice(VAT_RATES, m)
    cust_idx = rng.integers(0, n, m)
    same_address = rng.random(m) < 0.7
    ship_pc = [postcodes[int(rng.integers(0, n))] for _ in range(m)]
    orders = pd.DataFrame(
        {
            "order_id": np.arange(500_000, 500_000 + m),
            "order_customer_id": customers.customer_id.to_numpy()[cust_idx],
            "order_date": order_dates,
            "ship_date": [
                d + timedelta(days=int(k)) for d, k in zip(order_dates, rng.integers(0, 6, m), strict=True)
            ],
            "net_amount": net,
            "gross_amount": np.round(net * (1 + vat), 2),
            "currency": rng.choice(["EUR", "GBP", "USD"], m, p=[0.5, 0.3, 0.2]),
            "billing_postcode": [postcodes[i] for i in cust_idx],
            "shipping_postcode": [
                postcodes[i] if same else other
                for i, same, other in zip(cust_idx, same_address, ship_pc, strict=True)
            ],
            "order_status": rng.choice(
                ["placed", "shipped", "delivered", "cancelled"], m, p=[0.2, 0.3, 0.4, 0.1]
            ),
            "quantity": rng.integers(1, 10, m),
        }
    )
    k = max(n // 2, 10)
    categories = ["books", "garden", "kitchen", "toys", "sports", "music"]
    products = pd.DataFrame(
        {
            "product_id": np.arange(700_000, 700_000 + k),
            "sku": [
                f"{fake.random_uppercase_letter()}{fake.random_uppercase_letter()}-{i:05d}" for i in range(k)
            ],
            "product_name": [fake.catch_phrase() for _ in range(k)],
            "product_category": rng.choice(categories, k),
            "unit_price": np.round(rng.lognormal(2.5, 0.7, k), 2),
            "weight_kg": np.round(rng.gamma(2.0, 0.8, k), 3),
        }
    )
    pay_idx = rng.integers(0, m, m)
    payments = pd.DataFrame(
        {
            "payment_id": np.arange(900_000, 900_000 + m),
            "payment_order_id": orders.order_id.to_numpy()[pay_idx],
            "payment_type": rng.choice(["card", "voucher", "transfer", "wallet"], m, p=[0.6, 0.1, 0.2, 0.1]),
            "installments": rng.integers(1, 12, m),
            "payment_value": orders.gross_amount.to_numpy()[pay_idx],
            "paid_at": [
                orders.order_date.iloc[i] + timedelta(days=int(d))
                for i, d in zip(pay_idx, rng.integers(0, 3, m), strict=True)
            ],
        }
    )
    return {"customer": customers, "order": orders, "product": products, "payment": payments}


def _fmt(series: pd.Series, concept: Concept, date_format: str) -> list[str | None]:
    if concept.kind == "date":
        return [d.strftime(date_format) for d in series]
    if concept.kind == "amount":
        return [f"{float(v):.2f}" for v in series]
    return [str(v) for v in series]


# ----------------------------------------------------------------------------- pairs


def schema_pair(
    seed: int,
    kind: str = "clean",
    *,
    rows: int = 200,
    entities: tuple[str, ...] = ENTITIES,
    keep_share: float = 0.9,
    abbrev_p: float = 0.35,
    empty_target_share: float = 0.0,
    naming: str = "mixed",
) -> SchemaPair:
    if kind not in ("clean", "ambiguous"):
        raise ValueError("kind must be 'clean' or 'ambiguous'")
    if naming not in ("mixed", "opaque"):
        raise ValueError("naming must be 'mixed' or 'opaque'")
    rng = np.random.default_rng(seed)
    fake = Faker()
    fake.seed_instance(seed)
    universe = _universe(fake, rng, max(rows * 2, 40))
    ambiguous = {c for group in AMBIGUOUS_GROUPS.values() for c in group} if kind == "ambiguous" else set()

    source: dict[str, pd.DataFrame] = {}
    target: dict[str, pd.DataFrame] = {}
    key_rows: list[dict] = []
    kinds: dict[tuple[str, str], str] = {}

    for entity in entities:
        data = universe[entity]
        n = len(data)
        src_n, tgt_n = min(rows, n), min(rows // 2, n)
        # Source = newest rows; target = rows loaded earlier. Clean set: half of the target rows are the
        # same records (realistic re-loads), so values can identify a column. Ambiguous set: no shared
        # records, so look-alike columns (net vs gross amount) only share ranges, not values.
        src_idx = np.arange(n - src_n, n)
        start = n - src_n - (tgt_n if kind == "ambiguous" else tgt_n // 2)
        tgt_idx = np.arange(max(0, start), max(0, start) + tgt_n)
        s_table = str(rng.choice(SOURCE_TABLES[entity]))
        t_table = TARGET_TABLES[entity]
        prefix = str(rng.choice(["", "", "src", s_table.split("_")[0][:4]]))
        src_cols: dict[str, list] = {}
        tgt_cols: dict[str, list] = {}
        used_src: set[str] = set()
        counters: dict[str, int] = {}
        concepts = [c for c in CONCEPTS if c.entity == entity]
        order = rng.permutation(len(concepts))
        for i in order:
            c = concepts[int(i)]
            in_src = c.name in ambiguous or rng.random() < keep_share
            in_tgt = c.name in ambiguous or rng.random() < keep_share
            src_fmt = str(rng.choice(DATE_FORMATS))
            tgt_name = target_name(c.names[0])
            if in_tgt:
                tgt_cols[tgt_name] = _fmt(data[c.name].iloc[tgt_idx], c, "%Y-%m-%d")
            if not in_src:
                continue
            if c.name in ambiguous:
                group = next(g for g, members in AMBIGUOUS_GROUPS.items() if c.name in members)
                counters[group] = counters.get(group, 0) + 1
                s_name = f"{group}_{counters[group]}"
            elif naming == "opaque":
                # A legacy export with coded field names (FLD_017): only the values say what it is.
                s_name = f"FLD_{len(used_src) + 1:03d}"
            else:
                for _ in range(20):
                    # Any variant, the canonical one too: exact name matches happen in real data.
                    words = c.names[int(rng.integers(0, len(c.names)))]
                    s_name = source_name(words, rng, prefix=prefix or None, abbrev_p=abbrev_p)
                    if s_name not in used_src and s_name != tgt_name:
                        break
            used_src.add(s_name)
            src_cols[s_name] = _fmt(data[c.name].iloc[src_idx], c, src_fmt)
            kinds[(s_table, s_name)] = c.kind
            key_rows.append(
                {
                    "source_table": s_table,
                    "source_column": s_name,
                    "target_table": t_table if in_tgt else None,
                    "target_column": tgt_name if in_tgt else None,
                    "concept": c.name,
                    "ambiguous": c.name in ambiguous,
                }
            )
        for extra in SOURCE_ONLY:
            if rng.random() < 0.5:
                s_name = source_name(tuple(extra.split()), rng, prefix=None, abbrev_p=abbrev_p)
                src_cols[s_name] = [str(v) for v in rng.integers(0, 3, src_n)]
                kinds[(s_table, s_name)] = "int"
                key_rows.append(
                    {
                        "source_table": s_table,
                        "source_column": s_name,
                        "target_table": None,
                        "target_column": None,
                        "concept": None,
                        "ambiguous": False,
                    }
                )
        for extra in TARGET_ONLY:
            if rng.random() < 0.6:
                tgt_cols[target_name(tuple(extra.split()))] = [str(v) for v in rng.integers(0, 1000, tgt_n)]
        source[s_table] = pd.DataFrame(src_cols, dtype=str)
        tdf = pd.DataFrame(tgt_cols, dtype=str)
        # Header-only targets (a new warehouse table with no rows yet): only names can be compared.
        target[t_table] = tdf.head(0) if rng.random() < empty_target_share else tdf

    key = pd.DataFrame(
        key_rows,
        columns=["source_table", "source_column", "target_table", "target_column", "concept", "ambiguous"],
    )
    return SchemaPair(seed=seed, kind=kind, source=source, target=target, answer_key=key, concepts=kinds)


def corpus(
    seeds: range | list[int],
    *,
    rows: int = 120,
    ambiguous_share: float = 0.3,
    empty_target_share: float = 0.15,
) -> list[SchemaPair]:
    """Prior-training corpus: many pairs from seeds that the test sets don't use."""
    out = []
    for s in seeds:
        kind = "ambiguous" if np.random.default_rng(s).random() < ambiguous_share else "clean"
        out.append(schema_pair(int(s), kind, rows=rows, empty_target_share=empty_target_share))
    return out


__all__ = ["BY_NAME", "SchemaPair", "corpus", "schema_pair"]
