"""Tests which addresses an SVG picture can hold.

Every address uses a reserved name that leads nowhere.
"""

import time

import documents
import hypothesis
from hypothesis import strategies as st
import pytest

from app import errors
from app.word.package import packages

_WEB = "http://example.invalid/a"
_NAMESPACES = (
    'xmlns="http://www.w3.org/2000/svg" '
    'xmlns:xlink="http://www.w3.org/1999/xlink" '
    'xmlns:x="urn:x"'
)


def _svg(content: str) -> bytes:
    return documents.docx(
        parts={"word/media/a.svg": f"<svg {_NAMESPACES}>{content}</svg>"}
    )


def _refused(data: bytes) -> bool:
    try:
        packages.open_package(data)
    except errors.RefusedError as error:
        assert "drawing" in error.message
        return True
    return False


@pytest.mark.parametrize(
    "content",
    [
        *(
            f'<path {name}="url({_WEB}#m)"/>'
            for name in (
                *("marker", "marker-start", "marker-mid", "marker-end"),
                *("cursor", "mask-image", "color-profile", "anything"),
            )
        ),
        f"<path cursor=\"url( '{_WEB}' ), auto\"/>",
        f'<path marker-end="u\\72l({_WEB})"/>',
        f'<path cursor="image-set(&quot;{_WEB}&quot; 1x), auto"/>',
        f'<a><set attributeName="href" to="{_WEB}"/></a>',
        f'<a><set attributeName="xlink:href" to="{_WEB}"/></a>',
        '<image><set attributeName="href" to="other.png"/></image>',
        f'<image><animate attributeName="href" values="#a;{_WEB}"/></image>',
        f'<a><animate attributeName="href" from="{_WEB}" to="#a"/></a>',
        f'<image><animate attributeName="href" by="{_WEB}"/></image>',
        f'<rect><animate attributeName="fill" values="url({_WEB})"/></rect>',
        f'<rect><set attributeName="cursor" to="url({_WEB})"/></rect>',
        f'<rect><animate to="{_WEB}"/></rect>',
        '<rect><animate values="#a; //example.invalid/a"/></rect>',
        f'<x:object data="{_WEB}"/>',
        f'<x:video poster="{_WEB}"/>',
        f'<x:img srcset="{_WEB} 2x"/>',
        f'<a href="#a" ping="a {_WEB}"/>',
        f'<g anything="{_WEB}"/>',
        '<g anything=" \n//example.invalid/a"/>',
        '<g anything="\\\\example.invalid\\share"/>',
        '<g anything="file:///C:/a.png"/>',
        '<g x:anything="ht&#9;tps://example.invalid/a"/>',
    ],
)
def test_refuses_an_outside_address_anywhere(content: str) -> None:
    """Checks attributes and animations that no list names."""
    assert _refused(_svg(content))


_WORD = (
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 96 96" '
    'id="Icons_Acorn" overflow="hidden"><style>.MsftOfcThm_Text1_Fill '
    '{fill:#000000;}</style><path d="M1 1 9 9Z" class="MsftOfcThm_Text1_Fill" '
    'fill="#000000"/></svg>'
)
_POWERPOINT = (
    '<svg width="96" height="96" xmlns="http://www.w3.org/2000/svg" '
    'xmlns:xlink="http://www.w3.org/1999/xlink" xml:space="preserve">'
    '<defs><clipPath id="clip0"><rect width="96" height="96"/></clipPath>'
    '</defs><g clip-path="url(#clip0)"><image width="1" height="1" '
    'xlink:href="data:image/png;base64,AAAA"/><path d="M0 0" fill="#4472C4" '
    'fill-rule="evenodd" style="fill:url(#clip0)"/></g></svg>'
)
_INKSCAPE = (
    '<svg xmlns="http://www.w3.org/2000/svg" '
    'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
    'xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
    'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
    'xmlns:cc="http://creativecommons.org/ns#" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" version="1.1" '
    'sodipodi:docname="logo.svg" inkscape:version="1.3" '
    'inkscape:export-filename="C:\\Users\\a\\logo.png">'
    '<sodipodi:namedview pagecolor="#ffffff" inkscape:current-layer="g1"/>'
    '<metadata><rdf:RDF><cc:Work rdf:about=""><dc:format>image/svg+xml'
    "</dc:format><dc:type "
    'rdf:resource="http://purl.org/dc/dcmitype/StillImage"/><cc:license '
    'rdf:resource="http://creativecommons.org/licenses/by/4.0/"/>'
    "<dc:source>http://example.invalid</dc:source></cc:Work></rdf:RDF>"
    '</metadata><g inkscape:label="http://example.invalid" '
    'inkscape:groupmode="layer" id="g1"><path marker-end="url(#a)" '
    "style=\"marker-start:url(#a);-inkscape-font-specification:'Sans'\" "
    'sodipodi:nodetypes="cc"/></g></svg>'
)
_ILLUSTRATOR = (
    '<svg version="1.1" id="Layer_1" xmlns="http://www.w3.org/2000/svg" '
    'xmlns:i="http://ns.adobe.com/AdobeIllustrator/10.0/" x="0px" y="0px" '
    'viewBox="0 0 10 10" style="enable-background:new 0 0 10 10;" '
    'xml:space="preserve" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
    'xsi:schemaLocation="http://www.w3.org/2000/svg '
    'http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.xsd">'
    '<switch><foreignObject requiredExtensions="http://ns.adobe.com/'
    'AdobeIllustrator/10.0/" width="1" height="1"/><g i:extraneous="self" '
    'data-name="http://example.invalid"><linearGradient id="SVGID_1_" '
    'gradientUnits="userSpaceOnUse"/><path class="st0" '
    'fill="url(#SVGID_1_)"/></g></switch></svg>'
)
_ANIMATED = (
    '<svg xmlns="http://www.w3.org/2000/svg"><a href="#a"><set '
    'attributeName="href" to="#b"/><animate attributeName="href" '
    'values="#a;#b;"/></a><rect><animate attributeName="fill" '
    'values="red;url(#g);#00f" dur="2s"/><animateTransform '
    'attributeName="transform" type="rotate" from="0 5 5" to="360 5 5"/>'
    '<animate attributeName="x" by="5"/></rect></svg>'
)


@pytest.mark.parametrize(
    "picture",
    [_WORD, _POWERPOINT, _INKSCAPE, _ILLUSTRATOR, _ANIMATED],
    ids=["word", "powerpoint", "inkscape", "illustrator", "animated"],
)
def test_accepts_an_ordinary_picture(picture: str) -> None:
    """Checks that namespaces and metadata are not taken for addresses."""
    assert not _refused(documents.docx(parts={"word/media/a.svg": picture}))


_NAMES = st.from_regex(r"q[a-z]{0,8}(-[a-z]{1,6})?", fullmatch=True)
_ADDRESSES = st.builds(
    "{}{}example.invalid/{}".format,
    st.sampled_from(["http:", "HTTPS:", "ftp:", "file:", "", "ws:"]),
    st.sampled_from(["//", "\\\\"]),
    st.from_regex("[a-z]{0,5}", fullmatch=True),
)


@hypothesis.settings(max_examples=50, deadline=None)
@hypothesis.given(
    name=_NAMES,
    address=_ADDRESSES,
    form=st.sampled_from(
        [
            '<g {name}="{address}"/>',
            "<g {name}=\"url('{address}')\"/>",
            '<g><set attributeName="{name}" to="{address}"/></g>',
            '<g><animate attributeName="{name}" values="1;{address}"/></g>',
        ]
    ),
)
def test_refuses_an_address_in_a_name_nobody_listed(
    name: str, address: str, form: str
) -> None:
    """Checks made-up attributes, with and without "url"."""
    assert _refused(_svg(form.format(name=name, address=address)))


@hypothesis.settings(max_examples=50, deadline=None)
@hypothesis.given(name=_NAMES)
def test_accepts_a_place_in_the_picture_in_any_attribute(name: str) -> None:
    """Checks that a reference inside stays allowed."""
    assert not _refused(_svg(f'<g {name}="url(#a)"/>'))


@pytest.mark.parametrize(
    "line_break",
    ["\n", "&#13;&#10;", "&#13;", "&#10;", "&#9;", " "],
)
@pytest.mark.parametrize(
    "form",
    [
        '<path fill="{0}"/>',
        '<path style="fill:{0}"/>',
        '<rect><animate attributeName="fill" values="red;{0}"/></rect>',
    ],
)
def test_refuses_a_spelled_out_url(line_break: str, form: str) -> None:
    """Checks the one break that CSS drops after an escape."""
    spelled = f"u\\72{line_break}l({_WEB})"

    assert _refused(_svg(form.format(spelled)))


_HTML = 'xmlns:h="http://www.w3.org/1999/xhtml"'


def _html(content: str) -> bytes:
    return _svg(f"<foreignObject {_HTML}>{content}</foreignObject>")


@pytest.mark.parametrize(
    "content",
    [
        f'<h:meta http-equiv="refresh" content="0;url={_WEB}"/>',
        f'<h:a ping="a {_WEB}"/>',
        f'<h:link rel="preload" as="image" imagesrcset="a 1x, {_WEB} 2x"/>',
        '<h:img srcset="a.png 2x"/>',
        '<h:form action="a"/>',
        '<h:body background="a.png"/>',
        '<h:img src="a.png"/>',
        '<h:a href="a.html"/>',
        '<h:div anything="1"/>',
        '<h:div x:title="1"/>',
        f'<h:div style="background:url({_WEB})"/>',
    ],
)
def test_refuses_html_that_could_fetch_or_follow(content: str) -> None:
    """Checks HTML in a picture, which can have only harmless attributes."""
    assert _refused(_html(content))


_NAMED = (
    *("align", "alt", "bgcolor", "border", "cellpadding", "cellspacing"),
    *("class", "color", "colspan", "dir", "face", "height", "id", "lang"),
    *("rowspan", "size", "start", "style", "title", "type", "valign"),
    *("value", "width", "xmlns"),
    *("role", "tabindex", "nowrap", "span"),
)
_UNNAMED = st.from_regex("[a-z]{1,12}", fullmatch=True).filter(
    lambda name: name not in _NAMED
)


@hypothesis.settings(max_examples=50, deadline=None)
@hypothesis.given(name=_UNNAMED, value=st.sampled_from(["1", "a.png", _WEB]))
def test_refuses_an_html_attribute_nobody_listed(name: str, value: str) -> None:
    """Checks that only named HTML attributes pass."""
    assert _refused(_html(f'<h:div {name}="{value}"/>'))


def _label(inner: str) -> str:
    """Builds a label as draw.io and similar programs export it.

    Returns:
        The picture.
    """
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        'content="&lt;mxfile host=&quot;app.diagrams.net&quot;&gt;">'
        '<g><switch><foreignObject pointer-events="none" width="100%" '
        'height="100%" style="overflow: visible; text-align: left;" '
        'requiredFeatures="http://www.w3.org/TR/SVG11/feature#Extensibility">'
        '<div xmlns="http://www.w3.org/1999/xhtml" style="display: flex; '
        'align-items: unsafe center;"><div data-drawio-colors="color: black;"'
        f' style="box-sizing: border-box; font-size: 0px;">{inner}</div></div>'
        '</foreignObject><text x="60" y="64">Text</text></switch></g></svg>'
    )


@pytest.mark.parametrize(
    "inner",
    [
        '<div style="white-space: normal;">Text<br /><b>bold</b></div>',
        '<font color="#ff0000" face="Arial" size="2" title="a">red</font>',
        (
            '<table border="1" cellpadding="2" cellspacing="0" width="10">'
            '<tbody><tr align="center" valign="top" bgcolor="#fff">'
            '<td colspan="2" rowspan="1" height="4">a</td></tr></tbody></table>'
        ),
        (
            f'<span class="a" id="b" lang="en" dir="ltr" aria-label="{_WEB}" '
            f'data-link="{_WEB}" title="{_WEB}" xml:space="preserve">a</span>'
        ),
        '<img src="data:image/png;base64,AAAA" alt="a" width="4"/>',
        '<ol type="a" start="2"><li value="3">a</li></ol>',
    ],
    ids=["text", "font", "table", "names", "picture", "list"],
)
def test_accepts_an_exported_label(inner: str) -> None:
    """Checks foreignObject with div and style."""
    picture = _label(inner)

    assert not _refused(documents.docx(parts={"word/media/a.svg": picture}))


@pytest.mark.parametrize(
    "content",
    [
        "<script/>",
        f"<script>fetch('{_WEB}')</script>",
        "<x:script>a()</x:script>",
        f"<foreignObject {_HTML}><h:script>a()</h:script></foreignObject>",
        '<rect onclick="a()"/>',
        '<rect onLoad="a()"/>',
        '<rect onanything=""/>',
        f'<foreignObject {_HTML}><h:div onclick="a()"/></foreignObject>',
        '<rect><set attributeName="onclick" to="a()"/></rect>',
    ],
)
def test_refuses_scripts(content: str) -> None:
    """Checks script elements and event attributes."""
    assert _refused(_svg(content))


@pytest.mark.parametrize(
    "name",
    [
        "inkscape:export-filename",
        "xlink:role",
        "xlink:title",
        "alt",
        "label",
        "title",
        "inkscape:label",
    ],
)
@pytest.mark.parametrize(
    "address", [_WEB, "\\\\example.invalid\\share\\logo.png"]
)
def test_accepts_an_address_that_only_names(name: str, address: str) -> None:
    """Checks attributes from which nothing is fetched."""
    inkscape = 'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"'

    assert not _refused(_svg(f'<g {inkscape} {name}="{address}"/>'))


@pytest.mark.parametrize(
    "form",
    [
        '<g values="{0}{1}"/>',
        '<a><animate attributeName="href" values="{0}{1}"/></a>',
    ],
)
def test_judges_the_last_of_many_values(form: str) -> None:
    """Checks a list with a very large number of values."""
    many = "#a;" * 100_000

    assert not _refused(_svg(form.format(many, "#b")))
    assert _refused(_svg(form.format(many, f" {_WEB}")))


def test_judges_a_million_values_quickly() -> None:
    """Checks that the time grows with the text, not with every value."""
    picture = _svg(f'<g values="{"1;" * 1_000_000}"/>')
    started = time.process_time()

    assert not _refused(picture)
    assert time.process_time() - started < 1


def test_accepts_a_name_that_no_event_has() -> None:
    """Checks an editor's own attribute that only begins like an event."""
    assert not _refused(_svg('<g only_selected="false"/>'))


@pytest.mark.parametrize(
    "content",
    [
        f"<style>.a{{fill:u<x:a>z</x:a>rl({_WEB})}}</style>",
        f'<style>@im<x:a>z</x:a>port "{_WEB}";</style>',
        "<style><g/></style>",
        (
            f"<foreignObject {_HTML}><h:style>u<h:b>z</h:b>rl({_WEB})"
            "</h:style></foreignObject>"
        ),
    ],
)
def test_refuses_a_stylesheet_with_an_element_inside(content: str) -> None:
    """Checks what a browser leaves out of a stylesheet's text."""
    assert _refused(_svg(content))


@pytest.mark.parametrize("split", ["<!--z-->", "<?z z?>"])
def test_joins_a_stylesheet_around_what_is_not_text(split: str) -> None:
    """Checks comments and instructions, which a browser leaves out."""
    assert _refused(_svg(f"<style>a{{fill:u{split}rl({_WEB})}}</style>"))
    assert not _refused(_svg(f"<style>a{{fill:u{split}rl(#a)}}</style>"))


@pytest.mark.parametrize(
    "address",
    ['")/../x.png"', "')/../x.png'", '"\'x.png"', "'\"x.png'", '" )a"'],
)
def test_refuses_a_quoted_address_that_starts_oddly(address: str) -> None:
    """Checks that only the same quote ends an empty address."""
    assert _refused(_svg(f"<style>a{{fill:url({address})}}</style>"))


@pytest.mark.parametrize("address", ['""', "''", '" "', "", '"#a"'])
def test_accepts_an_empty_quoted_address(address: str) -> None:
    """Checks the addresses that name nothing outside."""
    assert not _refused(_svg(f"<style>a{{fill:url({address})}}</style>"))


@pytest.mark.parametrize("name", ["role", "tabindex", "nowrap", "span"])
def test_accepts_more_harmless_html_attributes(name: str) -> None:
    """Checks names that exported labels can have."""
    assert not _refused(_html(f'<h:div {name}="1"/>'))
