---
name: fio-do-contexto
description: Mantém o fio do contexto entre sessões e protege o trabalho já feito. Use ao retomar um projeto ("onde paramos?", "continua"), antes de qualquer teste/experimento que possa quebrar algo, ao fim de cada bloco de trabalho, e quando o contexto estiver longo ou perto de compactar.
---

# Fio do contexto

Objetivo: nunca perder o que foi decidido/feito e nunca quebrar o que já funcionava — gastando o mínimo de tokens.

## 1. Retomar (início de sessão ou "onde paramos?")
1. Ler o arquivo de estado do projeto, nesta ordem: `TASK_BOARD.md` → `.claude/STATE.md` → `~/hub/SPRINT.md`. Se não existir nenhum, criar `.claude/STATE.md` (modelo abaixo).
2. `git status --short` e `git log --oneline -5`.
3. Resumir em até 5 linhas: onde estamos, o que está pela metade, próximo passo. Não reexplorar o código se o estado já responde.

## 2. Antes de testar/experimentar (protege o que já funciona)
1. **Linha de base**: rodar os testes existentes e anotar o resultado (ex.: `142 passed`).
2. **Checkpoint**: árvore suja → commit local em branch (`git switch -c exp/<nome>`) ou `git stash push -m "<nome>"`. Commit local é permitido; **push nunca sem OK explícito**.
3. Experimento sempre em branch `exp/*` ou cópia — nunca direto em `main`.
4. Depois: rodar os mesmos testes. Piorou? Desfazer **o experimento** (voltar ao checkpoint), nunca "consertar" apagando testes ou código antigo.
5. Proibido sem perguntar: `git reset --hard`, `git push --force`, `rm -rf`, sobrescrever arquivo não lido, apagar testes.

## 3. Fechar um bloco de trabalho
Atualizar o arquivo de estado (máx. ~60 linhas; o que passar disso vai para `STATE-ARCHIVE.md`):

```markdown
# Estado — <projeto>   (atualizado: AAAA-MM-DD)
## Feito (últimos)
## Em andamento
## Próximo passo (1 linha, executável)
## Decisões (e por quê)
## Armadilhas / não fazer
## Linha de base dos testes
```

## 4. Economia de tokens
- `Grep`/`Glob` antes de `Read`; ler só o trecho (offset/limit) quando já se sabe onde está.
- Busca ampla em muitos arquivos → subagente `Explore` (só a conclusão volta pro contexto).
- Não reler arquivo recém-editado; filtrar saídas longas (`| tail -20`, `-q`).
- Preferir o arquivo de estado a reexplorar o projeto.
- Respostas curtas: o que mudou, o que falta, próximo passo.
