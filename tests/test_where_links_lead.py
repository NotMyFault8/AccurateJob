"""AJ-082 P1-03: the address a connection really goes to is checked, on the first request and after every redirect. No test connects anywhere:
names are looked up in a table and sockets are only noted down."""
import io
import socket

import pytest

from accuratejob import ats

PUBLIC, PUBLIC6 = "93.184.216.34", "2606:4700::1111"


class Net:
    def __init__(self):
        self.names, self.connected, self.looked_up, self.replies, self.down = {"careers.example.com": [PUBLIC]}, [], [], {}, set()

    def getaddrinfo(self, host, port, *args, **kw):
        host = host.decode() if isinstance(host, bytes) else host
        self.looked_up.append(host)
        try:
            found = [socket.inet_ntoa(socket.inet_aton(host))]            # like the system: 127.1, 0x7f.1 and 2130706433 are numbers
        except OSError:
            found = [host] if ":" in host else self.names.get(host.lower(), [])
        if callable(found):
            found = found()
        if not found:
            raise socket.gaierror("unknown")
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in found]

    def create_connection(self, address, timeout=None, source_address=None):
        self.connected.append(address)
        if address[0] in self.down:
            raise OSError("no route")
        return Line(self)


class Line:
    def __init__(self, net):
        self.net, self.sent = net, b""

    def sendall(self, data):
        self.sent += data

    def makefile(self, *a, **k):
        first, _, rest = self.sent.decode().partition("\r\n")
        host = next(x.split(": ")[1] for x in rest.split("\r\n") if x.lower().startswith("host:"))
        to = self.net.replies.get((host, first.split()[1]))
        return io.BytesIO((f"HTTP/1.1 302 Found\r\nLocation: {to}\r\n" if to else "HTTP/1.1 200 OK\r\n").encode() + b"Content-Length: 2\r\n\r\nok")

    def setsockopt(self, *a):
        pass

    def close(self):
        pass


@pytest.fixture
def net(monkeypatch):
    net = Net()
    monkeypatch.setattr(socket, "getaddrinfo", net.getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", net.create_connection)
    monkeypatch.setattr(socket.socket, "connect", lambda *a: pytest.fail("a real connection"))
    monkeypatch.setattr("ssl.SSLContext.wrap_socket", lambda self, sock, **kw: sock)
    for name in ("http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    return net


def read(url):
    return ats.Http(min_interval_s=0, retries=0).open(url)


INSIDE = ["127.0.0.1", "10.0.0.5", "172.16.3.4", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "198.18.0.7", "::1", "::", "fe80::1", "fc00::1", "ff02::1",
          "::ffff:127.0.0.1", "::ffff:192.168.1.1", "64:ff9b::7f00:1", "2002:7f00:1::", "2002:c0a8:101::"]


@pytest.mark.parametrize("address", INSIDE)
@pytest.mark.parametrize("scheme", ["http", "https"])
def test_a_public_name_that_leads_inside_is_not_connected_to(net, scheme, address):
    net.names["careers.example.com"] = [address]
    with pytest.raises(ValueError, match="careers.example.com leads to this computer or a local network"):
        read(f"{scheme}://careers.example.com/jobs")
    assert net.connected == [] and net.looked_up == ["careers.example.com"]


@pytest.mark.parametrize("mixed", [[PUBLIC, "10.0.0.5"], ["10.0.0.5", PUBLIC], [PUBLIC6, "::1"], [PUBLIC, "::ffff:127.0.0.1"], ["fe80::1", PUBLIC]])
def test_one_inside_address_among_public_ones_is_enough_to_refuse(net, mixed):
    net.names["careers.example.com"] = mixed
    with pytest.raises(ValueError, match="leads to"):
        read("https://careers.example.com/jobs")
    assert net.connected == []


@pytest.mark.parametrize("found", [[PUBLIC], [PUBLIC6], [PUBLIC6, PUBLIC], ["64:ff9b::5db8:d822"], ["::ffff:93.184.216.34"]])
@pytest.mark.parametrize("scheme,port", [("http", 80), ("https", 443)])
def test_public_ones_are_read_at_exactly_the_address_that_was_checked(net, scheme, port, found):
    net.names["careers.example.com"] = found
    assert read(f"{scheme}://careers.example.com/jobs") == (f"{scheme}://careers.example.com/jobs", "ok")
    assert net.connected == [(found[0], port)] and net.looked_up == ["careers.example.com"], "the name is looked up once, so a second answer can't differ"


def test_the_next_address_is_tried_when_one_does_not_answer(net):
    net.names["careers.example.com"], net.down = [PUBLIC6, PUBLIC], {PUBLIC6}
    assert read("https://careers.example.com/")[1] == "ok" and [c[0] for c in net.connected] == [PUBLIC6, PUBLIC]
    net.down.add(PUBLIC)
    with pytest.raises(OSError):
        read("https://careers.example.com/")


def test_an_answer_that_changes_between_requests_is_checked_again(net):
    answers = iter([[PUBLIC], ["127.0.0.1"]])
    net.names["careers.example.com"] = lambda: next(answers)
    http = ats.Http(min_interval_s=0, retries=0)
    assert http.open("https://careers.example.com/1")[1] == "ok"
    with pytest.raises(ValueError, match="leads to"):
        http.open("https://careers.example.com/2")
    assert net.connected == [(PUBLIC, 443)]


@pytest.mark.parametrize("last,message", [("https://inside.example.org/x", "inside.example.org leads to"), ("http://127.0.0.1/x", "Only public"), ("http://%31%32%37.0.0.1/x", "Only public"),
                                          ("file:///etc/passwd", "not allowed"), ("https://www.linkedin.com/jobs/1", "Job sites")])
def test_every_redirect_is_checked(net, last, message):
    net.names.update({"jobs.example.net": [PUBLIC6], "inside.example.org": ["192.168.1.1"]})
    net.replies = {("careers.example.com", "/a"): "https://jobs.example.net/b", ("jobs.example.net", "/b"): "/c", ("jobs.example.net", "/c"): last}
    with pytest.raises((ValueError, OSError), match=message):
        read("https://careers.example.com/a")
    assert net.connected == [(PUBLIC, 443), (PUBLIC6, 443), (PUBLIC6, 443)]


def test_public_redirects_still_work(net):
    net.names["jobs.example.net"] = [PUBLIC6]
    net.replies = {("careers.example.com", "/a"): "https://jobs.example.net/b", ("jobs.example.net", "/b"): "http://careers.example.com/c"}
    assert read("https://careers.example.com/a") == ("http://careers.example.com/c", "ok") and [c[1] for c in net.connected] == [443, 443, 80]


@pytest.mark.parametrize("url", ["http://%31%32%37.0.0.1/", "http://%6cocalhost/", "http://127%2e0%2e0%2e1/", "http://１２７.0.0.1/", "http://127。0。0。1/", "http://ⓛocalhost/", "http://0177.0.0.1/", "http://0x7f000001/",
                                 "http://127.0.0.1./", "http://[::ffff:7f00:1]/", "http://[64:ff9b::7f00:1]/", "http://8.8.8.8\\@127.0.0.1/", "http://careers.example.com@127.0.0.1/", "http://[fe80::1%25eth0]/"])
def test_other_ways_to_write_an_inside_address(net, url):
    with pytest.raises((ValueError, OSError)):
        read(url)
    assert net.connected == []


def test_through_your_proxy_only_the_proxy_is_connected_to(net, monkeypatch):
    """The proxy looks the name up; your own proxy may stand on this computer. Addresses written in a link are still refused."""
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:3128")
    assert read("http://careers.example.com/jobs")[1] == "ok" and net.connected == [("127.0.0.1", 3128)] and net.looked_up == []
    with pytest.raises(ValueError):
        read("http://%31%32%37.0.0.1/")
    assert len(net.connected) == 1
