"""Substation point catalogue and instrument reference sources.

These local explanatory frames are deliberately separate from organisation
measurements and alert evidence. They never claim a SCADA connection or write
readings into an organisation database. M/C/S describes the field acquisition
method, not the provenance of the illustrative value.
"""
from collections import Counter
from math import pi, sin

SOURCES = {
    'thermal': ('Qualitrol transformer monitoring', 'https://www.qualitrolcorp.com/wp-content/uploads/2020/06/QTMS-Brochure_Rev2.1-English-min.pdf'),
    'gas': ('Vaisala measured and calculated DGA parameters', 'https://docs.vaisala.com/r/M211858EN-AC/en-US/GUID-FB76FF0B-60AE-45E5-B206-31A018FDCFBD'),
    'bushing': ('Qualitrol bushing monitoring', 'https://www.qualitrolcorp.com/products/QBM'),
    'breaker': ('Qualitrol circuit-breaker monitoring', 'https://www.qualitrolcorp.com/asset-solutions/breakers'),
    'arrester': ('Hitachi Energy surge-arrester monitoring', 'https://www.hitachienergy.com/products-and-solutions/surge-arresters/high-voltage-surge-arresters/excount-iii'),
    'battery': ('Eaton battery monitoring', 'https://www.eaton.com/ca/en-gb/catalog/services/eaton-cellwatch-battery-monitoring.html'),
    'relay': ('SEL protection and monitoring', 'https://selinc.com/products/'),
}
GROUPS = (
    ('transformer', 'Transformer', 20, 'Main tank, cooling, temperatures and dissolved gases'),
    ('bushings', 'Bushings', 4, 'Capacitance, dissipation factor, leakage and temperature'),
    ('oltc', 'OLTC', 4, 'Oil temperature, motor current, tap position and count'),
    ('breakers', 'Circuit Breakers', 6, 'SF₆, trip coil, timing, position and count'),
    ('ctvt', 'CTs / VTs', 4, 'Secondary quantities, terminal temperature and ratio error'),
    ('arresters', 'Surge Arresters', 3, 'Leakage-current components and discharge count'),
    ('relays', 'Relays / IEDs', 4, 'Self-test, trip contact, communications and last event'),
    ('dc', 'Batteries / DC', 5, 'String and cell measurements'),
)


def parameter(code, group, name, kind, unit, value, source, note=''):
    return dict(code=code, group=group, name=name, kind=kind, unit=unit,
                value=value, source=source, note=note)


PARAMETERS = (
    parameter('top_oil', 'transformer', 'Top-oil temperature', 'M', '°C', 68.4, 'thermal'),
    parameter('bottom_oil', 'transformer', 'Bottom-oil temperature', 'M', '°C', 55.8, 'thermal'),
    parameter('winding', 'transformer', 'Winding temperature', 'M', '°C', 76.2, 'thermal', 'Direct fibre-optic winding sensing where fitted; thermal-image estimates belong in calculated indicators.'),
    parameter('ambient', 'transformer', 'Ambient temperature', 'M', '°C', 27.0, 'thermal'),
    parameter('moisture', 'transformer', 'Oil moisture', 'M', '%RS', 12.0, 'gas', 'Relative saturation; ppm conversion additionally requires oil properties and temperature.'),
    parameter('h2', 'transformer', 'Hydrogen H₂', 'M', 'ppm', 42.0, 'gas'),
    parameter('co', 'transformer', 'Carbon monoxide CO', 'M', 'ppm', 180.0, 'gas'),
    parameter('co2', 'transformer', 'Carbon dioxide CO₂', 'M', 'ppm', 1900.0, 'gas'),
    parameter('ch4', 'transformer', 'Methane CH₄', 'M', 'ppm', 18.0, 'gas'),
    parameter('c2h6', 'transformer', 'Ethane C₂H₆', 'M', 'ppm', 12.0, 'gas'),
    parameter('c2h4', 'transformer', 'Ethylene C₂H₄', 'M', 'ppm', 8.0, 'gas'),
    parameter('c2h2', 'transformer', 'Acetylene C₂H₂', 'M', 'ppm', 0.5, 'gas'),
    parameter('oil_level', 'transformer', 'Oil level', 'M', '%', 82.0, 'thermal'),
    parameter('fan_rpm', 'transformer', 'Cooling-fan speed', 'M', 'rpm', 1450, 'thermal'),
    parameter('hotspot', 'transformer', 'Estimated hot-spot', 'C', '°C', 88.1, 'thermal', 'Local explanatory temperature model; a field implementation needs validated transformer thermal parameters.'),
    parameter('load', 'transformer', 'Load factor', 'C', '%', 68.0, 'thermal', 'Load/rated load; this presentation holds loading constant.'),
    parameter('tdcg', 'transformer', 'Total combustible gases', 'C', 'ppm', 260.5, 'gas', 'H₂ + CO + CH₄ + C₂H₆ + C₂H₄ + C₂H₂; excludes CO₂.'),
    parameter('oil_rise', 'transformer', 'Top-oil rise over ambient', 'C', 'K', 41.4, 'thermal', 'Top-oil temperature minus ambient temperature.'),
    parameter('buchholz', 'transformer', 'Buchholz alarm', 'S', '', 'Clear', 'thermal'),
    parameter('fan_command', 'transformer', 'Cooling-fan command', 'S', '', 'ON', 'thermal'),
    parameter('capacitance', 'bushings', 'Bushing capacitance', 'C', 'pF', 501.3, 'bushing', 'Derived from the capacitive leakage component and reference voltage/frequency.'),
    parameter('tan_delta', 'bushings', 'Bushing tan δ', 'C', '%', 0.30, 'bushing', 'Derived from phase-angle/current components; baseline comparison is asset-specific.'),
    parameter('bushing_leak', 'bushings', 'Bushing leakage current', 'M', 'mA', 12.0, 'bushing'),
    parameter('bushing_temp', 'bushings', 'Bushing surface temperature', 'M', '°C', 43.0, 'thermal'),
    parameter('oltc_temp', 'oltc', 'OLTC oil temperature', 'M', '°C', 52.0, 'thermal'),
    parameter('oltc_current', 'oltc', 'Tap-motor current', 'M', 'A', 0.0, 'thermal', 'Zero while the motor is idle; operation signatures require triggered acquisition.'),
    parameter('tap_position', 'oltc', 'Tap position', 'S', '', '9 / 17', 'thermal'),
    parameter('tap_count', 'oltc', 'Tap-operation count', 'C', 'operations', 1260, 'thermal', 'Accumulated operation events, not a direct analogue sensor.'),
    parameter('sf6_density', 'breakers', 'SF₆ gas density', 'M', 'kg/m³', 35.0, 'breaker', 'Applicable only to SF₆ equipment; reference requirements depend on the breaker.'),
    parameter('sf6_pressure', 'breakers', 'SF₆ gas pressure', 'M', 'bar(g)', 5.4, 'breaker'),
    parameter('coil_current', 'breakers', 'Trip-coil current peak', 'M', 'A', 4.2, 'breaker', 'Last captured operation peak, not continuous current through an idle coil.'),
    parameter('opening_time', 'breakers', 'Breaker opening time', 'C', 'ms', 42.0, 'breaker', 'Calculated from captured command and travel/contact timing.'),
    parameter('breaker_position', 'breakers', 'Breaker position', 'S', '', 'Closed', 'breaker'),
    parameter('breaker_count', 'breakers', 'Breaker-operation count', 'C', 'operations', 418, 'breaker'),
    parameter('secondary_i', 'ctvt', 'CT secondary current', 'M', 'A', 3.4, 'relay'),
    parameter('secondary_v', 'ctvt', 'VT secondary voltage', 'M', 'V', 63.5, 'relay'),
    parameter('terminal_temp', 'ctvt', 'CT / VT terminal temperature', 'M', '°C', 36.0, 'thermal'),
    parameter('ratio_error', 'ctvt', 'VT ratio error', 'C', '%', 0.12, 'relay', 'Requires an independent reference measurement; a single VT output cannot establish its own ratio error.'),
    parameter('total_leak', 'arresters', 'Total leakage current', 'M', 'mA', 0.8, 'arrester'),
    parameter('resistive_leak', 'arresters', 'Resistive leakage component', 'C', 'µA', 85.0, 'arrester', 'Extracted from total current using a suitable reference/compensated method.'),
    parameter('surge_count', 'arresters', 'Surge-discharge count', 'C', 'events', 37, 'arrester'),
    parameter('self_test', 'relays', 'Relay self-test', 'S', '', 'Healthy', 'relay'),
    parameter('trip_contact', 'relays', 'Trip-output contact', 'S', '', 'Inactive', 'relay'),
    parameter('ied_link', 'relays', 'IED communication link', 'S', '', 'Available', 'relay', 'Equipment-state example; separate from this application’s external connection.'),
    parameter('last_trip', 'relays', 'Last-trip record', 'S', '', 'No event', 'relay'),
    parameter('string_v', 'dc', 'Battery-string voltage', 'M', 'V', 124.8, 'battery'),
    parameter('string_i', 'dc', 'Battery-string current', 'M', 'A', 1.2, 'battery'),
    parameter('cell_v', 'dc', 'Pilot-cell voltage', 'M', 'V', 2.23, 'battery'),
    parameter('cell_ohmic', 'dc', 'Pilot-cell ohmic value', 'M', 'mΩ', 0.32, 'battery', 'Measured by a suitable battery-monitoring instrument; not a direct capacity measurement.'),
    parameter('cell_temp', 'dc', 'Pilot-cell temperature', 'M', '°C', 25.5, 'battery'),
)
# The active overview requires twenty directly measured field quantities.
# Thermal estimates, load factor and alarm contacts are not counted as these 20.
TRANSFORMER_MEASUREMENTS = (
    parameter('top_oil','transformer','Top-oil temperature','M','°C',68.4,'thermal'),
    parameter('bottom_oil','transformer','Bottom-oil temperature','M','°C',55.8,'thermal'),
    parameter('winding','transformer','Direct winding temperature','M','°C',76.2,'thermal','Direct fibre-optic winding probe and transmitter. A conventional CT-heated winding-temperature indicator is an estimate and is not counted as a directly measured winding quantity.'),
    parameter('ambient','transformer','Ambient temperature','M','°C',27.0,'thermal'),
    parameter('moisture','transformer','Oil moisture','M','%RS',12.0,'gas'),
    parameter('h2','transformer','Hydrogen H₂','M','ppm',42.0,'gas'),
    parameter('co','transformer','Carbon monoxide CO','M','ppm',180.0,'gas'),
    parameter('co2','transformer','Carbon dioxide CO₂','M','ppm',1900.0,'gas'),
    parameter('ch4','transformer','Methane CH₄','M','ppm',18.0,'gas'),
    parameter('c2h6','transformer','Ethane C₂H₆','M','ppm',12.0,'gas'),
    parameter('c2h4','transformer','Ethylene C₂H₄','M','ppm',8.0,'gas'),
    parameter('c2h2','transformer','Acetylene C₂H₂','M','ppm',0.5,'gas'),
    parameter('oil_level','transformer','Oil level','M','%',82.0,'thermal'),
    parameter('fan_rpm','transformer','Cooling-fan speed','M','rpm',1450,'thermal'),
    parameter('tank_pressure','transformer','Tank gauge pressure','M','kPa(g)',2.5,'thermal'),
    parameter('pump_current','transformer','Cooling-pump motor current','M','A',3.2,'thermal'),
    parameter('hv_current','transformer','HV bushing-CT current','M','A',148.7,'relay','CT secondary is measured by a metering IED and scaled using the configured CT ratio; it is not connected directly to an RTU analogue voltage input.'),
    parameter('hv_voltage','transformer','HV line voltage','M','kV',132.0,'relay'),
    parameter('lv_voltage','transformer','LV line voltage','M','kV',33.0,'relay'),
    parameter('cooling_outlet','transformer','Cooling-oil outlet temperature','M','°C',51.2,'thermal'),
)
PARAMETERS = TRANSFORMER_MEASUREMENTS + tuple(p for p in PARAMETERS if p['group']!='transformer')
SOURCES.update({
 'dga_piping': ('DGA oil intake and return connections','https://docs.vaisala.com/r/M211857EN-W/en-US/GUID-8E3947EB-672B-4B8F-A915-34A6E13E58DB/GUID-CE3F93AF-C8F5-41DD-9BE6-E0A400DC4CF3'),
 'direct_winding': ('Direct winding temperature and remote output','https://www.qualitrolcorp.com/products/T-Guard-Link'),
 'analogue_temperature': ('Oil/winding temperature indicators and remote outputs','https://www.qualitrolcorp.com/products/AKM345'),
})

KINDS = {'M': 'Measured', 'C': 'Calculated', 'S': 'Equipment state'}
