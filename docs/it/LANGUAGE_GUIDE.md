# Guida al linguaggio

Il livello delle istruzioni è un piccolo linguaggio dichiarativo incorporato accanto al tuo Python. La definizione formale si trova in [SPECIFICATION.md](../../SPECIFICATION.md); questa guida spiega come usarlo.

## Sintassi

```python
#: phantom:0.1.0 category.name(arg1, arg2)
```

- una istruzione per riga, l'intera riga (è consentita l'indentazione iniziale);
- `phantom:0.1.0` è la versione della specifica (obbligatoria);
- gli argomenti sono letterali **stringa** (`"testo"`) o **intero** (`42`, `-1`) separati da virgole — niente espressioni, nomi o annidamenti;
- le stringhe supportano `\"`, `\\`, `\n`, `\t`, `\r`.

Un commento che contiene soltanto la parola `phantom` è un semplice commento.

Gli encoder e il generatore scrivono i caratteri di nuova riga, ritorno a capo e tabulazione negli argomenti stringa come `\n`, `\r` e `\t`, così ogni istruzione resta su una sola riga logica. Le sequenze di barre rovesciate letterali (per esempio i due caratteri `\n`) restano letterali dopo un ciclo di andata e ritorno. Altri separatori di riga, come U+0085, U+2028 e U+2029, non sono coperti da questi escape e presentano ancora limiti noti nel round trip ([#51](https://github.com/hayagrivai-labs/phantom/issues/51)).

## Istruzioni

| Istruzione | Cosa fa | Note |
| :--- | :--- | :--- |
| `event.declare(name)` | Dichiara un evento | Una nuova dichiarazione emette un avviso |
| `event.on(event, handler)` | Registra `"module.function"` per un evento dichiarato | Vengono generati solo i tre eventi del ciclo di vita |
| `diagnostic.note(message)` | Registra una diagnostica `INFO` con la posizione di questa riga | Stampata dopo l'output dell'host |
| `diagnostic.warn(message)` | Registra una diagnostica `WARNING` con la posizione di questa riga | Stampata dopo l'output dell'host |
| `counter.create(name, limit)` | Contatore a 0, limitato da `limit > 0` | Un nome duplicato è un errore |
| `counter.increment(name)` | Aggiunge 1 | Richiede un `counter.create` precedente; oltre il limite registra una diagnostica di errore e resta al limite |
| `counter.decrement(name)` | Sottrae 1 | Richiede un `counter.create` precedente; limitato inferiormente a 0 (registra una diagnostica di avviso) |
| `counter.reset(name)` | Riporta il contatore a 0, mantenendo il suo limite | Richiede un `counter.create` precedente |
| `meta.author(name)` | Registra l'autore | Solo metadati |
| `meta.version(version)` | Registra un'etichetta di versione | Solo metadati |
| `meta.license(name)` | Registra un'etichetta di licenza | Solo metadati |
| `meta.tags(tags)` | Registra le parole chiave come stringa separata da virgole | Solo metadati |
| `meta.description(text)` | Registra una breve descrizione dello scopo del livello | Solo metadati |

### Eventi

```python
#: phantom:0.1.0 event.on("phantom.pre_execute", "hooks.before")
#: phantom:0.1.0 event.on("phantom.post_execute", "hooks.after")
#: phantom:0.1.0 event.on("phantom.shutdown", "hooks.cleanup")
```

`hooks.py` (accanto al file host):

```python
def before(host_file, args): ...
def after(host_file, result): print(result.exit_code)
def cleanup(): ...
```

I gestori ricevono solo gli argomenti con nome che dichiarano (oppure tutti, se accettano `**kwargs`). Vengono eseguiti nell'ordine di registrazione; un gestore che fallisce viene segnalato e il successivo viene comunque eseguito. `event.declare` crea eventi personalizzati ai quali puoi collegare gestori, ma la v0.1.0 non offre modo di attivarli dal tuo programma. Importare un modulo gestore lo esegue: usa solo moduli fidati.

### Contatori

```python
#: phantom:0.1.0 counter.create("api_calls", 3)
#: phantom:0.1.0 counter.increment("api_calls")
#: phantom:0.1.0 counter.reset("api_calls")
```

### Quando vengono eseguite le istruzioni?

Tutte insieme, nell'ordine del sorgente, **prima che l'host inizi**. La posizione di un'istruzione nel file conta solo per l'ordine tra le istruzioni (per esempio `counter.create` deve venire prima di `counter.increment` e `counter.reset`) e per la posizione mostrata nelle diagnostiche. Un incremento scritto dentro un ciclo dell'host viene applicato una sola volta, non una volta per iterazione. Phantom non osserva il flusso di controllo dell'host.

## Tipi di argomento

| Tipo | Sintassi | Note |
| :--- | :--- | :--- |
| stringa | `"…"` | solo doppi apici |
| intero | `-?[0-9]+` | decimale |
| identificatore | — | *riservato*, non accettato nella v0.1.0 |

## Schemi adatti al modello

**Provenienza e note per revisori e strumenti**

```python
#: phantom:0.1.0 meta.author("Refactor bot v3")
#: phantom:0.1.0 meta.version("2.1.0")
#: phantom:0.1.0 diagnostic.note("Replaced O(n^2) scan; behavior unchanged")
```

**Report sul ciclo di vita senza toccare il programma**

```python
#: phantom:0.1.0 event.on("phantom.post_execute", "audit.record_run")
```

**Un budget dichiarato che gli strumenti possono leggere**

```python
#: phantom:0.1.0 counter.create("migrations", 10)
```

## Errori

`phantom check FILE` stampa ciascun problema con file, riga, colonna e un estratto del sorgente. Per esempio (output reale):

```text
error: Counter limit must be > 0, got 0
  --> docs/examples/invalid.py:5:1
   5 | #: phantom:0.1.0 counter.create("retries", 0)
     | ^
```

Se un file non si carica e non ci sono diagnostiche sulle istruzioni, il comando stampa l'errore di caricamento e omette il riepilogo delle diagnostiche.

Per un output leggibile dalle macchine, `phantom check --json FILE` stampa su stdout un array JSON con un oggetto per file, senza altro testo sullo stdout:

```json
[
  {
    "file": "program.py",
    "valid": true,
    "instruction_count": 5,
    "errors": [],
    "warnings": []
  }
]
```

Ogni voce in `errors` e `warnings` contiene `message`, `line`, `column` (1-based, come nell'output leggibile) e `severity`. I codici di uscita non cambiano: 2 se un file ha un errore, 1 se un file non può essere letto o analizzato (la voce ha allora `"valid": false` e una voce di errore che descrive il problema), altrimenti 0. Quando sono presenti sia `--json` sia `--format sarif`, ha la precedenza `--json`.

Per l'elenco completo vedi [TROUBLESHOOTING.md](../TROUBLESHOOTING.md).

## Limitazioni

1. Le istruzioni non possono leggere né modificare variabili, firme o flusso di controllo dell'host.
2. Gli argomenti sono letterali; le espressioni vengono rifiutate.
3. Le istruzioni non possono essere annidate.
4. Non esistono trigger per singola riga e il codice host non può attivare eventi personalizzati.
5. Sono supportati solo host Python.
