# Plano de Projeto — agent-shipit

## Visão
Skill open-source (padrão Agent Skills / SKILL.md) que agentes de IA executam
antes de declarar trabalho pronto: verificação determinística com scripts
executáveis, não apenas instruções em prosa.

## Justificativa (pesquisa dez/2026)
- Estudo RELAI (17/12/2026): 18/24 combinações skill×agente produziram MENOS correções prontas para merge; skills só-texto aumentam custo em 6–138%.
- Skills de topo que incluem scripts executáveis (webapp-testing, gstack) consistentemente ajudam.
- Nenhuma skill popular cobre o momento crítico: "o agente está prestes a dizer DONE".

## Milestone v1.0.0
| # | Issue | Escopo |
|---|-------|--------|
| 1 | Core: scripts/verify.py | guardas determinísticas: arquivos sujos, segredos, TODOs bloqueantes, branch |
| 2 | Core: scripts/deps_diff.py | diff de dependências (package.json, pyproject.toml, requirements.txt) |
| 3 | Core: scripts/release.py | changelog + bump semver + release notes |
| 4 | SKILL.md + referências | instruções do agente, quando usar, formato do relatório |
| 5 | CI + testes | unittest dos scripts, GitHub Actions em 3.x e 3.12 |

## Riscos
- Falsos positivos no scan de segredos → allowlist por projeto (.shipit.toml)
- Depende de git → compatibilidade declarada no frontmatter

## Doações
USDC na rede Base: 0x882742341335E9C6e7154f63538579e7a12AdfcA
