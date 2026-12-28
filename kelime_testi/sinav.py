"""Soru üretimi, cevap denetimi ve test oturumu. Arayüzden bağımsızdır."""
import random
import re
import unicodedata
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from .depo import Kelime
from .japonca import kana_sade


def sade(metin: str) -> str:
    """Karşılaştırma için: büyük/küçük harf, noktalama ve fazla boşluk önemsizdir."""
    metin = unicodedata.normalize("NFC", metin)
    metin = metin.replace("İ", "i").replace("I", "i").replace("ı", "i").casefold()
    metin = re.sub(r"[^\w\s]", " ", metin.replace("'", "").replace("’", ""))
    return " ".join(metin.split())


def _parcala(metin: str, sadelestir) -> set[str]:
    """'gitmek, varmak (bir yere)' -> gitmek | varmak | varmak bir yere | tamamı"""
    parcalar = [metin, *re.split(r"[,;/、；／・]", metin)]
    parcalar += [re.sub(r"[(（][^)）]*[)）]", " ", p) for p in parcalar]
    return {s for s in map(sadelestir, parcalar) if s}


def anlamlar(k: Kelime) -> set[str]:
    return _parcala(k.anlam, sade)


def okunuslar(k: Kelime) -> set[str]:
    return _parcala(k.okunus, kana_sade)


def japoncalar(k: Kelime) -> set[str]:
    return okunuslar(k) | (_parcala(k.kanji, kana_sade) if k.kanji else set())


@dataclass(frozen=True)
class Tur:
    yonerge: str
    metin: Callable[[Kelime], str]          # ekranda gösterilen
    cevap: Callable[[Kelime], str]          # doğru cevap / şık metni
    sorulan: Callable[[Kelime], set[str]]   # aynı soruya denk gelen kelimeleri bulmak için
    kabul: Callable[[Kelime], set[str]]     # yazılı cevapta kabul edilenler
    sadelestir: Callable[[str], str]


TURLER = {
    "kanji_anlam": Tur("Bu kelimenin anlamı ne?", lambda k: k.yazim, lambda k: k.anlam,
                       lambda k: {k.yazim}, anlamlar, sade),
    "okunus_anlam": Tur("Bu kelimenin anlamı ne?", lambda k: k.okunus, lambda k: k.anlam,
                        okunuslar, anlamlar, sade),
    "anlam_japonca": Tur("Bunun Japoncası ne?", lambda k: k.anlam, lambda k: k.yazim,
                         anlamlar, japoncalar, kana_sade),
    "kanji_okunus": Tur("Bu kanjinin okunuşu ne?", lambda k: k.kanji, lambda k: k.okunus,
                        lambda k: {k.kanji}, okunuslar, kana_sade),
}


@dataclass
class Soru:
    kelime: Kelime
    tur: Tur
    secenekler: list[str]  # boşsa cevap yazılır
    kabul: set[str]

    @property
    def metin(self) -> str:
        return self.tur.metin(self.kelime)

    @property
    def cevap(self) -> str:
        return self.tur.cevap(self.kelime)

    def denetle(self, cevap: str) -> bool:
        return cevap == self.cevap if self.secenekler else self.tur.sadelestir(cevap) in self.kabul


def soru_uret(kelime: Kelime, hepsi: list[Kelime], yon: str, bicim: str, rng=random) -> Soru:
    if yon == "karisik":
        yon = rng.choice(list(TURLER) if kelime.kanji else ["okunus_anlam", "anlam_japonca"])
    elif yon == "kanji_okunus" and not kelime.kanji:
        yon = "okunus_anlam"  # kanjisi olmayan kelimenin okunuşu sorulamaz
    tur = TURLER[yon]

    # Aynı soruya uyan başka kelimeler (eş anlamlı, eş sesli) varsa onların cevabı da doğrudur.
    sorulan = tur.sorulan(kelime)
    kabul = tur.kabul(kelime).union(*(tur.kabul(k) for k in hepsi if tur.sorulan(k) & sorulan))

    secenekler: list[str] = []
    if bicim == "secmeli":
        for k in rng.sample(hepsi, len(hepsi)):
            uygun = yon != "kanji_okunus" or k.kanji
            if uygun and not tur.kabul(k) & kabul and tur.cevap(k) not in secenekler:
                secenekler.append(tur.cevap(k))
            if len(secenekler) == 3:
                break
        if secenekler:
            secenekler.append(tur.cevap(kelime))
            rng.shuffle(secenekler)
    return Soru(kelime, tur, secenekler, kabul)


class Oturum:
    """Yanlış yapılan kelimeler, doğru cevaplanana kadar testin sonunda yeniden sorulur.
    Tekrar aralığını yalnızca ilk cevap belirler."""

    def __init__(self, kelimeler: list[Kelime]):
        self.kuyruk = deque(kelimeler)
        self.toplam = len(kelimeler)
        self.ilk_cevap: dict[int, bool] = {}
        self.yanlislar: list[Kelime] = []

    @property
    def siradaki(self) -> Kelime | None:
        return self.kuyruk[0] if self.kuyruk else None

    @property
    def tamamlanan(self) -> int:
        return self.toplam - len(self.kuyruk)

    @property
    def dogru_sayisi(self) -> int:
        return sum(self.ilk_cevap.values())

    @property
    def tekrar_mi(self) -> bool:
        return bool(self.kuyruk) and self.kuyruk[0].id in self.ilk_cevap

    def isle(self, dogru: bool) -> bool:
        """Sıradaki kelimenin sonucunu işler; ilk cevapsa (kaydedilmeliyse) True döner."""
        kelime = self.kuyruk.popleft()
        ilk = kelime.id not in self.ilk_cevap
        if ilk:
            self.ilk_cevap[kelime.id] = dogru
            if not dogru:
                self.yanlislar.append(kelime)
        if not dogru:
            self.kuyruk.append(kelime)
        return ilk
