from app.sources.upnp import parse_ssdp_location


def test_parse_ssdp_location_with_port():
    response = (
        "HTTP/1.1 200 OK\r\n"
        "CACHE-CONTROL: max-age=100\r\n"
        "LOCATION: http://192.168.1.8:1900/igd.xml\r\n"
        "ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n"
    )
    assert parse_ssdp_location(response) == "http://192.168.1.8:1900"


def test_parse_ssdp_location_default_port():
    assert parse_ssdp_location("LOCATION: http://10.0.0.1/igd.xml") == "http://10.0.0.1:80"


def test_parse_ssdp_location_missing():
    assert parse_ssdp_location("HTTP/1.1 200 OK\r\n") is None
    assert parse_ssdp_location("LOCATION:\r\n") is None
