import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

class SoundSkillTests(unittest.TestCase):
    def test_sound_skill_is_embedded_and_wrapped(self):
        self.assertTrue((ROOT / ".claude/skills/sound/SKILL.md").is_file())
        self.assertTrue((ROOT / ".claude/skills/sound/scripts/sfx.py").is_file())
        self.assertTrue((ROOT / "scripts/sound_skill.py").is_file())
        text = (ROOT / "scripts/sound_skill.py").read_text(encoding="utf-8")
        self.assertIn("--license", text)
        self.assertIn("cc0", text)
        self.assertIn("data", text)
        self.assertIn("sound-skill", text)

if __name__ == "__main__":
    unittest.main()
