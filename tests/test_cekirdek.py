import random
from datetime import date, timedelta

import pytest

from kelime_testi.csv_okuma import Kayit, kayitlar, tablo_oku
from kelime_testi.depo import Depo
from kelime_testi.japonca import kana_sade
from kelime_testi.sinav import TURLER, Oturum, soru_uret

GUN = date(2026, 1, 10)


@pytest.fixture
def depo():
    d = Depo(":memory:")
    yield d
    d.kapat()


def oku(metin, kodlama="utf-8"):
    return kayitlar(tablo_oku(metin.encode(kodlama)))


# --- CSV ---
@pytest.mark.parametrize("kodlama", ["utf-8", "utf-8-sig", "utf-16"])
@pytest.mark.parametrize("ayirici", [";", ",", "\t", "|"])
@pytest.mark.parametrize("baslik", ["", "Türkçesi;Hiragana/katakana;Kanji\r\n"])
def test_kullanicinin_bicimi(kodlama, ayirici, baslik):
    k, atlanan = oku((baslik + "ağaç;き;木\r\nkahve;コーヒー;\r\n").replace(";", ayirici), kodlama)
    assert k == [Kayit("ağaç", "き", "木"), Kayit("kahve", "コーヒー")] and atlanan == 0


def test_farkli_sutun_sirasi_ve_ornek():
    k, _ = oku('Kanji,Okunuş,Örnek,Anlam\n水,みず,水を飲みます。,"su, içme suyu"\n本,ほん,本を読む。,kitap\n')
    assert k == [Kayit("su, içme suyu", "みず", "水", "水を飲みます。"), Kayit("kitap", "ほん", "本", "本を読む。")]


def test_cogu_kana_olan_liste():
    k, _ = oku("kahve;コーヒー;コーヒー\ntelevizyon;テレビ;-\nsu;みず;水\n")
    assert k == [Kayit("kahve", "コーヒー"), Kayit("televizyon", "テレビ"), Kayit("su", "みず", "水")]


def test_iki_sutun():
    assert oku("su;みず\nkitap;ほん\n")[0] == [Kayit("su", "みず"), Kayit("kitap", "ほん")]


def test_es_sesli_ayri_ayni_kelime_birlesir_eksik_satir_atlanir():
    k, atlanan = oku("köprü;はし;橋\nçubuk;はし;箸\nyemek çubuğu;はし;箸\nboş;;\n;みず;水\n")
    assert k == [Kayit("köprü", "はし", "橋"), Kayit("çubuk / yemek çubuğu", "はし", "箸")] and atlanan == 2


@pytest.mark.parametrize("veri", [b"", b"\n\n", "su;??;?\n".encode("cp1254"), "みず\n".encode()])
def test_gecersiz_dosya(veri):
    with pytest.raises(ValueError):
        tablo_oku(veri)


# --- kana / romaji ---
@pytest.mark.parametrize("kana, romaji", [
    ("がっこう", "gakkou"), ("コーヒー", "koohii"), ("コーヒー", "ko-hi-"), ("おんな", "onna"), ("ほん", "hon"),
    ("ほん", "honn"), ("しゃしん", "shashin"), ("しゃしん", "syasin"), ("ざっし", "zasshi"), ("つくえ", "TSUKUE"),
    ("きんえん", "kin'en"), ("まっちゃ", "matcha"), ("りょこう", "ryokou"), ("いく", "IKU"), ("じゅぎょう", "jugyou"),
    ("こんにゃく", "konnyaku"), ("ふじさん", "Fujisan"), ("ﾃﾚﾋﾞ", "terebi"),
])
def test_romaji(kana, romaji):
    assert kana_sade(kana) == kana_sade(romaji)


def test_romaji_farkli_kelimeleri_ayirir():
    assert kana_sade("おばさん") != kana_sade("obaasan")
    assert kana_sade("きて") != kana_sade("kitte")


# --- depo ---
def test_yeniden_yukleme_ilerlemeyi_korur(depo):
    depo.ekle([Kayit("x", "あ", "", "örnek")])
    depo.cevapla(depo.hepsi()[0], True, GUN)
    assert depo.ekle([Kayit("y", "あ"), Kayit("z", "い")]) == (1, 1)
    a = depo.hepsi()[0]
    assert (a.kutu, a.anlam, a.ornek) == (1, "y", "örnek")
    assert depo.ekle([Kayit("y", "あ")]) == (0, 0)


def test_gunluk_sinir_ve_kaldigi_yerden_devam(depo):
    depo.ekle([Kayit(f"a{i}", f"k{i}") for i in range(30)])
    depo.ayar_yaz("gunluk", "5")
    for k in depo.gunluk_liste(GUN)[:2]:
        depo.cevapla(k, True, GUN)
    assert [k.okunus for k in depo.gunluk_liste(GUN)] == ["k2", "k3", "k4"]
    for k in depo.gunluk_liste(GUN):
        depo.cevapla(k, True, GUN)
    assert depo.gunluk_liste(GUN) == []
    # Ertesi gün: önce 5 tekrar, yeni kelime yok.
    assert [k.okunus for k in depo.gunluk_liste(GUN + timedelta(days=1))] == [f"k{i}" for i in range(5)]


def test_araliklar(depo):
    depo.ekle([Kayit("x", "あ")])
    gun, farklar = GUN, []
    for dogru in (True, True, True, True, True, True, True, False, True):
        depo.cevapla(depo.hepsi()[0], dogru, gun)
        yeni = date.fromisoformat(depo.hepsi()[0].sonraki)
        farklar.append((yeni - gun).days)
        gun = yeni
    assert farklar == [1, 2, 4, 8, 16, 32, 32, 1, 2]


def test_seri(depo):
    depo.ekle([Kayit("x", "あ")])
    assert depo.seri(GUN) == 0
    for g in (3, 2, 1):
        depo.cevapla(depo.hepsi()[0], True, GUN - timedelta(days=g))
    assert depo.seri(GUN) == 3
    depo.sil([1])
    assert depo.seri(GUN) == 3
    assert depo.seri(GUN + timedelta(days=1)) == 0


# --- sorular ---
def test_es_sesli_ve_es_anlamli(depo):
    depo.ekle([Kayit("köprü", "はし", "橋"), Kayit("yemek çubuğu", "はし", "箸"), Kayit("su", "みず", "水"),
               Kayit("soğuk su, su", "おひや", "お冷")])
    hepsi = depo.hepsi()
    for tohum in range(30):
        s = soru_uret(hepsi[0], hepsi, "okunus_anlam", "secmeli", random.Random(tohum))
        assert s.cevap in s.secenekler and "yemek çubuğu" not in s.secenekler
        s = soru_uret(hepsi[2], hepsi, "anlam_japonca", "secmeli", random.Random(tohum))
        assert "水" in s.secenekler and "お冷" not in s.secenekler
        s = soru_uret(hepsi[0], hepsi, "kanji_okunus", "secmeli", random.Random(tohum))
        assert s.secenekler.count("はし") == 1
    assert soru_uret(hepsi[0], hepsi, "okunus_anlam", "yazarak").denetle("yemek çubuğu")
    assert not soru_uret(hepsi[0], hepsi, "kanji_anlam", "yazarak").denetle("yemek çubuğu")


def test_yazili_denetim(depo):
    depo.ekle([Kayit("ILIK, yemek (fiil)", "たべる", "食べる")])
    k = depo.hepsi()
    s = soru_uret(k[0], k, "kanji_anlam", "yazarak")
    assert all(map(s.denetle, ("yemek", "YEMEK", "yemek fiil", "ılık"))) and not s.denetle("") and not s.denetle("ye")
    s = soru_uret(k[0], k, "anlam_japonca", "yazarak")
    assert all(map(s.denetle, ("たべる", "食べる", "taberu", "タベル"))) and not s.denetle("")
    s = soru_uret(k[0], k, "kanji_okunus", "yazarak")
    assert s.denetle("taberu") and not s.denetle("食べる")


def test_kanjisiz_kelimede_kanji_sorulmaz(depo):
    depo.ekle([Kayit("kahve", "コーヒー"), Kayit("su", "みず", "水")])
    kahve = depo.hepsi()[0]
    for yon in ("karisik", *TURLER):
        for tohum in range(20):
            s = soru_uret(kahve, depo.hepsi(), yon, "secmeli", random.Random(tohum))
            assert s.metin and s.cevap and all(s.secenekler) and s.tur is not TURLER["kanji_okunus"]


def test_tek_kelimede_secmeli_yaziya_doner(depo):
    depo.ekle([Kayit("su", "みず", "水")])
    assert soru_uret(depo.hepsi()[0], depo.hepsi(), "karisik", "secmeli").secenekler == []


def test_oturum_yanlisi_sona_atar(depo):
    depo.ekle([Kayit("x", "あ"), Kayit("y", "い")])
    o = Oturum(depo.hepsi())
    assert o.isle(False)
    assert o.isle(True)
    assert o.siradaki.okunus == "あ" and o.tekrar_mi
    assert not o.isle(True)
    assert o.siradaki is None and o.dogru_sayisi == 1 and o.tamamlanan == 2
