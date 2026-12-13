# Turkiye Winter Natural Gas Supply Security & Salt Cavern Stress Test

Turkiye elektrik ve isinma sisteminin kis pik talebinde boru hatti ithalatinin tamamen durmasi senaryosunu modelleyen acik kaynak Python stres testi ve `CoolProp` gercek gaz termodinamik simulasyonu.

Bu model, kagit uzerindeki `326,5 / 333,7 milyon Sm3/gun (%97,8)` anlik plaka kapasitesinin sahadaki fiziksel duvarlarla (gemi lojistigi, tank omru, rezervuar doluluk-debi iliskisi ve tuz kavernasi yastik gazi siniri) nasil karsilastigini hesaplar.

## Temel Muhendislik Bulgulari

1. **Kagit Ustu Plaka (%97,8) vs Fiziksel Tank Tamponu (~4 Gun):**
   - `24 Subat 2025` BOTAS kis tuketim rekoru: `333,7 milyon Sm3/gun`.
   - Yeralti depolama (`Tuz Golu 80 + Silivri 75 = 155 M/gun`), 5 LNG/FSRU noktasi (`161 M/gun`) ve yerli uretim (`Sakarya ~9,5 + Trakya ~1,0 = 10,5 M/gun`) toplamı anlik `326,5 milyon Sm3/gun` (`%97,8`) verir.
   - Ancak `161 M/gun` LNG akisinin surmesi icin gunde `~1,46` adet `170.000 m3` LNG gemisi (`~44 gemi/ay`) gerekir. Yeni gemi gelmediginde dolu bir FSRU tanki `~3,93 gun`, Marmara Ereglisi `~4,46 gun` dayanir; kapasitenin `%42,2`'si (`68 M/gun`) tek basina Aliaga koyundadir.

2. **Tuz Golu Gercek Gaz Termodinamigi (`CoolProp` Methane EOS):**
   - `1.100-1.500 m` derinlikteki tuz kavernalarinda `60-210 bar` tipik calisma araliginda ideal gaz yaklasimi (`Z = 1,0`) yogunlugu `%14+` hatali verir (`Z_210 = 0,873` @ `45 C`).
   - `40-60 C` kaverna sicakligi ve `0/15 C` standart kosul duyarliliginda birim kaya hacmi basina calisma gazi `136,8-161,6 Sm3/Nm3` arasinda degisir (`45 C, 15 C` baz: `156,9 Sm3/m3`).
   - Tuz kaya stabilitesi (`creep`) nedeniyle kaverna icinde birakilan gaz, basinc oraniyla `%28,6`, gercek gaz kutle oraniyla `%26,9`'dur.

3. **EPDK 2026 Stok Cercevesi ve Ocak 2022 Emsali:**
   - EPDK 2026 sezon basi verisinde toplam dogalgaz stoku `~5,95 milyar Sm3` (`~5,69 milyar Sm3` Silivri + Tuz Golu yeralti depolarinda) duzeyindedir.
   - Ocak 2022'de yalnizca tek boru hatti 10 gun kesildiginde dahi konut isinmasini korumak icin ilk kisinti yuksek tuketimli sanayi ve elektrik santrallerine uygulanmistir.

![Turkiye Kis Dogalgaz Stres Testi](docs/01_winter_stress_breakdown.png)

![Tuz Golu CoolProp Gercek Gaz Analizi](docs/02_tuz_golu_coolprop_eos.png)

## Kurulum ve Calistirma

```bash
git clone https://github.com/talhacrak01/turkey-winter-gas-stress-sim.git
cd turkey-winter-gas-stress-sim
pip install -r requirements.txt
python -m winter_gas_sim.simulate
```

---

### English Summary

Open-source stress test modeling Turkiye's winter natural gas security under a complete pipeline import cutoff. While combined nameplate capacity (`155 M Sm3/d` UGS + `161 M Sm3/d` LNG/FSRU + `~10.5 M Sm3/d` domestic = `326.5 M Sm3/d`) reaches `97.8%` of the `333.7 M Sm3/d` winter peak record (`24 Feb 2025`), physical constraints limit full-rate operation:

- **Maritime LNG Bottleneck:** Sustaining `161 M Sm3/d` requires `~1.46` standard `170,000 m3` LNG carriers per day (`~44/month`), with `42.2%` concentrated in Aliaga Bay. Without new cargoes, onboard FSRU storage depletes in `~3.93 days` (`~4.46 days` at Marmara Ereglisi).
- **Salt Cavern Real-Gas EOS (`CoolProp`):** Across `60-210 bar` (`40-60 C`), non-ideal methane compressibility (`Z = 0.873` at `210 bar, 45 C`) yields `136.8-161.6 Sm3/Nm3` working gas per `m3` of cavern (`156.9 Sm3/m3` base) and requires `~26.9%` mass cushion gas (`28.6%` pressure ratio) to maintain salt rock stability against creep.
