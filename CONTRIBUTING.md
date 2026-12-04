# Mitmachen

Schön, dass du helfen willst. Ein paar Dinge machen es für alle einfacher:

1. **Erst reden, dann bauen:** Bei größeren Änderungen mach zuerst ein Issue auf, damit wir die Idee kurz abstimmen können.
2. **Testumgebung:** `docker compose -f src/hass/devenv/docker-compose.yml up` startet Home Assistant, Mosquitto und die Bridge mit dem Simulator. Du brauchst keine echte SPS.
3. **Tests:** Vor dem Pull Request müssen diese Befehle grün sein:
   ```bash
   cd src/core && PYTHONPATH=. python -m unittest discover -s tests
   python -m unittest discover b3nb0x-plc-app/tests
   ```
   Neue Logik bringt einen eigenen Test mit.
4. **Commits** im Stil von [Conventional Commits](https://www.conventionalcommits.org/de/), z. B. `fix(hass): …` oder `feat(app): …`.
5. **Kein Siemens-Code:** keine Firmware, keine TIA-Projektdateien, nichts aus proprietären Handbüchern. Siehe `docs/LEGAL.md`.

Es gilt unser [Verhaltenskodex](CODE_OF_CONDUCT.md). Sicherheitslücken bitte nicht als Issue, sondern wie in [`SECURITY.md`](SECURITY.md) beschrieben melden.
