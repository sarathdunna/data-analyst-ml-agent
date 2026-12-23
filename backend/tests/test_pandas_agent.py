import pandas as pd
import pytest

from app.agents.pandas_agent import PandasOpRequest, run_pandas_op


@pytest.fixture
def df():
    return pd.DataFrame({"age": [20, 30, 40], "home city": ["Pune", "Delhi", "Pune"]})


def _run(df, **kwargs):
    return run_pandas_op(df, PandasOpRequest(**kwargs))


@pytest.mark.parametrize("op,value,expected", [
    ("==", 30, [30]), ("!=", 30, [20, 40]), (">", 30, [40]),
    ("<", 30, [20]), (">=", 30, [30, 40]), ("<=", 30, [20, 30]),
])
def test_filter_comparisons(df, op, value, expected):
    result = _run(df, op="filter", filter_col="age", filter_op=op, filter_value=value)
    assert [r["age"] for r in result["rows"]] == expected


def test_filter_column_name_with_space(df):
    result = _run(df, op="filter", filter_col="home city", filter_op="==", filter_value="Pune")
    assert result["row_count"] == 2


@pytest.mark.parametrize("column", [
    "age` + 0 == 1 or `age",
    "age` == @val.__class__.__name__ or `age",
    "missing",
])
def test_filter_rejects_unknown_or_crafted_column(df, column):
    with pytest.raises(ValueError, match="Unknown column"):
        _run(df, op="filter", filter_col=column, filter_op="==", filter_value=30)


def test_filter_incompatible_value_is_a_client_error(df):
    with pytest.raises(ValueError, match="Cannot compare"):
        _run(df, op="filter", filter_col="age", filter_op=">", filter_value="abc")


def test_pivot_rejects_unlisted_agg_func(df):
    with pytest.raises(ValueError, match="agg_func"):
        _run(df, op="pivot", pivot_index="home city", pivot_columns="age",
             pivot_values="age", agg_func="to_string")
