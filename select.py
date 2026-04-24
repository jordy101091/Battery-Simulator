from homeassistant.components.select import SelectEntity
from .const import DOMAIN

async def async_setup_entry(hass, config_entry, async_add_entities):
    async_add_entities([BatteryModeSelect(config_entry)])

class BatteryModeSelect(SelectEntity):
    def __init__(self, config_entry):
        self._entry_id = config_entry.entry_id
        self._attr_name = "BatteryLabs Strategie"
        self._attr_unique_id = f"{config_entry.entry_id}_mode"
        self._attr_options = ["Eco (Zelfverbruik)", "Smart (Dynamic)", "Full Charge (Force)"]
        self._attr_current_option = "Smart (Dynamic)"

    async def async_select_option(self, option: str) -> None:
        self._attr_current_option = option
        self.hass.bus.async_fire("sim_battery_mode_changed", {"mode": option})
        self.async_write_ha_state()

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": "BatteryLabs Systeem",
            "manufacturer": "BatteryLabs",
            "model": "Smart 3-Phase Simulator",
            "sw_version": "2.4.0",
        }