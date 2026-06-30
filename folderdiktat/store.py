import re
from datetime import datetime
from pathlib import Path

import yaml


def slugify(title: str) -> str:
    slug = title.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug, flags=re.UNICODE)
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug.strip("-") or "thema"


class FolderDiktatStore:
    def __init__(self, base_dir: str | Path = "./folderdiktat"):
        self.base_dir = Path(base_dir)
        self.recordings_dir = self.base_dir / "recordings"
        self.ideas_file = self.base_dir / "ideensammlung.md"
        self.meta_file = self.base_dir / "meta.yaml"
        self._ensure_structure()

    def _ensure_structure(self):
        self.recordings_dir.mkdir(parents=True, exist_ok=True)
        if not self.ideas_file.exists():
            self.ideas_file.write_text("# Ideensammlung\n", encoding="utf-8")
        if not self.meta_file.exists():
            self._write_meta({"topics": []})

    def _read_meta(self) -> dict:
        with open(self.meta_file, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {"topics": []}

    def _write_meta(self, meta: dict):
        with open(self.meta_file, "w", encoding="utf-8") as f:
            yaml.safe_dump(meta, f, allow_unicode=True, sort_keys=False)

    def load_ideensammlung(self) -> str:
        return self.ideas_file.read_text(encoding="utf-8")

    def list_topics(self) -> list[dict]:
        meta = self._read_meta()
        return meta.get("topics", [])

    def get_topic_by_slug(self, slug: str) -> dict | None:
        for topic in self.list_topics():
            if topic["slug"] == slug:
                return topic
        return None

    def add_topic(self, title: str) -> dict:
        slug = slugify(title)
        meta = self._read_meta()
        topics = meta.setdefault("topics", [])

        for topic in topics:
            if topic["slug"] == slug:
                return topic

        topic = {"slug": slug, "title": title, "recordings": []}
        topics.append(topic)
        self._write_meta(meta)

        content = self.load_ideensammlung()
        if f"## {title}" not in content:
            if not content.endswith("\n"):
                content += "\n"
            content += f"\n## {title}\n"
            self.ideas_file.write_text(content, encoding="utf-8")

        return topic

    def _recording_filename(self, topic_slug: str) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        return f"{timestamp}_{topic_slug}.wav"

    def save_recording_bytes(self, audio_bytes: bytes, topic_slug: str) -> Path:
        filename = self._recording_filename(topic_slug)
        path = self.recordings_dir / filename
        path.write_bytes(audio_bytes)
        return path

    def append_entry(
        self,
        topic_slug: str,
        text: str,
        recording_path: Path | str | None = None,
    ) -> dict:
        meta = self._read_meta()
        topics = meta.setdefault("topics", [])
        topic = next((t for t in topics if t["slug"] == topic_slug), None)
        if topic is None:
            raise ValueError(f"Thema '{topic_slug}' nicht gefunden")

        now = datetime.now()
        timestamp_iso = now.isoformat(timespec="seconds")
        timestamp_display = now.strftime("%Y-%m-%d %H:%M")

        rel_recording = None
        if recording_path:
            recording_path = Path(recording_path)
            rel_recording = recording_path.relative_to(self.base_dir).as_posix()
            topic.setdefault("recordings", []).append(
                {
                    "file": rel_recording,
                    "timestamp": timestamp_iso,
                    "text_preview": text[:120],
                }
            )

        self._write_meta(meta)
        self._append_to_markdown(topic["title"], text, timestamp_display, rel_recording)

        return {
            "topic_slug": topic_slug,
            "timestamp": timestamp_iso,
            "recording": rel_recording,
        }

    def _append_to_markdown(
        self,
        title: str,
        text: str,
        timestamp_display: str,
        recording: str | None,
    ):
        content = self.load_ideensammlung()
        section_header = f"## {title}"
        if section_header not in content:
            if not content.endswith("\n"):
                content += "\n"
            content += f"\n{section_header}\n"

        parts = content.split(section_header, 1)
        before = parts[0]
        after = parts[1] if len(parts) > 1 else "\n"

        entry_lines = []
        if recording:
            entry_lines.append(f"<!-- recording: {recording} -->")
        entry_lines.append(f"- {timestamp_display} — {text.strip()}")
        entry = "\n".join(entry_lines) + "\n"

        new_content = before + section_header + after.rstrip() + "\n\n" + entry
        if not new_content.endswith("\n"):
            new_content += "\n"
        self.ideas_file.write_text(new_content, encoding="utf-8")

    def get_topic_section(self, topic_slug: str) -> str:
        topic = self.get_topic_by_slug(topic_slug)
        if topic is None:
            return ""
        content = self.load_ideensammlung()
        section_header = f"## {topic['title']}"
        if section_header not in content:
            return section_header + "\n"
        parts = content.split(section_header, 1)
        after = parts[1]
        next_section = re.search(r"\n## ", after)
        section_body = after[: next_section.start()] if next_section else after
        return section_header + section_body.rstrip() + "\n"

    def get_context_for_agent(self, topic_slug: str | None = None) -> str:
        meta = self._read_meta()
        ideas = self.load_ideensammlung()
        if topic_slug:
            section = self.get_topic_section(topic_slug)
            topic = self.get_topic_by_slug(topic_slug)
            title = topic["title"] if topic else topic_slug
            return f"# Kontext: {title}\n\n{section}\n"
        meta_yaml = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)
        return f"# Ideensammlung\n\n{ideas}\n\n# Metadaten\n\n```yaml\n{meta_yaml}```\n"
