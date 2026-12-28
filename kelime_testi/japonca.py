"""Kana yardımcıları: katakana/hiragana birleştirme ve romaji -> hiragana."""
import re
import unicodedata

KANJI = re.compile(r"[\u3400-\u9fff\uf900-\ufaff々〆]")
KANA = re.compile(r"[\u3041-\u309f\u30a1-\u30ff\uff66-\uff9f]")


def kanji_var(metin: str) -> bool:
    return bool(KANJI.search(metin))


def yalniz_kana(metin: str) -> bool:
    return bool(KANA.search(metin)) and not kanji_var(metin)


def japonca_var(metin: str) -> bool:
    return bool(KANJI.search(metin) or KANA.search(metin))


_UNLU = "aiueo"
_HECE: dict[str, str] = dict(zip(_UNLU, "あいうえお"))
for _s, _kana in {
    "k": "かきくけこ", "g": "がぎぐげご", "s": "さしすせそ", "z": "ざじずぜぞ", "t": "たちつてと",
    "d": "だぢづでど", "n": "なにぬねの", "h": "はひふへほ", "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ",
    "m": "まみむめも", "r": "らりるれろ",
}.items():
    _HECE |= {_s + u: k for u, k in zip(_UNLU, _kana)}
    for _u, _y in zip("auo", "ゃゅょ"):
        _HECE[f"{_s}y{_u}"] = _kana[1] + _y
_HECE |= {"ya": "や", "yu": "ゆ", "yo": "よ", "wa": "わ", "wo": "を", "wi": "うぃ", "we": "うぇ",
          "shi": "し", "chi": "ち", "tsu": "つ", "fu": "ふ", "ji": "じ", "vu": "ゔ",
          "fa": "ふぁ", "fi": "ふぃ", "fe": "ふぇ", "fo": "ふぉ", "ti": "ち", "thi": "てぃ", "dhi": "でぃ",
          "she": "しぇ", "je": "じぇ", "che": "ちぇ"}
for _u, _y in zip("auo", "ゃゅょ"):
    _HECE |= {"sh" + _u: "し" + _y, "ch" + _u: "ち" + _y, "j" + _u: "じ" + _y}

_SESLI = {}
for _i, _u in enumerate("あいうえお"):
    _satirlar = ["あぁかがさざただなはばぱまやゃらわ", "いぃきぎしじちぢにひびぴみり",
                 "うぅくぐすずつづぬふぶぷむゆゅるゔ", "えぇけげせぜてでねへべぺめれ",
                 "おぉこごそぞとどのほぼぽもよょろを"]
    _SESLI |= {h: _u for h in _satirlar[_i]}


def romaji_hiragana(metin: str) -> str:
    """'gakkou' -> 'がっこう'. Çevrilemeyen harfler olduğu gibi kalır."""
    sonuc, i = "", 0
    while i < len(metin):
        for uzunluk in (3, 2, 1):
            parca = metin[i:i + uzunluk]
            if len(parca) == uzunluk and parca in _HECE:
                sonuc += _HECE[parca]
                i += uzunluk
                break
        else:
            h, sonraki = metin[i], metin[i + 1:i + 2]
            if h == "n":
                sonuc += "ん"
                # "honn" gibi klavye yazımı tek ん'dir; "onna" ise ん + な'dır.
                i += 2 if sonraki == "n" and metin[i + 2:i + 3] not in set("aiueoy") else 1
            elif h.isascii() and h.isalpha() and (sonraki == h or metin[i:i + 3] == "tch"):
                sonuc += "っ"
                i += 1
            else:
                sonuc += {"-": "ー", "'": ""}.get(h, h)
                i += 1
    return sonuc


def kana_sade(metin: str) -> str:
    """Hiragana, katakana ve romaji yazımlarını aynı biçime getirir (コーヒー = こおひい = koohii)."""
    metin = unicodedata.normalize("NFKC", metin)
    metin = metin.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()
    metin = romaji_hiragana(re.sub(r"[^\w'\-]", "", metin.replace("’", "'")))
    sonuc = ""
    for h in metin:
        if "ァ" <= h <= "ヶ":
            h = chr(ord(h) - 0x60)
        if h == "ー" and sonuc:
            h = _SESLI.get(sonuc[-1], h)
        sonuc += h
    return sonuc
