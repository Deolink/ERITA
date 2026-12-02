"""Una "patch audio" per un filmato Bink 2: solo l'audio nuovo, senza il video del gioco.

Uso:
    python -I bk2_patch.py crea     ORIGINALE.bk2 NUOVO.bk2 PATCH.erita-bk2
    python -I bk2_patch.py applica  ORIGINALE.bk2 PATCH.erita-bk2 USCITA.bk2
    python -I bk2_patch.py controlla PATCH.erita-bk2

Il filmato doppiato (fatto con RAD BinkMix, tracce ID 1 e ID 4) ha lo stesso video
dell'originale, byte per byte: cambiano solo i pacchetti audio di ogni frame, e quindi
l'intestazione con l'indice dei frame. La patch contiene esattamente questo:

  - l'intestazione del filmato nuovo, indice dei frame compreso;
  - per ogni frame, la sezione audio nuova (per ogni traccia: dimensione + dati);
  - la lunghezza della parte video di ogni frame, e lo SHA-256 dell'originale e del
    risultato.

`applica` ricostruisce il filmato nuovo prendendo il video dall'originale del giocatore:
nessun video del gioco viaggia nella patch. Si rifiuta se l'originale non e' quello
atteso (SHA-256) e controlla lo SHA-256 del risultato prima di consegnarlo.

Formato del file (tutto little-endian):
  "ERITABK2" versione(u32=1) n_frame(u32) sha_originale(32) dim_originale(u64)
  sha_nuovo(32) dim_nuovo(u64) dim_intestazione(u32) intestazione
  per frame: dim_audio(u32) dim_video(u32) audio
  coda: dim(u32) dati (i byte dopo l'ultimo frame, di solito nessuno)
Solo libreria standard: lo puo' lanciare il Python che ERITA installa.
"""
import hashlib
import os
import struct
import sys

MAGIA = b"ERITABK2"
VERSIONE = 1
BLOCCO = 1 << 20


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while blocco := f.read(BLOCCO):
            h.update(blocco)
    return h.digest()


def struttura(f):
    """(dim. intestazione, offset dei frame, n. tracce audio) di un Bink 2 aperto."""
    head = f.read(4096)
    if head[:3] not in (b"KB2", b"BIK"):
        raise SystemExit(f"Non e' un filmato Bink: firma {head[:4]!r}")
    n_frame, n_tracce = u32(head, 8), u32(head, 40)
    for extra in (4, 0):
        inizio_indice = 44 + extra + 12 * n_tracce
        f.seek(inizio_indice)
        indice = f.read(4 * (n_frame + 1))
        offsets = [o & ~1 for o in struct.unpack(f"<{n_frame + 1}I", indice)]
        if offsets[0] == inizio_indice + 4 * (n_frame + 1):
            return offsets[0], offsets, n_tracce
    raise SystemExit("Intestazione Bink non riconosciuta.")


def sezioni(f, offsets, n_tracce):
    """Per ogni frame: (byte audio, lunghezza video, byte video)."""
    for i in range(len(offsets) - 1):
        f.seek(offsets[i])
        frame = f.read(offsets[i + 1] - offsets[i])
        p = 0
        for _ in range(n_tracce):
            p += 4 + u32(frame, p)
        yield frame[:p], len(frame) - p, frame[p:]


def crea(originale, nuovo, patch):
    with open(originale, "rb") as fo, open(nuovo, "rb") as fn:
        dim_o, off_o, tr_o = struttura(fo)
        dim_n, off_n, tr_n = struttura(fn)
        if len(off_o) != len(off_n) or tr_o != tr_n:
            raise SystemExit("I due filmati hanno frame o tracce diversi: non e' lo stesso video.")
        fn.seek(0)
        intestazione = fn.read(dim_n)
        fn.seek(0, 2)
        fine_n = fn.tell()
        fn.seek(off_n[-1])
        coda = fn.read()
        corpo = []
        for i, ((_ao, lv_o, v_o), (a_n, lv_n, v_n)) in enumerate(
                zip(sezioni(fo, off_o, tr_o), sezioni(fn, off_n, tr_n))):
            if v_o != v_n:
                raise SystemExit(f"Frame {i}: il video e' diverso dall'originale. La patch vale "
                                 "solo per filmati con il video intatto (solo audio rimontato).")
            corpo.append(struct.pack("<II", len(a_n), lv_n) + a_n)
    with open(patch, "xb") as out:
        out.write(MAGIA + struct.pack("<II", VERSIONE, len(off_n) - 1))
        out.write(sha256(originale) + struct.pack("<Q", os.path.getsize(originale)))
        out.write(sha256(nuovo) + struct.pack("<Q", fine_n))
        out.write(struct.pack("<I", len(intestazione)) + intestazione)
        for c in corpo:
            out.write(c)
        out.write(struct.pack("<I", len(coda)) + coda)
    print(f"Patch scritta: {patch} ({os.path.getsize(patch):,} byte, "
          f"{len(off_n) - 1} frame, filmato {fine_n:,} byte)")


def leggi_testa(p):
    d = p.read(8 + 8 + 40 + 40 + 4)
    if d[:8] != MAGIA:
        raise SystemExit("Non e' una patch ERITA per filmati.")
    versione, n_frame = struct.unpack_from("<II", d, 8)
    if versione != VERSIONE:
        raise SystemExit(f"Versione della patch {versione} non supportata.")
    sha_o, (dim_o,) = d[16:48], struct.unpack_from("<Q", d, 48)
    sha_n, (dim_n,) = d[56:88], struct.unpack_from("<Q", d, 88)
    (dim_int,) = struct.unpack_from("<I", d, 96)
    return n_frame, sha_o, dim_o, sha_n, dim_n, dim_int


def controlla(patch):
    with open(patch, "rb") as p:
        n_frame, sha_o, dim_o, sha_n, dim_n, _ = leggi_testa(p)
    print(f"{patch}: {n_frame} frame\n  originale atteso {sha_o.hex()} ({dim_o:,} byte)"
          f"\n  risultato        {sha_n.hex()} ({dim_n:,} byte)")


def applica(originale, patch, uscita):
    if os.path.lexists(uscita):
        raise SystemExit(f"{uscita} esiste gia': non lo sovrascrivo.")
    with open(patch, "rb") as p:
        n_frame, sha_o, dim_o, sha_n, dim_n, dim_int = leggi_testa(p)
        if os.path.getsize(originale) != dim_o or sha256(originale) != sha_o:
            raise SystemExit("Il filmato del gioco non e' l'originale atteso (SHA-256 diverso): "
                             "verifica i file del gioco da Steam e riprova.")
        intestazione = p.read(dim_int)
        tmp = uscita + ".parziale"
        h = hashlib.sha256()
        with open(originale, "rb") as fo, open(tmp, "wb") as out:
            dim_o2, off_o, tr_o = struttura(fo)
            if len(off_o) - 1 != n_frame:
                raise SystemExit("Numero di frame diverso da quello della patch.")
            out.write(intestazione)
            h.update(intestazione)
            for i, (_a, lv_o, v_o) in enumerate(sezioni(fo, off_o, tr_o)):
                la, lv = struct.unpack("<II", p.read(8))
                if lv != lv_o:
                    raise SystemExit(f"Frame {i}: video di lunghezza inattesa.")
                a = p.read(la)
                out.write(a)
                out.write(v_o)
                h.update(a)
                h.update(v_o)
            (lc,) = struct.unpack("<I", p.read(4))
            coda = p.read(lc)
            out.write(coda)
            h.update(coda)
        if os.path.getsize(tmp) != dim_n or h.digest() != sha_n:
            os.remove(tmp)
            raise SystemExit("Il filmato ricostruito non e' quello atteso: niente e' stato cambiato.")
        os.replace(tmp, uscita)
    print(f"Filmato ricostruito e verificato: {uscita}")


def main(argv):
    if len(argv) == 4 and argv[0] == "crea":
        crea(*argv[1:])
    elif len(argv) == 4 and argv[0] == "applica":
        applica(*argv[1:])
    elif len(argv) == 2 and argv[0] == "controlla":
        controlla(argv[1])
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
