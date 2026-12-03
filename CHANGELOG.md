# Muutosloki / Changelog

## 0.2.0

**Uutta**

- Uudet valmiit sopimukset: Lumme Energia Joustosähkö, Helen Välkkysähkö (myös entinen Väre Välkky) ja Fortum Duo.
- Sähkön kokonaishinta: asetuksiin voi syöttää siirtohinnan ja sähköveron, ja uusi sensori näyttää energian, kulutusvaikutuksen, siirron ja veron summan.
- Energia-näkymän hinta (EUR/kWh), jonka voi valita Home Assistantin Energia-näkymän kustannuslaskentaan.
- Automaatioita varten: "Sähkö keskihintaa halvempaa", "Halvin jakso käynnissä", "Halvin jakso alkaa" ja "Vartin sijoitus päivän hinnoissa". Halvimman jakson pituuden voi valita asetuksista.
- Vianmääritystiedot voi ladata integraation sivulta.

**Korjattu**

- Juuri ennen kuunvaihdetta kulutettu sähkö lasketaan nyt oikealle kuukaudelle, vaikka lukema saapuisi vasta kuun vaihduttua.
- Sopimuksen vaihtaminen asetuksista päivittää myös laitteen nimen.

**Huomaa päivittäessä:** käy integraation asetuksissa (Määritä) lisäämässä siirtohintasi, jos haluat kokonaishinnan täsmäävän. Oletuksena siirtohinta on 0 ja sähkövero 2,918 c/kWh.

## 0.1.0

Ensimmäinen julkaisu. / First release.

- Kulutusvaikutuksen laskenta reaaliajassa: Oomi Jousto, Vaasan Sähkö Vaikuttaja ja oma kaava.
- Suomen 15 minuutin pörssihinnat haetaan automaattisesti (sahkotin.fi, varalla Nord Pool).
- Pörssihinta 15 min (sis. alv) -sensori, jonka attribuuteista saa tämän ja huomisen päivän hinnat käyrään.
- Asennus ja asetukset käyttöliittymästä, suomeksi ja englanniksi.
- Oma kuvake (Home Assistant 2026.3 tai uudempi).
