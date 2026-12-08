#!/usr/bin/env python
"""
Main DQ Pipeline - Assessment First, Then Cleansing (ENHANCED with LangChain)
Workflow: Profiling -> Assessment Report -> (Wait for Clean signal) -> Cleansing
Uses LangChain/LangGraph for intelligent rule interpretation with fallback
"""
import json
import pandas as pd
from pathlib import Path
import logging
from datetime import datetime
from .llm_client import LLMClient  # EDAIP: package-relative imports
from .default_cleaning import apply_default_rules, detect_column_types, text_rule_to_transform, \
    EMAIL_RE, parse_number, choose_dayfirst, _is_text_dtype, _parse_dates
# EDAIP: NULL_TOKENS and every threshold/severity below now come from per-client config via _s()
# (configs/defaults/quality.yaml; there is no fallback, see edaip_dq/settings.py).
from ..settings import active as _s

# EDAIP: removed import-time warnings.filterwarnings, langchain logger tweaks and logging.basicConfig
# (they changed the host application's global logging and warning state).
logger = logging.getLogger(__name__)


class DQAssessmentFirst:
    """Data Quality pipeline - Assessment first, cleansing only on demand (ENHANCED)"""
    
    def __init__(self, data_path=None, rules_config=None, llm_client=None):
        self.data_path = data_path
        self.rules_config = rules_config or {}
        self.df_original = None
        self.assessment_report = None
        self.rules_for_cleaning = {}
        self.assessment_rules = {}
        self.assessment_rule_results = []
        self.fast_mode = False
        
        # EDAIP: the LLM client is injected by the caller (no config/local.yaml read from the working
        # directory). Default: disabled, so every feature uses the rule-based fallbacks.
        self.llm_client = llm_client if llm_client is not None else LLMClient({'enabled': False})
        
    def load_data(self):
        """Load the user-supplied CSV or Excel file."""
        if not self.data_path:
            raise ValueError("No data file given. Pass the file to analyse (e.g. --data-file my_data.csv).")
        path = Path(self.data_path)
        if not path.exists():
            raise FileNotFoundError(f"Data file not found: {path}")
        # Read as text so values like '02134' keep their leading zeros; numbers are converted deliberately by the rules
        if path.suffix.lower() in ('.xlsx', '.xls'):
            self.df_original = pd.read_excel(path, dtype=str)
        else:
            self.df_original = pd.read_csv(path, dtype=str)
        logger.info(f"Loaded {self.df_original.shape[0]} records x {self.df_original.shape[1]} columns from {path.name}")
        return self.df_original

    def load_and_interpret_rules(self, rules_source):
        """
        Load the user's custom rules. There are no built-in rule files:
        when no custom rules are given, cleaning falls back to the generic
        default rules in rules_engine/default_cleaning.py.

        rules_source can be:
        - Path to a JSON ({column: rule}) or CSV (Column, Rule) file
        - Dict with custom rules {column: rule_text}
        - None (no custom rules)
        """
        logger.info("\n" + "="*80)
        logger.info("PHASE 1: LOADING CUSTOM RULES")
        logger.info("="*80)

        self.rules_for_cleaning = {}
        user_rules = {}

        if rules_source is None:
            logger.info("No custom rules provided.")
        
        elif isinstance(rules_source, str) and Path(rules_source).exists():
            logger.info(f"Step 2: Loading user rules from: {rules_source}")
            
            # Check if it's a JSON file
            if rules_source.endswith('.json'):
                logger.info(f"  → Reading JSON format...")
                try:
                    import json
                    with open(rules_source, 'r', encoding='utf-8') as f:
                        user_rules = json.load(f)
                    logger.info(f"  → Loaded {len(user_rules)} user rules from JSON")
                    # DEBUG: Show first few rules
                    for i, (col, rule) in enumerate(list(user_rules.items())[:3]):
                        logger.info(f"    DEBUG: JSON Rule {i+1}: {col} = {rule[:80] if rule else '(empty)'}")
                except Exception as e:
                    logger.error(f"  → Error reading JSON: {e}")
                    logger.info("  → Using system rules only")
            
            # Otherwise treat as CSV
            else:
                logger.info(f"  → Reading CSV format...")
                try:
                    rules_df = pd.read_csv(rules_source, encoding='latin-1')
                    logger.info(f"  → CSV loaded: {len(rules_df)} rows")
                    
                    # Try different column name combinations
                    if 'Column' in rules_df.columns and 'Rule' in rules_df.columns:
                        user_rules = dict(zip(rules_df['Column'], rules_df['Rule']))
                        logger.info(f"  → Loaded {len(user_rules)} user rules from CSV (Column/Rule headers)")
                    elif len(rules_df.columns) >= 2:
                        col_name = rules_df.columns[0]
                        rule_name = rules_df.columns[1]
                        user_rules = dict(zip(rules_df[col_name], rules_df[rule_name]))
                        logger.info(f"  → Using columns: '{col_name}' and '{rule_name}'")
                    else:
                        logger.error("  → CSV must have at least 2 columns (Column, Rule)")
                except Exception as e:
                    logger.error(f"  → Error reading CSV: {e}")
        
        elif isinstance(rules_source, dict):
            user_rules = rules_source

        self.rules_for_cleaning = {str(k).strip(): str(v).strip() for k, v in user_rules.items()
                                   if pd.notna(k) and pd.notna(v) and str(v).strip()}
        logger.info(f"{len(self.rules_for_cleaning)} custom rule(s) loaded")
        return self.rules_for_cleaning
    
    def profile_data(self):
        """Profile the data for DQ assessment"""
        logger.info("\n" + "="*80)
        logger.info("PHASE 2: DATA PROFILING")
        logger.info("="*80)
        
        if self.df_original is None:
            self.load_data()
        
        profile = {
            'total_records': len(self.df_original),
            'total_columns': len(self.df_original.columns),
            'columns': {},
            'data_quality_issues': []
        }
        
        # Profile each column
        columns = list(self.df_original.columns)
        for col in columns:
            col_profile = {
                'name': col,
                'data_type': str(self.df_original[col].dtype),
                'non_null_count': self.df_original[col].notna().sum(),
                'null_count': self.df_original[col].isna().sum(),
                'null_percentage': (self.df_original[col].isna().sum() / len(self.df_original)) * 100,
                'unique_values': self.df_original[col].nunique(),
                'sample_values': self.df_original[col].dropna().head(3).tolist()
            }
            
            profile['columns'][col] = col_profile
            
            # Use LLM to detect issues. In fast mode we'll batch/parallelize these calls.
            if self.llm_client.available:
                # collect profiles, will run detection after building profile map
                pass

        # If LLM available, detect issues for all columns (skip in fast mode to avoid timeouts)
        if not self.fast_mode and self.llm_client.available:
            col_items = [(c, profile['columns'][c]) for c in profile['columns']]
            for c, p in col_items:
                issues = self._detect_issues_with_llm(c, p)
                if issues:
                    profile['data_quality_issues'].extend(issues)
        elif self.fast_mode:
            logger.info("Fast mode: skipping per-column LLM issue detection")
        
        self.assessment_report = profile
        logger.info(f"Profiling complete: {profile['total_records']} records analyzed")
        return profile
    
    def _detect_issues_with_llm(self, column, col_profile, timeout: int | None = None):
        """Use LLM to detect data quality issues in a column"""
        prompt = f"""Analyze this column profile and identify data quality issues:

Column: {column}
Data Type: {col_profile['data_type']}
Non-null: {col_profile['non_null_count']} ({100-col_profile['null_percentage']:.1f}%)
Null: {col_profile['null_count']} ({col_profile['null_percentage']:.1f}%)
Unique Values: {col_profile['unique_values']}
Sample Values: {col_profile['sample_values']}

List specific data quality issues found."""
        
        try:
            response = self.llm_client.complete(prompt, timeout=timeout)
            if not response:
                return []
            # Parse issues from response (simple heuristic)
            return [f"{column}: {response.strip()[:200]}"]
        except Exception as e:
            logger.warning(f"LLM detection failed for {column}: {e}")
            return []
    
    def detect_violations(self):
        """Detect and categorize violations by dimension"""
        logger.info("\n" + "="*80)
        logger.info("PHASE 2B: VIOLATION DETECTION")
        logger.info("="*80)
        
        violations_by_dimension = {
            'Completeness': [],      # Null/missing values
            'Validity': [],           # Format/type issues
            'Uniqueness': [],         # Duplicate issues
            'Consistency': [],        # Cross-field consistency
            'Accuracy': [],           # Value correctness
            'Timeliness': [],         # Date/time issues
        }
        
        violations_by_column = {}
        # EDAIP: every check that ran, including those that found nothing (values checked, failures,
        # severity), so the platform can compute the quality score (edaip_dq/score.py).
        checks = []
        self._checks = checks
        df = self.df_original
        total_rows = max(len(df), 1)
        column_types = detect_column_types(df)
        self.assessment_report['column_types'] = column_types

        def add(dimension, col, issue, count, severity, n=total_rows):  # EDAIP: n = values checked
            checks.append({'dimension': dimension, 'column': col, 'type': issue, 'severity': severity,
                           'checked': int(n), 'failed': int(count or 0)})  # EDAIP: record every check
            if not count:
                return
            violations_by_dimension[dimension].append({
                'column': col, 'type': issue, 'severity': severity,
                'count': int(count), 'percentage': count / total_rows * 100,
            })
            violations_by_column[col] = violations_by_column.get(col, 0) + int(count)

        import re
        for col in df.columns:
            violations_by_column.setdefault(col, 0)
            series = df[col]
            col_type = column_types[col]
            text = series.dropna().astype(str).str.strip()

            # COMPLETENESS: empty cells plus placeholder values such as "N/A" or "null"
            missing = int(series.isna().sum())
            placeholders = int(text.str.lower().isin(_s().null_tokens).sum())
            n_present = len(text)  # EDAIP: values checked for placeholders
            add('Completeness', col, 'Missing Values', missing,  # EDAIP: was 'HIGH' if > 0.1 else 'MEDIUM'
                _s().severity('missing_high') if missing / total_rows > _s().missing_high_share else _s().severity('missing_low'))
            add('Completeness', col, 'Placeholder Values (N/A, null, -, ...)', placeholders, _s().severity('placeholder'), n_present)  # EDAIP: was 'MEDIUM'
            text = text[~text.str.lower().isin(_s().null_tokens)]

            # VALIDITY: values that don't fit the type detected from the column's own data
            if col_type == 'date' and _is_text_dtype(series):  # EDAIP: was `series.dtype == object`
                # EDAIP: was pd.to_datetime(text, ..., dayfirst=...); see _parse_dates for the pandas-3 fix
                parsed = _parse_dates(text, choose_dayfirst(list(text)))
                add('Validity', col, 'Invalid Date', int(parsed.isna().sum()), _s().severity('invalid_date'), len(text))  # EDAIP: was 'HIGH'
            elif col_type == 'email':
                bad = sum(1 for v in text if not EMAIL_RE.match(re.sub(r'^mailto:', '', v, flags=re.I).replace(' ', '')))
                add('Validity', col, 'Invalid Email', bad, _s().severity('invalid_email'), len(text))  # EDAIP: was 'MEDIUM'
            elif col_type == 'phone':
                bad = sum(1 for v in text if not _s().phone_min_digits <= len(re.sub(r'\D', '', v)) <= _s().phone_max_digits)  # EDAIP: was 7, 15
                add('Validity', col, 'Invalid Phone Number', bad, _s().severity('invalid_phone'), len(text))  # EDAIP: was 'MEDIUM'
            elif col_type == 'numeric' and _is_text_dtype(series):  # EDAIP: was `series.dtype == object`
                bad = sum(1 for v in text if parse_number(v) is None)
                add('Validity', col, 'Non-numeric Value', bad, _s().severity('non_numeric'), len(text))  # EDAIP: was 'HIGH'

            # CONSISTENCY: the same label written with different case or spacing
            if col_type in ('category', 'boolean'):
                raw = series.dropna().astype(str)
                keys = raw.map(lambda v: ' '.join(v.split()).casefold())
                # values that differ from the most common spelling of their label
                minority = sum(len(group) - group.value_counts().iloc[0] for _, group in raw.groupby(keys))
                add('Consistency', col, 'Inconsistent Case/Spacing', minority, _s().severity('inconsistent_case'), len(raw))  # EDAIP: was 'LOW'

            # UNIQUENESS: duplicates in a column whose values are almost all unique (likely a key)
            non_null = series.dropna()
            if len(non_null) >= _s().uniqueness_min_rows and col_type not in ('date', 'boolean', 'category') \
                    and not pd.api.types.is_float_dtype(series):
                dupes = int(non_null.duplicated().sum())
                if non_null.nunique() / len(non_null) >= _s().near_unique_ratio:  # EDAIP: was 20 rows, 0.95; also records zero-dupe checks
                    add('Uniqueness', col, 'Duplicate Values in Near-Unique Column', dupes, _s().severity('duplicate_key'), len(non_null))  # EDAIP: was 'HIGH'

        duplicate_rows = int(df.duplicated().sum())
        checks.append({'dimension': 'Uniqueness', 'column': '(entire row)', 'type': 'Duplicate Rows',
                       'severity': _s().severity('duplicate_rows'), 'checked': len(df),
                       'failed': duplicate_rows})  # EDAIP: record the check
        if duplicate_rows:
            violations_by_dimension['Uniqueness'].append({
                'column': '(entire row)', 'type': 'Duplicate Rows', 'severity': _s().severity('duplicate_rows'),  # EDAIP: was 'MEDIUM'
                'count': duplicate_rows, 'percentage': duplicate_rows / total_rows * 100,
            })

        if self.assessment_rules:
            self._apply_assessment_rules(violations_by_dimension, violations_by_column)

        # Store violations in assessment report
        self.assessment_report['violations_by_dimension'] = violations_by_dimension
        self.assessment_report['violations_by_column'] = violations_by_column
        self.assessment_report['checks'] = checks  # EDAIP
        self.assessment_report['total_violations'] = sum(violations_by_column.values())
        
        # Log summary
        logger.info(f"\nViolations detected: {self.assessment_report['total_violations']}")
        for dimension, violations in violations_by_dimension.items():
            if violations:
                logger.info(f"  {dimension}: {len(violations)} issues")
                for v in violations[:3]:  # Show first 3
                    logger.info(f"    • {v['column']}: {v['type']} ({v['count']} records)")
        
        return violations_by_dimension
    
    # ------------------------------------------------------------------
    # User-defined assessment rules
    # ------------------------------------------------------------------
    _SAFE_BUILTINS = {
        'len': len, 'str': str, 'int': int, 'float': float, 'bool': bool, 'abs': abs,
        'min': min, 'max': max, 'round': round, 'any': any, 'all': all, 'isinstance': isinstance,
        'set': set, 'list': list, 'tuple': tuple, 'range': range, 'sum': sum,
        'True': True, 'False': False, 'None': None, 'ValueError': ValueError, 'TypeError': TypeError,
    }
    # Standard-library modules that date/number formatting imports internally (e.g. strftime -> time).
    # LLM code itself can never import: anything containing "import" or "__" is rejected before it runs.
    _INTERNAL_IMPORTS = frozenset({'time', 'datetime', '_strptime', 'calendar', 'locale', '_locale',
                                   're', 'math', 'decimal', 'numbers', 'string', 'unicodedata'})

    @classmethod
    def _sandbox_import(cls, name, *args, **kwargs):
        if name.split('.')[0] not in cls._INTERNAL_IMPORTS:
            raise ImportError(f"import of '{name}' is not allowed in rule code")
        return __import__(name, *args, **kwargs)
    _FORBIDDEN_CODE = ('__', 'import', 'open(', 'exec', 'eval', 'compile', 'globals', 'locals',
                       'getattr', 'setattr', 'delattr', 'os.', 'sys.', 'subprocess')

    def _resolve_column(self, name):
        """Match a rule's column name to the data, ignoring case, spaces and underscores."""
        if name in self.df_original.columns:
            return name
        norm = lambda s: ''.join(ch for ch in str(s).lower() if ch.isalnum())
        target = norm(name)
        for c in self.df_original.columns:
            if norm(c) == target:
                return c
        return None

    def _compile_lambda(self, code):
        """Compile an LLM-written `lambda v: ...` into a callable, rejecting anything unsafe."""
        import re
        import math
        from dateutil import parser as dateutil_parser

        class _DateParser:
            """LLMs write both date_parser(text) and date_parser.parse(text): support both."""
            parse = staticmethod(dateutil_parser.parse)
            ParserError = dateutil_parser.ParserError

            def __call__(self, *args, **kwargs):
                return dateutil_parser.parse(*args, **kwargs)

        date_parser = _DateParser()
        code = str(code).strip()
        if not code.startswith('lambda') or any(bad in code for bad in self._FORBIDDEN_CODE):
            raise ValueError(f"rejected code: {code[:80]}")
        builtins = {**self._SAFE_BUILTINS, '__import__': self._sandbox_import}
        namespace = {'__builtins__': builtins, 're': re, 'math': math, 'date_parser': date_parser}
        return eval(code, namespace)

    def _llm_build_checks(self, rules):
        """One batched LLM call that turns every natural-language rule into a Python check.
        `rules` is a list of (rule_id, column, rule_text)."""
        lines = []
        for rule_id, col, rule in rules:
            series = self.df_original[col]
            samples = [str(v) for v in series.dropna().unique()[:_s().llm_sample_values]]  # EDAIP: was 6
            lines.append(f'- id {rule_id}, column "{col}" (dtype {series.dtype}, samples {samples}): {rule}')
        prompt = f"""You are a data quality engineer. Convert each rule below into a Python validation check.

Rules:
{chr(10).join(lines)}

Return ONLY a JSON array, one object per rule, with keys:
  "id": the rule id exactly as given (integer),
  "column": the column name exactly as given,
  "dimension": one of Completeness, Validity, Uniqueness, Consistency, Accuracy, Timeliness,
  "check_name": a short label (max 6 words),
  "python_check": a single-line Python lambda `lambda v: <expr>` returning True when the value v PASSES.
                  v is always a non-null value of the column (may be str, int or float, so convert with str()/float() as needed).
                  Only use builtins, the `re` module and `date_parser(text, dayfirst=...)` (returns a datetime). No imports.
                  For uniqueness rules use "lambda v: True" and set "uniqueness": true.
  "nulls_fail": true if missing/blank values violate the rule, else false,
  "uniqueness": true only if the rule requires values to be unique.
No explanations, no markdown."""
        response = self.llm_client.complete(prompt, timeout=self.llm_client.timeout, force_llm=True)
        if not response:
            return None
        import re
        match = re.search(r'\[.*\]', response, re.DOTALL)
        if not match:
            logger.warning("LLM did not return a JSON array for assessment rules")
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as e:
            logger.warning(f"Could not parse LLM assessment-rule JSON: {e}")
            return None

    def _heuristic_check(self, col, rule):
        """Non-LLM fallback for common rule phrasings."""
        import re
        r = rule.lower()
        spec = {'column': col, 'dimension': 'Validity', 'check_name': rule[:40],
                'python_check': None, 'nulls_fail': False, 'uniqueness': False}
        has = lambda action: any(k in r for k in _s().phrases(action))  # EDAIP: phrase lists from config
        if has('not_null'):
            spec.update(dimension='Completeness', check_name='Must not be empty', nulls_fail=True,
                        python_check="lambda v: str(v).strip() != ''")
        elif has('unique'):
            spec.update(dimension='Uniqueness', check_name='Must be unique', uniqueness=True,
                        python_check="lambda v: True")
        elif re.search(r"start(?:s)? with ['\"]?([\w\-]+)", rule, re.IGNORECASE):
            prefix = re.search(r"start(?:s)? with ['\"]?([\w\-]+)", rule, re.IGNORECASE).group(1)
            spec.update(check_name=f"Starts with {prefix}",
                        python_check=f"lambda v: str(v).startswith({prefix!r})")
        elif has('email_check'):
            spec['python_check'] = r"lambda v: re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', str(v).strip()) is not None"
        elif has('numeric_check'):
            spec['python_check'] = "lambda v: str(v).replace(',', '').replace('.', '', 1).lstrip('-').isdigit()"
        elif has('date_check'):
            spec['python_check'] = "lambda v: bool(date_parser.parse(str(v)))"
        else:
            return None
        return spec

    def _apply_assessment_rules(self, violations_by_dimension, violations_by_column):
        """Evaluate user-defined assessment rules and add their failures to the report."""
        logger.info("\nPHASE 2C: EVALUATING USER ASSESSMENT RULES")
        resolved, results = [], []
        for col, rule in self.assessment_rules.items():
            actual = self._resolve_column(col)
            if actual is None or not str(rule).strip():
                results.append({'column': col, 'rule': rule, 'status': 'skipped',
                                'detail': 'column not found in data'})
                continue
            resolved.append((len(resolved), actual, str(rule)))

        specs = self._llm_build_checks(resolved) if resolved and self.llm_client.available else None
        specs_by_id = {}
        for s in specs or []:
            try:
                specs_by_id[int(s.get('id'))] = s
            except (TypeError, ValueError):
                continue

        for rule_id, col, rule in resolved:
            spec = specs_by_id.get(rule_id)
            if spec and not spec.get('uniqueness'):
                try:
                    self._compile_lambda(spec.get('python_check', ''))
                except Exception as e:
                    logger.warning(f"  LLM check for {col} unusable ({e}); using fallback")
                    spec = None
            method = 'llm' if spec else 'heuristic'
            spec = spec or self._heuristic_check(col, rule)
            if not spec:
                results.append({'column': col, 'rule': rule, 'status': 'skipped',
                                'detail': 'could not interpret rule (LLM unavailable)'})
                continue
            series = self.df_original[col]
            failures = 0
            try:
                if spec.get('nulls_fail'):
                    failures += int(series.isna().sum())
                non_null = series.dropna()
                if spec.get('uniqueness'):
                    failures += int(non_null.duplicated(keep=False).sum())
                else:
                    check = self._compile_lambda(spec.get('python_check', ''))
                    for v in non_null:
                        try:
                            if not check(v):
                                failures += 1
                        except Exception:
                            failures += 1
            except Exception as e:
                results.append({'column': col, 'rule': rule, 'status': 'error', 'detail': str(e)})
                continue

            dimension = spec.get('dimension') if spec.get('dimension') in violations_by_dimension else 'Validity'
            results.append({'column': col, 'rule': rule, 'status': 'evaluated', 'method': method,
                            'dimension': dimension, 'check_name': spec.get('check_name', ''),
                            'check': spec.get('python_check', ''), 'violations': failures})
            getattr(self, '_checks', []).append({  # EDAIP: record the check for the quality score
                'dimension': dimension, 'column': col,
                'type': f"Custom rule: {spec.get('check_name') or rule[:40]}",
                'severity': _s().severity('custom_rule'), 'checked': int(len(series)), 'failed': int(failures)})
            if failures:
                violations_by_dimension[dimension].append({
                    'column': col,
                    'type': f"Custom rule: {spec.get('check_name') or rule[:40]}",
                    'severity': _s().severity('custom_rule'),  # EDAIP: was 'HIGH'
                    'count': failures,
                    'percentage': failures / max(len(series), 1) * 100,
                    'rule': rule,
                })
                violations_by_column[col] = violations_by_column.get(col, 0) + failures
            logger.info(f"  • {col}: '{rule[:60]}' → {failures} violation(s) [{method}]")

        self.assessment_rule_results = results

    def build_report(self):
        """EDAIP: replaces generate_assessment_report(). Same report dict, but nothing is written to
        disk and the run-specific 'timestamp' and 'data_file' keys are left to the caller."""
        if self.assessment_report is None:
            self.profile_data()
        total_violations = self.assessment_report.get('total_violations', 0)
        return {
            'summary': {
                'total_records': self.assessment_report['total_records'],
                'total_columns': self.assessment_report['total_columns'],
                'columns_with_issues': len([c for c in self.assessment_report['columns'].values()
                                           if c['null_percentage'] > _s().report_column_issue_null_pct]),  # EDAIP: was 10
                'total_violations': total_violations
            },
            'column_profiles': self.assessment_report['columns'],
            'column_types': self.assessment_report.get('column_types', {}),
            'data_quality_issues': self.assessment_report.get('data_quality_issues', []),
            'violations_by_dimension': self.assessment_report.get('violations_by_dimension', {}),
            'violations_by_column': self.assessment_report.get('violations_by_column', {}),
            'rules_for_cleaning': self.rules_for_cleaning,
            'assessment_rules': self.assessment_rules,
            'assessment_rule_results': self.assessment_rule_results,
            'checks': self.assessment_report.get('checks', []),  # EDAIP: input to the quality score
        }

    def propose_cleansing(self, skip_llm_guidance: bool = False, dedup_method: str = 'keep-first'):  # EDAIP: was perform_cleansing(..., preview)
        """
        Clean the data with exactly one rule set:
        - the custom rules for this run (self.rules_for_cleaning), if any are defined, or
        - the generic default rules (rules_engine/default_cleaning.py) when there are none.
        Deduplication runs afterwards in both cases.

        preview=True writes a *proposal* for human review instead of a final file:
        {stem}_PREVIEW_{ts}.csv plus _changes.csv (every changed cell with the rule that changed it)
        and _dropped.csv (every row that would be removed, with the reason).
        """
        logger.info("=" * 80)
        logger.info("PHASE 4: CLEANSING DATA")
        logger.info("="*80)

        df_clean = self.df_original.copy()
        custom_rules = {}
        for column, rule_info in self.rules_for_cleaning.items():
            rule_text = rule_info.get('user_rule', '') if isinstance(rule_info, dict) else rule_info
            if rule_text and str(rule_text).strip():
                custom_rules[column] = str(rule_text).strip()

        rule_summary, default_report = [], []
        if custom_rules:
            mode = 'custom'
            logger.info(f"Applying {len(custom_rules)} custom rule(s); default rules are switched off for this run")
            df_clean, rule_summary = self._apply_custom_rules(df_clean, custom_rules, skip_llm_guidance)
            column_rule = {r['column']: r['rule'] for r in rule_summary if r.get('rows_changed')}
            cell_rule = lambda idx, col: column_rule.get(col, '')
        else:
            mode = 'default'
            logger.info("No custom rules for this run: applying the default cleaning rules")
            cell_log = {}
            df_clean, default_report = apply_default_rules(df_clean, cell_log=cell_log, keep_index=True)
            cell_rule = lambda idx, col: ' → '.join(cell_log.get((idx, col), []))
            for r in default_report:
                logger.info(f"  ✓ {r['rule']} | {r['column']}: {r['values_changed']} change(s)")

        df_before_dedup = df_clean
        rows_before_dedup = len(df_clean)
        keep = {'keep-first': 'first', 'keep-last': 'last', 'remove-all': False}
        if dedup_method in keep:
            df_clean = df_clean.drop_duplicates(keep=keep[dedup_method])
        else:
            logger.warning(f"Unknown dedup method '{dedup_method}', keeping all records")
        rows_removed = rows_before_dedup - len(df_clean)
        logger.info(f"Deduplication ({dedup_method}): {rows_removed} row(s) removed, {len(df_clean)} remain")

        # Exact record of what changed, keyed by the source row (0-based position in the uploaded file)
        changes = self._collect_cell_changes(df_before_dedup, cell_rule)
        empty_rows = self.df_original.index.difference(df_before_dedup.index)
        duplicate_rows = df_before_dedup.index.difference(df_clean.index)
        dropped = pd.DataFrame(
            [{'source_row': int(i), 'reason': 'empty row'} for i in empty_rows]
            + [{'source_row': int(i), 'reason': f'duplicate ({dedup_method})'} for i in duplicate_rows],
            columns=['source_row', 'reason'])
        df_clean = df_clean.reset_index(drop=True)

        # EDAIP: the original wrote {stem}_PREVIEW_{ts}.csv, _changes.csv, _dropped.csv and _summary.json
        # here. The package returns the same content; storing it (as a proposal) is the platform's job.
        summary = {
            'cells_changed': int(len(changes)),
            'rows_dropped': int(len(dropped)),
            'dedup_method': dedup_method,
            'mode': mode,
            'rules': rule_summary,
            'default_rule_changes': default_report,
            'rows_before': int(len(self.df_original)),
            'rows_after': int(len(df_clean)),
            'duplicates_removed': int(rows_removed),
        }
        logger.info(f"Cleaning proposal: {len(changes)} cell change(s), {len(dropped)} row(s) removed")
        return {'cleaned': df_clean, 'changes': changes, 'dropped': dropped, 'summary': summary}

    def _collect_cell_changes(self, df_cleaned, cell_rule):
        """Every cell whose value differs from the source file: source_row, column, original/proposed value, rule."""
        frames = []
        for col in self.df_original.columns:
            if col not in df_cleaned.columns:
                continue
            before = self.df_original[col].reindex(df_cleaned.index)
            after = df_cleaned[col]
            mask = ~((before.isna() & after.isna()) | (before.astype(str) == after.astype(str)))
            if not mask.any():
                continue
            idx = df_cleaned.index[mask.to_numpy()]
            frames.append(pd.DataFrame({
                'source_row': idx.astype(int),
                'column': col,
                'original_value': before.loc[idx].where(before.loc[idx].notna(), None).to_numpy(),
                'proposed_value': [None if pd.isna(v) else str(v) for v in after.loc[idx]],
                'rule': [cell_rule(i, col) for i in idx],
            }))
        if not frames:
            return pd.DataFrame(columns=['source_row', 'column', 'original_value', 'proposed_value', 'rule'])
        return pd.concat(frames, ignore_index=True).sort_values(['source_row', 'column'], kind='stable')

    @staticmethod
    def _run_transform(values, transformation):
        """Apply a transformation value by value; values it can't handle are kept. Returns (values, errors, first_error)."""
        errors, first_error = 0, None

        def apply_one(x):
            nonlocal errors, first_error
            if pd.isna(x):
                return x
            try:
                return transformation(x)
            except Exception as exc:
                errors += 1
                first_error = first_error or f"{type(exc).__name__}: {str(exc)[:120]}"
                return x

        return values.astype(object).apply(apply_one), errors, first_error

    def _apply_custom_rules(self, df_clean, custom_rules, skip_llm_guidance):
        """Apply plain-English custom rules: one batched LLM call, plain-English fallback per rule."""
        rule_summary, to_process = [], []
        for column, rule_text in custom_rules.items():
            actual = self._resolve_column(column)
            if actual is None:
                rule_summary.append({'column': column, 'rule': rule_text, 'method': 'skipped',
                                     'rows_changed': 0, 'detail': 'column not found in data'})
                continue
            to_process.append((len(to_process), actual, rule_text))

        transforms = {}
        self._transform_code = {}  # rule id -> LLM-written code (kept for the audit trail)
        if to_process and not skip_llm_guidance and self.llm_client.available:
            transforms = self._llm_build_transformations(df_clean, to_process)
        logger.info(f"  LLM produced usable transformations for {len(transforms)}/{len(to_process)} rule(s)")

        for rule_id, column, rule_text in to_process:
            llm_transform = transforms.get(rule_id)
            fallback = text_rule_to_transform(rule_text)
            original_values = df_clean[column].copy()
            entry = {'column': column, 'rule': rule_text,
                     'llm_code': self._transform_code.get(rule_id) if llm_transform else None}

            if llm_transform is None and fallback is None:
                rule_summary.append({**entry, 'method': 'not applied', 'rows_changed': 0,
                                     'detail': 'rule could not be interpreted'})
                logger.warning(f"  ✗ {column}: could not interpret rule '{rule_text[:60]}'")
                continue

            if llm_transform is not None:
                new_values, errors, first_error = self._run_transform(original_values, llm_transform)
                method = 'llm'
                # The LLM's code failed on most values: use the built-in interpretation if it does better
                if errors and errors >= _s().llm_fallback_failure_share * original_values.notna().sum() and fallback is not None:  # EDAIP: was errors*2 >= n
                    fb_values, fb_errors, fb_first_error = self._run_transform(original_values, fallback)
                    if fb_errors < errors:
                        logger.warning(f"  {column}: LLM transformation failed on {errors} value(s) "
                                       f"({first_error}); using the built-in interpretation instead")
                        entry['llm_error'] = first_error
                        new_values, errors, first_error, method = fb_values, fb_errors, fb_first_error,                             'fallback (LLM code failed)'
                # The LLM's code silently changed nothing: prefer the built-in interpretation if it does change values
                elif method == 'llm' and fallback is not None and                         not ((original_values.astype(str) != new_values.astype(str)) & original_values.notna()).any():
                    fb_values, fb_errors, fb_first_error = self._run_transform(original_values, fallback)
                    fb_changed = ((original_values.astype(str) != fb_values.astype(str)) & original_values.notna()).any()
                    if fb_changed and fb_errors <= errors:
                        logger.warning(f"  {column}: LLM transformation changed nothing; using the built-in interpretation")
                        entry['llm_error'] = 'LLM transformation changed no values'
                        new_values, errors, first_error, method = fb_values, fb_errors, fb_first_error,                             'fallback (LLM changed nothing)'
            else:
                new_values, errors, first_error = self._run_transform(original_values, fallback)
                method = 'fallback'

            df_clean[column] = new_values
            changed = (original_values.astype(str) != new_values.astype(str)) & original_values.notna()
            count_changed = int(changed.sum())
            detail = f'{errors} value(s) left unchanged (could not transform: {first_error})' if errors else ''
            rule_summary.append({**entry, 'method': method, 'rows_changed': count_changed, 'detail': detail})
            logger.info(f"  ✓ {column} [{method}]: {count_changed} value(s) changed"
                        + (f", {errors} left unchanged" if errors else ""))
        return df_clean, rule_summary
    
    def _llm_build_transformations(self, df, rules, batch_size=None):
        """Batched LLM calls that turn cleaning rules into screened `lambda v: ...` transformations.
        `rules` is a list of (rule_id, column, rule_text); returns {rule_id: callable}."""
        import re
        batch_size = batch_size or _s().llm_batch_size  # EDAIP: was batch_size=20
        transforms = {}
        for start in range(0, len(rules), batch_size):
            batch = rules[start:start + batch_size]
            lines = []
            for rule_id, col, rule in batch:
                samples = [str(v) for v in df[col].dropna().unique()[:_s().llm_sample_values]]  # EDAIP: was 6
                lines.append(f'- id {rule_id}, column "{col}" (dtype {df[col].dtype}, samples {samples}): {rule}')
            prompt = f"""You are a data cleaning engineer. For each rule below, write a Python transformation.

Rules:
{chr(10).join(lines)}

Return ONLY a JSON array, one object per rule, with keys:
  "id": the rule id exactly as given (integer),
  "python_transform": a single-line Python lambda `lambda v: <expr>` returning the cleaned value.
      v is always a non-null value (may be str, int or float; convert with str()/float()/int() as needed).
      Return v unchanged when it already satisfies the rule or cannot be fixed.
      Only use builtins, the `re` and `math` modules and `date_parser(text, dayfirst=...)` (returns a datetime). No imports.
No explanations, no markdown."""
            response = self.llm_client.complete(prompt, timeout=self.llm_client.timeout, force_llm=True)
            match = re.search(r'\[.*\]', response or '', re.DOTALL)
            if not match:
                logger.warning("  LLM returned no usable transformations for this batch")
                continue
            try:
                items = json.loads(match.group(0))
            except json.JSONDecodeError as e:
                logger.warning(f"  Could not parse LLM transformation JSON: {e}")
                continue
            valid_ids = {r[0] for r in batch}
            for item in items:
                try:
                    rule_id = int(item.get('id'))
                    if rule_id in valid_ids:
                        code = item.get('python_transform', '')
                        transforms[rule_id] = self._compile_lambda(code)
                        self._transform_code[rule_id] = code
                except Exception as e:
                    logger.warning(f"  Rejected LLM transformation: {e}")
        return transforms


# EDAIP: the command-line main() was not copied; the platform calls the class directly.
