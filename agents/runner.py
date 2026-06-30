from pathlib import Path

import yaml

from folderdiktat.store import FolderDiktatStore
from instruct import instruct
from jinja import Jinja


class AgentRunner:
    def __init__(
        self,
        agents_dir: str | Path = "./agents",
        source_dir: str | Path = "./folderdiktat",
        templates_dir: str | Path = "./templates",
    ):
        self.agents_dir = Path(agents_dir)
        self.store = FolderDiktatStore(source_dir)
        self.jinja = Jinja(templates_dir)

    def list_agents(self) -> list[dict]:
        agents = []
        for yaml_file in sorted(self.agents_dir.glob("*.yaml")):
            with open(yaml_file, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f) or {}
            agents.append(
                {
                    "name": config.get("name", yaml_file.stem),
                    "description": config.get("description", ""),
                    "file": yaml_file.stem,
                }
            )
        return agents

    def load_agent(self, name: str) -> dict:
        yaml_path = self.agents_dir / f"{name}.yaml"
        if not yaml_path.exists():
            raise FileNotFoundError(f"Agent '{name}' nicht gefunden")
        with open(yaml_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def _resolve_scope(self, config: dict, topic_slug: str | None) -> str | None:
        scope = config.get("scope", "all")
        if scope == "all":
            return None
        if scope.startswith("topic:"):
            return scope.split(":", 1)[1]
        return topic_slug

    def run_agent(
        self,
        name: str,
        topic_slug: str | None = None,
        model: str | None = None,
    ) -> str:
        config = self.load_agent(name)
        effective_topic = self._resolve_scope(config, topic_slug)
        context = self.store.get_context_for_agent(effective_topic)

        template_chain = config.get("template_chain", [])
        if not template_chain:
            raise ValueError(f"Agent '{name}' hat keine template_chain")

        prompt_params = {template: {"context": context} for template in template_chain}
        prompt = self.jinja.chain(template_chain, prompt_params)

        system_prompt = config.get("system_prompt", "Du bist ein hilfreicher Assistent.")
        chosen_model = model or config.get("model", "groq-llama3")
        response, _ = instruct(system_prompt, prompt, chosen_model)
        return response
