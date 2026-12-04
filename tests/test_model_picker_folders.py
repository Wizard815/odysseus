"""Argos can name models "<server>/<family>/<model>/<profile>" (its "folders"
list), because an OpenAI /v1/models list has no field for groups. The picker
nests those names as folders inside their endpoint and keeps plain and
"vendor/model" names flat. The module needs browser globals, so this guards
the source like test_model_name_tooltip.py does.
"""
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "static/js/modelPicker.js").read_text(encoding="utf-8")


def test_names_with_three_or_more_parts_nest_as_folders():
    assert "function _renderFolders(parentEl, provider, models, path, isSearch)" in SRC
    assert "_folderParts(m.mid).length >= 3" in SRC, "only server/family/... names nest; vendor/model stays flat"


def test_folder_state_is_remembered_apart_from_endpoint_groups():
    assert "_saveList('odysseus-model-folders'" in SRC
    assert "_saveList('odysseus-model-collapsed'" in SRC


def test_a_model_with_one_profile_is_one_row_with_its_model_named():
    assert "isModelLevel && items.length === 1" in SRC
    assert "note: k" in SRC
