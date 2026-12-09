import pytest

from app.accounting import (
    bucket_start,
    compute_delta,
    crossed_thresholds,
    human_bytes,
    is_randomized_mac,
    percent,
    rate_bps,
)


def test_first_reading_is_baseline():
    d = compute_delta(None, None, 1000, 500)
    assert (d.rx, d.tx, d.reset) == (0, 0, False)


def test_normal_delta():
    d = compute_delta(1000, 500, 1600, 800)
    assert (d.rx, d.tx, d.reset) == (600, 300, False)


def test_rx_counter_reset_only():
    d = compute_delta(5000, 1000, 200, 1500)
    assert d.rx == 200          # counted since reboot
    assert d.tx == 500
    assert d.reset is True


def test_both_counters_reset():
    d = compute_delta(5000, 4000, 10, 20)
    assert (d.rx, d.tx, d.reset) == (10, 20, True)


def test_rate_normal():
    # 1000 bytes in 2 s -> 4000 bit/s
    assert rate_bps(0, 1000, 100.0, 102.0) == pytest.approx(4000.0)


def test_rate_after_reset_uses_current_value():
    assert rate_bps(1_000_000, 500, 10.0, 12.0) == pytest.approx(2000.0)


def test_rate_zero_dt():
    assert rate_bps(0, 100, 5.0, 5.0) == 0.0


def test_bucket_alignment():
    assert bucket_start(1000, 300) == 900
    assert bucket_start(1199, 300) == 900
    assert bucket_start(1200, 300) == 1200


def test_threshold_crossing():
    assert crossed_thresholds(49, 51) == [50]
    assert crossed_thresholds(49, 80) == [50, 75]
    assert crossed_thresholds(10, 100) == [50, 75, 90, 100]
    assert crossed_thresholds(60, 60) == []
    assert crossed_thresholds(95, 101) == [100]


def test_percent():
    assert percent(50, 100) == 50
    assert percent(1, 0) == 0


def test_randomized_mac_detection():
    assert is_randomized_mac("02:11:22:33:44:55") is True
    assert is_randomized_mac("a8:29:48:a9:96:a8") is False  # 0xa8 & 0x02 == 0
    assert is_randomized_mac("aa:bb:cc:dd:ee:ff") is True   # 0xaa & 0x02 == 2
    assert is_randomized_mac("not-a-mac") is False


def test_human_bytes():
    assert human_bytes(999) == "999 B"
    assert human_bytes(1500) == "1.50 KB"
    assert human_bytes(12_450_000_000) == "12.45 GB"
