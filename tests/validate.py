"""Run with: python -m pip install -r tests/requirements.txt; python tests/validate.py."""
import json
from pathlib import Path
import jsonschema
import yaml

root = Path(__file__).resolve().parents[1]


class StrictLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys (SPEC §2.2)."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep)


def load_strict(text):
    return yaml.load(text, Loader=StrictLoader)


def duplicate_ids(entries):
    """Explicit sibling IDs only; derived IDs need the consumer's slugifier."""
    ids = [e["id"] for e in entries if isinstance(e, dict) and "id" in e]
    return len(ids) != len(set(ids))
validators = {}
for kind, filename in [("index", "pinakes.schema.json"), ("registry", "registry.schema.json")]:
    schema = json.loads((root / "schema" / filename).read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    validators[kind] = jsonschema.Draft202012Validator(schema)
    assert schema["$defs"]["gitRef"]["properties"]["submodules"]["default"] is False
cases = json.loads((root / "tests" / "validation.json").read_text())
for case in cases:
    errors = list(validators[case["kind"]].iter_errors(case["value"]))
    assert (not errors) == case["valid"], (case["name"], [e.message for e in errors])
examples = list((root / "examples").glob("*.yaml"))
for path in examples:
    kind = "registry" if path.name == "registry.yaml" else "index"
    validators[kind].validate(load_strict(path.read_text()))
invalid = sorted((root / "tests" / "invalid").glob("*.yaml"))
for path in invalid:
    try:
        value = load_strict(path.read_text())
        rejected = bool(list(validators["index"].iter_errors(value))) or duplicate_ids(value["entries"])
    except yaml.YAMLError:
        rejected = True
    assert rejected, f"{path.name} must be rejected"
slugs = json.loads((root / "tests" / "slugify.json").read_text())
assert len({case["name"] for case in slugs}) == len(slugs)
print(
    f"Validated {len(cases)} shared cases and {len(examples)} examples against both schemas; "
    f"rejected {len(invalid)} invalid files; {len(slugs)} slug fixtures are well formed"
)
