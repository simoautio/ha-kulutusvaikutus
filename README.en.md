<img src="custom_components/kulutusvaikutus/brand/icon.png" alt="" width="96" align="right">

# Kulutusvaikutus (consumption impact)

**A Home Assistant integration that shows the consumption impact of your Finnish hybrid electricity contract while the month is still running.**

🇫🇮 [Ohjeet suomeksi](README.md)

Finnish "hybrid" contracts (for example Oomi Jousto) charge a *fixed price + consumption impact* ("kulutusvaikutus"). You normally learn the impact only from the invoice. This integration calculates the same figure continuously, so you can see:

- which way your consumption impact is heading this month
- how much it has cost or saved you so far, in euros
- whether electricity is cheaper or more expensive than the monthly average right now
- quarter-hour spot prices for today and tomorrow

## What is the consumption impact?

You pay a fixed price for electricity. Each month a small correction is added that depends on **when** you used it:

- Mostly during **cheap** periods (e.g. at night) → the impact is **negative** and your price goes down.
- Mostly during **expensive** periods (e.g. weekday evenings) → the impact is **positive** and your price goes up.
- Evenly → the impact is close to zero.

**Example:** your fixed price is 9.00 c/kWh. The month's average spot price was 10.00 c/kWh, but the electricity you used cost on average only 8.00 c/kWh on the exchange. Impact = 8.00 − 10.00 = −2.00 c/kWh, so you pay 7.00 c/kWh.

```
impact = A / B − C

A = each quarter hour's consumption × that quarter's spot price, summed
B = total consumption of the month (kWh)
C = plain average of the month's spot prices (c/kWh)
```

## Requirements

- **Home Assistant** 2025.1 or newer (the integration's own icon is shown from 2026.3).
- **[HACS](https://hacs.xyz)** (recommended).
- **A sensor that measures the total consumption of your home** as an increasing reading (kWh) – the one you would use in the Energy dashboard, such as a P1/HAN reader or a main-panel energy meter.

Spot prices are fetched automatically. No API key is needed.

## Installation

[![Open the repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=simoautio&repository=ha-kulutusvaikutus&category=integration)

Or by hand:

1. Open **HACS** → **three dots** in the top right → **Custom repositories**.
2. Add `https://github.com/simoautio/ha-kulutusvaikutus` with type **Integration**.
3. Find **Kulutusvaikutus** in HACS and press **Download**.
4. **Restart Home Assistant.**

Without HACS: copy `custom_components/kulutusvaikutus` from the [latest release](https://github.com/simoautio/ha-kulutusvaikutus/releases) into `config/custom_components/` and restart.

## Setup

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=kulutusvaikutus)

Or: **Settings → Devices & services → Add integration → Kulutusvaikutus**.

| Field | What to enter |
| --- | --- |
| Electricity contract | Your contract. Choose *Other contract* if it is not listed. |
| Consumption sensor | The energy sensor (kWh) for your home's total consumption. |
| Fixed energy price | Your contract price in c/kWh, including VAT. |
| Basic fee per month | Your monthly fee in €. Leave 0 if there is none. |
| Transfer price | Your grid company's fee in c/kWh incl. VAT. Only affects the *Total electricity price* sensor. May be left at 0. |
| Electricity tax | Pre-filled with 2.918 c/kWh (tax class I incl. VAT). Only affects the total price. |
| Value added tax | Pre-filled with 25.5 %. |
| Length of the cheapest period | How long a continuous cheapest period to look for each day (default 3 h). |

*Other contract* additionally asks for the calculation period (quarter hour or hour), whether VAT is added to the impact, and whether the energy price is floored at zero.

Sensors appear immediately. If Home Assistant has history for the consumption sensor, the month so far is filled in from it. Settings can be changed later with **Configure**.

**Language:** the UI follows your Home Assistant language and is available in Finnish and English.

### Supported contracts

| Contract | Period | Notes |
| --- | --- | --- |
| **Oomi Jousto** | quarter hour | Oomi's product terms, valid from 1 April 2026 |
| **Lumme Energia Joustosähkö** | quarter hour | Consumer terms, valid from 1 January 2026 |
| **Helen Välkkysähkö** (also former Väre Välkky) | quarter hour | Fixed-term Välkky terms. Energy price cannot be negative. |
| **Fortum Duo** | hour | As described on Fortum's product page |
| **Vaasan Sähkö Vaikuttaja** | hour | Energy fee + impact cannot be negative |
| **Other contract** | quarter hour or hour | You define the formula |

## Sensors

| Sensor | Unit | Meaning |
| --- | --- | --- |
| **Consumption impact** | c/kWh | This month's impact so far. Negative is good. |
| **Energy price with consumption impact** | c/kWh | Fixed price + impact: what you actually pay. |
| **Consumption impact cost** | € | The impact in euros. Negative means savings. |
| **Current spot price vs. average** | c/kWh | Negative = using electricity now improves your impact. |
| **Spot price 15 min (incl. VAT)** | c/kWh | Current quarter-hour price, with today's and tomorrow's prices as attributes. |
| **Total electricity price** | c/kWh | Energy + impact + transfer + electricity tax. |
| Electricity cheaper than average | on / off | On when the price is below the monthly average, i.e. using electricity now improves your impact. |
| Cheapest period active | on / off | On during today's cheapest continuous period (default 3 h). |
| Cheapest period starts | time | Start of today's cheapest period; end, average price and tomorrow's period as attributes. |
| Quarter-hour rank in today's prices | 1–96 | 1 = the cheapest quarter hour of the day. |
| Energy dashboard price | EUR/kWh | Price of electricity used right now, for the Energy dashboard (see below) |
| Consumption weighted average price | c/kWh | `A / B` of the formula |
| Average spot price | c/kWh | `C` of the formula, month to date |
| Current spot price (calculation period) | c/kWh | Current price per your contract's period |
| Consumption this month | kWh | Consumption since the start of the month |
| Energy cost this month | € | (Fixed price + impact) × consumption |
| Electricity bill this month | € | Energy cost + basic fee. Excludes grid fees and electricity tax. |
| Previous month consumption impact | c/kWh | Final value of last month – compare with your invoice |
| Prices updated | time | When spot prices were last fetched |

## Energy dashboard

To let Home Assistant's Energy dashboard calculate costs: **Settings → Dashboards → Energy → Electricity grid → grid consumption**, choose **Use an entity with current price** and select **Energy dashboard price**.

The sensor is the price of a kilowatt-hour used right now: fixed price + (current spot price − monthly average) + transfer + electricity tax. Summed over the month this matches an invoice corrected with the consumption impact. Basic fees are not included.

## Charting the spot price

**Past prices:** add Home Assistant's built-in **History graph** card with the *Spot price 15 min (incl. VAT)* sensor.

**Upcoming prices:** the sensor's `prices` attribute lists the quarter-hour prices for today and (after about 14:00 Finnish time) tomorrow as `{start, end, value}`. Example with [ApexCharts card](https://github.com/RomRider/apexcharts-card):

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Spot price (c/kWh, incl. VAT)
graph_span: 48h
span:
  start: day
now:
  show: true
series:
  - entity: sensor.oomi_jousto_spot_price_15_min_incl_vat
    type: column
    float_precision: 2
    data_generator: |
      return entity.attributes.prices.map((p) => [new Date(p.start).getTime(), p.value]);
```

Replace the entity ID with your own.

## Updates

New versions show up where all other Home Assistant updates do: at the top of **Settings** and in HACS. Press **Update** and restart Home Assistant. Changes are listed in [CHANGELOG.md](CHANGELOG.md) and on the [Releases page](https://github.com/simoautio/ha-kulutusvaikutus/releases).

## Good to know

- The value shown during the month is an estimate from the start of the month until now. The final impact is known only when the month ends.
- Your supplier invoices based on the grid company's meter, so the invoice can differ slightly from this estimate.
- With solar panels, choose the sensor for electricity **bought from the grid**.
- Prices come from [sahkotin.fi](https://sahkotin.fi), with the Nord Pool data portal as a fallback.
- This integration is not made or endorsed by any electricity supplier.

## License

[MIT](LICENSE)
