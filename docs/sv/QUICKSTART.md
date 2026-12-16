# Snabbstart

🌐 **Språk:** [English](../QUICKSTART.md) · [हिन्दी](../hi/QUICKSTART.md) · [Deutsch](../de/QUICKSTART.md) · [Español](../es/QUICKSTART.md) · [Português (Brasil)](../pt-BR/QUICKSTART.md) · [Français](../fr/QUICKSTART.md) · [简体中文](../zh-CN/QUICKSTART.md) · [日本語](../ja/QUICKSTART.md) · [Bahasa Indonesia](../id/QUICKSTART.md) · [Tiếng Việt](../vi/QUICKSTART.md) · Svenska

Varje kommando och varje utdata nedan har tagits fram genom att köra exempelfilerna i förrådet. Sökvägar är relativa till förrådets rot.

## 1. Installera

```bash
python --version            # 3.10 or newer
pip install -e ".[dev]"
phantom --version
```

```text
phantom 0.1.1
```

(`python -m phantom …` är likvärdigt om skriptet `phantom` inte finns på din `PATH`.)

## 2. Titta på en fil

[docs/examples/comments.py](../examples/comments.py) är vanlig Python följd av Phantom-instruktioner i kommentarer:

```python
#: phantom:0.1.0 meta.author("Ada Lovelace")
#: phantom:0.1.0 meta.version("1.0.0")
#: phantom:0.1.0 counter.create("greetings", 100)
#: phantom:0.1.0 counter.increment("greetings")
#: phantom:0.1.0 diagnostic.note("Greeting counter initialised")
```

Filen har ingen Phantom-import, ingen dekoratör och inget omslag.

## 3. Vanlig Python ignorerar instruktionerna

```bash
python docs/examples/comments.py
```

```text
Hello, World!
```

## 4. Validera utan att köra något

```bash
phantom check docs/examples/comments.py
```

```text
0 error(s), 0 warning(s)
```

En trasig fil ([docs/examples/invalid.py](../examples/invalid.py)) avvisas med plats och en caret, i radordning, och slutstatus 2:

```bash
phantom check docs/examples/invalid.py
```

```text
error: Counter limit must be > 0, got 0
  --> docs/examples/invalid.py:5:1
   5 | #: phantom:0.1.0 counter.create("retries", 0)
     | ^
error: Handler registered for undeclared event 'never.declared'
  --> docs/examples/invalid.py:6:1
   6 | #: phantom:0.1.0 event.on("never.declared", "handlers.go")
     | ^
error: Unknown instruction identifier: 'system.exec'
  --> docs/examples/invalid.py:7:1
   7 | #: phantom:0.1.0 system.exec("calc")
     | ^
3 error(s), 0 warning(s)
```

(Sammanfattningsraden skrivs ut sist; fel skrivs till stderr.) Okända instruktioner exekveras aldrig.

## 5. Inspektera

```bash
phantom inspect docs/examples/comments.py
```

```text
File: docs/examples/comments.py
Spec Version: 0.1.0
Total Instructions: 5

Instructions:
  [1] meta.author
      Arguments:    string='Ada Lovelace'
      Source:       docs/examples/comments.py:14:0
      Encoding:     comment
      Capabilities: cap.metadata
      Kind:         metadata-only
  ...
```

Använd `--json` för maskinläsbar utdata och `--strict` för att flagga misstänkta osynliga tecken. Inspektion kör aldrig filen.

## 6. Kör med Phantom

```bash
phantom run docs/examples/comments.py
```

```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (5 instruction(s), 0 warning(s))
Hello, World!

--- Phantom Diagnostics ---
[INFO] [docs/examples/comments.py:18:0 [comment]] Greeting counter initialised
```

`phantom run` validerade filen, tillämpade instruktionslagret, körde värdprogrammet som en underprocess och skrev sedan ut värdens utdata följt av diagnostiken. Dess slutstatus är värdens. Se [RUNTIME.md](../RUNTIME.md) för hela livscykeln och för vad instruktionerna gör och inte gör.

## 7. Hookar

[docs/examples/events.py](../examples/events.py) registrerar vanliga funktioner för de inbyggda livscykelhändelserna:

```bash
phantom run docs/examples/events.py
```

```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (2 instruction(s), 0 warning(s))
[hook] about to run events.py
[hook] finished with exit code 0
Doing the work.
```

## 8. Andra kodningar

[whitespace.py](../examples/whitespace.py), [unicode.py](../examples/unicode.py) och [hybrid.py](../examples/hybrid.py) bär sina instruktioner i osynlig form. De körs under vanlig Python och under Phantom:

```bash
phantom run docs/examples/whitespace.py
```

```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (1 instruction(s), 0 warning(s))
Executing core Python logic!

--- Phantom Diagnostics ---
[INFO] [docs/examples/whitespace.py:11:0 [whitespace]] hidden in whitespace
```

Läs [ENCODINGS.md](../ENCODINGS.md) innan du använder dem för riktigt arbete.

## 9. Generera (valfritt, fjärr)

```bash
phantom generate docs/examples/hello.py --intent "note the program start" \
    --allow-remote --dry-run
```

Detta skickar filen till den konfigurerade leverantören (kräver `pip install "phantom-lang[llm]"` och `GEMINI_API_KEY`). Se [GENERATOR.md](../GENERATOR.md).

## 10. Begränsa åtkomsten

Du kan begränsa körtidsfunktioner med `--deny` eller begränsa vilka kataloger handlers får läsas från med `--handlers-from`.

### Blockera funktioner

Använd `--deny` för att blockera specifika funktioner, till exempel `cap.counters`:

```bash
phantom inspect docs/examples/policy.py --deny cap.counters
```

Utdata:
```text
File: docs/examples/policy.py
Spec Version: 0.1.0
Total Instructions: 3

Instructions:
  [1] counter.create
      Arguments:    string='cap.counters', integer=10
      Source:       docs/examples/policy.py:10:0
      Encoding:     comment
      Capabilities: cap.counters
      Kind:         executable
      Policy:       BLOCKED (denied: cap.counters)
  [2] counter.increment
      Arguments:    string='cap.counters'
      Source:       docs/examples/policy.py:11:0
      Encoding:     comment
      Capabilities: cap.counters
      Kind:         executable
      Policy:       BLOCKED (denied: cap.counters)
  [3] event.on
      Arguments:    string='phantom.pre_execute', string='hooks.on_start'
      Source:       docs/examples/policy.py:12:0
      Encoding:     comment
      Capabilities: cap.events
      Kind:         executable
```

Om du försöker köra filen med nekade funktioner stoppas exekveringen innan värdprogrammet startar (slutstatus 2):

```bash
phantom run docs/examples/policy.py --deny cap.counters
```

Utdata:
```text
=== Phantom Runtime v0.1.1 ===
[ERROR] docs/examples/policy.py:10:0 [comment]: Instruction 'counter.create' requires cap.counters, which the capability policy denies
[ERROR] docs/examples/policy.py:11:0 [comment]: Instruction 'counter.increment' requires cap.counters, which the capability policy denies
Validation failed: 2 error(s), 0 warning(s)
```

### Begränsa händelsehanterare

Använd `--handlers-from` för att begränsa varifrån handlermoduler får importeras:

```bash
phantom run docs/examples/policy.py --handlers-from docs/examples
```

Utdata:
```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (3 instruction(s), 0 warning(s))
[hook] starting docs/examples/policy.py
Running host program under policy rules.
```

Om handlermodulen ligger utanför den angivna katalogen avvisar körtiden importen:

```bash
phantom run docs/examples/policy.py --handlers-from /tmp/elsewhere
```

Utdata:
```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (3 instruction(s), 0 warning(s))
Running host program under policy rules.

--- Phantom Diagnostics ---
[ERROR] Failed to resolve handler 'hooks.on_start' for event 'phantom.pre_execute': handler 'hooks.on_start' is not allowed by the handler policy (module at docs\examples\hooks.py); it was not imported
```

## Nästa

[LANGUAGE_GUIDE.md](../LANGUAGE_GUIDE.md) · [ENCODINGS.md](../ENCODINGS.md) · [RUNTIME.md](../RUNTIME.md) · [GENERATOR.md](../GENERATOR.md)
