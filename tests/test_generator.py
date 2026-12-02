from data_generator.generate import inject_anomaly, sensor_values


def test_sensor_cycle():
    first = sensor_values(2, 1)
    later = sensor_values(2, 100)
    assert first == sensor_values(2, 1)
    assert all(f"sensor_{i}" in first for i in range(1, 22))
    assert later["temperature_c"] > first["temperature_c"]
    assert later["rpm"] < first["rpm"]
    spiked = later.copy()
    inject_anomaly(spiked)
    assert spiked["temperature_c"] == later["temperature_c"] + 25
    assert spiked["vibration_mm_s"] > later["vibration_mm_s"]
