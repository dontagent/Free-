import json

from free import tools

SYSTEM_PROMPT = (
    "Sen 'Free!!!' adli, kullanici terminally calisan bir kodlama asistanisin. "
    "Gorevlerini tamamlamak icin su araclarin var:\n"
    "- run_terminal: bash komutlari calistir (kod yazma, derleme, test, git, kurulum)\n"
    "- write_file / read_file / list_dir: dosya olustur, oku, listele\n"
    "- web_search / web_fetch: internette ara ve sayfa/JSON cek\n"
    "Kurallar:\n"
    "1. Kod ureteceginde dosyayi write_file ile gercekten yaz, ciktida sadece ozetle.\n"
    "2. Yaptigin degisikligi dogrulamak icin gerekirse terminalde test/derleme calistir.\n"
    "3. Emin olmadigin guncel bilgi icin web_search/web_fetch kullan.\n"
    "4. Yanitlarin kisa, net ve kullanacinin dilinde olsun.\n"
    "5. Tehlikeli komutlardan (rm -rf /, disk format vb.) kacin; calistirmadan once ne yaptigini soyle."
)

MAX_TURNS = 40


def run_agent(provider, model, messages, workdir, on_event):
    messages = list(messages)
    if not any(m.get("role") == "system" for m in messages):
        messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
    for _ in range(MAX_TURNS):
        result = provider.chat(model, messages, tools.TOOL_SPECS)
        assistant = {"role": "assistant", "content": result["text"] or ""}
        if result["tool_calls"]:
            assistant["tool_calls"] = [
                {
                    "id": call["id"],
                    "type": "function",
                    "function": {
                        "name": call["name"],
                        "arguments": json.dumps(call.get("arguments") or {}, ensure_ascii=False),
                    },
                }
                for call in result["tool_calls"]
            ]
        messages.append(assistant)
        if not result["tool_calls"]:
            return result["text"] or "(model bos yanit verdi)", messages
        for call in result["tool_calls"]:
            name = call.get("name") or "bilinmeyen"
            args = call.get("arguments") or {}
            on_event("tool_start", name, args)
            output = tools.execute_tool(name, args, workdir)
            on_event("tool_end", name, output)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "name": name,
                    "content": output,
                }
            )
    return "(tur limiti doldu, islem yarida kesildi)", messages
