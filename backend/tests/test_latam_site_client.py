import httpx2
import pytest

from ranktracker.latam import LatamSiteClient, LatamUnavailable


def client_answering(handler) -> LatamSiteClient:
    return LatamSiteClient(httpx2.Client(transport=httpx2.MockTransport(handler)))


def test_fetch_cards_reports_the_site_as_unavailable_when_it_errors():
    client = client_answering(lambda request: httpx2.Response(503))

    with pytest.raises(LatamUnavailable):
        client.fetch_cards()


def test_fetch_cards_reports_the_site_as_unavailable_when_unreachable():
    def refuse(request):
        raise httpx2.ConnectError("connection refused", request=request)

    with pytest.raises(LatamUnavailable):
        client_answering(refuse).fetch_cards()


def test_fetch_cards_reports_the_site_as_unavailable_when_it_answers_html():
    client = client_answering(lambda request: httpx2.Response(200, text="<html>mantenimiento</html>"))

    with pytest.raises(LatamUnavailable):
        client.fetch_cards()


def test_a_card_image_is_fetched_by_its_hash():
    requested = []

    def answer(request):
        requested.append(str(request.url))
        return httpx2.Response(200, content=b"\x89PNG...")

    assert client_answering(answer).fetch_card_image("abc123") == b"\x89PNG..."
    assert requested == ["https://latam.shadowverse-wb.com/uploads/card_image/es419/card/abc123.png"]


def test_a_missing_card_image_reports_the_site_as_unavailable():
    with pytest.raises(LatamUnavailable):
        client_answering(lambda request: httpx2.Response(403)).fetch_card_image("nope")
