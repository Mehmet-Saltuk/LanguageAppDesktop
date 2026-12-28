"""Excel dosyasını (.xlsx) okur. Sütun tahmini csv_okuma.tablo_kur içindedir."""
import io

from .csv_okuma import temizle
from .japonca import japonca_var

ZIP_IMZASI = b"PK\x03\x04"  # .xlsx aslında bir zip dosyasıdır
OLE_IMZASI = b"\xd0\xcf\x11\xe0"  # eski .xls ve parola korumalı .xlsx


def excel_mi(veri: bytes) -> bool:
    return veri.startswith((ZIP_IMZASI, OLE_IMZASI))


def _metin(deger) -> str:
    if deger is None:
        return ""
    if isinstance(deger, float) and deger.is_integer():
        deger = int(deger)
    return str(deger)


def sayfalari_oku(veri: bytes) -> dict[str, list[list[str]]]:
    """Japonca içeren sayfalar: {sayfa adı: satırlar}. En az bir sayfa döner."""
    if veri.startswith(OLE_IMZASI):
        raise ValueError("Bu dosya eski Excel biçiminde (.xls) veya parola korumalı.\n\n"
                         "Excel'de açıp parolasız olarak \"Excel Çalışma Kitabı (.xlsx)\" türünde kaydet.")
    try:
        from openpyxl import load_workbook  # yalnızca gerekince yüklenir, açılışı yavaşlatmaz
    except ImportError:
        raise ValueError("Excel dosyası okumak için openpyxl kurulu olmalı.\n\n"
                         "Uygulama klasöründe şu komutu çalıştır:\n"
                         ".venv\\Scripts\\python -m pip install -r requirements.txt") from None
    try:
        kitap = load_workbook(io.BytesIO(veri), read_only=True, data_only=True)
        sayfalar = {}
        for sayfa in kitap.worksheets:
            sayfa.reset_dimensions()  # bazı programlar sayfa boyutunu yanlış yazar
            sayfalar[sayfa.title] = temizle(map(_metin, s) for s in sayfa.iter_rows(values_only=True))
    except Exception as hata:  # bozuk dosyada openpyxl çok farklı hatalar verebilir
        raise ValueError("Excel dosyası okunamadı. Dosya bozuk olabilir.") from hata
    sayfalar = {ad: s for ad, s in sayfalar.items() if any(japonca_var(h) for satir in s for h in satir)}
    if not sayfalar:
        raise ValueError("Dosyada Japonca karakter bulunamadı.")
    return sayfalar
