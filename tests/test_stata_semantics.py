"""Stata rules that the specifications rely on (see docs/replication.md)."""
import numpy as np
import pandas as pd

from nine_euro.specs import f32, stata_gt, stata_log, stata_p75


def test_p75_whole_position_averages_neighbours():
    # n = 4, 0.75 n = 3 is whole: mean of the 3rd and 4th order statistics
    assert stata_p75(pd.Series([4.0, 1.0, 3.0, 2.0])) == 3.5


def test_p75_fractional_position_takes_next_order_statistic():
    # n = 5, 0.75 n = 3.75: the 4th order statistic
    assert stata_p75(pd.Series([5.0, 1.0, 4.0, 2.0, 3.0])) == 4.0


def test_p75_ignores_missing():
    assert stata_p75(pd.Series([1.0, np.nan, 2.0, 3.0, 4.0])) == 3.5


def test_missing_compares_greater_than_any_number():
    out = stata_gt(pd.Series([1.0, 5.0, np.nan]), 2.0)
    assert out.tolist() == [False, True, True]


def test_log_of_non_positive_is_missing():
    out = stata_log(pd.Series([np.e, 0.0, -1.0]))
    assert out.iloc[0] == 1.0 and out.iloc[1:].isna().all()


def test_float_storage_rounds_to_single_precision():
    assert f32(pd.Series([0.1])).iloc[0] == float(np.float32(0.1))
    assert f32(pd.Series([0.1])).iloc[0] != 0.1
