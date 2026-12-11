"""Lance le dashboard : python -m botstage"""

from __future__ import annotations

import argparse
import os
import threading
import webbrowser
from pathlib import Path

from . import ancien_format, modele
from .web import creer_app

RACINE = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(prog="botstage", description="Dashboard BotStage")
    parser.add_argument(
        "--dossier",
        default=os.environ.get("BOTSTAGE_DOSSIER", str(RACINE / "donnees")),
        help="dossier où sont rangés contacts, message, CV et historique (défaut : ./donnees)",
    )
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--sans-navigateur", action="store_true", help="ne pas ouvrir le navigateur")
    args = parser.parse_args()

    app = creer_app(Path(args.dossier))
    stockage = app.extensions["botstage"]["stockage"]
    importes = ancien_format.importer(stockage, RACINE)
    if importes:
        print("📥 Importé depuis l'ancienne version : " + ", ".join(importes))
    exemple = RACINE / "exemples" / "message.txt"
    if not stockage.reglage("corps") and exemple.is_file():
        sujet, corps = modele.lire_ancien_modele(exemple.read_text(encoding="utf-8"))
        stockage.definir("sujet", sujet)
        stockage.definir("corps", corps)

    url = f"http://127.0.0.1:{args.port}"
    print(f"📧 BotStage tourne sur {url}  (Ctrl+C pour quitter)")
    print(f"📁 Tes données : {Path(args.dossier).resolve()}")
    if not args.sans_navigateur:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()
