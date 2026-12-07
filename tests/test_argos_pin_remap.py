"""Argos renames what it lists (model--profile, then the profile's name, then
server/family/profile) and stops listing base models. Pins saved under an old
name must follow the new name, and pins Argos no longer lists must go, or the
Argos endpoint shows every model twice (Wizard's 209-model list)."""
import ast
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlparse

SRC = (Path(__file__).resolve().parent.parent / "routes/model_routes.py").read_text(encoding="utf-8")


def _load(name):
    tree = ast.parse(SRC)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {"List": List, "Dict": Dict, "urlparse": urlparse}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "model_routes", "exec"), ns)
    return ns[name]


remap = _load("_argos_remap_pins")


def test_old_names_follow_argos_and_hidden_base_models_drop_off():
    live = [
        "llamacpp-rocm/gemma/gemma-4-31b-it-qat-gguf",
        "llamacpp-rocm/gemma/gemma-4-31b-it-qat-gguf-2",
        "llamacpp-rocm/gemma/gemma-4-e2b-it-qat-ud-q4_k_xl/chat",
        "llamacpp-rocm/gemma/gemma-4-e4b/chat",
        "llamacpp-cpu/gemma/gemma-4-e2b-q4-all-cpu-32k-mtp",
    ]
    pinned = [
        "gemma-4-31b-it-qat-ud-q4_k_xl",                                     # a base model: hidden now
        "gemma-4-31b-it-qat-ud-q4_k_xl--gemma-4-31b-it-qat-gguf",            # model--profile
        "gemma-4-31b-it-qat-gguf-2",                                         # the profile's name alone
        "gemma-4-e2b-it-qat-ud-q4_k_xl--chat",                               # shared name: the model's folder
        "llamacpp-cpu/gemma/gemma-4-e2b-q4-all-cpu-32k-mtp",                 # already the new name
        "gone-model--gone",                                                  # no longer listed
    ]
    assert remap(pinned, live) == [
        "llamacpp-rocm/gemma/gemma-4-31b-it-qat-gguf",
        "llamacpp-rocm/gemma/gemma-4-31b-it-qat-gguf-2",
        "llamacpp-rocm/gemma/gemma-4-e2b-it-qat-ud-q4_k_xl/chat",
        "llamacpp-cpu/gemma/gemma-4-e2b-q4-all-cpu-32k-mtp",
    ]


def test_an_empty_list_from_argos_keeps_the_pins():
    assert remap(["a", "b"], []) == ["a", "b"], "Argos down: do not wipe the user's choice"


def test_only_argos_endpoints_are_tidied():
    assert "if pinned and _is_argos_endpoint(base_url):" in SRC
