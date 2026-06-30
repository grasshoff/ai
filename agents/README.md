# Agents

Agenten arbeiten auf dem Quellordner `folderdiktat/` und werten die Ideensammlung aus.

## Schema (YAML)

```yaml
name: agent_name
description: Kurzbeschreibung
source: folderdiktat
scope: all              # all | topic:<slug>
system_prompt: |
  Systemnachricht für das LLM
template_chain:
  - agent_template_name  # Jinja-Template in templates/
model: groq-llama3
output: markdown
```

## Verfügbare Agenten

| Datei | Aufgabe |
|-------|---------|
| `summarize.yaml` | Themenweise Zusammenfassung |
| `evaluate.yaml` | Bewertung und Strukturierung |
| `extract_actions.yaml` | To-dos und offene Fragen |

## Programmaufruf

```python
from agents.runner import AgentRunner

runner = AgentRunner()
result = runner.run_agent("summarize")
```

Optional mit Themenfilter:

```python
result = runner.run_agent("evaluate", topic_slug="mein-thema")
```
