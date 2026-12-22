"""Shift calendar: turns clock timestamps into "working hours".

A work centre with 2 shifts x 8 h works 06:00-22:00, Monday to Friday. An operation that
starts Friday 20:00 and ends Monday 08:00 took 4 working hours, not 60 clock hours.
"""
import numpy as np
import pandas as pd

ORIGIN = pd.Timestamp("2026-05-25")  # a Monday, before the first simulated record
DAY_START = 6                        # first shift starts at 06:00


def to_working_hours(timestamp, hours_per_day):
    """Working hours elapsed between ORIGIN and the timestamp."""
    shifted = pd.Timestamp(timestamp) - pd.Timedelta(hours=DAY_START)
    day = shifted.normalize()
    full_days = np.busday_count(ORIGIN.date(), day.date())
    in_day = 0.0
    if np.is_busday(day.date()):
        in_day = min((shifted - day).total_seconds() / 3600, hours_per_day)
    return full_days * hours_per_day + in_day


def from_working_hours(hours, hours_per_day, is_end=False):
    """Inverse of to_working_hours. An END on a day boundary belongs to the earlier day."""
    days, rest = divmod(round(hours, 4), hours_per_day)
    if is_end and rest == 0 and days > 0:
        days, rest = days - 1, hours_per_day
    day = np.busday_offset(ORIGIN.date(), int(days), roll="forward")
    stamp = pd.Timestamp(day) + pd.Timedelta(hours=DAY_START + rest)
    return stamp.round("s")


def working_hours(start, end, hours_per_day):
    """Working hours between two timestamps (negative if end is before start)."""
    if pd.isna(start) or pd.isna(end):
        return np.nan
    return to_working_hours(end, hours_per_day) - to_working_hours(start, hours_per_day)
