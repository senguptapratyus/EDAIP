"""
Default cleaning rules that make sense for almost any tabular dataset.

Every rule decides which columns it applies to by inspecting the VALUES
(not column names), so nothing is tied to a particular dataset. Rules are
conservative: a value that cannot be confidently cleaned is left unchanged.
"""
import re
import unicodedata

import numpy as np
import pandas as pd


def _is_text_dtype(series):
    # EDAIP: pandas 3 reads dtype=str as the new 'str' dtype, not object, so `dtype == object`
    # checks silently skipped every column. Accept both (see docs/PROVENANCE.md).
    return pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)

NULL_TOKENS = {
    '', 'na', 'n/a', 'n.a.', 'nan', 'null', 'none', 'nil', '-', '--', '?', '#n/a',
    'undefined', 'missing', 'not available', 'unknown',
}
TRUE_TOKENS = {'yes', 'y', 'true', 't', '1'}
FALSE_TOKENS = {'no', 'n', 'false', 'f', '0'}
TEXT_BOOL_TOKENS = {'yes', 'y', 'true', 't', 'no', 'n', 'false', 'f'}

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
URL_RE = re.compile(r'^(https?://|www\.)\S+$', re.IGNORECASE)
PHONE_CHARS_RE = re.compile(r'^\+?[\d\s().\-/]+$')
NUMERIC_RE = re.compile(r'^\(?[-+]?[$€£₹¥]?\s*[-+]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?\s*%?\)?$')
INVISIBLE_RE = re.compile('[​‌‍⁠﻿\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
PUNCT_MAP = str.maketrans({'‘': "'", '’': "'", '“': '"', '”': '"',
                           '–': '-', '—': '-', ' ': ' ', '…': '...'})

DETECT_THRESHOLD = 0.8   # share of non-null values that must match for a column to be detected as a type
NUMERIC_THRESHOLD = 0.8


# ---------------------------------------------------------------------------
# Column type detection (shared with the assessment)
# ---------------------------------------------------------------------------

def _text_values(series):
    return series.dropna().astype(str).str.strip()


def _sample_values(series, n=1000):
    """Non-null text values, sampled so type detection stays fast on large files."""
    values = _text_values(series)
    return values.sample(n, random_state=0) if len(values) > n else values


def _share(values, predicate):
    if len(values) == 0:
        return 0.0
    return sum(1 for v in values if predicate(v)) / len(values)


def parse_number(value):
    """Parse '1,234.50', '$99', '(45)', '12%' into a float; None if not a number."""
    s = str(value).strip()
    if not NUMERIC_RE.match(s):
        return None
    negative = s.startswith('(') and s.endswith(')')
    s = re.sub(r'[()$€£₹¥,%\s]', '', s)
    try:
        number = float(s)
    except ValueError:
        return None
    return -number if negative else number


def _has_leading_zero_codes(values):
    """Values like '00123' are codes (postcodes, IDs) and must stay text."""
    return any(len(v) > 1 and v[0] == '0' and v[1].isdigit() and '.' not in v for v in values)


def looks_numeric(series):
    if pd.api.types.is_numeric_dtype(series):
        return True
    values = _sample_values(series)
    values = values[values != '']
    if len(values) == 0 or _has_leading_zero_codes(values):
        return False
    return _share(values, lambda v: parse_number(v) is not None) >= NUMERIC_THRESHOLD


def looks_boolean(series):
    values = _text_values(series).str.lower()
    values = values[values != '']
    if len(values) == 0:
        return False
    tokens = set(values)
    return tokens <= (TRUE_TOKENS | FALSE_TOKENS) and bool(tokens & TEXT_BOOL_TOKENS)


def looks_email(series):
    values = _sample_values(series)
    return len(values) > 0 and _share(values, lambda v: EMAIL_RE.match(v.lower().replace('mailto:', '')) is not None) >= DETECT_THRESHOLD


def looks_url(series):
    values = _sample_values(series)
    return len(values) > 0 and _share(values, lambda v: URL_RE.match(v) is not None) >= DETECT_THRESHOLD


DATE_SHAPE_RE = re.compile(r'^\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4}(\s+\d{1,2}:\d{2}(:\d{2})?)?$')


def _phone_like(v):
    if DATE_SHAPE_RE.match(v):
        return False
    digits = re.sub(r'\D', '', v)
    return bool(PHONE_CHARS_RE.match(v)) and 7 <= len(digits) <= 15


def looks_phone(series):
    if pd.api.types.is_numeric_dtype(series):
        return False
    values = _sample_values(series)
    if len(values) == 0:
        return False
    # Require formatting (+, spaces, dashes, brackets) on a good share of values so plain numeric IDs aren't mistaken for phones
    formatted = _share(values, lambda v: bool(re.search(r'[+\s().\-]', v)))
    return _share(values, _phone_like) >= DETECT_THRESHOLD and formatted >= 0.3


YEAR_FIRST_RE = re.compile(r'^\s*\d{4}[/\-.]\d{1,2}[/\-.]\d{1,2}')


def _parse_dates(values, dayfirst):
    # EDAIP: pandas 3 applies dayfirst=True to year-first dates ('2024-06-08' -> 2024-08-06);
    # pandas 2.2, which this code was written against, kept them as year-month-day. Year-first
    # values are therefore always parsed with dayfirst=False (see docs/PROVENANCE.md).
    values = values if isinstance(values, pd.Series) else pd.Series(list(values), dtype=object)
    year_first = values.astype(str).str.match(YEAR_FIRST_RE).fillna(False).astype(bool)
    parsed = pd.to_datetime(values.where(~year_first), errors='coerce', format='mixed', dayfirst=dayfirst)
    if year_first.any():
        parsed[year_first] = pd.to_datetime(values[year_first], errors='coerce', format='mixed', dayfirst=False)
    return parsed


def choose_dayfirst(values):
    """Pick day-first vs month-first parsing using the values themselves."""
    first_parts = [int(m.group(1)) for v in values if (m := re.match(r'^(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}', v))]
    if any(p > 12 for p in first_parts):
        return True
    second_parts = [int(m.group(2)) for v in values if (m := re.match(r'^(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}', v))]
    if any(p > 12 for p in second_parts):
        return False
    return False


def looks_date(series):
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if pd.api.types.is_numeric_dtype(series):
        return False
    values = _sample_values(series)
    values = values[values != '']
    if len(values) == 0:
        return False
    # Pure numbers (amounts, IDs, years) are not treated as dates
    if _share(values, lambda v: parse_number(v) is not None) >= 0.5:
        return False
    if _share(values, lambda v: bool(re.search(r'\d', v))) < DETECT_THRESHOLD:
        return False
    parsed = _parse_dates(values, choose_dayfirst(list(values)))
    return parsed.notna().mean() >= DETECT_THRESHOLD


def looks_categorical(series):
    if not _is_text_dtype(series):  # EDAIP: was `series.dtype != object`
        return False
    values = _text_values(series)
    if len(values) < 5:
        return False
    distinct = values.nunique()
    return distinct <= max(20, int(len(values) * 0.05))


def detect_column_type(series):
    """Best-guess semantic type of a column, used by both cleaning and assessment."""
    if series.dropna().astype(str).str.strip().eq('').all():
        return 'empty'
    for name, test in (('boolean', looks_boolean), ('email', looks_email), ('url', looks_url),
                       ('date', looks_date), ('phone', looks_phone), ('numeric', looks_numeric),
                       ('category', looks_categorical)):
        if test(series):
            return name
    return 'text'


def detect_column_types(df):
    return {col: detect_column_type(df[col]) for col in df.columns}


# ---------------------------------------------------------------------------
# Value-level helpers
# ---------------------------------------------------------------------------

def _map_text(df, col, fn):
    """Apply fn to non-null string values of a column; return number of values changed."""
    series = df[col]
    mask = series.notna() & series.map(lambda v: isinstance(v, str))
    if not mask.any():
        return 0
    old = series[mask]
    new = old.map(fn)
    changed = (old != new) & ~(old.isna() & new.isna())
    df.loc[mask, col] = new
    return int(changed.sum())


def _text_columns(df):
    return [c for c in df.columns if _is_text_dtype(df[c])]  # EDAIP: was `df[c].dtype == object`


# ---------------------------------------------------------------------------
# The default rules
# ---------------------------------------------------------------------------

def rule_remove_invisible_characters(df):
    return {c: _map_text(df, c, lambda v: INVISIBLE_RE.sub('', v)) for c in _text_columns(df)}


def rule_normalize_unicode(df):
    return {c: _map_text(df, c, lambda v: unicodedata.normalize('NFKC', v.translate(PUNCT_MAP)))
            for c in _text_columns(df)}


def rule_trim_whitespace(df):
    return {c: _map_text(df, c, lambda v: ' '.join(v.split())) for c in _text_columns(df)}


def rule_strip_wrapping_quotes(df):
    def strip(v):
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
            return v[1:-1].strip()
        return v
    return {c: _map_text(df, c, strip) for c in _text_columns(df)}


def rule_standardize_missing_values(df):
    changes = {}
    for c in _text_columns(df):
        mask = df[c].map(lambda v: isinstance(v, str) and v.strip().lower() in NULL_TOKENS)
        if mask.any():
            df.loc[mask, c] = np.nan
            changes[c] = int(mask.sum())
    return changes


def rule_standardize_booleans(df):
    changes = {}
    for c in _text_columns(df):
        if not looks_boolean(df[c]):
            continue
        def to_bool(v):
            t = str(v).strip().lower()
            return 'True' if t in TRUE_TOKENS else 'False' if t in FALSE_TOKENS else v
        changes[c] = _map_text(df, c, to_bool)
    return changes


def rule_standardize_emails(df):
    changes = {}
    for c in _text_columns(df):
        if looks_email(df[c]):
            changes[c] = _map_text(df, c, lambda v: re.sub(r'^mailto:', '', v.strip(), flags=re.I).replace(' ', '').lower())
    return changes


def rule_standardize_phones(df):
    changes = {}
    for c in _text_columns(df):
        if looks_date(df[c]) or not looks_phone(df[c]):
            continue
        def clean(v):
            if not _phone_like(v.strip()):
                return v
            digits = re.sub(r'\D', '', v)
            return ('+' + digits) if v.strip().startswith('+') else digits
        changes[c] = _map_text(df, c, clean)
    return changes


def rule_standardize_urls(df):
    changes = {}
    for c in _text_columns(df):
        if not looks_url(df[c]):
            continue
        def clean(v):
            v = v.strip()
            if v.lower().startswith('www.'):
                v = 'https://' + v
            m = re.match(r'^(https?://)([^/?#]+)(.*)$', v, re.IGNORECASE)
            if not m:
                return v
            rest = m.group(3)
            if rest == '/':
                rest = ''
            return m.group(1).lower() + m.group(2).lower() + rest
        changes[c] = _map_text(df, c, clean)
    return changes


def rule_convert_numeric_text(df):
    changes = {}
    for c in _text_columns(df):
        if looks_phone(df[c]) or looks_date(df[c]) or not looks_numeric(df[c]):
            continue
        def convert(v):
            number = parse_number(v)
            if number is None:
                return v
            number = float(number)
            if number.is_integer():
                return str(int(number))
            # Plain decimal text: avoids float up-casting of the column (99 -> 99.0) and scientific notation
            return f"{number:.10f}".rstrip('0').rstrip('.')
        changes[c] = _map_text(df, c, convert)
    return changes


def rule_fix_whole_number_floats(df):
    """Excel/CSV often turns whole numbers into 12.0; turn such columns back into integers."""
    changes = {}
    for c in df.columns:
        series = df[c]
        values = series.dropna()
        if len(values) == 0:
            continue
        if not all(isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) for v in values):
            continue
        floats = [v for v in values if isinstance(v, (float, np.floating))]
        if floats and all(float(v).is_integer() for v in values):
            df[c] = series.map(lambda v: int(v) if pd.notna(v) else v).astype('Int64')
            changes[c] = len(floats)
    return changes


def rule_standardize_dates(df):
    changes = {}
    for c in _text_columns(df):
        if not looks_date(df[c]):
            continue
        values = _text_values(df[c])
        parsed = _parse_dates(values, choose_dayfirst(list(values)))
        has_time = bool((parsed.dropna().dt.hour + parsed.dropna().dt.minute + parsed.dropna().dt.second).any())
        fmt = '%Y-%m-%d %H:%M:%S' if has_time else '%Y-%m-%d'
        lookup = {raw: p.strftime(fmt) for raw, p in zip(values, parsed) if pd.notna(p)}
        changes[c] = _map_text(df, c, lambda v: lookup.get(v.strip(), v))
    return changes


def rule_unify_category_spelling(df):
    """In columns with few distinct values, map case/spacing variants ('active', 'ACTIVE ') to the most common form."""
    changes = {}
    for c in _text_columns(df):
        if not looks_categorical(df[c]):
            continue
        counts = df[c].dropna().astype(str).value_counts()
        canonical = {}
        for value in counts.index:  # most frequent first
            key = ' '.join(value.split()).casefold()
            canonical.setdefault(key, value)
        mapping = {v: canonical[' '.join(v.split()).casefold()] for v in counts.index}
        changes[c] = _map_text(df, c, lambda v: mapping.get(v, v))
    return changes


def rule_drop_empty_rows(df):
    empty = df.isna().all(axis=1)
    count = int(empty.sum())
    if count:
        df.drop(index=df.index[empty], inplace=True)
    return {'(all columns)': count} if count else {}


DEFAULT_RULES = [
    {'id': 'remove_invisible_characters', 'name': 'Remove invisible characters',
     'description': 'Deletes zero-width spaces, byte-order marks and control characters from text.',
     'applies_to': 'All text columns', 'fn': rule_remove_invisible_characters},
    {'id': 'normalize_unicode', 'name': 'Normalise special characters',
     'description': 'Turns curly quotes, long dashes and non-breaking spaces into plain equivalents; unifies Unicode forms.',
     'applies_to': 'All text columns', 'fn': rule_normalize_unicode},
    {'id': 'trim_whitespace', 'name': 'Trim and collapse whitespace',
     'description': 'Removes leading/trailing spaces and squeezes repeated spaces to one.',
     'applies_to': 'All text columns', 'fn': rule_trim_whitespace},
    {'id': 'strip_wrapping_quotes', 'name': 'Strip wrapping quotes',
     'description': "Removes quotes that wrap an entire value, e.g. '\"Acme\"' becomes 'Acme'.",
     'applies_to': 'All text columns', 'fn': rule_strip_wrapping_quotes},
    {'id': 'standardize_missing_values', 'name': 'Standardise missing values',
     'description': 'Treats placeholders such as N/A, null, none, -, ? and empty strings as missing.',
     'applies_to': 'All text columns', 'fn': rule_standardize_missing_values},
    {'id': 'drop_empty_rows', 'name': 'Drop empty rows',
     'description': 'Removes rows in which every value is missing.',
     'applies_to': 'Whole table', 'fn': rule_drop_empty_rows},
    {'id': 'standardize_booleans', 'name': 'Standardise yes/no values',
     'description': 'Converts yes/no, y/n, true/false, t/f (and 1/0 in the same column) to True/False.',
     'applies_to': 'Columns that only contain yes/no-style values', 'fn': rule_standardize_booleans},
    {'id': 'standardize_emails', 'name': 'Standardise email addresses',
     'description': "Lower-cases emails and removes spaces and 'mailto:' prefixes.",
     'applies_to': 'Columns where most values are email addresses', 'fn': rule_standardize_emails},
    {'id': 'standardize_phones', 'name': 'Standardise phone numbers',
     'description': 'Removes spaces, dashes and brackets, keeping digits and a leading +.',
     'applies_to': 'Columns where most values are formatted phone numbers', 'fn': rule_standardize_phones},
    {'id': 'standardize_urls', 'name': 'Standardise web addresses',
     'description': 'Adds https:// to www. addresses, lower-cases the domain and drops a bare trailing slash.',
     'applies_to': 'Columns where most values are URLs', 'fn': rule_standardize_urls},
    {'id': 'convert_numeric_text', 'name': 'Convert numbers stored as text',
     'description': "Turns '1,234.50', '$99', '(45)' and '12%' into numbers. Codes with leading zeros are left alone.",
     'applies_to': 'Columns where at least 80% of values are numbers', 'fn': rule_convert_numeric_text},
    {'id': 'fix_whole_number_floats', 'name': 'Fix whole numbers shown as decimals',
     'description': 'Turns 12.0-style values back into 12 when every number in the column is whole.',
     'applies_to': 'Numeric columns', 'fn': rule_fix_whole_number_floats},
    {'id': 'standardize_dates', 'name': 'Standardise dates',
     'description': 'Converts dates in mixed formats to YYYY-MM-DD (with time if present); day/month order is inferred from the data.',
     'applies_to': 'Columns where most values are dates', 'fn': rule_standardize_dates},
    {'id': 'unify_category_spelling', 'name': 'Unify category spelling',
     'description': "Maps case/spacing variants of the same label ('active', 'ACTIVE ') to its most common form.",
     'applies_to': 'Text columns with few distinct values', 'fn': rule_unify_category_spelling},
]


def default_rules_catalogue():
    """Rule metadata without the functions (safe to serialise / show in a UI)."""
    return [{k: v for k, v in r.items() if k != 'fn'} for r in DEFAULT_RULES]


def _changed_mask(before, after):
    """True where two aligned Series differ (two missing values count as equal)."""
    both_missing = before.isna() & after.isna()
    return ~(both_missing | (before.astype(str) == after.astype(str)))


def apply_default_rules(df, cell_log=None, keep_index=False):
    """
    Apply every default rule in order. Returns (cleaned_df, report) where report lists changes per rule/column.

    cell_log: optional dict, filled with {(row_index, column): [rule names]} for every cell a rule changed.
    keep_index: keep the original row labels (needed to line cleaned rows up with the source rows).
    """
    df = df.copy()
    report = []
    for rule in DEFAULT_RULES:
        before = df.copy() if cell_log is not None else None
        changes = rule['fn'](df)
        for column, count in changes.items():
            if not count:
                continue
            report.append({'rule_id': rule['id'], 'rule': rule['name'], 'column': column, 'values_changed': int(count)})
            if before is not None and column in df.columns:
                mask = _changed_mask(before[column].reindex(df.index), df[column])
                for idx in df.index[mask.to_numpy()]:
                    cell_log.setdefault((idx, column), []).append(rule['name'])
    if not keep_index:
        df.reset_index(drop=True, inplace=True)
    return df, report


# ---------------------------------------------------------------------------
# Plain-English rule fallback (used for custom rules when the LLM is unavailable)
# ---------------------------------------------------------------------------

def text_rule_to_transform(rule_text):
    """Turn common plain-English cleaning instructions into a value transformation, or None."""
    r = rule_text.lower()

    m = re.search(r"replace\s+['\"]?(.+?)['\"]?\s+with\s+['\"]?(.*?)['\"]?$", rule_text, re.IGNORECASE)
    if m:
        old, new = m.group(1), m.group(2)
        return lambda v: str(v).replace(old, new)

    m = re.search(r"(?:add|prefix(?: with)?)\s+(?:the\s+)?(?:prefix\s+)?['\"]?([\w\-]+)['\"]?", rule_text, re.IGNORECASE)
    if m and ('prefix' in r or 'start with' in r or 'starts with' in r):
        prefix = m.group(1)
        return lambda v: str(v) if str(v).startswith(prefix) else prefix + str(v)
    m = re.search(r"start(?:s)? with\s+['\"]?([\w\-]+)['\"]?", rule_text, re.IGNORECASE)
    if m:
        prefix = m.group(1)
        return lambda v: str(v) if str(v).startswith(prefix) else prefix + str(v)

    m = re.search(r'(\d+)\s*decimal', r)
    if m or 'round' in r:
        places = int(m.group(1)) if m else 0
        def to_rounded(v):
            n = parse_number(v)
            return v if n is None else round(n, places)
        return to_rounded

    if 'upper' in r:
        return lambda v: str(v).upper()
    if 'lower' in r:
        return lambda v: str(v).lower()
    if 'title' in r or 'capitali' in r or 'proper case' in r:
        return lambda v: str(v).title()
    if 'digits only' in r or 'only digits' in r or 'remove non-digit' in r:
        return lambda v: re.sub(r'\D', '', str(v))
    if 'special char' in r or 'alphanumeric' in r:
        return lambda v: re.sub(r'[^A-Za-z0-9\s]', '', str(v))
    if 'email' in r:
        return lambda v: re.sub(r'^mailto:', '', str(v).strip(), flags=re.I).replace(' ', '').lower()
    if 'phone' in r:
        return lambda v: (('+' if str(v).strip().startswith('+') else '') + re.sub(r'\D', '', str(v)))
    if 'date' in r or 'yyyy' in r:
        fmt = '%Y-%m-%d'
        for pattern, f in (('dd/mm/yyyy', '%d/%m/%Y'), ('dd-mm-yyyy', '%d-%m-%Y'), ('mm/dd/yyyy', '%m/%d/%Y'),
                           ('mm-dd-yyyy', '%m-%d-%Y'), ('yyyy/mm/dd', '%Y/%m/%d'), ('yyyy-mm-dd', '%Y-%m-%d')):
            if pattern in r:
                fmt = f
                break
        def to_date(v):
            parsed = pd.to_datetime(str(v), errors='coerce', format='mixed')
            return v if pd.isna(parsed) else parsed.strftime(fmt)
        return to_date
    if 'numeric' in r or 'number' in r:
        def to_number(v):
            n = parse_number(v)
            return v if n is None else (int(n) if float(n).is_integer() else n)
        return to_number
    if 'trim' in r or 'whitespace' in r or 'spaces' in r:
        return lambda v: ' '.join(str(v).split())
    return None
