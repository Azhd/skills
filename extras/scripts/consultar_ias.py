import os, sys, json, urllib.request

def load_env():
    for path in [".env", os.path.expanduser("~/.claude/.env")]:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if "=" in line and not line.strip().startswith("#"):
                        k, v = line.strip().split("=", 1)
                        os.environ.setdefault(k, v.strip('"\''))

def ask_gemini(prompt):
    key = os.getenv("GEMINI_API_KEY")
    if not key: return "Aviso: GEMINI_API_KEY não configurada."
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    data = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.loads(res.read())["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        return f"Erro Gemini: {e}"

def ask_openai(prompt):
    key = os.getenv("OPENAI_API_KEY")
    if not key: return "Aviso: OPENAI_API_KEY não configurada."
    url = "https://api.openai.com/v1/chat/completions"
    data = json.dumps({"model": "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.loads(res.read())["choices"][0]["message"]["content"]
    except Exception as e:
        return f"Erro OpenAI: {e}"

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    if len(sys.argv) < 3:
        print("Uso: python consultar_ias.py [gemini|openai|ambos] 'sua pergunta'")
        sys.exit(1)
    alvo, pergunta = sys.argv[1].lower(), " ".join(sys.argv[2:])
    if alvo in ["gemini", "ambos"]:
        print("=== RESPOSTA GEMINI ===\n" + ask_gemini(pergunta) + "\n")
    if alvo in ["openai", "ambos"]:
        print("=== RESPOSTA CHATGPT ===\n" + ask_openai(pergunta) + "\n")
