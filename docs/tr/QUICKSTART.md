# Hızlı Başlangıç

🌐 **Diller:** [English](../QUICKSTART.md) · [हिन्दी](../hi/QUICKSTART.md) · [Deutsch](../de/QUICKSTART.md) · [Español](../es/QUICKSTART.md) · [Português (Brasil)](../pt-BR/QUICKSTART.md) · [Français](../fr/QUICKSTART.md) · [简体中文](../zh-CN/QUICKSTART.md) · [日本語](../ja/QUICKSTART.md) · [Bahasa Indonesia](../id/QUICKSTART.md) · [Tiếng Việt](../vi/QUICKSTART.md) · Türkçe

Aşağıdaki tüm komutlar ve çıktılar, depodaki örnek dosyaların çalıştırılmasıyla üretilmiştir. Yollar depo kök dizinine görelidir.

## 1. Kurulum

```bash
python --version            # 3.10 or newer
pip install -e ".[dev]"
phantom --version
```

```text
phantom 0.1.1
```

(`phantom` betiği `PATH` içinde değilse `python -m phantom …` eşdeğerdir.)

## 2. Bir dosyayı inceleyin

[docs/examples/comments.py](../examples/comments.py), yorum satırlarında Phantom yönergeleri içeren sıradan bir Python dosyasıdır:

```python
#: phantom:0.1.0 meta.author("Ada Lovelace")
#: phantom:0.1.0 meta.version("1.0.0")
#: phantom:0.1.0 counter.create("greetings", 100)
#: phantom:0.1.0 counter.increment("greetings")
#: phantom:0.1.0 diagnostic.note("Greeting counter initialised")
```

Phantom içe aktarması (import), dekoratör veya sarmalayıcı (wrapper) içermez.

## 3. Standart Python yönergeleri yok sayar

```bash
python docs/examples/comments.py
```

```text
Hello, World!
```

## 4. Hiçbir şey çalıştırmadan doğrulayın

```bash
phantom check docs/examples/comments.py
```

```text
0 error(s), 0 warning(s)
```

Hatalı bir dosya ([docs/examples/invalid.py](../examples/invalid.py)), satır sırasına göre konum ve işaretçiyle reddedilir ve 2 çıkış koduyla sonlanır:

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

(Özet satırı en sonda yazdırılır; hatalar stderr'e gönderilir.) Bilinmeyen yönergeler hiçbir zaman çalıştırılmaz.

## 5. İnceleme (Inspect)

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

Makine tarafından okunabilir çıktı için `--json`, şüpheli görünmez karakterleri işaretlemek için `--strict` kullanın. İnceleme işlemi dosyayı hiçbir zaman çalıştırmaz.

## 6. Phantom ile çalıştırma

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

`phantom run` dosyayı doğruladı, yönerge katmanını uyguladı, ana (host) programı bir alt süreç olarak çalıştırdı ve ardından ana programın çıktısıyla birlikte tanılama bilgilerini yazdırdı. Çıkış kodu, ana programın çıkış kodudur. Tam yaşam döngüsü ve yönergelerin neleri yapıp neleri yapmadığı hakkında bilgi için [RUNTIME.md](../RUNTIME.md) dosyasına bakın.

## 7. Kancalar (Hooks)

[docs/examples/events.py](../examples/events.py), yerleşik yaşam döngüsü olayları için sıradan fonksiyonlar kaydeder:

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

## 8. Diğer kodlamalar

[whitespace.py](../examples/whitespace.py), [unicode.py](../examples/unicode.py) ve [hybrid.py](../examples/hybrid.py) yönergelerini görünmez biçimde taşır. Hem standart Python hem de Phantom altında çalışırlar:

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

Bunları gerçek projelerde kullanmadan önce [ENCODINGS.md](../ENCODINGS.md) belgesini okuyun.

## 9. Oluşturma (isteğe bağlı, uzak)

```bash
phantom generate docs/examples/hello.py --intent "note the program start" \
    --allow-remote --dry-run
```

Bu komut dosyayı yapılandırılmış sağlayıcıya gönderir (`pip install "phantom-lang[llm]"` ve `GEMINI_API_KEY` gerektirir). Bkz. [GENERATOR.md](../GENERATOR.md).

## 10. İzinleri kısıtlama
`--deny` kullanarak çalışma zamanı yeteneklerini (capabilities) kısıtlayabilir veya `--handlers-from` ile izin verilen işleyici (handler) dizinlerini sınırlandırabilirsiniz.

### Yetenekleri engelleme
`cap.counters` gibi belirli yetenekleri engellemek için `--deny` kullanın:

```bash
phantom inspect docs/examples/policy.py --deny cap.counters
```

Çıktı:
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

Engellenmiş yeteneklere sahip bir dosyayı çalıştırmayı denemek, ana program başlamadan yürütmeyi durdurur (çıkış kodu 2):

```bash
phantom run docs/examples/policy.py --deny cap.counters
```

Çıktı:
```text
=== Phantom Runtime v0.1.1 ===
[ERROR] docs/examples/policy.py:10:0 [comment]: Instruction 'counter.create' requires cap.counters, which the capability policy denies
[ERROR] docs/examples/policy.py:11:0 [comment]: Instruction 'counter.increment' requires cap.counters, which the capability policy denies
Validation failed: 2 error(s), 0 warning(s)
```

### Olay işleyicilerini kısıtlama
İşleyici modüllerinin hangi dizinden içe aktarılabileceğini sınırlandırmak için `--handlers-from` kullanın:

```bash
phantom run docs/examples/policy.py --handlers-from docs/examples
```

Çıktı:
```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (3 instruction(s), 0 warning(s))
[hook] starting docs/examples/policy.py
Running host program under policy rules.
```

İşleyici modülü belirtilen dizinin dışındaysa çalışma zamanı içe aktarmayı reddeder:

```bash
phantom run docs/examples/policy.py --handlers-from /tmp/elsewhere
```

Çıktı:
```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (3 instruction(s), 0 warning(s))
Running host program under policy rules.

--- Phantom Diagnostics ---
[ERROR] Failed to resolve handler 'hooks.on_start' for event 'phantom.pre_execute': handler 'hooks.on_start' is not allowed by the handler policy (module at docs\examples\hooks.py); it was not imported
```

## Sonraki adımlar

[LANGUAGE_GUIDE.md](../LANGUAGE_GUIDE.md) · [ENCODINGS.md](../ENCODINGS.md) · [RUNTIME.md](../RUNTIME.md) · [GENERATOR.md](../GENERATOR.md)
