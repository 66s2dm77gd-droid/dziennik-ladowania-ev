# Dziennik ładowania EV

Aplikacja na telefon (PWA) do zapisywania sesji ładowania samochodu elektrycznego.

**Adres:** https://66s2dm77gd-droid.github.io/dziennik-ladowania-ev/

- **Ładuj:** tarcza baterii, ulubione stacje na górze, start/stop ładowania, licznik, automatyczna pogoda,
  szacunek kWh i kosztu na żywo, rozpoznanie stacji po lokalizacji.
- **Stacje:** ulubione, taryfa stała lub dynamiczna, abonamenty miesięczne z wyliczeniem opłacalności.
- **Mapa:** wszystkie publiczne stacje w Polsce z oficjalnego rejestru EIPA – moc AC/DC, złącza i ceny
  za kWh; raport „Gdzie ładowałeś” za miesiąc / kwartał / rok / dowolny zakres.
- **Historia i statystyki:** sesje po miesiącach, koszty z abonamentami, koszt na 100 km, wpisy wsteczne.

Twoje dane zostają tylko na telefonie. W Ustawieniach: kopia zapasowa i eksport CSV.

## Instalacja na iPhonie

Safari → otwórz adres → Udostępnij → „Do ekranu początkowego” (z włączonym „Otwórz jako aplikację www”).

## Jak to działa

Workflow `.github/workflows/pages.yml` dwa razy na dobę pobiera pliki EIPA, skrypt
`tools/eipa_build.py` odchudza je do `data/eipa.json`, a całość trafia na GitHub Pages.
Klucz dostępu do EIPA jest w sekrecie repozytorium `EIPA_KEY` – nigdy w kodzie.

## Źródła danych

- Stacje i ceny: EIPA – Ewidencja Infrastruktury Paliw Alternatywnych (Urząd Dozoru Technicznego).
  Ceny dotyczą ładowania bez umowy z operatorem.
- Mapa: © współtwórcy OpenStreetMap; zapasowo stacje z Overpass API.
- Pogoda: Open-Meteo. Biblioteka mapy: Leaflet 1.9.4.
