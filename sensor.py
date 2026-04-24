import logging
import json
import os
import math
from datetime import datetime, timedelta
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.components.sensor import SensorEntity, SensorStateClass, SensorDeviceClass
from homeassistant.const import (
    PERCENTAGE, UnitOfPower, UnitOfTemperature, 
    CURRENCY_EURO, UnitOfElectricPotential, UnitOfElectricCurrent,
    UnitOfEnergy
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, config_entry, async_add_entities):
    coordinator = BatteryCoordinator(hass, config_entry.data, config_entry.entry_id)
    
    sensors = [
        # --- BASIS BATTERIJ ---
        BatterySensor(coordinator, "SoC", "soc", PERCENTAGE, SensorDeviceClass.BATTERY),
        BatterySensor(coordinator, "Batterij Vermogen Totaal", "p_total", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Batterij DC Stroom", "i_dc", UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT),
        BatterySensor(coordinator, "Batterij DC Spanning", "v_dc", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
        BatterySensor(coordinator, "State of Health", "soh", PERCENTAGE, None),
        BatterySensor(coordinator, "Batterij Cycli", "cycles", None, None),
        
        # --- NIEUW: HEALTH & EFFICIENCY ---
        BatteryTextSensor(coordinator, "Health Check", "health_msg", "mdi:heart-pulse"),
        BatterySensor(coordinator, "Round Trip Efficiency", "rte", PERCENTAGE, None),
        
        # --- VICTRON-STYLE TIJD ---
        BatteryTextSensor(coordinator, "Tijd tot Leeg", "time_to_empty", "mdi:battery-clock"),
        BatteryTextSensor(coordinator, "Tijd tot Vol", "time_to_full", "mdi:battery-arrow-up-clock"),
        
        # --- ENERGIE BALANS & ZON ---
        BatterySensor(coordinator, "Zon naar Batterij", "solar_to_bat", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Zon naar Net", "solar_to_grid", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "P1 Werkelijk Totaal", "p_net_real", UnitOfPower.WATT, SensorDeviceClass.POWER),

        # --- FINANCIËN & ROI ---
        BatterySensor(coordinator, "Besparing Totaal", "savings", CURRENCY_EURO, SensorDeviceClass.MONETARY),
        BatterySensor(coordinator, "ROI Percentage", "roi_perc", PERCENTAGE, None),
        BatterySensor(coordinator, "Batterij Geladen Totaal", "energy_in", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY),
        BatterySensor(coordinator, "Batterij Ontladen Totaal", "energy_out", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY),
        
        # --- INVERTERS VERMOGEN ---
        BatterySensor(coordinator, "Inverter L1 Vermogen", "p1", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Inverter L2 Vermogen", "p2", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Inverter L3 Vermogen", "p3", UnitOfPower.WATT, SensorDeviceClass.POWER),
        
        # --- NETTO RESULTAAT (SIM P1) ---
        BatterySensor(coordinator, "Netto P1 Totaal (Sim)", "sim_p_total", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Netto P1 L1 (Sim)", "sim_p1", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Netto P1 L2 (Sim)", "sim_p2", UnitOfPower.WATT, SensorDeviceClass.POWER),
        BatterySensor(coordinator, "Netto P1 L3 (Sim)", "sim_p3", UnitOfPower.WATT, SensorDeviceClass.POWER),
        
        # --- PERFORMANCE & TEMPERATUREN ---
        BatterySensor(coordinator, "Autarkie Score", "autarky", PERCENTAGE, None),
        BatterySensor(coordinator, "Eigenverbruik Score", "self_consumption", PERCENTAGE, None),
        BatterySensor(coordinator, "Batterij Temperatuur", "t_bat", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
        BatterySensor(coordinator, "Inverter L1 Temperatuur", "t_inv1", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
        BatterySensor(coordinator, "Inverter L2 Temperatuur", "t_inv2", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
        BatterySensor(coordinator, "Inverter L3 Temperatuur", "t_inv3", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
        
        # --- STATUSSEN ---
        BatteryStatusSensor(coordinator),
        BatteryInverterStatusSensor(coordinator, "L1", "inv_l1_stat"),
        BatteryInverterStatusSensor(coordinator, "L2", "inv_l2_stat"),
        BatteryInverterStatusSensor(coordinator, "L3", "inv_l3_stat")
    ]
    
    async_add_entities(sensors)
    async_track_time_interval(hass, coordinator.update_logic, timedelta(seconds=config_entry.data.get("update_interval", 5)))

class BatteryCoordinator:
    def __init__(self, hass, config, entry_id):
        self.hass = hass
        self._config = config
        self._entry_id = entry_id
        self._state_file = hass.config.path(f"sim_battery_{entry_id}.json")
        self.data = {
            "soc": 50.0, "soh": 100.0, "savings": 0.0, "energy_in": 0.001, "energy_out": 0.0, "cycles": 0.0,
            "p_total": 0.0, "p1": 0.0, "p2": 0.0, "p3": 0.0, "p_net_real": 0.0,
            "i_dc": 0.0, "v_dc": 52.4, "sim_p_total": 0.0, "sim_p1": 0.0, "sim_p2": 0.0, "sim_p3": 0.0,
            "autarky": 0.0, "self_consumption": 0.0, "roi_perc": 0.0, "rte": 100.0, "health_msg": "Healthy",
            "solar_to_bat": 0.0, "solar_to_grid": 0.0,
            "time_to_empty": "N.v.t.", "time_to_full": "N.v.t.",
            "t_bat": 20.0, "t_inv1": 25.0, "t_inv2": 25.0, "t_inv3": 25.0,
            "status": "Standby", "inv_l1_stat": "Standby", "inv_l2_stat": "Standby", "inv_l3_stat": "Standby",
            "mode": "Smart (Dynamic)"
        }
        self._last_run = datetime.now()
        self._load_data()
        hass.bus.async_listen("sim_battery_mode_changed", self._handle_mode_change)

    def _format_time(self, hours_decimal):
        if hours_decimal <= 0 or hours_decimal > 240: return "N.v.t."
        total_min = int(hours_decimal * 60)
        return f"{total_min // 60}u {total_min % 60}m"

    def _handle_mode_change(self, event):
        self.data["mode"] = event.data.get("mode")

    def _load_data(self):
        if os.path.exists(self._state_file):
            try:
                with open(self._state_file, 'r') as f:
                    self.data.update(json.load(f))
            except: pass

    def _save_data(self):
        try:
            with open(self._state_file, 'w') as f:
                json.dump({k: self.data[k] for k in ["soc", "soh", "savings", "energy_in", "energy_out", "t_bat", "roi_perc", "cycles"]}, f)
        except: pass

    async def update_logic(self, _):
        now = datetime.now()
        dt = (now - self._last_run).total_seconds()
        self._last_run = now
        if dt <= 0: return

        try:
            p_net_phases = []
            for i in range(1, 4):
                imp_state = self.hass.states.get(self._config[f"l{i}_import_kw"]).state
                exp_state = self.hass.states.get(self._config[f"l{i}_export_kw"]).state
                def to_watt(val):
                    if val in [None, 'unknown', 'unavailable', 'none']: return 0.0
                    return float(str(val).replace(',', '.')) * 1000
                p_net_phases.append(to_watt(imp_state) - to_watt(exp_state))
            
            p_net_real = sum(p_net_phases)
            self.data["p_net_real"] = p_net_real
            
            price_state = self.hass.states.get(self._config["price_sensor"]).state
            price = float(str(price_state).replace(',', '.')) if price_state not in [None, 'unknown'] else 0.0
            
            temp_state = self.hass.states.get(self._config["temp_sensor"]).state
            t_out = float(str(temp_state).replace(',', '.')) if temp_state not in [None, 'unknown'] else 20.0
        except Exception as e:
            _LOGGER.error("BatteryLabs Data Error: %s", e)
            return

        # 1. Inverter Logica (incl. 95% rendement)
        limit_phase = self._config["inv_kw_per_phase"] * 1000
        p_bat_phases = [0.0, 0.0, 0.0]
        
        if self.data["mode"] == "Full Charge (Force)":
            p_bat_phases = [limit_phase] * 3
        else:
            for i in range(3):
                if p_net_phases[i] > 10 and self.data["soc"] > self._config["min_soc"]:
                    p_bat_phases[i] = -min(p_net_phases[i], limit_phase)
                elif p_net_phases[i] < -10 and self.data["soc"] < 100:
                    p_bat_phases[i] = min(abs(p_net_phases[i]), limit_phase)

        p_total_raw = sum(p_bat_phases)
        p_eff = p_total_raw * 0.95 if p_total_raw > 0 else p_total_raw / 0.95
        
        # Update vermogens en statussen
        self.data.update({
            "p1": p_bat_phases[0], "p2": p_bat_phases[1], "p3": p_bat_phases[2], 
            "p_total": p_total_raw
        })

        for i in range(1, 4):
            val = self.data[f"p{i}"]
            status_key = f"inv_l{i}_stat"
            if abs(val) < 5:
                self.data[status_key] = "Standby"
            elif val > 0:
                self.data[status_key] = "Laden"
            else:
                self.data[status_key] = "Ontladen"

        # 2. Thermische Simulatie (Dynamisch)
        # We simuleren dat 6% van het vermogen wordt omgezet in warmte (interne weerstand)
        # De batterij koelt ook af naar de omgeving (t_out)
        heat_gain = (abs(p_total_raw) * 0.06) / 500 
        cooling = (self.data["t_bat"] - t_out) * 0.0015
        self.data["t_bat"] = round(self.data["t_bat"] + (heat_gain - cooling) * (dt/60), 2)

        # 3. Health Check (BMS Analyse)
        health = "Healthy"
        if self.data["t_bat"] > 45: health = "Warning: Overheating"
        elif self.data["t_bat"] < 5: health = "Caution: Low Temp"
        elif self.data["soc"] < 10: health = "Caution: Low Battery"
        elif self.data["soh"] < 80: health = "Warning: High Degradation"
        self.data["health_msg"] = health

        # 4. Solar Yield & Tijdberekening
        if p_net_real < 0:
            overschot = abs(p_net_real)
            self.data["solar_to_bat"] = min(overschot, max(0, p_total_raw))
            self.data["solar_to_grid"] = max(0, overschot - self.data["solar_to_bat"])
        else:
            self.data["solar_to_bat"] = 0.0
            self.data["solar_to_grid"] = 0.0

        cap_wh = self._config["cap_kwh"] * 1000
        if p_total_raw < -50:
            usable_wh = ((self.data["soc"] - self._config["min_soc"]) / 100) * cap_wh
            self.data["time_to_empty"] = self._format_time(usable_wh / abs(p_total_raw))
            self.data["time_to_full"] = "N.v.t."
        elif p_total_raw > 50:
            needed_wh = ((100 - self.data["soc"]) / 100) * cap_wh
            self.data["time_to_full"] = self._format_time(needed_wh / p_total_raw)
            self.data["time_to_empty"] = "N.v.t."
        else:
            self.data["time_to_empty"] = "N.v.t."
            self.data["time_to_full"] = "N.v.t."

        # 5. Energie Counters, Cycli & RTE
        cap_kwh = self._config.get("cap_kwh", 10.0)
        if p_total_raw > 0: 
            self.data["energy_in"] += (p_total_raw / 1000) * (dt / 3600)
        elif p_total_raw < -10: 
            energy_out_delta = (abs(p_total_raw) / 1000) * (dt / 3600)
            self.data["energy_out"] += energy_out_delta
            if cap_kwh > 0:
                self.data["cycles"] = round(self.data.get("cycles", 0.0) + (energy_out_delta / cap_kwh), 4)

        # Round Trip Efficiency berekening
        if self.data["energy_in"] > 0.1:
            self.data["rte"] = round((self.data["energy_out"] / self.data["energy_in"]) * 100, 1)

        # 6. Finale Updates
        self.data["soc"] = max(0, min(100, self.data["soc"] + (p_eff * (dt/3600) / cap_wh) * 100))
        self.data["sim_p_total"] = p_net_real + p_total_raw
        self.data["v_dc"] = 48.0 + (self.data["soc"] / 100 * 8.4)
        self.data["i_dc"] = self.data["p_total"] / self.data["v_dc"]
        
        if p_total_raw < -10 and price > 0:
            self.data["savings"] += (abs(p_total_raw) / 1000) * (dt / 3600) * price
        self.data["roi_perc"] = (self.data["savings"] / self._config.get("system_cost_euro", 15000)) * 100

        self.data["status"] = "Laden" if p_total_raw > 50 else "Ontladen" if p_total_raw < -50 else "Standby"
        
        # Inverter temperaturen gebaseerd op belasting en omgeving
        self.data["t_inv1"] = t_out + (abs(self.data["p1"]) / 110)
        self.data["t_inv2"] = t_out + (abs(self.data["p2"]) / 110)
        self.data["t_inv3"] = t_out + (abs(self.data["p3"]) / 110)
        
        if now.minute % 10 == 0: self._save_data()

# --- SENSOR CLASSES ---

class BatterySensor(SensorEntity):
    def __init__(self, coordinator, name_suffix, data_key, unit, device_class):
        self._coordinator = coordinator
        self._attr_name = f"BatteryLabs {name_suffix}"
        self._data_key = data_key
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING if unit == "kWh" else SensorStateClass.MEASUREMENT
        self._attr_unique_id = f"bl_{data_key}_{coordinator._entry_id}"
    @property
    def native_value(self):
        val = self._coordinator.data.get(self._data_key, 0)
        return round(val, 2) if isinstance(val, (int, float)) else val
    @property
    def device_info(self): return {"identifiers": {(DOMAIN, self._coordinator._entry_id)}, "name": "BatteryLabs Systeem"}

class BatteryTextSensor(SensorEntity):
    def __init__(self, coordinator, name_suffix, data_key, icon):
        self._coordinator = coordinator
        self._attr_name = f"BatteryLabs {name_suffix}"
        self._data_key = data_key
        self._attr_icon = icon
        self._attr_unique_id = f"bl_txt_{data_key}_{coordinator._entry_id}"
    @property
    def native_value(self): return self._coordinator.data.get(self._data_key, "N.v.t.")
    @property
    def device_info(self): return {"identifiers": {(DOMAIN, self._coordinator._entry_id)}, "name": "BatteryLabs Systeem"}

class BatteryStatusSensor(SensorEntity):
    def __init__(self, coordinator):
        self._coordinator = coordinator
        self._attr_name = "BatteryLabs Systeem Status"
        self._attr_unique_id = f"bl_status_{coordinator._entry_id}"
    @property
    def native_value(self): return self._coordinator.data.get("status", "Standby")
    @property
    def device_info(self): return {"identifiers": {(DOMAIN, self._coordinator._entry_id)}, "name": "BatteryLabs Systeem"}

class BatteryInverterStatusSensor(SensorEntity):
    def __init__(self, coordinator, phase, data_key):
        self._coordinator = coordinator
        self._attr_name = f"BatteryLabs Inverter {phase} Status"
        self._attr_unique_id = f"bl_stat_{phase}_{coordinator._entry_id}"
        self._data_key = data_key
    @property
    def native_value(self): return self._coordinator.data.get(self._data_key, "Standby")
    @property
    def device_info(self): return {"identifiers": {(DOMAIN, self._coordinator._entry_id)}, "name": "BatteryLabs Systeem"}