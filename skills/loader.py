"""
Skills 自动发现与加载器
从 skills/ 目录下自动扫描子文件夹，每个子文件夹包含 SKILL.md。
加载后注入到面试官 Agent 的 system prompt 中。
"""
import os
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from app.core import config


class Skill:
    """单个技能的数据结构"""

    def __init__(self, name: str, description: str, content: str, path: str, enabled: bool = True):
        self.name = name
        self.description = description
        self.content = content  # SKILL.md 的 markdown 正文
        self.path = path
        self.enabled = enabled

    def to_dict(self):
        return {
            "name": self.name,
            "description": self.description,
            "enabled": self.enabled,
            "path": self.path,
        }


class SkillsLoader:
    """技能文件夹加载器"""

    def __init__(self, skills_dir: Optional[str] = None):
        self.skills_dir = Path(skills_dir) if skills_dir else config.SKILLS_DIR
        self.skills: Dict[str, Skill] = {}
        self._load_all()

    def _parse_skill_md(self, skill_path: Path) -> Optional[Skill]:
        """解析 SKILL.md 文件，提取 YAML frontmatter 和 markdown 正文"""
        skill_file = skill_path / "SKILL.md"
        if not skill_file.exists():
            return None

        text = skill_file.read_text(encoding="utf-8")

        # 解析 YAML frontmatter
        name = skill_path.name
        description = ""
        content = text

        if text.startswith("---"):
            parts = text.split("---", 2)
            if len(parts) >= 3:
                try:
                    meta = yaml.safe_load(parts[1])
                    if isinstance(meta, dict):
                        name = meta.get("name", skill_path.name)
                        description = meta.get("description", "")
                    content = parts[2].strip()
                except yaml.YAMLError:
                    content = text

        return Skill(
            name=name,
            description=description,
            content=content,
            path=str(skill_path),
        )

    def _load_all(self):
        """扫描 skills 目录，加载所有技能"""
        if not self.skills_dir.exists():
            self.skills_dir.mkdir(parents=True, exist_ok=True)
            return

        for entry in sorted(self.skills_dir.iterdir()):
            if entry.is_dir() and not entry.name.startswith("_"):
                skill = self._parse_skill_md(entry)
                if skill:
                    self.skills[skill.name] = skill
                    print(f"  ✅ 加载技能: {skill.name} - {skill.description}")

    def get_enabled_skills(self) -> List[Skill]:
        """返回所有已启用的技能"""
        return [s for s in self.skills.values() if s.enabled]

    def get_skills_prompt(self) -> str:
        """将所有已启用技能的内容拼接为 prompt 注入段落"""
        enabled = self.get_enabled_skills()
        if not enabled:
            return ""

        sections = ["### 已加载的专业技能模块：\n"]
        for skill in enabled:
            sections.append(f"#### 【{skill.name}】 - {skill.description}")
            sections.append(skill.content)
            sections.append("")

        return "\n".join(sections)

    def list_skills(self) -> List[dict]:
        """列出所有技能"""
        return [s.to_dict() for s in self.skills.values()]

    def toggle_skill(self, name: str, enabled: bool) -> bool:
        """启用/禁用技能"""
        if name in self.skills:
            self.skills[name].enabled = enabled
            return True
        return False

    def add_skill(self, name: str, description: str, content: str) -> Skill:
        """动态添加新技能"""
        skill_dir = self.skills_dir / name
        skill_dir.mkdir(parents=True, exist_ok=True)

        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text(
            f"---\nname: {name}\ndescription: {description}\n---\n\n{content}",
            encoding="utf-8",
        )

        skill = Skill(
            name=name,
            description=description,
            content=content,
            path=str(skill_dir),
        )
        self.skills[name] = skill
        return skill

    def delete_skill(self, name: str) -> bool:
        """删除技能"""
        import shutil
        if name in self.skills:
            skill_path = Path(self.skills[name].path)
            if skill_path.exists():
                shutil.rmtree(skill_path)
            del self.skills[name]
            return True
        return False

    def reload(self):
        """重新加载所有技能"""
        self.skills.clear()
        self._load_all()
