# claude-skills-pack

Um pacote de skills para o **Claude Code**, escolhidas a dedo, que transforma o Claude num parceiro de projetos: PM, Scrum Master e desenvolvedor. Ele guarda o contexto, faz você pensar antes de codar, economiza tokens e cuida de segurança.

> 🔒 **Regra do pacote: nada é instalado sem passar pelo [SkillSpector](https://github.com/NVIDIA/skillspector)** (scanner de segurança de skills da NVIDIA).

## Como a verificação funciona

Para **cada** item, o instalador faz isto:

1. **Baixa da fonte original, no commit auditado.** Confere o hash do commit; se for outro, para.
2. **Roda o SkillSpector** contra um **baseline** guardado neste repositório (`baselines/<item>.json`). O baseline lista os achados que já foram **revisados à mão** e eram falso-positivos. Assim, qualquer achado **novo** aparece na hora.
3. **Procura Unicode invisível**, o truque clássico para esconder instruções maliciosas dentro do texto.
4. **Bloqueia** o item se houver qualquer achado novo. Com `--sim`, um item bloqueado **nunca** é instalado; no modo interativo, você precisa digitar o nome dele para forçar.
5. **Plugins** são escaneados **depois** de instalados, porque é o Claude Code que os baixa. Se aparecer algo novo, o plugin é **desinstalado na hora**.

Teste real, feito na criação do pacote: foi acrescentada uma linha com `curl … | bash` e o envio de `~/.ssh/id_rsa` dentro da skill `ffmpeg`. O gate bloqueou com 4 achados (Credential Access, External Script Fetching, Self-Modification, Skill Enumeration).

O código das skills de terceiros **não** é copiado para cá. O instalador baixa cada uma da fonte original, o que respeita a licença de cada autor e garante que você recebe exatamente o que foi auditado.

## Instalação

Requisitos: **Python 3.10+**, **git** e, para os plugins, o **Claude Code** (comando `claude`).

```bash
git clone https://github.com/Azhd/skills.git
cd skills
python instalar.py --listar          # o que você já tem e o que falta
python instalar.py                   # escolhe os grupos e instala
```

Na primeira vez, se o SkillSpector não estiver instalado, o instalador oferece instalá-lo, na versão fixada, num venv separado em `~/.claude/tools/skillspector-venv`.

Outras opções:

```bash
python instalar.py --grupos essencial,arquitetura   # só alguns grupos
python instalar.py --tudo --sim                     # tudo, sem perguntas (bloqueados ficam de fora)
python instalar.py --verificar                      # reaudita o que já está instalado
python instalar.py --destino ./teste --tudo         # ensaio numa pasta isolada (sem plugins)
```

Nada é sobrescrito: o que você já tem é mantido. Com `--atualizar`, a versão antiga é guardada como `.bak`. Depois de instalar, **abra uma sessão nova** do Claude Code.

## O que vem no pacote

### 🧭 essencial
| Skill | Para que serve |
|---|---|
| **skill-inspector** | Audita qualquer skill antes de você instalar |
| **parceiro-pm** ⭐ | PM, Scrum Master e dev: planejamento, retrospectiva, backlog e banco de ideias. Nunca agenda nada sozinho |
| **fio-do-contexto** ⭐ | Retoma de onde parou, roda os testes antes de experimentar, cria checkpoint e usa branch `exp/*` |
| **grill-me** + grilling | Te interroga, uma pergunta por vez, até fechar todas as decisões de um plano |
| **handoff** | `/handoff`: passa a conversa para uma sessão nova sem perder nada |
| **ponytail** | A menor mudança que resolve. Teste independente: cerca de 10–15% menos custo |
| **karpathy-guidelines** | Evita os vícios de IA programando |

### 🏛️ arquitetura
| Skill | Para que serve |
|---|---|
| **teach** | `/teach <assunto>`: uma escola dentro da pasta, com objetivo, aulas em HTML e registro do que você aprendeu |
| **improve-codebase-architecture** | `/improve-codebase-architecture`: relatório visual de melhorias e entrevista sobre a escolhida |
| codebase-design + domain-modeling | Base do item acima: vocabulário de módulos, GLOSSARY.md e ADRs |
| **grill-with-docs** | A entrevista do grill-me, usando a documentação do projeto |

### 🎬 video
| Skill | Para que serve |
|---|---|
| **video-editing** | Pipeline de edição de vídeo real |
| **ffmpeg** / **moviepy** | Converter, cortar, comprimir; montagem em Python |
| **remotion-*** (4) | Vídeo feito com React: criar, legendar, renderizar. **Precisa de Node.js** |

### 🎨 frontend
| Skill | Para que serve |
|---|---|
| **ui-ux-pro-max** | Base local de estilos, paletas, fontes e regras de UX |
| **react-best-practices** | Performance em React e Next.js (Vercel) |
| **web-design-guidelines** | Auditoria de UX e acessibilidade |

### 🤖 multi-ia (segunda opinião do Gemini)
| Item | Para que serve |
|---|---|
| **orquestrador-multi-ia** ⭐ | Decide quando vale consultar outra IA e como combinar as respostas |
| **consultor-gemini** (agente) | Consulta o app Gemini do Windows e devolve um resumo curto |
| **/gemini** (comando) | Pergunta ao Gemini pelo navegador do app |
| **consultar_ias.py** | Gemini e OpenAI por API. Chaves em `~/.claude/.env`, nunca no código |

⚠️ Tudo o que você manda ao Gemini ou à OpenAI vai para os servidores deles. Não envie segredos nem dados pessoais.

### 🔌 plugins
**superpowers** (brainstorming, planos, TDD, debug sistemático), **example-skills** da Anthropic (frontend-design, mcp-builder, skill-creator, webapp-testing…) e 7 da **Trail of Bits**: insecure-defaults, supply-chain-risk-auditor, differential-review, sharp-edges, c-review, rust-review, property-based-testing.

⭐ = skill própria deste pacote.

> **Estado da v1.0:** `c-review`, `rust-review` e `property-based-testing` ainda não têm baseline, então o instalador os **bloqueia**, o que é o comportamento seguro. Para instalá-los à mão: `claude plugin install <nome>@trailofbits`. Nos itens grandes (superpowers, remotion-best-practices, ui-ux-pro-max), os achados aceitos no baseline foram revisados **por amostragem**, junto com a leitura completa dos hooks e uma varredura de padrões. Não foram lidos um por um.

## As skills próprias usam `~/hub/`
`parceiro-pm` e `fio-do-contexto` usam uma pasta central `~/hub/` com `ROADMAP.md`, `SPRINT.md`, `IDEIAS.md`, `RETROS.md` e `SEGURANCA.md`. Crie a pasta, ou troque o caminho nos `SKILL.md`.

## Ficou de fora de propósito
- **TDD do Matt Pocock**: duplica o TDD do Superpowers.
- **Agent Skills** (Addy Osmani): sobrepõe-se ao Superpowers.
- **Graphify**: é instalado por projeto e escreve no CLAUDE.md do projeto.
- **gstack** e **claude-mem**: pesados.
- **modern-python** (Trail of Bits): bloqueia `pip` e `python` quando o `uv` está instalado.

## Para quem mantém o pacote
Para atualizar um item, troque o commit em `pacote.json`, **revise à mão** os achados novos do SkillSpector e regenere os baselines com `python instalar.py --gerar-baselines`. Um baseline aceita achados; nunca gere um sem ler o que ele está aceitando.

## Licença
Os arquivos deste repositório (instalador, manifesto, baselines e as skills ⭐) estão sob a licença [MIT](LICENSE). As skills de terceiros pertencem aos seus autores e seguem as licenças deles (veja [TERCEIROS.md](TERCEIROS.md)). Elas são baixadas da fonte original, não redistribuídas aqui.
