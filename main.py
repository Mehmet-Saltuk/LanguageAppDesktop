import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from kelime_testi.arayuz import AnaPencere
from kelime_testi.depo import Depo


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("KelimeTesti")
    app.setStyle("Fusion")
    klasor = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / "kelimeler.db"
    depo = Depo(str(yol))
    pencere = AnaPencere(depo, str(yol))
    pencere.show()
    kod = app.exec()
    depo.kapat()
    return kod


if __name__ == "__main__":
    sys.exit(main())
