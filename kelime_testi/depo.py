"""SQLite deposu ve aralıklı tekrar (Leitner kutuları)."""
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from .csv_okuma import Kayit

# Kutu numarası -> bir sonraki tekrara kadar geçecek gün.
ARALIKLAR = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16, 6: 32}
SON_KUTU = max(ARALIKLAR)
OGRENILDI = 5  # bu kutudan itibaren "öğrenildi" sayılır

VARSAYILAN_AYARLAR = {"gunluk": "20", "yon": "karisik", "bicim": "secmeli"}

SEMA = """
CREATE TABLE IF NOT EXISTS kelimeler (
    id INTEGER PRIMARY KEY,
    anlam TEXT NOT NULL,
    okunus TEXT NOT NULL,
    kanji TEXT NOT NULL DEFAULT '',    -- kana ile yazılan kelimede boş
    ornek TEXT NOT NULL DEFAULT '',
    kutu INTEGER NOT NULL DEFAULT 0,   -- 0: hiç sorulmadı
    sonraki TEXT,                      -- ISO tarih; yeni kelimede NULL
    UNIQUE (kanji, okunus)
);
CREATE TABLE IF NOT EXISTS cevaplar (
    id INTEGER PRIMARY KEY,
    kelime_id INTEGER NOT NULL REFERENCES kelimeler(id) ON DELETE CASCADE,
    gun TEXT NOT NULL,
    dogru INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS cevaplar_gun ON cevaplar(gun);
CREATE TABLE IF NOT EXISTS gunler (gun TEXT PRIMARY KEY);  -- test çözülen günler (seri için)
CREATE TABLE IF NOT EXISTS ayarlar (ad TEXT PRIMARY KEY, deger TEXT NOT NULL);
"""


@dataclass(frozen=True)
class Kelime:
    id: int
    anlam: str
    okunus: str
    kanji: str
    ornek: str
    kutu: int
    sonraki: str | None

    @property
    def yazim(self) -> str:
        return self.kanji or self.okunus

    @property
    def tam(self) -> str:
        return f"{self.kanji}（{self.okunus}）" if self.kanji else self.okunus


SUTUNLAR = "id, anlam, okunus, kanji, ornek, kutu, sonraki"


class Depo:
    def __init__(self, yol: str):
        self.db = sqlite3.connect(yol)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SEMA)

    def kapat(self):
        self.db.close()

    # --- kelimeler ---
    def ekle(self, kayitlar: list[Kayit]) -> tuple[int, int]:
        """(yeni, güncellenen). Var olan kelimenin ilerlemesi korunur."""
        yeni = guncel = 0
        with self.db:
            for k in kayitlar:
                eski = self.db.execute("SELECT id, anlam, ornek FROM kelimeler WHERE kanji = ? AND okunus = ?",
                                       (k.kanji, k.okunus)).fetchone()
                if eski is None:
                    self.db.execute("INSERT INTO kelimeler (anlam, okunus, kanji, ornek) VALUES (?, ?, ?, ?)",
                                    (k.anlam, k.okunus, k.kanji, k.ornek))
                    yeni += 1
                elif eski[1:] != (k.anlam, k.ornek or eski[2]):
                    self.db.execute("UPDATE kelimeler SET anlam = ?, ornek = ? WHERE id = ?",
                                    (k.anlam, k.ornek or eski[2], eski[0]))
                    guncel += 1
        return yeni, guncel

    def hepsi(self) -> list[Kelime]:
        return [Kelime(*s) for s in self.db.execute(f"SELECT {SUTUNLAR} FROM kelimeler ORDER BY id")]

    def sil(self, idler: list[int]):
        with self.db:
            self.db.executemany("DELETE FROM kelimeler WHERE id = ?", [(i,) for i in idler])

    # --- günlük test ---
    def bugun_cevaplanan(self, bugun: date) -> int:
        return self.db.execute("SELECT COUNT(DISTINCT kelime_id) FROM cevaplar WHERE gun = ?",
                               (bugun.isoformat(),)).fetchone()[0]

    def sorulacaklar(self, bugun: date, adet: int) -> list[Kelime]:
        """Önce zamanı gelen tekrarlar (en gecikmiş önce), sonra dosya sırasıyla yeni kelimeler."""
        return [Kelime(*s) for s in self.db.execute(
            f"""SELECT {SUTUNLAR} FROM kelimeler WHERE sonraki IS NULL OR sonraki <= ?
                ORDER BY sonraki IS NULL, sonraki, id LIMIT ?""", (bugun.isoformat(), max(adet, 0)))]

    def gunluk_liste(self, bugun: date) -> list[Kelime]:
        """Bugünün testinden kalanlar; uygulama kapatılıp açılsa da kaldığı yerden sürer."""
        return self.sorulacaklar(bugun, int(self.ayar("gunluk")) - self.bugun_cevaplanan(bugun))

    def cevapla(self, kelime: Kelime, dogru: bool, bugun: date):
        kutu = min(kelime.kutu + 1, SON_KUTU) if dogru else 1
        sonraki = bugun + timedelta(days=ARALIKLAR[kutu])
        with self.db:
            self.db.execute("UPDATE kelimeler SET kutu = ?, sonraki = ? WHERE id = ?",
                            (kutu, sonraki.isoformat(), kelime.id))
            self.db.execute("INSERT INTO cevaplar (kelime_id, gun, dogru) VALUES (?, ?, ?)",
                            (kelime.id, bugun.isoformat(), int(dogru)))
            self.db.execute("INSERT OR IGNORE INTO gunler VALUES (?)", (bugun.isoformat(),))

    # --- istatistik ---
    def seri(self, bugun: date) -> int:
        """Art arda test çözülen gün sayısı. Bugün henüz çözülmediyse seri dünden sayılır."""
        gunler = {g for (g,) in self.db.execute("SELECT gun FROM gunler")}
        gun = bugun if bugun.isoformat() in gunler else bugun - timedelta(days=1)
        sayi = 0
        while gun.isoformat() in gunler:
            sayi += 1
            gun -= timedelta(days=1)
        return sayi

    def ozet(self) -> tuple[int, int]:
        """(toplam kelime, öğrenilen kelime)"""
        return self.db.execute("SELECT COUNT(*), COALESCE(SUM(kutu >= ?), 0) FROM kelimeler",
                               (OGRENILDI,)).fetchone()

    # --- ayarlar ---
    def ayar(self, ad: str) -> str:
        satir = self.db.execute("SELECT deger FROM ayarlar WHERE ad = ?", (ad,)).fetchone()
        return satir[0] if satir else VARSAYILAN_AYARLAR[ad]

    def ayar_yaz(self, ad: str, deger: str):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ayarlar VALUES (?, ?)", (ad, deger))
