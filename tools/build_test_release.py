#!/usr/bin/env python3
"""Costruisce un pacchetto di TEST interno di ERITA con un payload italiano parziale.

    python tools/build_test_release.py --patch-data patch_data --wheelhouse WHEELS \
        --etichetta test1 --output CARTELLA [--filmato CARTELLA_FILMATO]

Il pacchetto ha la stessa forma dello ZIP di rilascio per Windows (tools/build_source_release.py):
ERITA.cmd, interno/, patcher/, wheelhouse/ e patch_data/ accanto. La differenza e' il payload:
non quello pinnato in `patcher/patch_data.py`, ma la cartella `--patch-data` (di solito
`patch_data/` composta da `lavora.cmd componi`). Per questo il pacchetto porta una copia di
`patcher/patch_data.py` con i pin (`PAYLOAD_*`) ricalcolati su quel payload: chi lo usa fa
doppio clic su ERITA.cmd come con il rilascio vero, **senza** il bypass di sviluppo, e il
patcher verifica conteggi, dimensioni e SHA-256 dell'albero come fara' con il payload finale.

Il repository non cambia: i pin di produzione restano quelli del rilascio, e i verificatori di
rilascio rifiuterebbero questo pacchetto (e' giusto cosi': non e' un rilascio). Il nome dice
TEST, la versione del patcher resta quella del repository.

Con `--filmato` aggiunge la cartella `filmato/` (patch audio dei filmati Bink fatte con
tools/filmati/bk2_patch.py, lo script che le applica e FILMATO.cmd): niente .bk2 nel pacchetto
e niente cartella movie/ accanto all'installer, che ERITA rifiuta.

Con `--leggimi` mette LEGGIMI_TEST.txt nella cartella del programma. Con `--guida` mette la guida
in PDF dei tester (doppiaggio/tools/guida_test.py) in cima allo zip, come ISTRUZIONI.pdf accanto
alla cartella del programma: aperto lo zip si vedono solo quelle due cose, e ai tester basta lo zip.

I nomi, se non si dice altro: lo zip ERITA-TEST-<etichetta>-Windows.zip (lo cerca anche
doppiaggio/tools/post.py per le wheel) e la cartella del programma ERITA-TEST-<etichetta>. Per i
tester si possono scegliere con `--nome` (lo zip, senza .zip: "Estrai tutto" di Windows crea una
cartella con lo stesso nome) e `--cartella`, per esempio `--nome ERITA-TEST-5-12-26 --cartella ERITA`.

Scrive in CARTELLA lo zip, il payload zip usato per i pin e un .json con il manifesto (pin,
SHA-256 di ogni file, origine).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import struct
import sys
import unicodedata
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import build_source_release as rel  # noqa: E402

ETICHETTA = re.compile(r"[a-z0-9][a-z0-9-]{0,30}")
NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")
SELLEN = "553755359"


def file_del_payload(cartella: Path) -> list[tuple[str, Path]]:
    """[(percorso relativo posix, file)] in ordine canonico; solo .wem/.bnk."""
    voci = []
    for cur, dirs, files in os.walk(cartella):
        for d in dirs:
            if os.path.islink(os.path.join(cur, d)):
                raise SystemExit(f"Link nel payload: {d}")
        for f in files:
            p = Path(cur) / f
            rel_ = p.relative_to(cartella).as_posix()
            if rel_ == ".erita-payload.json":
                continue
            if p.is_symlink() or p.suffix.lower() not in (".wem", ".bnk"):
                raise SystemExit(f"File inatteso nel payload: {rel_}")
            if p.suffix.lower() == ".wem" and p.stem == SELLEN:
                raise SystemExit("Il WEM di Sellen deve restare vanilla.")
            voci.append((rel_, p))
    voci.sort(key=lambda v: (unicodedata.normalize("NFC", v[0]).casefold(), v[0]))
    return voci


def impronta_albero(voci: list[tuple[str, Path]]) -> tuple[str, dict[str, str], int, int, int, int]:
    """Lo SHA-256 dell'albero come lo calcola patcher/patch_data.py, e le statistiche."""
    albero = hashlib.sha256()
    per_file, wem, bnk, totale, massimo = {}, 0, 0, 0, 0
    # patch_data.validate_patch_directory ordina per casefold
    for rel_, p in sorted(voci, key=lambda v: v[0].casefold()):
        d = p.read_bytes()
        nome = rel_.encode("utf-8")
        albero.update(struct.pack("<I", len(nome)) + nome + struct.pack("<Q", len(d)) + d)
        per_file[rel_] = hashlib.sha256(d).hexdigest()
        wem += rel_.lower().endswith(".wem")
        bnk += rel_.lower().endswith(".bnk")
        totale += len(d)
        massimo = max(massimo, len(d))
    return albero.hexdigest(), per_file, wem, bnk, totale, massimo


def scrivi_zip_payload(voci, destinazione: Path) -> None:
    with zipfile.ZipFile(destinazione, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel_, p in voci:
            z.writestr(rel.zip_info(rel_), p.read_bytes())


def pin_sostituiti(sorgente: str, valori: dict[str, object]) -> str:
    """patch_data.py con i valori PAYLOAD_* nuovi, riga per riga, controllando ogni sostituzione."""
    for nome, valore in valori.items():
        if isinstance(valore, int):
            testo = f"{valore:_}"
        elif valore is None:
            testo = "None"
        else:
            testo = json.dumps(valore)
        schema = re.compile(rf"^({nome}(?:: [^=]+)? = ).*$", re.MULTILINE)
        sorgente, n = schema.subn(lambda m: m.group(1) + testo, sorgente, count=1)
        if n != 1:
            raise SystemExit(f"Pin {nome} non trovato in patcher/patch_data.py")
    return sorgente


def carica_modulo(testo: str, nome: str):
    """Il patch_data.py del pacchetto, caricato come modulo per convalidare il payload."""
    spec = importlib.util.spec_from_loader(nome, loader=None)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod  # le dataclass vogliono il modulo registrato
    exec(compile(testo, f"<{nome}>", "exec"), mod.__dict__)
    return mod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--patch-data", type=Path, required=True)
    ap.add_argument("--wheelhouse", type=Path, required=True)
    ap.add_argument("--etichetta", required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--filmato", type=Path)
    ap.add_argument("--leggimi", type=Path, help="testo per i tester, messo in cima al pacchetto")
    ap.add_argument("--guida", type=Path, help="la guida PDF dei tester, in cima allo zip come ISTRUZIONI.pdf")
    ap.add_argument("--nome", help="nome dello zip, senza .zip (di solito ERITA-TEST-<etichetta>-Windows)")
    ap.add_argument("--cartella", help="la cartella del programma nello zip (di solito ERITA-TEST-<etichetta>)")
    a = ap.parse_args(argv)
    if os.environ.get("ERITA_DEV_UNSAFE_SKIP_PAYLOAD_PIN"):
        raise SystemExit("Togli ERITA_DEV_UNSAFE_SKIP_PAYLOAD_PIN: il pacchetto si convalida senza bypass.")
    if not ETICHETTA.fullmatch(a.etichetta):
        raise SystemExit("Etichetta: minuscole, cifre e trattini (es. test1).")
    nome_zip = a.nome or f"ERITA-TEST-{a.etichetta}-Windows"
    radice = a.cartella or f"ERITA-TEST-{a.etichetta}"
    for n in (nome_zip, radice):
        if not NOME.fullmatch(n):
            raise SystemExit(f"Nome non valido: {n!r} (lettere, cifre, trattini, punti).")
    a.output.mkdir(parents=True, exist_ok=True)
    nome_payload = f"patch_data_{a.etichetta}.zip"
    zip_payload = a.output / nome_payload
    uscita = a.output / f"{nome_zip}.zip"
    for p in (zip_payload, uscita):
        if p.exists():
            raise SystemExit(f"{p} esiste gia': scegli un'altra etichetta o spostalo.")

    voci = file_del_payload(a.patch_data)
    if not voci:
        raise SystemExit("Il payload e' vuoto.")
    albero, per_file, wem, bnk, totale, massimo = impronta_albero(voci)
    print(f"payload: {wem} .wem, {bnk} .bnk, {totale:,} byte, albero {albero[:16]}...")
    scrivi_zip_payload(voci, zip_payload)
    pin = {
        "PAYLOAD_VERSION": f"test-{a.etichetta}",
        "PAYLOAD_ARCHIVE_NAME": nome_payload,
        "PAYLOAD_URL": None,
        "PAYLOAD_ARCHIVE_SIZE": zip_payload.stat().st_size,
        "PAYLOAD_SHA256": rel.sha256(zip_payload),
        "PAYLOAD_TREE_SHA256": albero,
        "PAYLOAD_WEM_COUNT": wem,
        "PAYLOAD_BNK_COUNT": bnk,
        "PAYLOAD_FILE_COUNT": wem + bnk,
        "PAYLOAD_UNCOMPRESSED_SIZE": totale,
        "PAYLOAD_MAX_FILE_SIZE": massimo,
    }
    sorgente = (ROOT / "patcher/patch_data.py").read_text(encoding="utf-8")
    nuovo = pin_sostituiti(sorgente, pin)

    # la stessa convalida che fara' il patcher del pacchetto, senza bypass: zip e albero
    mod = carica_modulo(nuovo, "erita_test_patch_data")
    mod.validate_archive(zip_payload, spec=mod.PRODUCTION_PAYLOAD)
    mod.validate_patch_directory(a.patch_data, spec=mod.PRODUCTION_PAYLOAD)
    print("convalida del patcher del pacchetto (senza bypass): zip e albero ok")

    membri: list[tuple[str, bytes]] = []
    for relativo in rel.SOURCE_FILES:
        sorg = ROOT / relativo
        rel.require_regular_file(sorg)
        dati = rel.release_bytes(sorg)
        if relativo == "patcher/patch_data.py":
            dati = nuovo.replace("\r\n", "\n").encode("utf-8")
        membri.append((f"{radice}/{relativo}", dati))
    for nome, atteso in rel.WHEELS.items():
        w = a.wheelhouse / nome
        rel.require_regular_file(w)
        if rel.sha256(w) != atteso:
            raise SystemExit(f"SHA-256 errato per {nome}")
        membri.append((f"{radice}/wheelhouse/{nome}", w.read_bytes()))
    if a.leggimi:
        membri.append((f"{radice}/LEGGIMI_TEST.txt",
                       a.leggimi.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")))
    if a.guida:
        rel.require_regular_file(a.guida)
        dati = a.guida.read_bytes()
        if not dati.startswith(b"%PDF-"):
            raise SystemExit(f"{a.guida} non e' un PDF.")
        # fuori dalla cartella del programma: aperto lo zip, e' la prima cosa che si vede
        membri.append(("ISTRUZIONI.pdf", dati))
    filmati = []
    if a.filmato:
        for f in sorted(a.filmato.iterdir()):
            if f.suffix.lower() == ".bk2":
                raise SystemExit("Niente .bk2 nel pacchetto: solo patch audio (.erita-bk2).")
            if f.is_file():
                dati = f.read_bytes()
                if f.suffix.lower() in (".cmd", ".py", ".txt"):
                    dati = rel.release_bytes(f) if f.suffix.lower() != ".txt" else \
                        f.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")
                membri.append((f"{radice}/filmato/{f.name}", dati))
                filmati.append({"file": f.name, "sha256": hashlib.sha256(dati).hexdigest()})

    tmp = uscita.with_name(uscita.name + ".parziale")
    with zipfile.ZipFile(tmp, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for nome, dati in sorted(membri):
            if nome.lower().endswith(".exe"):
                raise SystemExit(f"Eseguibile proibito: {nome}")
            z.writestr(rel.zip_info(nome), dati)
        for rel_, p in voci:
            z.writestr(rel.zip_info(f"{radice}/patch_data/{rel_}"), p.read_bytes())
    os.replace(tmp, uscita)

    manifesto = {
        "pacchetto": uscita.name,
        "sha256": rel.sha256(uscita),
        "creato": datetime.datetime.now().isoformat(timespec="seconds"),
        "pin": pin,
        "payload": per_file,
        "filmato": filmati,
    }
    (a.output / f"ERITA-TEST-{a.etichetta}.json").write_text(
        json.dumps(manifesto, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Creato: {uscita} ({uscita.stat().st_size / 1e6:,.1f} MB, {manifesto['sha256']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
