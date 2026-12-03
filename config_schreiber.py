"""
Schreib-Helfer für config.json (nur Linux, Schüler-Konto).

Wird vom Programm per
    sudo -n <Programmordner>/venv/bin/python -I <Programmordner>/config_schreiber.py
aufgerufen (die passende sudoers-Regel legt schueler_einrichten.sh an) und läuft
dann mit Administratorrechten. Er schreibt config.json NUR, wenn das
Lehrkraft-Passwort stimmt, das gegen den bereits gespeicherten Hash geprüft wird.
Das Passwort kommt gemeinsam mit der neuen Konfiguration als JSON über stdin:

    {"passwort": "...", "config": {...}}

Ausgabe: Fehlermeldungen auf stderr. Rückgabewerte:
    0 gespeichert   2 falsches Passwort   3 noch kein Passwort festgelegt
    4 ungültige Eingabe   5 Schreibfehler

Bewusst nur mit der Standardbibliothek (und config.py aus demselben Ordner).
"""

import json
import os
import sys
import tempfile
import time

ORDNER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ORDNER)

import config  # noqa: E402  (nach sys.path-Anpassung)


def fehler(code: int, text: str):
    print(text, file=sys.stderr)
    sys.exit(code)


def main():
    try:
        eingabe = json.loads(sys.stdin.read())
        passwort = eingabe["passwort"]
        neu = config.AppConfig(**eingabe["config"])
        if not isinstance(passwort, str):
            raise TypeError("passwort")
    except Exception as e:
        fehler(4, f"Ungültige Eingabe: {e}")

    pfad = config.CONFIG_PATH
    if not os.path.exists(pfad):
        fehler(3, "Es ist noch kein Lehrkraft-Passwort festgelegt. Das geht nur im Lehrkraft-Konto.")
    try:
        alt = config.load_config()
    except Exception as e:
        fehler(5, f"config.json ist nicht lesbar: {e}")
    if not alt.einstellungen_passwort_hash:
        fehler(3, "Es ist noch kein Lehrkraft-Passwort festgelegt. Das geht nur im Lehrkraft-Konto.")

    if not config.pruefe_passwort(passwort, alt.einstellungen_passwort_hash):
        time.sleep(2)  # bremst automatisches Durchprobieren
        fehler(2, "Falsches Passwort.")

    if not neu.einstellungen_passwort_hash:
        neu.einstellungen_passwort_hash = alt.einstellungen_passwort_hash  # Passwort nie löschen

    # Atomar schreiben (kein halb geschriebenes config.json) und Besitzer sowie
    # Rechte der bestehenden Datei beibehalten.
    st = os.stat(pfad)
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(dir=ORDNER, prefix=".config-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(config.asdict(neu), f, indent=2, ensure_ascii=False)
        os.chown(tmp, st.st_uid, st.st_gid)
        os.chmod(tmp, st.st_mode & 0o777)
        os.replace(tmp, pfad)
    except OSError as e:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
        fehler(5, f"Schreiben fehlgeschlagen: {e}")


if __name__ == "__main__":
    main()
