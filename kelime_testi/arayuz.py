"""PySide6 arayüzü."""
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

from .csv_okuma import Tablo, kayitlar, tablo_kur, tablo_oku
from .depo import SON_KUTU, Depo
from .excel_okuma import excel_mi, sayfalari_oku
from .japonca import kana_sade
from .sinav import Oturum, Soru, soru_uret

STIL = """
* { font-family: "Segoe UI", "Yu Gothic UI", "Meiryo", "DejaVu Sans", "Noto Sans CJK JP", sans-serif; font-size: 15px; color: #1f2937; }
QMainWindow, QDialog, QWidget#sayfa { background: #f5f6f8; }
QTabWidget::pane { border: 0; }
QTabBar::tab { padding: 10px 22px; background: transparent; color: #6b7280; }
QTabBar::tab:selected { color: #1d4ed8; border-bottom: 3px solid #1d4ed8; }
QFrame#kart { background: white; border: 1px solid #e5e7eb; border-radius: 12px; }
QLabel#buyuk { font-size: 36px; font-weight: 600; }
QLabel#baslik { font-size: 22px; font-weight: 600; }
QLabel#soluk { color: #6b7280; }
QLabel#geri[durum="dogru"] { color: #15803d; font-weight: 600; }
QLabel#geri[durum="yanlis"] { color: #b91c1c; font-weight: 600; }
QPushButton { background: white; border: 1px solid #d1d5db; border-radius: 8px; padding: 10px 18px; }
QPushButton:hover { background: #eef2ff; }
QPushButton:focus { border: 2px solid #1d4ed8; }
QPushButton:disabled { color: #9ca3af; background: #f3f4f6; }
QPushButton#ana { background: #1d4ed8; color: white; border-color: #1d4ed8; font-weight: 600; }
QPushButton#ana:hover { background: #1e40af; }
QPushButton#ana:disabled { background: #9ca3af; border-color: #9ca3af; }
QPushButton#secenek { font-size: 19px; text-align: left; padding: 14px 18px; }
QPushButton#secenek[durum="dogru"] { background: #dcfce7; border-color: #15803d; color: #14532d; }
QPushButton#secenek[durum="yanlis"] { background: #fee2e2; border-color: #b91c1c; color: #7f1d1d; }
QLineEdit { background: white; border: 1px solid #d1d5db; border-radius: 8px; padding: 8px; }
QSpinBox, QComboBox { min-height: 32px; }
QComboBox QAbstractItemView { background: white; }
QTableWidget { background: white; border: 1px solid #e5e7eb; gridline-color: #f0f1f3; }
QHeaderView::section { background: #f9fafb; border: 0; border-bottom: 1px solid #e5e7eb; padding: 8px; }
QProgressBar { background: #e5e7eb; border: 0; border-radius: 4px; max-height: 8px; }
QProgressBar::chunk { background: #1d4ed8; border-radius: 4px; }
"""

YONLER = [("Karışık", "karisik"), ("Kanji → Türkçe", "kanji_anlam"), ("Okunuş → Türkçe", "okunus_anlam"),
          ("Türkçe → Japonca", "anlam_japonca"), ("Kanji → okunuş", "kanji_okunus")]
BICIMLER = [("Çoktan seçmeli", "secmeli"), ("Cevabı yazarak", "yazarak")]


def etiket(metin="", ad="", ortala=False) -> QLabel:
    e = QLabel(metin)
    e.setTextFormat(Qt.TextFormat.PlainText)  # dosya içeriği HTML olarak yorumlanmasın
    e.setObjectName(ad)
    e.setWordWrap(True)
    if ortala:
        e.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return e


def dugme(metin, tikla, ad="") -> QPushButton:
    d = QPushButton(metin)
    d.setObjectName(ad)
    d.setAutoDefault(True)  # odaktayken Enter ile de basılsın
    d.clicked.connect(lambda: tikla())
    return d


def durum_ver(w: QWidget, durum: str):
    w.setProperty("durum", durum)
    w.style().unpolish(w)
    w.style().polish(w)


class AktarmaPenceresi(QDialog):
    """Dosyanın önizlemesi ve hangi sütunun ne olduğunun seçimi."""

    def __init__(self, tablo: Tablo, dosya: str, ust=None):
        super().__init__(ust)
        self.tablo = tablo
        self.setWindowTitle("Dosya yükle")
        self.resize(680, 520)
        duzen = QVBoxLayout(self)
        duzen.addWidget(etiket(dosya, "baslik"))
        duzen.addWidget(etiket("Sütunlar doğru eşleşmiş mi? Değilse aşağıdan değiştir.", "soluk"))

        self.baslik = QCheckBox("İlk satır sütun başlığı")
        self.baslik.setChecked(tablo.baslik_var)
        self.anlam, self.okunus, self.kanji, self.ornek = self.kutular = [QComboBox() for _ in range(4)]
        self.kanji.addItem("(yok)", None)
        self.ornek.addItem("(yok)", None)
        form = QFormLayout()
        for kutu, ad, secili in zip(self.kutular, ("Türkçesi:", "Hiragana/katakana:", "Kanji:", "Örnek cümle:"),
                                    (tablo.anlam, tablo.okunus, tablo.kanji, tablo.ornek)):
            for i in range(tablo.sutun_sayisi):
                ilk = tablo.satirlar[0][i] if i < len(tablo.satirlar[0]) else ""
                kutu.addItem(f"{i + 1}. sütun ({ilk[:30]})", i)
            kutu.setCurrentIndex(kutu.findData(secili) if secili is not None else 0)
            form.addRow(ad, kutu)
        form.addRow("", self.baslik)
        duzen.addLayout(form)

        self.onizleme = QTableWidget(0, 4)
        self.onizleme.setHorizontalHeaderLabels(["Türkçesi", "Okunuş", "Kanji", "Örnek"])
        self.onizleme.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.onizleme.verticalHeader().hide()
        self.onizleme.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        duzen.addWidget(self.onizleme)
        self.durum = etiket("", "soluk")
        duzen.addWidget(self.durum)

        kutular = QDialogButtonBox()
        self.yukle = kutular.addButton("Yükle", QDialogButtonBox.ButtonRole.AcceptRole)
        self.yukle.setObjectName("ana")
        kutular.addButton("Vazgeç", QDialogButtonBox.ButtonRole.RejectRole)
        kutular.accepted.connect(self.accept)
        kutular.rejected.connect(self.reject)
        duzen.addWidget(kutular)

        for kutu in self.kutular:
            kutu.currentIndexChanged.connect(self.yenile)
        self.baslik.toggled.connect(self.yenile)
        self.yenile()

    def yenile(self, *_):
        t = self.tablo
        t.anlam, t.okunus, t.kanji, t.ornek = secili = [k.currentData() for k in self.kutular]
        t.baslik_var = self.baslik.isChecked()
        self.kayitlar, atlanan = kayitlar(t)
        self.onizleme.setRowCount(min(len(self.kayitlar), 6))
        for i, k in enumerate(self.kayitlar[:6]):
            for j, metin in enumerate((k.anlam, k.okunus, k.kanji, k.ornek)):
                self.onizleme.setItem(i, j, QTableWidgetItem(metin))
        dolu = [i for i in secili if i is not None]
        cakisma = len(set(dolu)) < len(dolu)
        self.yukle.setEnabled(bool(self.kayitlar) and not cakisma)
        if cakisma:
            self.durum.setText("Her alan için farklı bir sütun seç.")
        else:
            ek = f" Türkçesi veya okunuşu boş olan {atlanan} satır atlanacak." if atlanan else ""
            self.durum.setText(f"{len(self.kayitlar)} kelime bulundu.{ek}")


class TestSayfasi(QWidget):
    def __init__(self, pencere: "AnaPencere"):
        super().__init__()
        self.setObjectName("sayfa")
        self.pencere, self.depo = pencere, pencere.depo
        self.oturum: Oturum | None = None
        self.soru: Soru | None = None
        self.sonuc: bool | None = None  # None: cevap bekleniyor
        self.yigin = QStackedWidget()
        dis = QVBoxLayout(self)
        dis.setContentsMargins(32, 20, 32, 28)
        dis.addWidget(self.yigin)
        self._ozet_kur()
        self._soru_kur()
        for n in range(4):
            QShortcut(QKeySequence(str(n + 1)), self, activated=lambda n=n: self._kisayol(n))

    # --- özet ekranı ---
    def _ozet_kur(self):
        kart = QFrame(objectName="kart")
        d = QVBoxLayout(kart)
        d.setContentsMargins(40, 40, 40, 40)
        d.setSpacing(16)
        self.o_baslik = etiket(ad="buyuk", ortala=True)
        self.o_aciklama = etiket(ortala=True)
        self.o_istatistik = etiket(ad="soluk", ortala=True)
        self.o_yanlis = etiket(ortala=True)
        self.o_ana = dugme("", self._ana_tikla, "ana")
        d.addStretch()
        for w in (self.o_baslik, self.o_aciklama, self.o_yanlis):
            d.addWidget(w)
        d.addWidget(self.o_ana, alignment=Qt.AlignmentFlag.AlignCenter)
        d.addWidget(self.o_istatistik)
        d.addStretch()
        self.yigin.addWidget(kart)

    def ozet_goster(self):
        """Test sürmüyorken ana ekranı güncel duruma göre çizer."""
        bugun = date.today()
        toplam, ogrenilen = self.depo.ozet()
        kalan = self.depo.gunluk_liste(bugun)
        cozulen = self.depo.bugun_cevaplanan(bugun)
        ekstra = [] if kalan else self.depo.sorulacaklar(bugun, 10)
        self.liste = kalan or ekstra
        self.o_ana.setVisible(True)
        self.o_yanlis.setVisible(False)
        if not toplam:
            self.o_baslik.setText("Kelimelerini yükle")
            self.o_aciklama.setText("Türkçesi, hiragana/katakana ve kanji sütunları olan bir Excel veya CSV dosyası seç. "
                                    "Günlük testin bu kelimelerden hazırlanır.")
            self.o_ana.setText("Dosya yükle")
        elif kalan:
            tekrar = sum(k.kutu > 0 for k in kalan)
            self.o_baslik.setText("Bugünün testi")
            self.o_aciklama.setText(f"{len(kalan)} kelime seni bekliyor: "
                                    f"{tekrar} tekrar, {len(kalan) - tekrar} yeni.")
            self.o_ana.setText("Teste devam et" if cozulen else "Teste başla")
        else:
            self.o_baslik.setText("Bugünlük tamam" if cozulen else "Bugün tekrar yok")
            self.o_aciklama.setText(f"Bugün {cozulen} kelime çalıştın." if cozulen else
                                    "Tüm kelimelerin tekrar günü ileride. Yeni kelime yükleyebilirsin.")
            self.o_ana.setText(f"{len(ekstra)} kelime daha çöz")
            self.o_ana.setVisible(bool(ekstra))
        self.o_istatistik.setText(
            f"Seri: {self.depo.seri(bugun)} gün   •   Toplam: {toplam} kelime   •   "
            f"Öğrenilen: {ogrenilen}" if toplam else "")
        self.yigin.setCurrentIndex(0)
        self.o_ana.setFocus()

    def _ana_tikla(self):
        if self.liste:
            self.baslat(self.liste)
        else:
            self.pencere.dosya_yukle()

    # --- soru ekranı ---
    def _soru_kur(self):
        sayfa = QWidget()
        d = QVBoxLayout(sayfa)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(12)
        ust = QHBoxLayout()
        self.s_sayac = etiket(ad="soluk")
        ust.addWidget(self.s_sayac, 1)
        ust.addWidget(dugme("Testi bırak", self.bitir))
        d.addLayout(ust)
        self.s_ilerleme = QProgressBar(textVisible=False)
        d.addWidget(self.s_ilerleme)

        kart = QFrame(objectName="kart")
        k = QVBoxLayout(kart)
        k.setContentsMargins(24, 24, 24, 24)
        self.s_yonerge = etiket(ad="soluk", ortala=True)
        self.s_metin = etiket(ad="buyuk", ortala=True)
        self.s_ornek = etiket(ad="soluk", ortala=True)
        for w in (self.s_yonerge, self.s_metin, self.s_ornek):
            k.addWidget(w)
        d.addWidget(kart, 1)

        self.s_secenek_alani = QWidget()
        izgara = QGridLayout(self.s_secenek_alani)
        izgara.setContentsMargins(0, 0, 0, 0)
        self.s_secenekler = []
        for i in range(4):
            b = dugme("", lambda i=i: self._sec(i), "secenek")
            self.s_secenekler.append(b)
            izgara.addWidget(b, i // 2, i % 2)
        izgara.setColumnStretch(0, 1)
        izgara.setColumnStretch(1, 1)
        d.addWidget(self.s_secenek_alani)

        self.s_yazi = QLineEdit(placeholderText="")
        self.s_yazi.returnPressed.connect(self._yaz)
        d.addWidget(self.s_yazi)

        self.s_geri = etiket(ad="geri")
        d.addWidget(self.s_geri)
        alt = QHBoxLayout()
        self.s_bilmiyorum = dugme("Bilmiyorum", lambda: self._cevapla(""))
        self.s_dogru_say = dugme("Doğru say", self._dogru_say)
        self.s_dogru_say.setToolTip("Cevabın doğruysa (yazım hatası, eş anlamlı) doğru sayılsın")
        self.s_sonraki = dugme("Sonraki", self._sonraki, "ana")
        alt.addWidget(self.s_bilmiyorum)
        alt.addStretch()
        alt.addWidget(self.s_dogru_say)
        alt.addWidget(self.s_sonraki)
        d.addLayout(alt)
        self.yigin.addWidget(sayfa)

    def baslat(self, kelimeler):
        self.oturum = Oturum(kelimeler)
        self.hepsi = self.depo.hepsi()
        self.yigin.setCurrentIndex(1)
        self._soru_goster()

    def _soru_goster(self):
        o = self.oturum
        self.sonuc = None
        self.soru = s = soru_uret(o.siradaki, self.hepsi, self.depo.ayar("yon"), self.depo.ayar("bicim"))
        self.s_sayac.setText(f"{o.tamamlanan} / {o.toplam} tamamlandı"
                             + ("   •   yanlış yaptığın kelime tekrar soruluyor" if o.tekrar_mi else ""))
        self.s_ilerleme.setMaximum(o.toplam)
        self.s_ilerleme.setValue(o.tamamlanan)
        self.s_yonerge.setText(s.tur.yonerge)
        self.s_metin.setText(s.metin)
        self.s_ornek.setText("")
        self.s_geri.setText("")
        self.s_secenek_alani.setVisible(bool(s.secenekler))
        for i, b in enumerate(self.s_secenekler):
            b.setVisible(i < len(s.secenekler))
            b.setEnabled(True)
            durum_ver(b, "")
            if i < len(s.secenekler):
                b.setText(f"{i + 1}.  {s.secenekler[i]}".replace("&", "&&"))
                b.setToolTip("")
        self.s_yazi.setVisible(not s.secenekler)
        self.s_yazi.setReadOnly(False)
        self.s_yazi.clear()
        self.s_yazi.setPlaceholderText("Kana, kanji veya romaji yaz (örnek: gakkou) ve Enter'a bas"
                                       if s.tur.sadelestir is kana_sade else "Türkçesini yaz ve Enter'a bas")
        self.s_bilmiyorum.setVisible(True)
        self.s_dogru_say.setVisible(False)
        self.s_sonraki.setVisible(False)
        (self if s.secenekler else self.s_yazi).setFocus()

    def _kisayol(self, n):
        if self.oturum and self.soru.secenekler:
            self._sec(n)

    def _sec(self, i):
        if i < len(self.soru.secenekler):
            self._cevapla(self.soru.secenekler[i])

    def _yaz(self):
        if self.sonuc is not None:
            self._sonraki()
        elif self.s_yazi.text().strip():
            self._cevapla(self.s_yazi.text())

    def _cevapla(self, cevap: str):
        if self.sonuc is not None:
            return
        s = self.soru
        self.sonuc = s.denetle(cevap)
        for b, secenek in zip(self.s_secenekler, s.secenekler):
            if secenek == s.cevap:
                durum_ver(b, "dogru")
            elif secenek == cevap:
                durum_ver(b, "yanlis")
        self.s_yazi.setReadOnly(True)
        self.s_ornek.setText(s.kelime.ornek)
        self.s_geri.setText(f"{'Doğru' if self.sonuc else 'Yanlış'}:  {s.kelime.tam} = {s.kelime.anlam}")
        durum_ver(self.s_geri, "dogru" if self.sonuc else "yanlis")
        self.s_bilmiyorum.setVisible(False)
        self.s_dogru_say.setVisible(not self.sonuc and not s.secenekler and bool(cevap))
        self.s_sonraki.setVisible(True)
        self.s_sonraki.setFocus()

    def _dogru_say(self):
        self.sonuc = True
        self._sonraki()

    def _kaydet(self):
        """Verilmiş cevabı işler. 'Doğru say' seçilebilsin diye kayıt geçişte yapılır."""
        if self.sonuc is None:
            return
        kelime = self.oturum.siradaki
        if self.oturum.isle(self.sonuc):
            self.depo.cevapla(kelime, self.sonuc, date.today())
        self.sonuc = None

    def _sonraki(self):
        self._kaydet()
        if self.oturum.siradaki:
            self._soru_goster()
        else:
            self.bitir()

    def bitir(self):
        """Test bitince veya yarıda bırakılınca özet ekranına döner."""
        self._kaydet()
        o, self.oturum = self.oturum, None
        self.ozet_goster()
        if o and o.ilk_cevap:
            self.o_aciklama.setText(f"{len(o.ilk_cevap)} kelimeden {o.dogru_sayisi} tanesini "
                                    "ilk denemede bildin.\n" + self.o_aciklama.text())
            if o.yanlislar:
                self.o_yanlis.setText("Zorlandıkların:\n" + "\n".join(
                    f"{k.tam} = {k.anlam}" for k in o.yanlislar[:8]))
                self.o_yanlis.setVisible(True)
        self.pencere.kelimeler.yenile()


class KelimelerSayfasi(QWidget):
    def __init__(self, pencere: "AnaPencere"):
        super().__init__()
        self.setObjectName("sayfa")
        self.pencere, self.depo = pencere, pencere.depo
        d = QVBoxLayout(self)
        d.setContentsMargins(32, 20, 32, 28)
        ust = QHBoxLayout()
        self.ara = QLineEdit(placeholderText="Türkçe, kana veya kanji ara", clearButtonEnabled=True)
        self.ara.textChanged.connect(self._suz)
        ust.addWidget(self.ara, 1)
        self.sil_dugme = dugme("Seçilenleri sil", self._sil)
        ust.addWidget(self.sil_dugme)
        ust.addWidget(dugme("Dosya yükle", pencere.dosya_yukle, "ana"))
        d.addLayout(ust)
        self.tablo = QTableWidget(0, 5)
        self.tablo.setHorizontalHeaderLabels(["Türkçesi", "Okunuş", "Kanji", "Seviye", "Sonraki tekrar"])
        baslik = self.tablo.horizontalHeader()
        baslik.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i in (3, 4):
            baslik.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.tablo.verticalHeader().hide()
        self.tablo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tablo.itemSelectionChanged.connect(self._secim)
        d.addWidget(self.tablo)
        self.yenile()

    def yenile(self):
        kelimeler = self.depo.hepsi()
        bugun = date.today().isoformat()
        self.tablo.clearSelection()
        self.tablo.setRowCount(len(kelimeler))
        for i, k in enumerate(kelimeler):
            if k.sonraki is None:
                seviye, sonraki = "yeni", ""
            else:
                seviye = f"{k.kutu} / {SON_KUTU}"
                sonraki = "bugün" if k.sonraki <= bugun else date.fromisoformat(k.sonraki).strftime("%d.%m.%Y")
            for j, metin in enumerate((k.anlam, k.okunus, k.kanji, seviye, sonraki)):
                hucre = QTableWidgetItem(metin)
                hucre.setData(Qt.ItemDataRole.UserRole, k.id)
                if k.ornek:
                    hucre.setToolTip(k.ornek)
                self.tablo.setItem(i, j, hucre)
        self._suz()
        self._secim()

    def _suz(self, *_):
        aranan = self.ara.text().casefold().strip()
        for i in range(self.tablo.rowCount()):
            metin = "\n".join(self.tablo.item(i, j).text() for j in range(3))
            self.tablo.setRowHidden(i, aranan not in metin.casefold())

    def _secilenler(self) -> list[int]:
        return [self.tablo.item(s.row(), 0).data(Qt.ItemDataRole.UserRole)
                for s in self.tablo.selectionModel().selectedRows() if not self.tablo.isRowHidden(s.row())]

    def _secim(self):
        self.sil_dugme.setEnabled(bool(self.tablo.selectionModel().selectedRows()))

    def _sil(self):
        idler = self._secilenler()
        if idler and self.pencere.onayla(f"{len(idler)} kelime ve ilerlemesi silinsin mi? Bu geri alınamaz."):
            self.depo.sil(idler)
            self.pencere.icerik_degisti()


class AyarlarSayfasi(QWidget):
    def __init__(self, pencere: "AnaPencere", veri_yolu: str):
        super().__init__()
        self.setObjectName("sayfa")
        depo = pencere.depo
        d = QVBoxLayout(self)
        d.setContentsMargins(32, 28, 32, 28)
        form = QFormLayout()
        form.setVerticalSpacing(14)
        adet = QSpinBox(minimum=1, maximum=500, value=int(depo.ayar("gunluk")))
        adet.valueChanged.connect(lambda v: (depo.ayar_yaz("gunluk", str(v)), pencere.icerik_degisti()))
        form.addRow("Günlük kelime sayısı:", adet)
        for ad, baslik, liste in (("yon", "Soru yönü:", YONLER), ("bicim", "Cevap biçimi:", BICIMLER)):
            kutu = QComboBox()
            for metin, deger in liste:
                kutu.addItem(metin, deger)
            kutu.setCurrentIndex(kutu.findData(depo.ayar(ad)))
            kutu.currentIndexChanged.connect(lambda _, a=ad, k=kutu: depo.ayar_yaz(a, k.currentData()))
            form.addRow(baslik, kutu)
        d.addLayout(form)
        d.addWidget(etiket("Doğru bildiğin kelime 1, 2, 4, 8, 16 ve 32 gün aralıklarla yeniden sorulur. "
                           "Yanlış bildiğin kelime başa döner ve ertesi gün yine gelir.", "soluk"))
        yol = etiket(f"Verilerin bu dosyada: {veri_yolu}", "soluk")
        yol.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        d.addWidget(yol)
        d.addStretch()


class AnaPencere(QMainWindow):
    def __init__(self, depo: Depo, veri_yolu: str = ""):
        super().__init__()
        self.depo = depo
        self.setWindowTitle("Kelime Testi")
        self.resize(900, 660)
        self.setStyleSheet(STIL)
        self.sekmeler = QTabWidget()
        self.test = TestSayfasi(self)
        self.kelimeler = KelimelerSayfasi(self)
        self.sekmeler.addTab(self.test, "Bugün")
        self.sekmeler.addTab(self.kelimeler, "Kelimeler")
        self.sekmeler.addTab(AyarlarSayfasi(self, veri_yolu), "Ayarlar")
        self.sekmeler.currentChanged.connect(lambda _: self.test.oturum or self.test.ozet_goster())
        self.setCentralWidget(self.sekmeler)
        self.test.ozet_goster()

    def closeEvent(self, olay):
        if self.test.oturum:
            self.test._kaydet()
        super().closeEvent(olay)

    def onayla(self, soru: str) -> bool:
        kutu = QMessageBox(QMessageBox.Icon.Question, "Kelime Testi", soru, parent=self)
        evet = kutu.addButton("Sil", QMessageBox.ButtonRole.DestructiveRole)
        kutu.setDefaultButton(kutu.addButton("Vazgeç", QMessageBox.ButtonRole.RejectRole))
        kutu.exec()
        return kutu.clickedButton() is evet

    def icerik_degisti(self):
        """Kelime listesi veya günlük sayı değişti; süren test varsa kapanır (cevaplar kayıtlı)."""
        self.test._kaydet() if self.test.oturum else None
        self.test.oturum = None
        self.test.ozet_goster()
        self.kelimeler.yenile()

    def _sayfa_sec(self, sayfalar: dict[str, list[list[str]]]) -> list[list[str]] | None:
        """Japonca içeren tek sayfa varsa onu, birden fazlaysa kullanıcının seçtiğini verir."""
        ad = next(iter(sayfalar))
        if len(sayfalar) > 1:
            ad, tamam = QInputDialog.getItem(self, "Sayfa seç", "Hangi sayfa yüklensin?", list(sayfalar), 0, False)
            if not tamam:
                return None
        return sayfalar[ad]

    def dosya_yukle(self):
        yol, _ = QFileDialog.getOpenFileName(self, "Kelime dosyası seç", "",
                                             "Kelime dosyaları (*.xlsx *.xlsm *.xls *.csv *.tsv *.txt)")
        if not yol:
            return
        try:
            veri = Path(yol).read_bytes()
            if excel_mi(veri):
                satirlar = self._sayfa_sec(sayfalari_oku(veri))
                if satirlar is None:
                    return
                tablo = tablo_kur(satirlar)
            else:
                tablo = tablo_oku(veri)
        except (OSError, ValueError) as hata:
            QMessageBox.warning(self, "Dosya okunamadı", str(hata))
            return
        pencere = AktarmaPenceresi(tablo, Path(yol).name, self)
        if pencere.exec() == QDialog.DialogCode.Accepted:
            yeni, guncel = self.depo.ekle(pencere.kayitlar)
            self.icerik_degisti()
            ayni = len(pencere.kayitlar) - yeni - guncel
            QMessageBox.information(self, "Yüklendi",
                                    f"{yeni} yeni kelime eklendi, {guncel} kelime güncellendi, "
                                    f"{ayni} kelime zaten vardı.")
