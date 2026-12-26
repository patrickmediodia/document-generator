"""Tests which addresses an SVG picture can hold.

Every address uses a reserved name that leads nowhere.
"""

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
        '<x:body background="a.png"/>',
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
