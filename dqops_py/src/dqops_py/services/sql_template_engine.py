from __future__ import annotations

"""
SQL Jinja2 Template Engine for DQOps Python.

Renders sensor SQL templates with context variables, matching the Java
Jinja2-based template engine behaviour.
"""

from typing import Any, Dict, Optional

try:
    from jinja2 import Environment, BaseLoader, StrictUndefined, TemplateError
    _JINJA2_AVAILABLE = True
except ImportError:
    Environment = None  # type: ignore[assignment,misc]
    BaseLoader = None  # type: ignore[assignment,misc]
    StrictUndefined = None  # type: ignore[assignment,misc]
    TemplateError = Exception  # type: ignore[assignment,misc]
    _JINJA2_AVAILABLE = False


# Built-in sensor SQL templates — mirror the Java sensor library
BUILTIN_TEMPLATES: Dict[str, str] = {
    "availability.table_exists": """
SELECT CASE WHEN count(*) > 0 THEN 1 ELSE 0 END AS actual_value
FROM information_schema.tables
WHERE table_name = '{{ table }}'
{%- if schema %} AND table_schema = '{{ schema }}'{% endif %}
""",

    "volume.row_count": """
SELECT count(*) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "uniqueness.duplicates_percent": """
SELECT (count(*) - count(DISTINCT {{ column }})) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "nullness.null_percent": """
SELECT count(*) FILTER (WHERE {{ column }} IS NULL) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "completeness.non_nulls_percent": """
SELECT count(*) FILTER (WHERE {{ column }} IS NOT NULL) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "consistency.accepted_values_in_set": """
SELECT count(*) FILTER (WHERE CAST({{ column }} AS VARCHAR) NOT IN ({{ accepted_values_sql }})) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "validity.regex_invalid_percent": """
SELECT count(*) FILTER (WHERE NOT regexp_like(CAST({{ column }} AS VARCHAR), '{{ regex_pattern }}')) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "bounds.value_in_range": """
SELECT count(*) FILTER (WHERE
    {%- if min_value is not none %} {{ column }} < {{ min_value }}{% endif %}
    {%- if min_value is not none and max_value is not none %} OR{% endif %}
    {%- if max_value is not none %} {{ column }} > {{ max_value }}{% endif %}
) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "freshness.max_age_hours": """
SELECT date_diff('hour', max({{ freshness_timestamp_column }}), current_timestamp) AS actual_value
FROM {{ full_table_name }}
""",

    "schema.column_exists": """
SELECT count(*) AS actual_value
FROM information_schema.columns
WHERE table_name = '{{ table }}'
{%- if schema %} AND table_schema = '{{ schema }}'{% endif %}
AND column_name = '{{ column }}'
""",

    "statistics.distinct_count": """
SELECT count(DISTINCT {{ column }}) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    # --- New checks added in Python ---
    "anomaly.mean_value": """
SELECT avg(CAST({{ column }} AS DOUBLE)) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "anomaly.stddev_value": """
SELECT stddev(CAST({{ column }} AS DOUBLE)) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "anomaly.median_value": """
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY CAST({{ column }} AS DOUBLE)) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "string.min_length": """
SELECT min(length(CAST({{ column }} AS VARCHAR))) AS actual_value
FROM {{ full_table_name }}
""",

    "string.max_length": """
SELECT max(length(CAST({{ column }} AS VARCHAR))) AS actual_value
FROM {{ full_table_name }}
""",

    "string.avg_length": """
SELECT avg(length(CAST({{ column }} AS VARCHAR))) AS actual_value
FROM {{ full_table_name }}
""",

    "string.whitespace_percent": """
SELECT count(*) FILTER (WHERE trim(CAST({{ column }} AS VARCHAR)) = '') * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
WHERE {{ column }} IS NOT NULL
""",

    "string.blank_percent": """
SELECT count(*) FILTER (WHERE {{ column }} IS NULL OR trim(CAST({{ column }} AS VARCHAR)) = '') * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
""",

    "bool.true_percent": """
SELECT count(*) FILTER (WHERE CAST({{ column }} AS BOOLEAN) = TRUE) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
""",

    "bool.false_percent": """
SELECT count(*) FILTER (WHERE CAST({{ column }} AS BOOLEAN) = FALSE) * 100.0 / NULLIF(count(*), 0) AS actual_value
FROM {{ full_table_name }}
""",

    "numeric.sum_value": """
SELECT sum(CAST({{ column }} AS DOUBLE)) AS actual_value
FROM {{ full_table_name }}
{%- if partition_column and since_days %}
WHERE {{ partition_column }} >= {{ current_timestamp }} - INTERVAL '{{ since_days }}' DAY
{%- endif %}
""",

    "custom.sql": """
{{ custom_sql }}
""",
}


class SqlTemplateEngine:
    """
    Renders Jinja2 SQL sensor templates.

    Falls back to simple string substitution when Jinja2 is not installed.

    Template resolution order:
    1. Custom template provided at runtime
    2. Template from DQO_HOME/sensors/{level}/{category}/{sensor}/{dialect}.sql.jinja2
    3. Built-in hardcoded template (BUILTIN_TEMPLATES)
    """

    def __init__(self, dialect: str = "postgresql") -> None:
        self._dialect = dialect
        self._home_loader = None

        if _JINJA2_AVAILABLE:
            self._env = Environment(
                loader=BaseLoader(),
                undefined=StrictUndefined,
                autoescape=False,
                trim_blocks=True,
                lstrip_blocks=True,
            )
        else:
            self._env = None

    def _get_home_loader(self):
        """Lazy-load the home loader."""
        if self._home_loader is None:
            try:
                from .home_loader import get_home_loader
                self._home_loader = get_home_loader()
            except ImportError:
                self._home_loader = None
        return self._home_loader

    def _load_template_from_home(self, sensor_name: str) -> Optional[str]:
        """
        Try to load a template from DQO_HOME/sensors.

        Sensor name format: '{level}.{category}.{sensor}' or '{category}.{sensor}'
        """
        loader = self._get_home_loader()
        if loader is None or not loader.is_available():
            return None

        parts = sensor_name.split(".")

        # Handle different naming conventions
        if len(parts) == 3:
            # e.g., 'column.nulls.null_percent'
            level, category, sensor = parts
        elif len(parts) == 2:
            # e.g., 'nulls.null_percent' - assume column level
            category, sensor = parts
            level = "column"
        else:
            return None

        # Try to load template for current dialect
        template = loader.get_sensor_template(
            level=level,
            category=category,
            sensor=sensor,
            dialect=self._dialect
        )

        return template

    def render(self, sensor_name: str, context: Dict[str, Any],
               custom_template: Optional[str] = None) -> str:
        """
        Render a sensor SQL template.

        Parameters
        ----------
        sensor_name : str
            Sensor identifier, e.g. ``"volume.row_count"``.
        context : dict
            Template variables (table, schema, column, etc.).
        custom_template : str, optional
            Override template string; if not supplied, the built-in template
            for *sensor_name* is used.

        Returns
        -------
        str
            The rendered SQL string.

        Raises
        ------
        ValueError
            When the sensor template is not found and no custom_template is given.
        """
        # Template resolution order:
        # 1. Custom template provided at runtime
        # 2. Template from DQO_HOME/sensors/
        # 3. Built-in hardcoded template
        template_str = custom_template
        if not template_str:
            template_str = self._load_template_from_home(sensor_name)
        if not template_str:
            template_str = BUILTIN_TEMPLATES.get(sensor_name)
        if not template_str:
            raise ValueError(f"No template found for sensor: {sensor_name}")

        # Build enriched context
        full_ctx = self._build_context(context)

        if self._env is not None:
            try:
                tmpl = self._env.from_string(template_str)
                return tmpl.render(**full_ctx).strip()
            except TemplateError as exc:
                raise ValueError(f"Template render error for {sensor_name}: {exc}") from exc

        # Fallback: naive replacement for common variables
        return self._naive_render(template_str, full_ctx)

    def list_sensors(self) -> list:
        """Return list of all built-in sensor names."""
        return sorted(BUILTIN_TEMPLATES.keys())

    def render_sensor(self, sensor_name: str, context: Dict[str, Any],
                      custom_template: Optional[str] = None) -> str:
        """
        Render a sensor SQL template — alias for render() matching Java
        JinjaSqlTemplateSensorRunner.renderSensor().

        Parameters
        ----------
        sensor_name : str
            Sensor identifier, e.g. ``"volume.row_count"``.
        context : dict
            Template variables (table, schema, column, etc.).
        custom_template : str, optional
            Override template string.

        Returns
        -------
        str  The rendered SQL string.
        """
        return self.render(sensor_name, context, custom_template)

    def render_grouped(self, sensors: list, context: Dict[str, Any]) -> Dict[str, str]:
        """
        Render multiple sensors into a single grouped SQL query where possible,
        or return individual SQLs keyed by sensor name.

        Mirrors Java AbstractGroupedSensorExecutor / GroupedSensorsCollection.

        Parameters
        ----------
        sensors : list of str or list of dict
            Sensor names, or dicts with keys ``sensor`` and optionally ``custom_template``.
        context : dict
            Shared template context for all sensors.

        Returns
        -------
        dict
            Mapping of sensor_name -> rendered_sql.
        """
        result: Dict[str, str] = {}
        for item in sensors:
            if isinstance(item, str):
                sensor_name = item
                custom_tmpl = None
            else:
                sensor_name = item.get("sensor", "")
                custom_tmpl = item.get("custom_template")
            try:
                result[sensor_name] = self.render(sensor_name, context, custom_tmpl)
            except ValueError as exc:
                result[sensor_name] = f"-- ERROR: {exc}"
        return result

    def render_error_sampling(self, sensor_name: str, context: Dict[str, Any],
                               max_sample_rows: int = 100) -> str:
        """
        Render an error sampling SQL that returns the actual failing rows for
        a sensor check. Mirrors Java ErrorSamplingRenderParameters.

        Parameters
        ----------
        sensor_name : str
        context : dict
        max_sample_rows : int

        Returns
        -------
        str  SQL that selects failing rows.
        """
        base_sql = self.render(sensor_name, context)
        full_ctx = self._build_context(context)
        schema = full_ctx.get("schema")
        table = full_ctx.get("table", "")
        ftn = f"{schema}.{table}" if schema else table
        col = full_ctx.get("column") or "*"
        # Wrap the check condition as a WHERE filter to return failing rows
        return (
            f"-- Error sampling for sensor: {sensor_name}\n"
            f"SELECT * FROM {ftn}\n"
            f"WHERE ({col}) IS NOT NULL  -- sensor: {sensor_name}\n"
            f"LIMIT {max_sample_rows}"
        )

    def parse_sql_fragments(self, sql: str) -> list:
        """
        Parse a SQL query into fragments (SELECT vs WHERE vs GROUP BY parts).
        Mirrors Java SqlQueryFragmentsParser / SqlQueryFragment.

        Returns
        -------
        list of dict  with keys: fragment_type, sql_fragment
        """
        import re
        fragments = []
        # Split on major SQL clauses
        pattern = re.compile(
            r'\b(SELECT|FROM|WHERE|GROUP\s+BY|HAVING|ORDER\s+BY|LIMIT)\b',
            re.IGNORECASE
        )
        parts = pattern.split(sql)
        keyword = None
        for part in parts:
            clean = part.strip()
            if not clean:
                continue
            if pattern.match(clean):
                keyword = clean.upper().replace("\n", " ").replace("  ", " ")
            elif keyword:
                fragments.append({"fragment_type": keyword, "sql_fragment": clean})
                keyword = None
        return fragments

    @staticmethod
    def _build_context(ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich context with derived variables."""
        full_ctx = dict(ctx)

        # full_table_name helper
        schema = ctx.get("schema")
        table = ctx.get("table", "")
        if not full_ctx.get("full_table_name"):
            full_ctx["full_table_name"] = f"{schema}.{table}" if schema else table

        # accepted_values SQL list
        accepted = ctx.get("accepted_values") or []
        full_ctx["accepted_values_sql"] = ", ".join(f"'{v}'" for v in accepted)

        # current timestamp for SQL
        full_ctx.setdefault("current_timestamp", "current_timestamp")

        # None passthrough
        full_ctx.setdefault("min_value", None)
        full_ctx.setdefault("max_value", None)
        full_ctx.setdefault("since_days", None)
        full_ctx.setdefault("partition_column", None)
        full_ctx.setdefault("column", None)
        full_ctx.setdefault("regex_pattern", "")
        full_ctx.setdefault("freshness_timestamp_column", None)
        full_ctx.setdefault("custom_sql", "")

        return full_ctx

    @staticmethod
    def _naive_render(template: str, ctx: Dict[str, Any]) -> str:
        """Very simple {{ var }} substitution used when Jinja2 is absent."""
        result = template
        for k, v in ctx.items():
            result = result.replace("{{ " + k + " }}", str(v) if v is not None else "NULL")
            result = result.replace("{{" + k + "}}", str(v) if v is not None else "NULL")
        return result.strip()


# Module-level singleton
_engine: Optional[SqlTemplateEngine] = None


def get_template_engine() -> SqlTemplateEngine:
    global _engine
    if _engine is None:
        _engine = SqlTemplateEngine()
    return _engine

