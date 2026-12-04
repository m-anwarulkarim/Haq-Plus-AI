import pytest

from app.integrations import parsers
from app.integrations.errors import IntegrationError
from app.integrations.parsers import parse_csv, parse_json, parse_payload, parse_xml
from app.integrations.paths import as_list, get_path


def test_get_path_supports_indexes_and_missing_values() -> None:
    data = {"images": [{"url": "a"}, {"url": "b"}], "n": {"x": 1}}

    assert get_path(data, "images.0.url") == "a"
    assert get_path(data, "images.1.url") == "b"
    assert get_path(data, "images.9.url") is None
    assert get_path(data, "images.url") is None
    assert get_path(data, "n.x.y") is None
    assert get_path(None, "a") is None
    assert get_path(data, "") == data


def test_get_path_wildcard_collects_from_every_list_element() -> None:
    data = {
        "cats": [{"n": "x"}, {"n": "y"}, {"m": 1}],
        "groups": [{"items": [{"n": 1}, {"n": 2}]}, {"items": [{"n": 3}]}],
    }

    assert get_path(data, "cats[].n") == ["x", "y"]
    assert get_path(data, "cats[]") == data["cats"]
    assert get_path(data, "groups[].items[].n") == [1, 2, 3]
    assert get_path(data, "missing[].n") is None
    assert get_path(data, "cats.n[]") is None


def test_get_path_reads_keys_that_contain_dots_and_as_list_wraps_single_values() -> None:
    assert get_path({"image.url": "u"}, "image.url") == "u"
    assert as_list(None) == [] and as_list({"a": 1}) == [{"a": 1}] and as_list([1]) == [1]


def test_json_parser_rejects_invalid_and_hostile_documents() -> None:
    assert parse_json(b'{"a": [1, 2]}') == {"a": [1, 2]}
    with pytest.raises(IntegrationError, match="not valid JSON"):
        parse_json(b"{nope")
    with pytest.raises(IntegrationError, match="deeply nested"):
        parse_json(b"[" * 200 + b"]" * 200)
    with pytest.raises(IntegrationError):
        parse_json(b"[" * 100_000)


@pytest.mark.parametrize("delimiter", [",", ";", "\t", "|"])
def test_csv_parser_sniffs_the_supported_delimiters(delimiter: str) -> None:
    body = f"id{delimiter}name{delimiter}price\n1{delimiter}Mug{delimiter}10\n\n2{delimiter}Cap{delimiter}20\n"

    rows = parse_csv(body.encode())

    assert rows == [{"id": "1", "name": "Mug", "price": "10"}, {"id": "2", "name": "Cap", "price": "20"}]


def test_csv_parser_handles_bom_quotes_and_ragged_rows() -> None:
    body = '\ufeffid,name,price\n1,"Mug, large",10\n2,Cap\n'.encode()

    rows = parse_csv(body)

    assert rows[0] == {"id": "1", "name": "Mug, large", "price": "10"}
    assert rows[1] == {"id": "2", "name": "Cap"}


def test_csv_parser_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(parsers, "MAX_CSV_ROWS", 3)
    with pytest.raises(IntegrationError, match="too many rows"):
        parse_csv(b"id,name\n1,a\n2,b\n3,c\n4,d\n")
    with pytest.raises(IntegrationError, match="too many columns"):
        parse_csv(("c," * 400 + "c\n1\n").encode())
    with pytest.raises(IntegrationError, match="empty"):
        parse_csv(b"")
    with pytest.raises(IntegrationError, match="UTF-8"):
        parse_csv(b"id,name\n\xff\xfe,bad\n")
    with pytest.raises(IntegrationError, match="valid CSV"):
        parse_csv(b"id,name\n1," + b"x" * 200_000 + b"\n")


def test_xml_parser_converts_deterministically() -> None:
    body = b"""<?xml version="1.0"?>
    <products>
      <product id="1"><name>Mug</name><price>10</price><tag>a</tag><tag>b</tag></product>
      <product id="2"><name lang="bn">Cap</name><price>20</price></product>
    </products>"""

    data = parse_xml(body)

    first, second = data["products"]["product"]
    assert first == {"@id": "1", "name": "Mug", "price": "10", "tag": ["a", "b"]}
    assert second["name"] == {"@lang": "bn", "#text": "Cap"}


def test_xml_single_child_stays_a_dict_so_callers_wrap_it() -> None:
    data = parse_xml(b"<products><product><name>Mug</name></product></products>")

    assert data == {"products": {"product": {"name": "Mug"}}}


def test_xml_parser_rejects_entity_bombs_dtds_and_malformed_input() -> None:
    bomb = (
        b'<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">'
        b'<!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
        b'<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">]>'
        b"<lolz>&lol3;</lolz>"
    )
    external = b'<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>'

    for hostile in (bomb, external):
        with pytest.raises(IntegrationError, match="DTDs or entities"):
            parse_xml(hostile)
    with pytest.raises(IntegrationError, match="not valid XML"):
        parse_xml(b"<a><b></a>")
    with pytest.raises(IntegrationError, match="too deeply nested"):
        parse_xml(b"<a>" * 60 + b"x" + b"</a>" * 60)


def test_parse_payload_uses_the_configured_format_and_hints_on_mismatch() -> None:
    assert parse_payload(b"id,name\n1,a\n", "csv") == [{"id": "1", "name": "a"}]
    with pytest.raises(IntegrationError, match="looks like XML"):
        parse_payload(b"<a/>", "json", "application/xml")
    with pytest.raises(IntegrationError, match="not valid JSON"):
        parse_payload(b"<a/>", "json", "text/plain")
