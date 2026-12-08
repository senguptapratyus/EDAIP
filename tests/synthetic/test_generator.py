"""The synthetic generator is deterministic, its answer keys are consistent, and its quality
labels are exact: the DQ assessment finds exactly the labelled problems it is meant to find."""

import pandas as pd
import pytest

import edaip_dq
import edaip_synth as synth
from app.core.config_store import SeedLookup

S = edaip_dq.DQSettings.from_lookup(SeedLookup())


def test_same_seed_same_data():
    a, b = synth.schema_pair(5, "clean", rows=60), synth.schema_pair(5, "clean", rows=60)
    assert a.source.keys() == b.source.keys()
    for t in a.source:
        pd.testing.assert_frame_equal(a.source[t], b.source[t])
    pd.testing.assert_frame_equal(a.answer_key, b.answer_key)
    c = synth.schema_pair(6, "clean", rows=60)
    assert any(not a.source[t].equals(c.source.get(t, pd.DataFrame())) for t in a.source)


@pytest.mark.parametrize("kind", ["clean", "ambiguous"])
def test_answer_key_points_at_real_columns(kind):
    p = synth.schema_pair(synth.TEST_SEEDS[kind], kind)
    key = p.answer_key
    for t, df in p.source.items():
        assert set(key[key.source_table == t].source_column) == set(df.columns)
    mapped = key.dropna(subset=["target_column"])
    for r in mapped.itertuples():
        assert r.target_column in p.target[r.target_table].columns
    assert mapped.groupby(["target_table", "target_column"]).size().max() == 1  # one source per target
    assert key.target_column.isna().any()  # some source columns have no target (hard negatives)


def test_ambiguous_set_hides_meaning_in_names_but_not_in_values():
    p = synth.schema_pair(synth.TEST_SEEDS["ambiguous"], "ambiguous")
    amb = p.answer_key[p.answer_key.ambiguous]
    assert len(amb) == 6
    assert set(amb.source_column.str.rsplit("_", n=1).str[0]) == {"date", "amount", "postcode"}
    orders = p.source[amb.source_table.iloc[0]]
    pcs = amb[amb.concept.str.endswith("postcode")].source_column.tolist()
    shared = (orders[pcs[0]] == orders[pcs[1]]).mean()
    assert 0.5 < shared < 1.0  # mostly the same address, not always


def test_test_seeds_are_not_in_the_prior_corpus():
    assert not set(synth.TEST_SEEDS.values()) & set(synth.PRIOR_SEEDS)


def _injected():
    p = synth.schema_pair(synth.TEST_SEEDS["clean"], "clean")
    out = {}
    for t, df in p.source.items():
        kinds = {c: k for (tt, c), k in p.concepts.items() if tt == t}
        out[t] = (df, synth.inject(df, kinds, seed=7))
    return out


def test_labels_are_exact_and_cells_change_only_where_labelled():
    for original, inj in _injected().values():
        n = len(original)
        cells = inj.labels[(inj.labels.column != "(entire row)") & (inj.labels.row < n)]
        changed = {
            (r, c)
            for c in original.columns
            for r in range(n)
            if not (pd.isna(original.at[r, c]) and pd.isna(inj.table.at[r, c]))
            and original.at[r, c] != inj.table.at[r, c]
        }
        assert changed == set(zip(cells.row, cells.column, strict=True))


def test_assessment_finds_exactly_the_labelled_problems():
    for _, inj in _injected().values():
        report = edaip_dq.assess(inj.table, settings=S)
        found: dict[tuple[str, str], int] = {}
        for dim, items in report["violations_by_dimension"].items():
            for v in items:
                found[(dim, v["column"], v["type"])] = int(v["count"])
        for issue, expected in synth.EXPECTED_FINDING.items():
            if expected is None:
                continue
            dim, ftype = expected
            labels = inj.labels[inj.labels.issue == issue]
            for col, n in labels.groupby("column").size().items():
                assert found.get((dim, col, ftype), 0) == n, (issue, col)


def test_opaque_naming_codes_every_clear_source_column():
    pair = synth.schema_pair(1001, "clean", naming="opaque")
    # columns with a correct target are coded; the extra "no target" columns keep their own names
    key = pair.answer_key.dropna(subset=["target_column"])
    names = list(key.source_column)
    assert names and all(n.startswith("FLD_") for n in names)
    assert not key.duplicated(["source_table", "source_column"]).any()  # unique within a table


def test_unknown_naming_is_refused():
    with pytest.raises(ValueError):
        synth.schema_pair(1001, "clean", naming="other")
