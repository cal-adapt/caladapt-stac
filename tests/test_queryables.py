from scripts.register_queryables import queryable_schema


def test_string_property_with_values():
    assert queryable_schema(["day", "mon"]) == {
        "type": "string",
        "enum": ["day", "mon"],
    }


def test_string_property_with_too_many_values():
    assert queryable_schema(None) == {"type": "string"}


def test_list_property_lists_its_elements():
    assert queryable_schema(["pr", "tasmax"], is_list=True) == {
        "type": "array",
        "items": {"type": "string", "enum": ["pr", "tasmax"]},
    }
