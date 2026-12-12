# Free!!!

Terminalde calisan coklu saglayicili AI kodlama harness'i. Basliginda ASCII art ile acilir; kod yazar, terminal komutu calistirir, dosya isler ve web'e erisir.

```
  ███████╗██████╗ ███████╗███████╗██╗██╗██╗
  ██╔════╝██╔══██╗██╔════╝██╔════╝██║██║██║
  █████╗  ██████╔╝█████╗  █████╗  ██║██║██║
  ██╔══╝  ██╔══██╗██╔══╝  ██╔══╝  ╚═╝╚═╝╚═╝
  ██║     ██║  ██║██║     ███████╗██║██║██║
  ╚═╝     ╚═╝  ╚═╝╚═╝     ╚══════╝╚═╝╚═╝╚═╝
```

## Ozellikler

- **6 saglayici**: OpenAI, Anthropic (Claude), Google Gemini, DeepSeek, Groq, OpenRouter
- **Canli model listesi**: modeller her saglayicinin `/models` (veya esdeger) API'sinden o anda cekilir; sabit liste yok
- **Dogrudan API anahtari**: anahtarlar ilk acilista terminalden girilir, lokalde `~/.free_harness/config.json` dosyasinda saklanir (yetki 600)
- **Arac kullanimi (agent loop)**:
  - `run_terminal` — bash komutlari (derleme, test, git, kurulum)
  - `write_file` / `read_file` / `list_dir` — dosya islemleri
  - `web_search` — internette arama (anahtarsiz)
  - `web_fetch` — sayfa/JSON cekme

## Kurulum

### npx ile (Node.js varsa en pratik)

```bash
npx free-harness
```

veya global kurup `free` komutuyla:

```bash
npm install -g free-harness
free
```

Not: npm paket adlarinda `!` karakteri yasak oldugu icin paket adi `free-harness`; komutlar `free` ve `free-harness`. `npx free-harness` ilk calistirmada Python venv'i `~/.free_harness/venv` altina hazirlar ve bagimliliklari kurar; sonraki acilislar aninda baslar. Bagimliliklari yeniden kurmak icin `npx free-harness --refresh`.

### Python ile dogrudan

```bash
pip install -r requirements.txt
python harness.py
```

Ilk acilista her saglayici icin API anahtari sorulur (bos gecersen atlanir). Anahtar sayfalarinin adresleri asagidaki saglayici listesinde ve `/key` hata mesajlarinda yer alir.

## Kullanim

```
free!!! > merhaba.py dosyasini olustur, fibonnaci yaz ve test et
  [arac] write_file merhaba.py
  [sonuc] OK: /home/kullanici/merhaba.py yazildi (210 karakter).
  [arac] run_terminal python merhaba.py
  ...
```

Komutlar:

| Komut | Islev |
|---|---|
| `/help` | Yardim |
| `/keys` | Maskeli anahtarlari listele |
| `/key <id>` | Anahtar guncelle (orn. `/key groq`) |
| `/provider` | Saglayici degistir, modelleri yeniden cek |
| `/models` | Model listesini API'den tazele |
| `/model <ad>` | Model sec (orn. `/model deepseek-chat`) |
| `/new` | Sohbeti sifirla |
| `/exit` | Cikis |

Saglayici id'leri: `openai`, `anthropic`, `gemini`, `deepseek`, `groq`, `openrouter`.

## Guvenlik

- API anahtarlari **sadece kendi bilgisayarinda** `~/.free_harness/config.json` icinde tutulur; hicbir yere gonderilmez (sadece ilgili saglayicinin API'sine `Authorization` basligiyla gider).
- `run_terminal` araci modelin komut calistirmasini saglar; hassas klasorlerde dikkatli kullan.
- `FREE_HARNESS_HOME` ortam degiskeni ile konum degistirilebilir.

## Lisans

MIT — bkz. [LICENSE](LICENSE).
