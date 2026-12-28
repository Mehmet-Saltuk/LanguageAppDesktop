"""CSV dosyasını okur; CSV ve Excel satırlarında başlığı ve sütunları içeriğe bakarak tahmin eder."""
import csv
import io
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .japonca import japonca_var, kanji_var, yalniz_kana

AYIRICILAR = (";", "\t", "|", ",")  # eşitlikte öndeki kazanır
ORNEK_BASLIKLARI = {"örnek", "örnek cümle", "cümle", "example", "sentence", "例文"}


@dataclass
class Tablo:
    satirlar: list[list[str]]
    baslik_var: bool
    anlam: int
    okunus: int
    kanji: int | None
    ornek: int | None

    @property
    def sutun_sayisi(self) -> int:
        return max(len(s) for s in self.satirlar)


@dataclass
class Kayit:
    anlam: str
    okunus: str
    kanji: str = ""  # yalnızca kana ile yazılan kelimelerde boş
    ornek: str = ""


def coz(veri: bytes) -> str:
    if veri.startswith((b"\xff\xfe", b"\xfe\xff")):
        return veri.decode("utf-16")
    try:
        return veri.decode("utf-8-sig")
    except UnicodeDecodeError:
        return veri.decode("cp1254", errors="replace")


def temizle(satirlar: Iterable[Iterable[str]]) -> list[list[str]]:
    """Hücreleri sadeleştirir, boş satırları atar."""
    temiz = [[unicodedata.normalize("NFC", h).strip() for h in satir] for satir in satirlar]
    return [s for s in temiz if any(s)]


def _satirlar(metin: str, ayirici: str) -> list[list[str]]:
    return temizle(csv.reader(io.StringIO(metin, newline=""), delimiter=ayirici, skipinitialspace=True))


def _tutarlilik(satirlar: list[list[str]]) -> float:
    """Satırların ne kadarı en yaygın (en az 2) sütun sayısına sahip?"""
    sayim = Counter(len(s) for s in satirlar if len(s) >= 2)
    return sayim.most_common(1)[0][1] / len(satirlar) if sayim else 0.0


def tablo_oku(veri: bytes) -> Tablo:
    metin = coz(veri)
    if not metin.strip():
        raise ValueError("Dosya boş.")
    if not japonca_var(metin):
        raise ValueError("Dosyada Japonca karakter bulunamadı.\n\nExcel'in normal \"CSV\" seçeneği Japonca "
                         "karakterleri soru işaretine çevirir. Excel dosyasını (.xlsx) doğrudan yükle.")
    return tablo_kur(max((_satirlar(metin, a) for a in AYIRICILAR), key=_tutarlilik))


def tablo_kur(satirlar: list[list[str]]) -> Tablo:
    genislik = max(len(s) for s in satirlar)
    if genislik < 2:
        raise ValueError("Dosyada en az iki sütun olmalı: Türkçesi ve okunuşu (kana).")

    sutunlar = [[s[i] for s in satirlar if i < len(s) and s[i]] for i in range(genislik)]
    kana = [sum(map(yalniz_kana, s)) for s in sutunlar]
    kanji = [sum(map(kanji_var, s)) for s in sutunlar]
    japonca = [sum(map(japonca_var, s)) / max(len(s), 1) for s in sutunlar]

    def kisa(i):  # örnek cümle sütunu kelime sütunu sanılmasın
        return sum(map(len, sutunlar[i])) / max(len(sutunlar[i]), 1)

    okunus = max(range(genislik), key=lambda i: (kana[i], kanji[i], -kisa(i)))
    kanjililer = [i for i in range(genislik) if i != okunus and kanji[i]]
    kanji_s = min(kanjililer, key=kisa) if kanjililer else None
    anlam = min((i for i in range(genislik) if i != okunus), key=lambda i: (japonca[i], i))
    if kanji_s == anlam:
        kanji_s = None

    ilk = satirlar[0]
    # Okunuş sütununun ilk hücresinde kana yoksa ("Hiragana" gibi) ilk satır başlıktır.
    baslik_var = len(satirlar) > 1 and okunus < len(ilk) and bool(ilk[okunus]) and (
        not japonca_var(ilk[okunus]) or ilk[okunus] in {"ひらがな", "かな", "読み方", "よみかた", "読み"})
    ornek = next((i for i, h in enumerate(ilk) if baslik_var and h.casefold() in ORNEK_BASLIKLARI), None)
    return Tablo(satirlar, baslik_var, anlam, okunus, kanji_s, ornek)


def kayitlar(tablo: Tablo) -> tuple[list[Kayit], int]:
    """(kayıtlar, atlanan satır sayısı). Aynı kelimenin farklı anlamları birleştirilir."""
    sonuc: dict[tuple[str, str], Kayit] = {}
    atlanan = 0
    for satir in tablo.satirlar[1 if tablo.baslik_var else 0:]:
        anlam, okunus, kanji, ornek = (
            satir[i] if i is not None and i < len(satir) else ""
            for i in (tablo.anlam, tablo.okunus, tablo.kanji, tablo.ornek))
        if not japonca_var(okunus):
            okunus = ""
        if not okunus and yalniz_kana(kanji):
            okunus = kanji
        if not kanji_var(kanji):  # boş, "-" veya kananın tekrarı
            kanji = ""
        if not anlam or not okunus:
            atlanan += 1
            continue
        onceki = sonuc.setdefault((kanji, okunus), Kayit(anlam, okunus, kanji, ornek))
        if anlam not in onceki.anlam.split(" / "):
            onceki.anlam += " / " + anlam
        onceki.ornek = onceki.ornek or ornek
    return list(sonuc.values()), atlanan
