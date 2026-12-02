import json
from pathlib import Path

from altyazitr.settings import PROFILE_DEFAULTS

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "settings.schema.json")
                    .read_text(encoding="utf-8"))


def test_schema_lists_every_profile_option():
    assert set(SCHEMA["$defs"]["profile"]["properties"]) == {"game", *PROFILE_DEFAULTS}
