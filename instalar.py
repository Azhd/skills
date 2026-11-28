#!/usr/bin/env python3
"""Instalador do claude-skills-pack.

Regra do pacote: NADA é instalado sem passar pelo SkillSpector.
Cada item é baixado no commit auditado, conferido, escaneado contra o baseline
revisado à mão (baselines/<id>.json) e procurado por Unicode invisível.
Qualquer achado novo bloqueia o item.

Uso:
  python instalar.py                      interativo
  python instalar.py --listar             mostra o que você já tem e o que falta
  python instalar.py --verificar          reaudita o que já está instalado
  python instalar.py --grupos essencial,video [--sim]
  python instalar.py --tudo [--sim]
  python instalar.py --destino PASTA      instala numa pasta de teste (sem plugins)
Só biblioteca padrão. Requer: Python 3.10+, git e, para plugins, o comando `claude`.
"""
from __future__ import annotations

import argparse, json, os, re, shutil, subprocess, sys, tempfile, venv
from pathlib import Path

PKG = Path(__file__).resolve().parent
MANIFESTO = json.loads((PKG / "pacote.json").read_text(encoding="utf-8"))
CLAUDE = Path.home() / ".claude"
VENV = CLAUDE / "tools" / "skillspector-venv"
OCULTOS = re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")
TEXTO = {".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".py", ".sh", ".js", ".mjs", ".ts", ".toml", ".html", ".cmd", ".ps1"}
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "COLUMNS": "200"}
_cache: dict[str, Path] = {}
_tmp = Path(tempfile.mkdtemp(prefix="skills-pack-"))


def out(msg=""):
    print(msg, flush=True)


def rodar(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, **kw)


def perguntar(msg, sim):
    if sim:
        return True
    return input(f"{msg} [s/N] ").strip().lower() in ("s", "sim", "y")


# ---------- SkillSpector ----------
def skillspector(sim=False) -> str:
    """Devolve o executável do SkillSpector na versão fixada; instala num venv se faltar."""
    alvo = MANIFESTO["skillspector"]["versao"]
    bindir = VENV / ("Scripts" if os.name == "nt" else "bin")
    for exe in (shutil.which(str(bindir / "skillspector")), shutil.which("skillspector")):
        if exe:
            v = rodar([exe, "--version"]).stdout
            if alvo in v:
                return exe
            out(f"  SkillSpector encontrado ({v.strip()}), mas o pacote exige {alvo}.")
    out(f"SkillSpector {alvo} não encontrado. Ele é obrigatório: todo item passa por ele.")
    if not perguntar(f"Instalar o SkillSpector {alvo} em {VENV}?", sim):
        sys.exit("Sem SkillSpector não há instalação. Encerrado.")
    venv.create(VENV, with_pip=True)
    py = bindir / ("python.exe" if os.name == "nt" else "python")
    r = rodar([str(py), "-m", "pip", "install", "-q", MANIFESTO["skillspector"]["fonte"]])
    if r.returncode:
        sys.exit("Falha ao instalar o SkillSpector:\n" + r.stderr[-2000:])
    return str(bindir / "skillspector")


def escanear(ss: str, pasta: Path, baseline: Path | None) -> dict:
    cmd = [ss, "scan", str(pasta), "--no-llm", "--format", "json"]
    if baseline and baseline.exists():
        cmd += ["--baseline", str(baseline)]
    r = rodar(cmd)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"erro": (r.stderr or r.stdout)[-800:]}


def unicode_oculto(pasta: Path) -> list[str]:
    achados = []
    for p in pasta.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXTO:
            for n, linha in enumerate(p.read_text("utf-8", "replace").splitlines(), 1):
                for c in set(OCULTOS.findall(linha)):
                    # U+200D dentro de emoji e BOM no início do arquivo são benignos
                    if c == "‍" and re.search("[\U0001F300-\U0001FAFF]", linha):
                        continue
                    if c == "﻿" and n == 1:
                        continue
                    achados.append(f"{p.relative_to(pasta)}:{n} U+{ord(c):04X}")
    return achados


def gate(ss: str, item: dict, pasta: Path) -> tuple[bool, list[str]]:
    """Retorna (aprovado, motivos)."""
    motivos = []
    bl = PKG / "baselines" / f"{item['id']}.json"
    if not bl.exists():
        motivos.append("sem baseline auditado no pacote")
    rel = escanear(ss, pasta, bl)
    if "erro" in rel:
        return False, [f"SkillSpector falhou: {rel['erro']}"]
    for i in rel.get("issues", []):
        loc = i.get("location") or {}
        motivos.append(f"NOVO {i['severity']} {i['id']} {i.get('pattern','')} em {loc.get('file','?')}:{loc.get('start_line','?')}")
    motivos += [f"Unicode invisível: {x}" for x in unicode_oculto(pasta)]
    return not motivos, motivos


# ---------- obtenção ----------
def baixar(repo_id: str) -> Path:
    if repo_id in _cache:
        return _cache[repo_id]
    r = MANIFESTO["repos"][repo_id]
    d = _tmp / repo_id
    for cmd in (["git", "init", "-q", str(d)],
                ["git", "-C", str(d), "fetch", "-q", "--depth", "1", r["url"], r["commit"]],
                ["git", "-C", str(d), "checkout", "-q", "FETCH_HEAD"]):
        res = rodar(cmd)
        if res.returncode:
            raise RuntimeError(f"git falhou em {r['url']}: {res.stderr.strip()[:300]}")
    head = rodar(["git", "-C", str(d), "rev-parse", "HEAD"]).stdout.strip()
    if head != r["commit"]:
        raise RuntimeError(f"commit diferente do auditado ({head[:12]} ≠ {r['commit'][:12]})")
    _cache[repo_id] = d
    return d


def origem(item: dict) -> Path:
    """Pasta (ou arquivo) já pronta para escanear, numa área temporária."""
    if "local" in item:
        src = PKG / item["local"]
    else:
        src = baixar(item["repo"]) / item["caminho"]
    if not src.exists():
        raise RuntimeError(f"caminho não existe na fonte: {src}")
    dst = _tmp / "itens" / item["id"]
    if dst.exists():
        shutil.rmtree(dst)
    if src.is_dir():
        shutil.copytree(src, dst)
    else:
        dst.mkdir(parents=True)
        shutil.copy2(src, dst / src.name)
    for sub in item.get("remover", []):
        shutil.rmtree(dst / sub, ignore_errors=True)
    return dst


def destino_de(item: dict, raiz: Path) -> Path:
    if item["tipo"] == "arquivo":
        return raiz / item["destino"]
    return raiz / "skills" / item["id"]


def instalado(item: dict, raiz: Path) -> bool:
    if item["tipo"] == "plugin":
        return item["plugin"] in plugins_instalados()
    return destino_de(item, raiz).exists()


_plug: set[str] | None = None


def plugins_instalados() -> set[str]:
    global _plug
    if _plug is None:
        f = CLAUDE / "plugins" / "installed_plugins.json"
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            _plug = set((d.get("plugins") or d).keys())
        except (OSError, ValueError):
            _plug = set()
    return _plug


def pasta_do_plugin(item: dict) -> Path | None:
    f = CLAUDE / "plugins" / "installed_plugins.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        e = (d.get("plugins") or d).get(item["plugin"])
        e = e[0] if isinstance(e, list) else e
        if e and e.get("installPath") and Path(e["installPath"]).exists():
            return Path(e["installPath"])
    except (OSError, ValueError, AttributeError):
        pass
    nome, mkt = item["plugin"].split("@")
    achados = sorted((CLAUDE / "plugins" / "cache" / mkt / nome).glob("*"))
    return achados[-1] if achados else None


# ---------- instalação ----------
def instalar_item(ss: str, item: dict, raiz: Path, sim: bool, atualizar: bool) -> str:
    if item["tipo"] == "plugin":
        return instalar_plugin(ss, item, sim)
    dst = destino_de(item, raiz)
    if dst.exists() and not atualizar:
        return "já tinha (mantido)"
    pasta = origem(item)
    ok, motivos = gate(ss, item, pasta)
    if not ok:
        out(f"  ⛔ {item['id']} BLOQUEADO pelo gate:")
        for m in motivos[:15]:
            out(f"     - {m}")
        if sim or input(f"     Para instalar mesmo assim, digite '{item['id']}': ").strip() != item["id"]:
            return "BLOQUEADO"
    if dst.exists():
        shutil.move(str(dst), str(dst) + ".bak")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if item["tipo"] == "arquivo":
        shutil.copy2(next(pasta.iterdir()), dst)
    else:
        shutil.copytree(pasta, dst)
    return "instalado" if ok else "instalado APESAR do gate"


def instalar_plugin(ss: str, item: dict, sim: bool) -> str:
    if not shutil.which("claude"):
        return "pulado (comando claude não encontrado)"
    if item["plugin"] in plugins_instalados():
        return "já tinha (mantido)"
    rodar(["claude", "plugin", "marketplace", "add", item["marketplace"]])
    r = rodar(["claude", "plugin", "install", item["plugin"]])
    if r.returncode:
        return "falhou: " + (r.stderr or r.stdout).strip()[-200:]
    global _plug
    _plug = None
    pasta = pasta_do_plugin(item)
    if not pasta:
        rodar(["claude", "plugin", "uninstall", item["plugin"]])
        return "BLOQUEADO (não achei a pasta instalada para escanear; desinstalado)"
    aviso = "" if item["versao"] in str(pasta) else f" (versão {pasta.name} ≠ auditada {item['versao']})"
    ok, motivos = gate(ss, item, pasta)
    if not ok:
        out(f"  ⛔ {item['id']}{aviso}: achados novos depois de instalar:")
        for m in motivos[:15]:
            out(f"     - {m}")
        if sim or input(f"     Manter mesmo assim? Digite '{item['id']}': ").strip() != item["id"]:
            rodar(["claude", "plugin", "uninstall", item["plugin"]])
            return "BLOQUEADO e desinstalado" + aviso
        return "mantido APESAR do gate" + aviso
    return "instalado" + aviso


def com_dependencias(ids: list[str]) -> list[dict]:
    por_id = {i["id"]: i for i in MANIFESTO["itens"]}
    ordem: list[str] = []

    def add(x):
        for dep in por_id[x].get("requer", []):
            add(dep)
        if x not in ordem:
            ordem.append(x)
    for x in ids:
        add(x)
    return [por_id[x] for x in ordem]


def listar(raiz: Path):
    out(f"{'item':32} {'grupo':12} {'status':8} para que serve")
    for i in MANIFESTO["itens"]:
        st = "✅ tem" if instalado(i, raiz) else "❌ falta"
        out(f"{i['id']:32} {i['grupo']:12} {st:8} {i['para']}")


def verificar(ss: str, raiz: Path):
    out("Reauditando o que já está instalado contra os baselines…")
    for i in MANIFESTO["itens"]:
        if not instalado(i, raiz):
            continue
        pasta = pasta_do_plugin(i) if i["tipo"] == "plugin" else destino_de(i, raiz)
        if pasta is None:
            continue
        if i["tipo"] == "arquivo":
            tmp = _tmp / "verif" / i["id"]
            tmp.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pasta, tmp / pasta.name)
            pasta = tmp
        for sub in i.get("remover", []):
            if (pasta / sub).exists():
                out(f"  ⚠️  {i['id']}: contém {sub}, que o pacote remove")
        ok, motivos = gate(ss, i, pasta)
        out(f"  {'✅' if ok else '⛔'} {i['id']}" + ("" if ok else f": {len(motivos)} achado(s) novo(s)"))
        for m in motivos[:8]:
            out(f"       - {m}")


def gerar_baselines(ss: str):
    """Mantenedor: grava baselines a partir das fontes fixadas (revise os achados antes de publicar!)."""
    (PKG / "baselines").mkdir(exist_ok=True)
    for i in MANIFESTO["itens"]:
        pasta = pasta_do_plugin(i) if i["tipo"] == "plugin" else origem(i)
        if pasta is None:
            out(f"  ? {i['id']}: plugin não instalado aqui, sem baseline")
            continue
        r = rodar([ss, "baseline", str(pasta), "--no-llm", "-o", "-",
                   "--reason", f"Revisado à mão em {MANIFESTO['auditado_em']} (ver SEGURANCA.md)"])
        d = json.loads(r.stdout)
        (PKG / "baselines" / f"{i['id']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        regras = sorted({f["rule_id"] for f in d.get("fingerprints", [])})
        out(f"  {i['id']}: {len(d.get('fingerprints', []))} achado(s) aceito(s) {regras}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--grupos")
    ap.add_argument("--tudo", action="store_true")
    ap.add_argument("--sim", action="store_true", help="não pergunta (itens bloqueados NUNCA são instalados)")
    ap.add_argument("--atualizar", action="store_true", help="substitui o que já existe (guarda .bak)")
    ap.add_argument("--destino", type=Path, help="raiz alternativa no lugar de ~/.claude (teste)")
    ap.add_argument("--gerar-baselines", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    raiz = a.destino.resolve() if a.destino else CLAUDE
    if os.name == "nt":
        sys.stdout.reconfigure(encoding="utf-8")

    if a.listar:
        return listar(raiz)
    ss = skillspector(a.sim)
    out(f"SkillSpector OK: {ss}\n")
    if a.gerar_baselines:
        return gerar_baselines(ss)
    if a.verificar:
        return verificar(ss, raiz)

    grupos = list(MANIFESTO["grupos"])
    if a.tudo:
        escolhidos = grupos
    elif a.grupos:
        escolhidos = [g.strip() for g in a.grupos.split(",")]
    else:
        listar(raiz)
        out("\nGrupos:")
        for g, desc in MANIFESTO["grupos"].items():
            out(f"  {g:12} {desc}")
        escolhidos = [g.strip() for g in input("\nQuais grupos instalar? (ex.: essencial,video ou 'tudo') ").split(",")]
        if escolhidos == ["tudo"]:
            escolhidos = grupos
    invalidos = set(escolhidos) - set(grupos)
    if invalidos:
        sys.exit(f"Grupo desconhecido: {', '.join(invalidos)}")
    itens = com_dependencias([i["id"] for i in MANIFESTO["itens"] if i["grupo"] in escolhidos])
    if a.destino:
        itens = [i for i in itens if i["tipo"] != "plugin"]
    out(f"\n{len(itens)} item(ns). Cada um passa pelo SkillSpector antes de instalar.\n")
    if not perguntar("Continuar?", a.sim):
        return
    resultado = []
    for i in itens:
        out(f"→ {i['id']}")
        try:
            st = instalar_item(ss, i, raiz, a.sim, a.atualizar)
        except Exception as e:  # um item com problema não derruba os outros
            st = f"erro: {e}"
        resultado.append((i["id"], st))
        out(f"  {st}")
    out("\n=== Resumo ===")
    for nome, st in resultado:
        out(f"  {nome:32} {st}")
    shutil.rmtree(_tmp, ignore_errors=True)
    out("\nAbra uma sessão NOVA do Claude Code para as skills carregarem.")


if __name__ == "__main__":
    main()
