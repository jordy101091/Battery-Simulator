import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import DOMAIN

class BatteryLabsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            # Hier zetten we de tekst om naar getallen voor de opslag
            try:
                processed_input = user_input.copy()
                processed_input["cap_kwh"] = float(str(user_input["cap_kwh"]).replace(',', '.'))
                processed_input["inv_kw_per_phase"] = float(str(user_input["inv_kw_per_phase"]).replace(',', '.'))
                processed_input["min_soc"] = float(str(user_input["min_soc"]).replace(',', '.'))
                processed_input["update_interval"] = int(user_input["update_interval"])
                return self.async_create_entry(title="BatteryLabs Systeem", data=processed_input)
            except Exception:
                errors["base"] = "invalid_numbers"

        return self.async_show_form(
            step_id="user", 
            data_schema=self._get_schema(),
            errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BatteryLabsOptionsFlowHandler(config_entry)

    def _get_schema(self, defaults=None):
        if defaults is None: defaults = {}
        
        # We gebruiken hier 'str' voor ALLES behalve de selectors om HA niet te verwarren
        return vol.Schema({
            vol.Required("l1_import_kw", default=defaults.get("l1_import_kw")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("l1_export_kw", default=defaults.get("l1_export_kw")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("l2_import_kw", default=defaults.get("l2_import_kw")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("l2_export_kw", default=defaults.get("l2_export_kw")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("l3_import_kw", default=defaults.get("l3_import_kw")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("l3_export_kw", default=defaults.get("l3_export_kw")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("price_sensor", default=defaults.get("price_sensor")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("temp_sensor", default=defaults.get("temp_sensor")): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor")),
            vol.Required("cap_kwh", default=str(defaults.get("cap_kwh", "10.0"))): str,
            vol.Required("inv_kw_per_phase", default=str(defaults.get("inv_kw_per_phase", "3.0"))): str,
            vol.Required("min_soc", default=str(defaults.get("min_soc", "10.0"))): str,
            vol.Required("update_interval", default=str(defaults.get("update_interval", "5"))): str,
        })

class BatteryLabsOptionsFlowHandler(config_entries.OptionsFlow):
    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            # Dezelfde conversie bij het opslaan van opties
            try:
                processed_input = user_input.copy()
                processed_input["cap_kwh"] = float(str(user_input["cap_kwh"]).replace(',', '.'))
                processed_input["inv_kw_per_phase"] = float(str(user_input["inv_kw_per_phase"]).replace(',', '.'))
                processed_input["min_soc"] = float(str(user_input["min_soc"]).replace(',', '.'))
                processed_input["update_interval"] = int(user_input["update_interval"])
                
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data={**self.config_entry.data, **processed_input}
                )
                return self.async_create_entry(title="", data=processed_input)
            except:
                return self.async_show_form(step_id="init", data_schema=self._get_schema(user_input))

        return self.async_show_form(
            step_id="init",
            data_schema=self.hass.config_entries.async_get_config_flow(DOMAIN)._get_schema(self.config_entry.data)
        )