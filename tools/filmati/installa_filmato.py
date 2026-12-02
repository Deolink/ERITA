"""Mette nel gioco (o toglie) il doppiaggio dei filmati Bink, dalle patch audio di ERITA.

Uso (di solito da FILMATO.cmd, nella stessa cartella delle patch):
    python -I installa_filmato.py installa  [CARTELLA_GAME]
    python -I installa_filmato.py ripristina [CARTELLA_GAME]
    python -I installa_filmato.py stato     [CARTELLA_GAME]

Per ogni filmato <id> la cartella contiene due patch (tools/filmati/bk2_patch.py):
  <id>.erita-bk2             originale -> doppiato
  <id>.ripristino.erita-bk2  doppiato  -> originale
Nessuna copia del filmato originale: il ripristino lo ricostruisce dal doppiato, e lo
SHA-256 del risultato e' controllato. Si scrive accanto (`<id>.erita-tmp`), si verifica, e
solo allora si sostituisce `movie/<id>.bk2`. Un filmato che non e' ne' l'originale ne' il
doppiato atteso non si tocca: si ripara verificando i file del gioco da Steam.

CARTELLA_GAME e' la cartella `Game` di Elden Ring; senza, la si cerca nelle librerie di Steam.
Solo libreria standard.
"""
import os
import re
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI))
import bk2_patch  # noqa: E402


def librerie_steam():
    radici = []
    try:
        import winreg
        for chiave, valore in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                               (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(chiave, valore) as k:
                    for nome in ("SteamPath", "InstallPath"):
                        try:
                            radici.append(Path(winreg.QueryValueEx(k, nome)[0]))
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        radici.append(Path.home() / ".steam/steam")
    librerie = []
    for r in radici:
        vdf = r / "steamapps" / "libraryfolders.vdf"
        librerie.append(r)
        if vdf.is_file():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="replace")):
                librerie.append(Path(m.group(1).replace("\\\\", "\\")))
    return list(dict.fromkeys(librerie))


def cartella_game(argomento):
    if argomento:
        g = Path(argomento)
        if (g / "Game").is_dir() and not (g / "movie").is_dir():
            g = g / "Game"
        return g
    for lib in librerie_steam():
        g = lib / "steamapps" / "common" / "ELDEN RING" / "Game"
        if (g / "eldenring.exe").is_file():
            return g
    raise SystemExit("Non trovo Elden Ring nelle librerie di Steam: trascina la cartella Game "
                     "di ELDEN RING su FILMATO.cmd, o passala come argomento.")


def patch_presenti():
    """{id: (patch di installazione, patch di ripristino)}."""
    fatte = {}
    for p in sorted(QUI.glob("*.erita-bk2")):
        if p.name.endswith(".ripristino.erita-bk2"):
            continue
        r = QUI / (p.name[: -len(".erita-bk2")] + ".ripristino.erita-bk2")
        if not r.is_file():
            raise SystemExit(f"Manca {r.name}: senza il ripristino non installo {p.name}.")
        fatte[p.name[: -len(".erita-bk2")]] = (p, r)
    if not fatte:
        raise SystemExit("Nessuna patch .erita-bk2 in questa cartella.")
    return fatte


def testa(p):
    with open(p, "rb") as f:
        _n, sha_o, dim_o, sha_n, dim_n, _ = bk2_patch.leggi_testa(f)
    return (sha_o, dim_o), (sha_n, dim_n)


def com_e(filmato, atteso):
    sha, dim = atteso
    return filmato.is_file() and filmato.stat().st_size == dim and bk2_patch.sha256(filmato) == sha


def stato_di(filmato, inst):
    originale, doppiato = testa(inst)
    if not filmato.is_file():
        return "assente"
    dim = filmato.stat().st_size
    if dim not in (originale[1], doppiato[1]):
        return "sconosciuto"
    h = bk2_patch.sha256(filmato)
    if (h, dim) == originale:
        return "originale"
    if (h, dim) == doppiato:
        return "doppiato"
    return "sconosciuto"


def sostituisci(filmato, patch):
    tmp = filmato.with_name(filmato.stem + ".erita-tmp")
    if tmp.exists():
        tmp.unlink()
    bk2_patch.applica(str(filmato), str(patch), str(tmp))
    os.replace(tmp, filmato)


def main(argv):
    if not argv or argv[0] not in ("installa", "ripristina", "stato"):
        raise SystemExit(__doc__)
    game = cartella_game(argv[1] if len(argv) > 1 else None)
    print(f"Gioco: {game}")
    for fid, (inst, rip) in patch_presenti().items():
        filmato = game / "movie" / f"{fid}.bk2"
        s = stato_di(filmato, inst)
        print(f"  {fid}.bk2: {s}")
        if argv[0] == "installa":
            if s == "originale":
                sostituisci(filmato, inst)
                print(f"  {fid}.bk2: doppiato in italiano")
            elif s != "doppiato":
                raise SystemExit("  ! filmato diverso dall'originale atteso: verifica i file del gioco "
                                 "da Steam, poi riprova. Non ho cambiato niente.")
        elif argv[0] == "ripristina":
            if s == "doppiato":
                sostituisci(filmato, rip)
                print(f"  {fid}.bk2: di nuovo originale")
            elif s != "originale":
                raise SystemExit("  ! filmato diverso da quello atteso: verifica i file del gioco da Steam.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
