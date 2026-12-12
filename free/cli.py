import getpass
import os
import sys

from free import agent
from free import config as cfg
from free import providers as pv
from free.banner import render

C_RESET = "\033[0m"
C_DIM = "\033[2m"
C_BOLD = "\033[1m"
C_CYAN = "\033[1;36m"
C_GREEN = "\033[1;32m"
C_YELLOW = "\033[1;33m"
C_RED = "\033[1;31m"

HELP_TEXT = f"""{C_BOLD}Komutlar:{C_RESET}
  /help          Bu yardim metni
  /keys          Kayitli API anahtarlarini (maskeli) goster
  /key <id>      Saglayici anahtarini degistir (orn: /key groq)
  /provider      Saglayici degistir ve modelleri yeniden cek
  /models        Guncel model listesini API'den yeniden cek
  /model <ad>    Modeli dogrudan sec (orn: /model llama-3.3-70b-versatile)
  /new           Sohbeti sifirla
  /exit          Cikis (veya Ctrl+D)
"""


def c(color, text):
    return f"{color}{text}{C_RESET}"


def ensure_keys(config):
    existing = [pid for pid in pv.PROVIDER_ORDER if cfg.get_key(config, pid)]
    if existing:
        print(c(C_DIM, "Kayitli anahtarlar bulundu: " + ", ".join(existing)))
        answer = input("Mevcut anahtarlarla devam? [E/h]: ").strip().lower()
        if answer in ("", "e", "evet", "y"):
            return
    print(c(C_BOLD, "\nAPI anahtari kurulumu - en az 1 saglayici icin anahtar gir (bos gecersen atlanir):"))
    for pid in pv.PROVIDER_ORDER:
        info = pv.PROVIDERS[pid]
        current = cfg.get_key(config, pid)
        note = c(C_DIM, f" [kayitli: {cfg.mask_key(current)}]") if current else ""
        try:
            key = getpass.getpass(f"  {info['label']} anahtari{note}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if key:
            cfg.set_key(config, pid, key)
            print(c(C_GREEN, f"  {info['label']} anahtari kaydedildi."))
    if not any(cfg.get_key(config, p) for p in pv.PROVIDER_ORDER):
        print(c(C_RED, "\nHic anahtar girilmedi. Cikiliyor."))
        sys.exit(1)
    print()


def choose_provider(config):
    while True:
        print(c(C_BOLD, "Saglayici sec (modeller API'den canli cekilecek):"))
        with_key = [pid for pid in pv.PROVIDER_ORDER if cfg.get_key(config, pid)]
        for i, pid in enumerate(with_key, 1):
            print(f"  {i}. {pv.PROVIDERS[pid]['label']} {c(C_DIM, '(' + pid + ')')}")
        try:
            raw = input(f"Secim [1-{len(with_key)}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(0)
        if raw.isdigit() and 1 <= int(raw) <= len(with_key):
            return with_key[int(raw) - 1]
        print(c(C_RED, "Gecersiz secim.\n"))


def fetch_models(provider):
    print(c(C_DIM, f"{provider.label}: guncel modeller API'den cekiliyor..."))
    models = provider.list_models()
    print(c(C_GREEN, f"{len(models)} model bulundu."))
    return models


def choose_model(provider, models):
    while True:
        for i, mid in enumerate(models[:120], 1):
            print(f"  {i:3d}. {mid}")
        if len(models) > 120:
            print(c(C_DIM, f"  ... toplam {len(models)} model (aramak icin model adi yaz)"))
        try:
            raw = input(f"Model sec [1-{min(len(models), 120)}] veya model adi yaz: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(0)
        if raw.isdigit() and 1 <= int(raw) <= len(models):
            return models[int(raw) - 1]
        if raw in models:
            return raw
        matches = [m for m in models if raw and raw.lower() in m.lower()]
        if matches:
            if len(matches) == 1:
                return matches[0]
            for i, m in enumerate(matches[:20], 1):
                print(f"  {i:3d}. {m}")
            pick = input("Numara sec: ").strip()
            if pick.isdigit() and 1 <= int(pick) <= len(matches):
                return matches[int(pick) - 1]
        print(c(C_RED, "Model bulunamadi, tekrar dene.\n"))


def print_event(kind, name, payload):
    if kind == "tool_start":
        detail = ""
        if name == "run_terminal":
            detail = str(payload.get("command", ""))[:120]
        elif name in ("write_file", "read_file", "list_dir"):
            detail = str(payload.get("path", ""))[:120]
        elif name == "web_fetch":
            detail = str(payload.get("url", ""))[:120]
        elif name == "web_search":
            detail = str(payload.get("query", ""))[:120]
        print(c(C_YELLOW, f"  [arac] {name} {detail}"))
    elif kind == "tool_end":
        text = str(payload).strip().splitlines()
        first = text[0] if text else ""
        print(c(C_DIM, f"  [sonuc] {first[:120]}"))


def handle_command(cmd, arg, state, config):
    provider = state["provider"]
    models = state["models"]
    model = state["model"]
    if cmd in ("/exit", "/quit", "/q"):
        print(c(C_DIM, "Gorusuruz!"))
        state["done"] = True
    elif cmd == "/help":
        print(HELP_TEXT)
    elif cmd == "/keys":
        for pid in pv.PROVIDER_ORDER:
            print(f"  {pid:11s} {cfg.mask_key(cfg.get_key(config, pid))}")
    elif cmd == "/key":
        if not arg:
            print(c(C_RED, "Kullanim: /key <saglayici-id>  (ids: " + ", ".join(pv.PROVIDER_ORDER) + ")"))
        elif arg not in pv.PROVIDERS:
            print(c(C_RED, f"Bilinmeyen saglayici: {arg}"))
        else:
            key = getpass.getpass(f"  {pv.PROVIDERS[arg]['label']} anahtari: ").strip()
            if key:
                cfg.set_key(config, arg, key)
                print(c(C_GREEN, "Kaydedildi."))
            else:
                print(c(C_DIM, "Bos girildi, degisiklik yapilmadi."))
    elif cmd == "/provider":
        state["provider"] = None
        state["model"] = None
        print()
    elif cmd == "/models":
        if provider is None:
            print(c(C_RED, "Once /provider ile saglayici sec."))
        else:
            try:
                state["models"] = fetch_models(provider)
                if model not in state["models"]:
                    state["model"] = choose_model(provider, state["models"])
                    print(c(C_GREEN, f"Model: {state['model']}"))
            except pv.ProviderError as e:
                print(c(C_RED, f"Hata: {e}"))
    elif cmd == "/model":
        if provider is None:
            print(c(C_RED, "Once /provider ile saglayici sec."))
        elif not arg:
            state["model"] = choose_model(provider, models)
            print(c(C_GREEN, f"Model: {state['model']}"))
        elif arg in models:
            state["model"] = arg
            print(c(C_GREEN, f"Model: {arg}"))
        else:
            matches = [m for m in models if arg.lower() in m.lower()]
            if matches:
                print(c(C_DIM, "Eslesen modeller: " + ", ".join(matches[:10])))
                state["model"] = choose_model(provider, matches)
            else:
                print(c(C_YELLOW, f"{arg} API listesinde yok, yine de denenecek."))
                state["model"] = arg
            print(c(C_GREEN, f"Model: {state['model']}"))
    elif cmd == "/new":
        state["messages"] = []
        print(c(C_GREEN, "Sohbet sifirlandi."))
    else:
        print(c(C_RED, f"Bilinmeyen komut: {cmd} - /help"))


def setup_provider(config):
    pid = choose_provider(config)
    provider = pv.build_provider(pid)
    provider.bind_key(cfg.get_key(config, pid))
    while True:
        try:
            models = fetch_models(provider)
        except pv.ProviderError as e:
            print(c(C_RED, f"Hata: {e}"))
            print(c(C_DIM, f"Anahtar almak icin: {pv.PROVIDERS[pid]['key_url']}"))
            answer = input("Anahtari yeniden girmek ister misin? [E/h]: ").strip().lower()
            if answer not in ("", "e", "evet", "y"):
                return None
            key = getpass.getpass(f"  {pv.PROVIDERS[pid]['label']} anahtari: ").strip()
            if not key:
                return None
            cfg.set_key(config, pid, key)
            provider.bind_key(key)
            continue
        model = choose_model(provider, models)
        return {"provider": provider, "models": models, "model": model}


def main():
    render()
    config = cfg.load_config()
    ensure_keys(config)
    state = {"provider": None, "models": [], "model": None, "messages": [], "done": False}
    workdir = os.getcwd()

    while not state.get("done"):
        if state["provider"] is None:
            setup = setup_provider(config)
            if setup is None:
                print(c(C_RED, "Saglayici secilemedi. Cikiliyor."))
                return
            state.update(setup)
            state["messages"] = []
            print(c(C_GREEN, f"\nHazir: {state['provider'].label} / {state['model']} - calisma klasoru: {workdir}"))
            print(HELP_TEXT)

        try:
            line = input(c(C_CYAN, "free!!! > ")).strip()
        except (EOFError, KeyboardInterrupt):
            print("\n" + c(C_DIM, "Gorusuruz!"))
            break
        if not line:
            continue

        if line.startswith("/"):
            parts = line.split(maxsplit=1)
            handle_command(parts[0].lower(), parts[1].strip() if len(parts) > 1 else "", state, config)
            continue

        try:
            answer, messages = agent.run_agent(
                state["provider"], state["model"], state["messages"], workdir, print_event
            )
            state["messages"] = messages
            print()
            print(answer)
            print()
        except pv.ProviderError as e:
            print(c(C_RED, f"Hata: {e}"))
        except KeyboardInterrupt:
            print(c(C_YELLOW, "\n(iptal edildi)"))


if __name__ == "__main__":
    main()
