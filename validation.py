"""Input validation utilities."""
from typing import Dict, Any
from config.config import CHARGING_PARAMS

efficiency = CHARGING_PARAMS['battery_efficiency']
voltage = CHARGING_PARAMS['voltage']
min_power = CHARGING_PARAMS['min_power']


def validate_charging_input(data: Dict[str, Any]) -> tuple[bool, float, str]:
    """Validate charging session input data."""
    energy_max = 3 * voltage * data["max_current"] * data["duration"] * efficiency / 1000  # [kWh]
    energy_min = min_power * 1 * efficiency  # [kWh]

    if data["energy"] > energy_max:
        return [False, energy_max, "energy_max"]
    if data["energy"] < energy_min:
        return [False, energy_min, "energy_min"]
    else:
        return [True, None, "OK"]
