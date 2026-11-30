# Nota di sessione — 30 novembre 2026: la post produzione

> Appunto di lavoro per riprendere in un'altra sessione (di Claude o di una persona). Non è
> un documento di riferimento. Segue `NOTE_SESSIONE_2026-11-13_consegne-ed-esiti.md`; del 21
> novembre (sicurezza, primo pacchetto di test interno) c'è il riassunto nella §2 di
> `doppiaggio/docs/RIPARTIRE_DA_QUI.md`.
>
> Il piano completo, con lo stato in cima, è `doppiaggio/docs/PIANO_POST_PRODUZIONE.md`.

## In breve

- **Nuovo utente del ponte: la post produzione.** Scarica le battute buone (o consegnate e
  non ancora controllate) con l'inglese accanto, le lavora e rimanda le sue versioni in una
  cartella a parte, `ERITA/PostProduzione/<personaggio>/`.
- **Solo aggiunte** (regola dell'utente): niente di quello che c'era è stato tolto o rifatto.
  Il giro di doppiatori, socio e postazione funziona uguale anche senza post produzione.
- **Pubblicato tutto la sera stessa** e pushato. Restano gli avvisi e la prova nel gioco.

## 1. Che cosa c'è di nuovo, pezzo per pezzo

| dove | cosa |
|---|---|
| `Ponte.gs` | ruolo `postproduzione`; operazioni `post_carica_molti`, `post_consegna` (solo post produzione), `post_tutte` (post, socio, postazione), `post_elenco`, `post_scarica_molti` (anche il doppiatore, solo per il suo personaggio); colonne *post* in fondo alle schede del foglio, righe "tocca a post" in Da fare |
| `tools/socio/postpro.py` | lo strumento della post produzione (porta 8776): *Scarica le nuove* (in `DA_LAVORARE/<personaggio>/inglese` e `italiano`, con `ELENCO.html`), *Manda le lavorate* (da `LAVORATI/<personaggio>/`, stesso nome dell'originale), controlli di nome, formato e durata prima dell'invio. Importa `controllo.py`, non lo copia |
| `tools/socio/controllo.py` | "Controlla le consegne" prende gli elenchi e le lavorate dal ponte; colonne e filtri *post* nell'Avanzamento; nei report, servito con uno script in più: stato post sotto OK, BUONA, la lavorata da ascoltare, 4 filtri |
| `tools/server_pacchetto.py` | il copione del doppiatore, con uno script in più: etichetta *lavorata in post* o *post: da rifare*, "Ascolta la lavorata", 2 filtri, l'avviso a riregistrare |
| `tools/post.py`, `lavora.py`, pannello | `lavora post` (scarica le lavorate in `<consegne>/postproduzione/` e ne tiene lo stato), `lavora post --codice [--nuovo]` (il codice e lo zip), `lavora prova-post [--pacchetto]` (una `patch_data` di prova a parte) |
| guide e immagini | `GUIDA_POST_PRODUZIONE.pdf`, `ANTEPRIMA_POST_PRODUZIONE.html`, `docs/img/post_produzione_*.png` |

**Lavorata, da rifare.** Ogni lavorata ricorda l'italiano da cui è partita (md5, crc32,
byte). Se l'italiano consegnato oggi è un altro, perché il doppiatore ha riregistrato, la
battuta torna *da rifare*. Lo stato lo calcola lo strumento del socio, che è l'unico a
scrivere il foglio.

## 2. Prove

- `node tools/prova_ponte_post.js tools/ponte/Ponte.gs`: 99 controlli, con un Drive finto.
- Sul banco, fuori da git, in `prove-ponte/interfaccia/post/`:
  - `prova_post.py`: 35 controlli;
  - `prova_postazione.py [--gioco]`: 12 controlli;
  - `prova_avanzamento.py`: 10 controlli.
- Le pagine viste nel browser, in chiaro e in scuro, dai launch di `ERITA/.claude/launch.json`:

  | launch | porta | cosa apre |
  |---|---|---|
  | `post-prova` | 8776 | lo strumento della post produzione |
  | `socio-post-prova` | 8775 | lo strumento del socio |
  | `ponte-finto-giro` | 18897 | il ponte finto |
  | `copione-post-prova` | 18899 | il copione di un doppiatore |

  La 8797 è occupata da un altro programma.
- `ponte.py prova-sicurezza` ha circa 30 casi nuovi. Dopo la pubblicazione di `Ponte.gs`,
  sul ponte vero è passata tutta.

## 3. La pubblicazione (30 novembre sera)

In quest'ordine, lo stesso da seguire per un cambio futuro:
1. `Ponte.gs` incollato e pubblicato dall'utente, poi `impostaAvanzamento()` e
   `prova-sicurezza Gostoc`;
2. `controlla_allineamento --drive`;
3. `lavora pubblica --socio` (5 file del programma);
4. `lavora pubblica`, cioè il `server.py` nei 76 pacchetti;
5. `lavora post --codice`;
6. di nuovo `controlla_allineamento --drive`: tutto in linea.

**Una correzione dopo la pubblicazione.** Lo zip non contiene cartelle vuote, quindi chi lo
estraeva non avrebbe trovato `LAVORATI`. Ora `postpro.py` crea `DA_LAVORARE` e `LAVORATI`
all'avvio. Corretto, ripubblicato (solo `postpro.py`) e di nuovo in linea. Lo zip non va
rifatto: lo strumento si aggiorna da solo al primo avvio.

Il codice della post produzione è nel foglio dei codici della postazione, fuori da git. Lo
zip lo manda l'utente solo a quella persona.

## 4. Cosa resta

1. Gli avvisi alla post produzione, al socio e ai doppiatori. L'utente ha detto "non ora".
2. La prima volta col socio vero: guardare che "Controlla le consegne" prenda gli elenchi
   post e che il foglio riempia le colonne post.
3. Fase 7, la prova nel gioco quando arrivano le lavorate: `lavora post`, poi `lavora
   prova-post --pacchetto`. Quest'ultimo usa `tools/build_test_release.py` del repo ERITA,
   che è lavoro dell'utente non committato. Cita anche `verifica --patch-data`, che fa parte
   del suo lavoro sul volume, anche quello non committato.
