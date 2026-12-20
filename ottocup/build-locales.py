"""Generate static press-kit catalogs with a local M2M100 CTranslate2 model.

Requires beautifulsoup4, ctranslate2, sentencepiece, opencc-python-reimplemented.
Usage: python ottocup/build-locales.py /path/to/model
"""
import json
import re
import sys
from pathlib import Path

import ctranslate2
import sentencepiece
from bs4 import BeautifulSoup
from opencc import OpenCC

ROOT = Path(__file__).resolve().parent
LANGUAGES = {
    "tr": "tr", "fr": "fr", "de": "de", "es-ES": "es", "nl": "nl",
    "ja": "ja", "ko": "ko", "nb": "no", "pl": "pl", "pt-BR": "pt",
    "ru": "ru", "zh-Hans": "zh", "zh-Hant": "zh", "th": "th",
}
VIKING_AXE = dict(zip(LANGUAGES, (
    "Viking Baltası", "Hache viking", "Wikingeraxt", "Hacha vikinga",
    "Vikingbijl", "ヴァイキングの斧", "바이킹 도끼", "Vikingøks",
    "Topór wikingów", "Machado viking", "Топор викингов",
    "维京战斧", "維京戰斧", "ขวานไวกิง",
)))
SECTION_KEYS = ("What is Ottocup?", "Fact sheet", "Gameplay", "The Teams", "Controls")
SECTION_NAMES = {
    "tr": ("Ottocup nedir?", "Oyun künyesi", "Oynanış", "Takımlar", "Kontroller"),
    "fr": ("Qu’est-ce qu’Ottocup ?", "Fiche technique", "Jouabilité", "Les équipes", "Commandes"),
    "de": ("Was ist Ottocup?", "Spieldaten", "Spielablauf", "Die Teams", "Steuerung"),
    "es-ES": ("¿Qué es Ottocup?", "Ficha técnica", "Jugabilidad", "Los equipos", "Controles"),
    "nl": ("Wat is Ottocup?", "Spelinformatie", "Spelverloop", "De teams", "Besturing"),
    "ja": ("Ottocupとは？", "ゲーム概要", "ゲームプレイ", "チーム", "操作方法"),
    "ko": ("Ottocup이란?", "게임 정보", "게임플레이", "팀 소개", "조작법"),
    "nb": ("Hva er Ottocup?", "Fakta om spillet", "Spillmekanikk", "Lagene", "Kontroller"),
    "pl": ("Czym jest Ottocup?", "Informacje o grze", "Rozgrywka", "Drużyny", "Sterowanie"),
    "pt-BR": ("O que é Ottocup?", "Ficha técnica", "Jogabilidade", "As equipes", "Controles"),
    "ru": ("Что такое Ottocup?", "Сведения об игре", "Игровой процесс", "Команды", "Управление"),
    "zh-Hans": ("什么是 Ottocup？", "游戏资料", "游戏玩法", "球队", "操作指南"),
    "zh-Hant": ("什麼是 Ottocup？", "遊戲資料", "遊戲玩法", "球隊", "操作指南"),
    "th": ("Ottocup คืออะไร?", "ข้อมูลเกม", "วิธีเล่น", "ทีมต่าง ๆ", "การควบคุม"),
}


def messages():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    picker = (ROOT / "languages.js").read_text(encoding="utf-8")
    selector = re.search(r"const selector = (\[.*?\])\.join", picker, re.S)[1]
    selector = ",".join(json.loads(re.sub(r",\s*]", "]", selector)))
    soup = BeautifulSoup(page, "html.parser")
    strings = [soup.title.get_text(), *(node.get_text() for node in soup.select(selector))]
    inline = page.split("const BESGEN_AD = ", 1)[1]
    strings.extend(json.loads(inline.split(";", 1)[0]))
    strings.extend(re.findall(r'class="bolum-baslik">([^<${]+)<', inline))
    strings.extend(("Primary", "Secondary", "Ruler", "intensity"))
    for team in json.loads(re.search(r"^const TAKIMLAR = (.*);$", page, re.M)[1]):
        strings.extend(team.get(key) for key in ("country", "name", "unvan", "kilicAd", "kaleAd"))
        ability = team.get("yetenek")
        if ability:
            strings.extend((ability["ad"], ability["aciklama"]))
            strings.extend(key for key, _ in ability["olcu"])
        pitch = team.get("saha")
        if pitch:
            strings.extend((pitch["zemin"], pitch["hava"]))
    return sorted({
        key for value in strings if value and (key := " ".join(value.split()))
        and re.search(r"[A-Za-z]", key) and (
            len(key) > 2 or key in ("Up",)
        ) and key not in {"Steam", "Berzah Games A.Ş.", "X / Twitter", "Tab", "Esc"}
        and not re.fullmatch(r"(?:[A-Z0-9]+\s*/\s*[A-Z0-9]+|F\d+\s*–\s*F\d+)", key)
    })


def main(model):
    keys = messages()
    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(model / "sentencepiece.bpe.model"))
    translator = ctranslate2.Translator(str(model), device="cpu", compute_type="int8", intra_threads=8)
    tokens = [["__en__", *pieces, "</s>"] for pieces in tokenizer.encode(keys, out_type=str)]
    output = ROOT / "locales"
    output.mkdir(exist_ok=True)
    simplified = None
    for locale, lang in LANGUAGES.items():
        if locale == "zh-Hant":
            convert = OpenCC("s2twp").convert
            catalog = {key: convert(value) for key, value in simplified.items()}
        else:
            prefix = f"__{lang}__"
            results = translator.translate_batch(
                tokens, target_prefix=[[prefix] for _ in tokens], max_batch_size=24, beam_size=1,
            )
            catalog = {}
            for key, result in zip(keys, results, strict=True):
                pieces = result.hypotheses[0]
                text = tokenizer.decode(pieces[1:] if pieces[:1] == [prefix] else pieces).strip()
                catalog[key] = text if text and "⁇" not in text else key
            if locale == "zh-Hans":
                simplified = catalog
        catalog["Viking Axe"] = VIKING_AXE[locale]
        catalog.update(zip(SECTION_KEYS, SECTION_NAMES[locale]))
        overrides = output / f"{locale}-overrides.json"
        if overrides.exists():
            catalog.update(json.loads(overrides.read_text(encoding="utf-8")))
        (output / f"{locale}.json").write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        print(locale, len(catalog), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
