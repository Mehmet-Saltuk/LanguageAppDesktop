import io
import zipfile

import pytest
from openpyxl import Workbook

from kelime_testi.csv_okuma import Kayit, kayitlar, tablo_kur
from kelime_testi.excel_okuma import excel_mi, sayfalari_oku


def xlsx(**sayfalar) -> bytes:
    kitap = Workbook()
    kitap.remove(kitap.active)
    for ad, satirlar in sayfalar.items():
        sayfa = kitap.create_sheet(ad)
        for satir in satirlar:
            sayfa.append(satir)
    tampon = io.BytesIO()
    kitap.save(tampon)
    return tampon.getvalue()


@pytest.mark.parametrize("baslik", [[], [("Türkçesi", "Hiragana/katakana", "Kanji")]])
def test_kullanicinin_sutun_sirasi(baslik):
    veri = xlsx(Sayfa1=[*baslik, ("ağaç, odun", "き", "木"), (None, None, None), ("kahve", " コーヒー ", None),
                        (5, "ご", "五"), (7.0, "なな", "七"), ("boş", None, None)])
    assert excel_mi(veri)
    k, atlanan = kayitlar(tablo_kur(sayfalari_oku(veri)["Sayfa1"]))
    assert k == [Kayit("ağaç, odun", "き", "木"), Kayit("kahve", "コーヒー"), Kayit("5", "ご", "五"),
                 Kayit("7", "なな", "七")]
    assert atlanan == 1


def test_yalniz_japonca_iceren_sayfalar():
    veri = xlsx(Notlar=[("merhaba", "dünya")], Ders1=[("su", "みず")], Bos=[], Ders2=[("kitap", "ほん")])
    assert list(sayfalari_oku(veri)) == ["Ders1", "Ders2"]


def test_gecersiz_dosya():
    zip_dosyasi = io.BytesIO()
    with zipfile.ZipFile(zip_dosyasi, "w") as z:
        z.writestr("a.txt", "みず")
    for veri in (zip_dosyasi.getvalue(), b"PK\x03\x04bozuk", b"\xd0\xcf\x11\xe0eski", xlsx(S=[("su", "??")])):
        assert excel_mi(veri)
        with pytest.raises(ValueError):
            sayfalari_oku(veri)
    assert not excel_mi("su;みず".encode())
