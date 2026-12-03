<img src="custom_components/kulutusvaikutus/brand/icon.png" alt="" width="96" align="right">

# Kulutusvaikutus

**Home Assistant -integraatio, joka näyttää hybridisähkösopimuksesi kulutusvaikutuksen jo kesken kuukauden.**

🇬🇧 [English instructions](README.en.md)

Jos sinulla on sähkösopimus, jossa on *kiinteä hinta + kulutusvaikutus* (esimerkiksi Oomi Jousto), saat laskulla vasta jälkikäteen tietää, paljonko kulutuksesi ajoitus nosti tai laski hintaa. Tämä integraatio laskee saman luvun koko ajan, jotta näet:

- mihin suuntaan kulutusvaikutuksesi on tässä kuussa menossa
- paljonko se on tähän mennessä maksanut tai säästänyt euroina
- onko sähkö juuri nyt kuukauden keskihintaa halvempaa vai kalliimpaa
- pörssisähkön varttihinnat tälle ja huomiselle päivälle

---

## Sisällys

1. [Mikä kulutusvaikutus on?](#mikä-kulutusvaikutus-on)
2. [Mitä tarvitset](#mitä-tarvitset)
3. [Asennus](#asennus)
4. [Käyttöönotto](#käyttöönotto)
5. [Sensorit](#sensorit)
6. [Pörssihinnan käyrä](#pörssihinnan-käyrä)
7. [Päivitykset](#päivitykset)
8. [Usein kysyttyä](#usein-kysyttyä)
9. [Miten laskenta toimii](#miten-laskenta-toimii)

---

## Mikä kulutusvaikutus on?

Hybridisopimuksessa maksat sähköstä kiinteän hinnan. Sen päälle tulee joka kuukausi pieni korjaus, kulutusvaikutus, joka riippuu siitä, **milloin** käytit sähköä:

- Käytit sähköä enimmäkseen **halpoina hetkinä** (esimerkiksi yöllä) → kulutusvaikutus on **negatiivinen** ja hintasi laskee.
- Käytit sähköä enimmäkseen **kalliina hetkinä** (esimerkiksi arki-iltaisin) → kulutusvaikutus on **positiivinen** ja hintasi nousee.
- Käytit sähköä tasaisesti → kulutusvaikutus on lähellä nollaa.

### Esimerkki

Kiinteä hintasi on 9,00 c/kWh. Kuukauden pörssihintojen keskiarvo oli 10,00 c/kWh. Koska latasit autoa ja lämmitit vettä öisin, sinun käyttämäsi sähkö maksoi pörssissä keskimäärin vain 8,00 c/kWh.

```
kulutusvaikutus = 8,00 − 10,00 = −2,00 c/kWh
maksamasi hinta = 9,00 − 2,00  =  7,00 c/kWh
```

### Kaava

```
kulutusvaikutus = A / B − C

A = jokaisen vartin kulutus × saman vartin pörssihinta, kaikki vartit yhteen laskettuna
B = kuukauden kokonaiskulutus (kWh)
C = kuukauden pörssihintojen tavallinen keskiarvo (c/kWh)
```

`A / B` on siis *sinun* sähkösi keskihinta pörssissä ja `C` *kaikkien varttien* keskihinta.

## Mitä tarvitset

- **Home Assistant** 2025.1 tai uudempi. Integraation oma kuvake näkyy versiosta 2026.3 alkaen.
- **[HACS](https://hacs.xyz)** (suositeltu asennustapa).
- **Sensori, joka mittaa talon kokonaiskulutusta** kasvavana lukemana (kWh). Sama sensori, jota käyttäisit Home Assistantin Energia-näkymässä, esimerkiksi:
  - sähkömittarin P1/HAN-portin lukija
  - sähköpääkeskukseen asennettu energiamittari (Shelly 3EM tms.)
  - verkkoyhtiön tai sähköyhtiön integraation kulutuslukema

Pörssihintoja varten et tarvitse mitään: integraatio hakee ne itse, eikä API-avainta tarvita.

## Asennus

### HACSin kautta (suositus)

[![Avaa repositorio HACSissa](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=simoautio&repository=ha-kulutusvaikutus&category=integration)

Yllä oleva painike avaa repositorion suoraan omassa Home Assistantissasi. Jos se ei toimi, tee sama käsin:

1. Avaa **HACS**.
2. Paina oikean yläkulman **kolmea pistettä** → **Custom repositories**.
3. Liitä osoitteeksi `https://github.com/simoautio/ha-kulutusvaikutus`, valitse tyypiksi **Integration** ja paina **Add**.
4. Etsi HACSista **Kulutusvaikutus** ja paina **Download**.
5. **Käynnistä Home Assistant uudelleen.**

### Käsin

1. Lataa uusin versio [Releases-sivulta](https://github.com/simoautio/ha-kulutusvaikutus/releases).
2. Kopioi kansio `custom_components/kulutusvaikutus` Home Assistantin `config/custom_components/`-kansioon.
3. Käynnistä Home Assistant uudelleen.

## Käyttöönotto

[![Lisää integraatio](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=kulutusvaikutus)

Tai käsin: **Asetukset → Laitteet ja palvelut → Lisää integraatio → Kulutusvaikutus**.

Asennus kysyy kaksi sivua tietoja:

**Sivu 1**

| Kenttä | Mitä siihen laitetaan |
| --- | --- |
| Sähkösopimus | Oma sopimuksesi. Jos sitä ei ole listalla, valitse *Muu sopimus*. |
| Kulutusta mittaava sensori | Talon kokonaiskulutuksen energiasensori (kWh). |

**Sivu 2**

| Kenttä | Mitä siihen laitetaan |
| --- | --- |
| Kiinteä energian hinta | Sopimuksesi hinta, c/kWh, arvonlisäveroineen. Löytyy sopimusvahvistuksesta tai laskulta. |
| Perusmaksu kuukaudessa | Sopimuksesi perusmaksu, €/kk. Jos sitä ei ole, jätä 0. |
| Siirtohinta | Verkkoyhtiösi siirtomaksu, c/kWh arvonlisäveroineen. Vaikuttaa vain *Sähkön kokonaishinta* -sensoriin. Voit jättää arvoksi 0. |
| Sähkövero | Valmiina 2,918 c/kWh (veroluokka I, sis. alv). Vaikuttaa vain kokonaishintaan. |
| Arvonlisävero | Valmiina 25,5 %. Muuta vain, jos verokanta muuttuu. |
| Halvimman jakson pituus | Kuinka pitkää yhtenäistä halvinta jaksoa päivästä etsitään (oletus 3 h). |

Jos valitsit *Muu sopimus*, sivulla 2 kysytään lisäksi:

| Kenttä | Mitä se tarkoittaa |
| --- | --- |
| Laskentajakso | Laskeeko yhtiösi kulutusvaikutuksen vartin vai tunnin tarkkuudella. |
| Lisää arvonlisävero kulutusvaikutukseen | Päällä, jos sopimuksesi hinnat ovat verollisia (kuluttajasopimuksissa yleensä ovat). |
| Energian hinta ei voi olla negatiivinen | Päällä, jos ehdoissa sanotaan, ettei kiinteän hinnan ja kulutusvaikutuksen summa voi mennä alle nollan. |

Valmista. Sensorit ilmestyvät heti. Jos Home Assistantilla on kulutussensorista historiaa, kuluvan kuukauden alkuosa täytetään siitä automaattisesti.

**Asetusten muuttaminen myöhemmin:** Asetukset → Laitteet ja palvelut → Kulutusvaikutus → **Määritä**. Esimerkiksi kun sopimuksesi hinta muuttuu.

**Kieli:** käyttöliittymä on suomeksi tai englanniksi sen mukaan, kumpi kieli Home Assistantissa on valittuna.

### Tuetut sopimukset

| Sopimus | Laskentajakso | Huomiot |
| --- | --- | --- |
| **Oomi Jousto** | vartti | Oomin tuotekohtaiset ehdot, 1.4.2026 alkaen |
| **Lumme Energia Joustosähkö** | vartti | Kuluttajaehdot, 1.1.2026 alkaen |
| **Helen Välkkysähkö** (myös entinen Väre Välkky) | vartti | Määräaikaisen Välkkysähkön ehdot. Energian hinta ei voi olla negatiivinen. |
| **Fortum Duo** | tunti | Fortumin tuotesivun kuvauksen mukaan |
| **Vaasan Sähkö Vaikuttaja** | tunti | Energiamaksun ja omavaikutuksen summa ei voi olla negatiivinen |
| **Muu sopimus** | vartti tai tunti | Määrität kaavan itse |

Kaavat on tarkistettu yhtiöiden omilta sivuilta joulukuussa 2026. Ehdot voivat muuttua, ja vanhemmissa sopimuksissa voi olla eri ehdot (esimerkiksi Helenin ehdoissa laskentajakso seuraa mittarisi mittausjaksoa: jos mittarisi mittaa vielä tunneittain, valitse *Muu sopimus* ja laskentajaksoksi tunti).

Lähes kaikki kulutusvaikutteiset sopimukset käyttävät samaa peruskaavaa, joten *Muu sopimus* sopii yleensä muillekin yhtiöille. Tarkista laskentajakso oman sopimuksesi ehdoista. Jos haluat yhtiösi valmiiksi listalle, [tee issue](https://github.com/simoautio/ha-kulutusvaikutus/issues) ja liitä mukaan linkki sopimusehtoihin.

## Sensorit

Tärkeimmät ensin:

| Sensori | Yksikkö | Mitä se kertoo |
| --- | --- | --- |
| **Kulutusvaikutus** | c/kWh | Tämän kuun kulutusvaikutus tähän hetkeen asti. Miinus = hyvä. |
| **Energian hinta kulutusvaikutuksella** | c/kWh | Kiinteä hinta + kulutusvaikutus eli hinta, jonka oikeasti maksat. |
| **Kulutusvaikutuksen kustannus** | € | Kulutusvaikutus euroina. Miinus = olet säästänyt. |
| **Pörssihinnan ero keskihintaan nyt** | c/kWh | Miinus = sähkön käyttö juuri nyt parantaa kulutusvaikutustasi. |
| **Pörssihinta 15 min (sis. alv)** | c/kWh | Meneillään olevan vartin pörssihinta. Sisältää myös päivän ja huomisen hinnat käyrää varten. |
| **Sähkön kokonaishinta** | c/kWh | Energia + kulutusvaikutus + siirto + sähkövero. |

Automaatioita varten:

| Sensori | Arvo | Mitä se kertoo |
| --- | --- | --- |
| Sähkö keskihintaa halvempaa | päällä / pois | Päällä, kun sähkö on nyt kuukauden keskihintaa halvempaa eli sen käyttö pienentää kulutusvaikutustasi. |
| Halvin jakso käynnissä | päällä / pois | Päällä tämän päivän halvimman yhtenäisen jakson ajan (oletus 3 h). |
| Halvin jakso alkaa | aika | Milloin päivän halvin jakso alkaa. Attribuuteissa myös jakson loppu, keskihinta ja huomisen jakso. |
| Vartin sijoitus päivän hinnoissa | 1–96 | 1 = päivän halvin vartti. |

Muut:

| Sensori | Yksikkö | Mitä se kertoo |
| --- | --- | --- |
| Kulutuksella painotettu keskihinta | c/kWh | Kaavan `A / B`: sinun sähkösi keskihinta pörssissä |
| Pörssisähkön keskihinta | c/kWh | Kaavan `C`: pörssin keskihinta kuun alusta |
| Pörssihinta nyt (laskentajakso) | c/kWh | Nykyinen hinta sopimuksesi laskentajakson (vartti/tunti) mukaan |
| Kuukauden kulutus | kWh | Kuun alusta kertynyt kulutus |
| Kuukauden energiakustannus | € | (Kiinteä hinta + kulutusvaikutus) × kulutus |
| Kuukauden sähkölasku | € | Energiakustannus + perusmaksu. Ei sisällä siirtoa eikä sähköveroa. |
| Energia-näkymän hinta | EUR/kWh | Juuri nyt käytetyn sähkön hinta Energia-näkymää varten, ks. alla |
| Edellisen kuukauden kulutusvaikutus | c/kWh | Edellisen kuun lopullinen arvo – vertaa tätä laskuusi |
| Hinnat päivitetty | aika | Milloin pörssihinnat on viimeksi haettu |

Hinnat ovat arvonlisäverollisia.

### Esimerkki: varaaja päälle halvimman jakson ajaksi

```yaml
automation:
  - alias: Varaaja halvimman jakson mukaan
    triggers:
      - trigger: state
        entity_id: binary_sensor.oomi_jousto_halvin_jakso_kaynnissa
    actions:
      - action: "switch.turn_{{ trigger.to_state.state }}"
        target:
          entity_id: switch.lamminvesivaraaja
```

Jos haluat ohjata laitetta aina kun sähkö on keskimääräistä halvempaa, käytä samalla tavalla sensoria *Sähkö keskihintaa halvempaa*. Vaihda tunnisteet omiisi.

### Energia-näkymä

Home Assistantin Energia-näkymä osaa laskea sähkön kustannukset, kun sille antaa hintasensorin:

1. **Asetukset → Kojelaudat → Energia → Sähköverkko → verkosta kulutettu** (muokkaa kulutuslähdettä).
2. Valitse **Käytä entiteettiä, joka seuraa nykyistä hintaa**.
3. Valitse sensori **Energia-näkymän hinta**.

Sensori kertoo, paljonko juuri nyt käytetty kilowattitunti maksaa: kiinteä hinta + (pörssihinta nyt − kuukauden keskihinta) + siirto + sähkövero. Kun Energia-näkymä kertoo tämän kulutuksella vartti kerrallaan, kuukauden summa vastaa kulutusvaikutuksella korjattua laskua. Perusmaksut eivät ole mukana.

## Pörssihinnan käyrä

**Toteutunut hinta:** lisää kojelautaan Home Assistantin oma **Historiakaavio**-kortti ja valitse siihen sensori *Pörssihinta 15 min (sis. alv)*. Muuta ei tarvita.

**Tulevat hinnat:** sensorin `prices`-attribuutissa on tämän päivän ja (noin klo 14 jälkeen) huomisen varttihinnat:

```yaml
prices:
  - start: "2026-11-30T00:00:00+02:00"
    end: "2026-11-30T00:15:00+02:00"
    value: 6.274   # c/kWh, sis. alv
```

Samasta sensorista löytyvät myös `today_average`, `today_min`, `today_max` ja `tomorrow_available`.

Näistä saa pylväskäyrän [ApexCharts-kortilla](https://github.com/RomRider/apexcharts-card), jonka voi asentaa HACSista. Lisää kojelautaan *Manuaalinen*-kortti ja liitä:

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

Vaihda `entity`-riville oman sensorisi tunniste. Näet sen kohdasta Asetukset → Laitteet ja palvelut → Kulutusvaikutus → sensorin tiedot.

## Päivitykset

Kun integraatiosta julkaistaan uusi versio, se ilmestyy Home Assistantiin samaan paikkaan kuin muutkin päivitykset: **Asetukset**-sivun yläreunaan ja HACSiin. Paina **Päivitä** ja käynnistä Home Assistant uudelleen.

- Asennettu versio näkyy kohdassa Asetukset → Laitteet ja palvelut → Kulutusvaikutus.
- Mitä kussakin versiossa muuttui: [CHANGELOG.md](CHANGELOG.md) tai [Releases-sivu](https://github.com/simoautio/ha-kulutusvaikutus/releases).

## Usein kysyttyä

**Miksi luku muuttuu koko ajan?**
Kuukauden aikana näkyvä arvo on arvio kuun alusta tähän hetkeen. Lopullinen kulutusvaikutus selviää vasta kuun vaihteessa, koska loppukuun hinnat ja kulutus vaikuttavat sekä sinun keskihintaasi että pörssin keskihintaan. Kuun alussa luku heiluu paljon, loppua kohti se vakiintuu.

**Luku ei täsmää laskuun sentilleen. Miksi?**
Sähköyhtiö laskee verkkoyhtiön mittarin lukemista, tämä integraatio sinun sensoristasi. Mittaustarkkuus ja ajoitus eroavat hieman. Erot ovat yleensä sentin kymmenyksiä. Jos ero on suurempi, tarkista että sensori mittaa koko talon kulutuksen ja että laskutusjaksosi on kalenterikuukausi.

**Jokin ei toimi. Mistä saan tietoja vian selvittämiseen?**
Asetukset → Laitteet ja palvelut → Kulutusvaikutus → kolme pistettä → **Lataa vianmääritystiedot**. Liitä tiedosto [issueen](https://github.com/simoautio/ha-kulutusvaikutus/issues). Siinä ei ole henkilötietoja, vain asetuksesi ja laskennan tila.

**Sensori näyttää "Tuntematon".**
Kulutusvaikutusta ei voi laskea ennen kuin kuussa on kertynyt kulutusta. Odota, että kulutussensorisi päivittyy. Jos hinnat puuttuvat, katso *Hinnat päivitetty* -sensoria ja Home Assistantin lokia.

**Minulla on aurinkopaneelit.**
Valitse sensori, joka mittaa **verkosta ostettua** sähköä, ei talon kokonaiskulutusta. Kulutusvaikutus lasketaan vain ostetusta sähköstä.

**Home Assistant oli pois päältä. Meneekö laskenta sekaisin?**
Ei. Katkon aikana kulunut sähkö jaetaan tasan katkon ajalle. Pitkä katko heikentää tarkkuutta hieman, koska kulutuksen tarkka ajoitus ei ole tiedossa.

**Voinko seurata kahta käyttöpaikkaa?**
Kyllä. Lisää integraatio uudelleen ja valitse toinen kulutussensori.

**Mistä hinnat tulevat?**
Suomen hinta-alueen 15 minuutin pörssihinnat haetaan osoitteesta [sahkotin.fi](https://sahkotin.fi). Jos se ei vastaa, käytetään Nord Poolin dataportaalia. Huomisen hinnat tulevat noin klo 14.

## Miten laskenta toimii

- **Kulutus** kerätään kulutussensorin lukeman muutoksista vartti kerrallaan. Jos sensori päivittyy harvemmin kuin vartin välein, kulutus jaetaan tasan kuluneelle ajalle (samoin kuin Oomi jakaa tuntimittauksen neljälle vartille).
- **Kuukausi** vaihtuu Suomen ajan mukaan. Vaihtuessa lopullinen arvo tallennetaan *Edellisen kuukauden kulutusvaikutus* -sensoriin ja laskenta alkaa alusta.
- **Siirtohinta** on yksi luku. Yö- ja päiväsiirtoa tai tehomaksua ei ole eroteltu; käytä halutessasi keskimääräistä hintaa.
- **Arvonlisävero** lisätään kertomalla pörssihinnat verokannalla, myös negatiiviset hinnat.
- Kerätty kulutus tallennetaan Home Assistantin `.storage`-kansioon, joten se säilyy uudelleenkäynnistyksissä.

Integraatio ei ole minkään sähköyhtiön tekemä tai tukema. Luvut ovat arvioita; laskutuksessa pätee aina sähköyhtiön oma laskelma.

## Kehittäjille

Laskentalogiikka on tiedostossa `custom_components/kulutusvaikutus/calc.py` eikä riipu Home Assistantista:

```bash
pytest tests
```

Uusi versio julkaistaan nostamalla `manifest.json`-tiedoston `version`-kenttää ja lisäämällä muutokset `CHANGELOG.md`-tiedostoon. Kun muutos on `main`-haarassa, GitHub Actions tekee julkaisun automaattisesti.

Uuden sähkösopimuksen lisääminen: `PROVIDER_FORMULAS` ja `PROVIDER_TITLES` tiedostossa `const.py` sekä nimi käännöstiedostoihin.

## Lisenssi

[MIT](LICENSE)
