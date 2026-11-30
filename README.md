# Kulutusvaikutus – Home Assistant -integraatio

Laskee hybridisähkösopimuksen (kiinteä hinta + kulutusvaikutus) **kulutusvaikutuksen reaaliajassa**. Näet jo kesken kuukauden, mihin suuntaan kulutusvaikutuksesi on menossa ja kannattaako sähköä käyttää juuri nyt.

*A Home Assistant integration that calculates the consumption impact ("kulutusvaikutus") of Finnish hybrid electricity contracts in real time. The UI is available in Finnish and English.*

## Mikä kulutusvaikutus on?

Hybridisopimuksessa maksat kiinteän energian hinnan, jota korjataan kuukausittain kulutusvaikutuksella:

```
kulutusvaikutus (c/kWh) = A / B − C

A = jokaisen vartin (tai tunnin) kulutus × saman jakson pörssihinta, summattuna
B = kuukauden kokonaiskulutus (kWh)
C = kuukauden pörssihintojen keskiarvo (c/kWh)
```

Jos käytät sähköä keskimääräistä halvempina hetkinä, kulutusvaikutus on negatiivinen ja sähkösi hinta laskee. Kalliina hetkinä käytetty sähkö nostaa hintaa.

## Tuetut sopimukset

| Sopimus | Laskentajakso | Huomiot |
| --- | --- | --- |
| **Oomi Jousto** | vartti | Kaava `A/B − C` Oomin tuotekohtaisten ehtojen (1.4.2026 alkaen) mukaan |
| **Vaasan Sähkö Vaikuttaja** | tunti | Kaava `MA/E − K`; energiamaksun ja omavaikutuksen summa ei voi olla negatiivinen |
| **Muu sopimus** | vartti tai tunti | Valitset itse laskentajakson, arvonlisäveron käsittelyn ja nollarajauksen |

Useimmat kulutusvaikutteiset sopimukset käyttävät samaa peruskaavaa, joten *Muu sopimus* sopii yleensä muillekin yhtiöille – tarkista laskentajakso ja mahdolliset rajaukset oman sopimuksesi ehdoista. Uusia valmiita sopimuksia voi ehdottaa issuella tai pull requestilla (ks. `PROVIDER_FORMULAS` tiedostossa `const.py`).

## Asennus

### HACS

1. Avaa HACS → kolmen pisteen valikko → **Custom repositories**.
2. Lisää tämän repositorion osoite, tyypiksi **Integration**.
3. Etsi HACSista **Kulutusvaikutus**, asenna ja käynnistä Home Assistant uudelleen.

### Käsin

Kopioi kansio `custom_components/kulutusvaikutus` Home Assistantin `config/custom_components/`-kansioon ja käynnistä Home Assistant uudelleen.

## Käyttöönotto

**Asetukset → Laitteet ja palvelut → Lisää integraatio → Kulutusvaikutus.** Ohjattu asennus kysyy:

1. **Sähkösopimuksen** ja **kulutusta mittaavan sensorin**. Sensorin pitää olla kumulatiivinen energiamittari (laiteluokka *energy*, esim. kWh), esimerkiksi P1-lukijan tai sähköpääkeskuksen mittarin kokonaiskulutus – sama sensori, jota käyttäisit Energia-näkymässä.
2. **Kiinteän energian hinnan** (c/kWh), **perusmaksun** (€/kk) ja **arvonlisäveron** (oletus 25,5 %). *Muu sopimus* -valinnalla lisäksi kaavan asetukset.

Asetuksia voi muuttaa myöhemmin integraation **Määritä**-painikkeesta. Voit lisätä integraation useaan kertaan eri käyttöpaikoille.

## Sensorit

| Sensori | Yksikkö | Kuvaus |
| --- | --- | --- |
| Kulutusvaikutus | c/kWh | Kuluvan kuukauden kulutusvaikutus tähän hetkeen asti |
| Energian hinta kulutusvaikutuksella | c/kWh | Kiinteä hinta + kulutusvaikutus |
| Kulutuksella painotettu keskihinta | c/kWh | Kaavan `A / B` |
| Pörssisähkön keskihinta | c/kWh | Kaavan `C` kuukauden alusta |
| Pörssihinta 15 min (sis. alv) | c/kWh | Meneillään olevan vartin pörssihinta arvonlisäveroineen; attribuuteissa tämän ja huomisen päivän varttihinnat käyrän piirtämiseen |
| Pörssihinta nyt (laskentajakso) | c/kWh | Meneillään olevan laskentajakson (vartti tai tunti) hinta sopimuksen kaavan mukaisena |
| Pörssihinnan ero keskihintaan nyt | c/kWh | Negatiivinen = nyt käytetty sähkö pienentää kulutusvaikutusta |
| Kuukauden kulutus | kWh | Kuukauden alusta kertynyt kulutus |
| Kulutusvaikutuksen kustannus | € | Kulutusvaikutus × kulutus (negatiivinen = säästöä) |
| Kuukauden energiakustannus | € | (Kiinteä hinta + kulutusvaikutus) × kulutus |
| Kuukauden sähkölasku | € | Energiakustannus + perusmaksu (ilman siirtoa ja sähköveroa) |
| Edellisen kuukauden kulutusvaikutus | c/kWh | Edellisen kuukauden lopullinen arvo |
| Hinnat päivitetty | aika | Milloin pörssihinnat on viimeksi haettu |

Hinnat sisältävät arvonlisäveron, ellei sitä ole kytketty pois *Muu sopimus* -asetuksista.

## Pörssihinnan käyrä

*Pörssihinta 15 min (sis. alv)* -sensorin tila päivittyy vartin välein, joten toteutunut hinta piirtyy suoraan Home Assistantin omalla **Historiakaavio**- tai **Tilastokaavio**-kortilla.

Tulevat hinnat ovat sensorin `prices`-attribuutissa. Siinä on tämän päivän ja (noin klo 14 jälkeen) huomisen varttihinnat muodossa:

```yaml
prices:
  - start: "2026-11-30T00:00:00+02:00"
    end: "2026-11-30T00:15:00+02:00"
    value: 6.274   # c/kWh, sis. alv
```

Lisäksi attribuuteissa ovat `today_average`, `today_min`, `today_max` ja `tomorrow_available`.

Esimerkki [ApexCharts-kortilla](https://github.com/RomRider/apexcharts-card) (asennettavissa HACSista). Tarkista sensorin tunniste omasta asennuksestasi:

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Pörssisähkö (c/kWh, sis. alv)
graph_span: 48h
span:
  start: day
now:
  show: true
  label: Nyt
series:
  - entity: sensor.oomi_jousto_porssihinta_15_min_sis_alv
    name: Hinta
    type: column
    float_precision: 2
    data_generator: |
      return entity.attributes.prices.map((p) => [new Date(p.start).getTime(), p.value]);
```

`prices`-attribuuttia ei tallenneta Home Assistantin tietokantaan, jotta se ei kasvata sitä turhaan.

## Miten laskenta toimii

- **Pörssihinnat** haetaan automaattisesti Suomen hinta-alueelle 15 minuutin tarkkuudella osoitteesta [sahkotin.fi](https://sahkotin.fi). Jos se ei vastaa, käytetään Nord Poolin dataportaalia. API-avainta ei tarvita. Seuraavan päivän hinnat haetaan noin klo 14 jälkeen.
- **Kulutus** kerätään kulutussensorin lukemien muutoksista varttikohtaisesti. Jos sensori päivittyy harvoin tai Home Assistant on ollut pois päältä, väliin jäänyt kulutus jaetaan tasan kuluneelle ajalle (samoin kuin Oomi jakaa tuntimittauksen neljälle vartille).
- **Ensimmäisellä käynnistyksellä** kuluvan kuukauden aiempi kulutus täytetään Home Assistantin pitkän aikavälin tilastoista tunnin tarkkuudella, joten lukema on heti suuntaa antava.
- **Kuukausi** vaihtuu Suomen ajan mukaan. Vaihtuessa lopullinen arvo tallennetaan *Edellisen kuukauden kulutusvaikutus* -sensoriin.

### Hyvä tietää

- Kuukauden aikana näkyvä arvo on **arvio kuukauden alusta tähän hetkeen**. Lopullinen kulutusvaikutus selviää vasta kuukauden päätyttyä, koska loppukuun hinnat ja kulutus muuttavat sekä painotettua että tavallista keskihintaa.
- Sähköyhtiö laskuttaa verkkoyhtiön mittaaman kulutuksen perusteella. Oman mittauksesi tarkkuus ja ajoitus voivat poiketa siitä hieman, joten laskun luku voi erota tästä arviosta.
- Jos sopimuksesi laskutusjakso ei ole kalenterikuukausi, luvut eivät vastaa laskua suoraan.
- Integraatio ei ole Oomin, Vaasan Sähkön tai muun sähköyhtiön tekemä tai tukema.

## Kehitys

Laskentalogiikka on tiedostossa `custom_components/kulutusvaikutus/calc.py` eikä riipu Home Assistantista:

```bash
pytest tests
```

## Lisenssi

MIT
