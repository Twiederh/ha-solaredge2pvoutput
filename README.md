# ha-solaredge2pvoutput

A native Home Assistant integration that reads inverter values from
**existing Home Assistant entities** (e.g. from the built-in SolarEdge
Modbus integration) and periodically uploads them to
**PVOutput** (https://pvoutput.org). Configured entirely through the UI
(Config Flow) - no YAML, no separate container, no extra Modbus
connection to the inverter.

This is the Home Assistant counterpart to
[`solaredge-pvoutput`](https://github.com/Twiederh/solaredge-pvoutput), a
standalone Docker container that does the same job either via direct
Modbus TCP or via the HA REST API. If Home Assistant is already polling
your inverter (which it usually is), this integration is the simpler
option: it reads the values straight out of HA's own state machine, so
there's only ever one Modbus client talking to the inverter.

Values sent to PVOutput:

- `v1` - lifetime energy yield in Wh (meter reading, `c1=1`) - PVOutput
  calculates the accurate daily energy from this itself
- `v2` - current AC power in W
- `v5` - inverter temperature (optional, can be disabled)
- `v6` - grid voltage (optional, can be disabled)

## Installation

### Option A: HACS (custom repository)

1. HACS → the 3-dot menu (top right) → **Custom repositories**.
2. Add `https://github.com/Twiederh/ha-solaredge2pvoutput` as category
   **Integration**.
3. Install "SolarEdge to PVOutput" from HACS, then restart Home Assistant.

### Option B: Manual

1. Copy `custom_components/solaredge2pvoutput` into your Home Assistant
   config's `custom_components` folder (so you end up with
   `config/custom_components/solaredge2pvoutput/...`).
2. Restart Home Assistant.

## Setup

Settings → Devices & Services → **Add Integration** → search for
"SolarEdge to PVOutput".

1. **Select source entities**: pick the entity for lifetime energy
   (required), plus optionally current power, temperature, voltage and
   inverter status. Any sensor entity works, regardless of which
   integration created it (SolarEdge Modbus, SolarEdge cloud, a template
   sensor, ...). Units are auto-detected from each entity's
   `unit_of_measurement` and converted as needed (kW → W, kWh → Wh,
   °F → °C).
2. **PVOutput account**: enter an optional name (e.g. "Roof South"), your
   API key and System ID (see below).

After setup, a diagnostic sensor **"PVOutput upload status"** is created,
showing the outcome of the most recent upload cycle (`Uploaded`,
`Skipped`, or `Dry run`) with attributes for the last status label,
power, energy and timestamp.

### Editing entities later (e.g. adding voltage)

To add, change or remove an entity on an already-configured inverter -
for example adding a voltage entity you didn't set up initially - don't
delete and re-add the integration. Instead:

Settings → Devices & Services → SolarEdge to PVOutput → the specific
entry → 3-dot menu → **Reconfigure**.

This re-opens the same two setup steps, pre-filled with the current
entities and PVOutput credentials. Fill in (or clear) whichever entity
fields you want to change and continue through to the end; the
integration reloads automatically with the new values, no restart and no
new device/entities are created. Name, API key and System ID can be
edited the same way (changing the System ID re-checks it isn't already
used by another entry).

### Multiple inverters / PV systems

You can add this integration multiple times - once per inverter. Each
instance has its own, completely independent set of source entities,
PVOutput API key/System ID, options and "upload status" sensor, so
several inverters map 1:1 to several PVOutput systems:

1. Settings → Devices & Services → **Add Integration** → "SolarEdge to
   PVOutput" again.
2. Pick the entities belonging to the *other* inverter (e.g. from a
   second SolarEdge Modbus integration entry, or differently-named
   entities if you have multiple inverters on one Modbus connection).
3. Enter a distinguishing name (recommended once you have more than one,
   e.g. "Roof South" / "Roof North" / "Flat Roof") plus that inverter's
   own PVOutput API key and System ID.

Adding the same System ID a second time is rejected ("already
   configured") - each PVOutput system can only be linked to one set of
entities within this integration.

### Get a PVOutput API key

1. Create an account at https://pvoutput.org, register your system under
   "Add Output".
2. Generate an API key: https://pvoutput.org/account.jsp → "API Settings" →
   enable Access Key.
3. You'll find the System ID in your system's URL, or under "Settings"
   for that output.

## Options

Settings → Devices & Services → SolarEdge to PVOutput → **Configure**:

| Option | Default | Description |
|---|---|---|
| Upload interval (seconds) | `300` | PVOutput allows a minimum of one update every 5 minutes without a donation account |
| Include temperature | on | Include `v5` in the upload |
| Include grid voltage | on | Include `v6` in the upload |
| Skip upload for these statuses | `Sleeping` | Comma-separated inverter statuses to skip uploading for, e.g. `Sleeping,Off`; leave empty to always upload |
| Dry run | off | Only log the payload, don't actually send it to PVOutput |

Changing an option reloads the integration and applies immediately - no
restart needed.

## Inverter status

If you select a status entity, its state is matched case-insensitively
against "Skip upload for these statuses" and the upload for that cycle is
skipped when it matches (typically **Sleeping** at night - no point
uploading 0 W). The status entity's state is accepted either as text
(`"Sleeping"`, `"Producing"`, ...) or as a numeric SunSpec status code
(1-8, as reported by the raw Modbus status register):

| Code | Meaning |
|---|---|
| 1 | Off |
| 2 | Sleeping |
| 3 | Starting |
| 4 | Producing |
| 5 | Producing (Throttled) |
| 6 | Shutting Down |
| 7 | Fault |
| 8 | Standby |

If the status entity is temporarily unavailable, the upload is still
sent (just without a status check).

## Troubleshooting

- **Integration fails to set up / shows "retrying"**: the required
  energy entity was unavailable during the first update (e.g. right
  after Home Assistant startup, before the underlying integration has
  polled the inverter yet). It retries automatically.
- **"PVOutput upload status" shows `Skipped` all day**: check which
  status your status entity reports and compare it against "Skip upload
  for these statuses" in the options - adjust the list if needed.
- **PVOutput HTTP 403**: wrong API key or System ID, or the rate limit
  was hit (uploads faster than 5 minutes apart without a donation
  account) - increase the upload interval in the options.
- No values arrive at all: verify the selected entities actually have a
  numeric state under Developer Tools → States.

## Uninstalling

Settings → Devices & Services → SolarEdge to PVOutput → 3-dot menu →
**Delete**. If installed via HACS, remove it there afterwards too.
