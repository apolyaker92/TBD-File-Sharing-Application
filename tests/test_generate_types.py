import importlib.util
import unittest
from collections import OrderedDict
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "generate_types.py"
spec = importlib.util.spec_from_file_location("generate_types", SCRIPT)
assert spec is not None and spec.loader is not None
generate_types = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate_types)

Color = Literal["red", "blue"]


class Inner(TypedDict):
    color: Color


class Outer(TypedDict):
    items: list[Inner]
    lookup: dict[str, int]
    note: NotRequired[str | None]


class Unexported(TypedDict):
    value: int


class ExampleApi:
    def find(self, color: Color, limit: int) -> list[Inner]:
        return []

    def ping(self) -> None:
        pass

    def _hidden(self) -> str:
        return ""


class UntypedApi:
    def find(self, color):
        return color


class GenerateTypesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.generator = generate_types.Generator(
            {"Color": Color, "Inner": Inner, "Outer": Outer}, indent=2
        )

    def test_literals(self) -> None:
        self.assertEqual(
            self.generator.expand(Literal["it's", 3, True]), "'it\\'s' | 3 | true"
        )

    def test_named_types_are_referenced_by_name(self) -> None:
        self.assertEqual(
            self.generator.interface("Inner", Inner),
            "export interface Inner {\n  color: Color\n}\n",
        )

    def test_containers_and_optional_keys(self) -> None:
        self.assertEqual(
            self.generator.interface("Outer", Outer),
            "export interface Outer {\n"
            "  items: Inner[]\n"
            "  lookup: Record<string, number>\n"
            "  note?: string | null\n"
            "}\n",
        )

    def test_list_of_union_is_parenthesized(self) -> None:
        self.assertEqual(self.generator.expand(list[str | None]), "(string | null)[]")

    def test_unexported_typed_dict_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            _ = self.generator.reference(Unexported)

    def test_unsupported_type_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            _ = self.generator.reference(set[str])

    def test_api_methods_become_promises(self) -> None:
        self.assertEqual(
            self.generator.api("RemoteApi", ExampleApi),
            "export interface RemoteApi {\n"
            "  find(color: Color, limit: number): Promise<Inner[]>\n"
            "  ping(): Promise<null>\n"
            "}\n",
        )

    def test_api_method_without_hints_is_rejected(self) -> None:
        with self.assertRaises(TypeError):
            _ = self.generator.api("Untyped", UntypedApi)

    def test_load_api(self) -> None:
        self.assertEqual(
            generate_types.load_api("collections:OrderedDict=Ordered"),
            ("Ordered", OrderedDict),
        )
        self.assertEqual(
            generate_types.load_api("collections:OrderedDict"),
            ("OrderedDict", OrderedDict),
        )
        with self.assertRaises(ValueError):
            _ = generate_types.load_api("collections")


if __name__ == "__main__":
    unittest.main()
