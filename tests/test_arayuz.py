import os
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from openpyxl import Workbook
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox

from kelime_testi import arayuz
from kelime_testi.depo import Depo

ORNEK = Path(__file__).parent.parent / "ornek_kelimeler.csv"


@pytest.fixture
def pencere(monkeypatch):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(ORNEK), ""))
    monkeypatch.setattr(arayuz.AktarmaPenceresi, "exec", lambda s: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    depo = Depo(":memory:")
    p = arayuz.AnaPencere(depo)
    p.show()
    p.activateWindow()
    assert QTest.qWaitForWindowActive(p)
    yield p
    p.close()
    depo.kapat()


def test_secmeli_tam_akis(pencere):
    t, depo = pencere.test, pencere.depo
    QTest.mouseClick(t.o_ana, Qt.MouseButton.LeftButton)  # dosya yükle
    assert depo.ozet() == (12, 0)
    QTest.mouseClick(t.o_ana, Qt.MouseButton.LeftButton)  # başla
    ilk = t.soru
    yanlis = next(i for i, s in enumerate(ilk.secenekler) if s != ilk.cevap)
    QTest.keyClick(t, Qt.Key(Qt.Key.Key_1 + yanlis))
    assert t.sonuc is False
    QTest.keyClick(t.s_sonraki, Qt.Key.Key_Return)
    adim = 0
    while t.oturum:
        QTest.keyClick(t, Qt.Key(Qt.Key.Key_1 + t.soru.secenekler.index(t.soru.cevap)))
        QTest.keyClick(t.s_sonraki, Qt.Key.Key_Return)
        adim += 1
    assert adim == 12  # 11 kalan + yanlış yapılanın tekrarı
    assert "12 kelimeden 11" in t.o_aciklama.text()
    assert ilk.kelime.tam in t.o_yanlis.text()
    assert depo.gunluk_liste(date.today()) == [] and depo.seri(date.today()) == 1


def test_yazarak_ve_dogru_say(pencere):
    t, depo = pencere.test, pencere.depo
    pencere.dosya_yukle()
    depo.ayar_yaz("bicim", "yazarak")
    t.baslat(t.liste)
    QTest.keyClicks(t.s_yazi, "yanlis1")
    assert t.s_yazi.text() == "yanlis1"  # rakam kısayolu yazıyı bozmamalı
    QTest.keyClick(t.s_yazi, Qt.Key.Key_Return)
    assert t.sonuc is False and t.s_dogru_say.isVisible()
    QTest.mouseClick(t.s_dogru_say, Qt.MouseButton.LeftButton)
    assert t.oturum.dogru_sayisi == 1
    # Cevaplanıp "Sonraki"ye basılmadan bırakılan soru da kaydedilir.
    t._cevapla("")
    t.bitir()
    assert depo.bugun_cevaplanan(date.today()) == 2


def test_silme(pencere, monkeypatch):
    pencere.dosya_yukle()
    monkeypatch.setattr(pencere, "onayla", lambda s: True)
    pencere.kelimeler.tablo.selectRow(0)
    pencere.kelimeler._sil()
    assert pencere.depo.ozet()[0] == 11


def test_excel_sayfa_secimi(pencere, monkeypatch, tmp_path):
    kitap = Workbook()
    kitap.active.title = "Ders 1"
    kitap.active.append(("su", "みず", "水"))
    kitap.create_sheet("Ders 2").append(("kitap", "ほん", "本"))
    yol = tmp_path / "kelimeler.xlsx"
    kitap.save(yol)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(yol), ""))
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: ("Ders 2", False))
    pencere.dosya_yukle()
    assert pencere.depo.ozet()[0] == 0  # vazgeçildi
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: ("Ders 2", True))
    pencere.dosya_yukle()
    assert [k.anlam for k in pencere.depo.hepsi()] == ["kitap"]
