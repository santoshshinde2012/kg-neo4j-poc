"""A scripted browser for a local Keycloak: fills the real login page, as a person would.

Only the integration tests and the sign-in capture use it, against loopback servers with made-up demo users. It is not
part of the installed package and no command of the program calls it.
"""

from __future__ import annotations

import html
import http.cookiejar
import re
import urllib.parse
import urllib.request

_FORM = re.compile(r'<form[^>]*id="kc-form-login"[^>]*action="([^"]+)"', re.S)
_ANY_FORM = re.compile(r'<form[^>]*action="([^"]+)"[^>]*>(.*?)</form>', re.S)


class _LoopbackIsSecure(http.cookiejar.DefaultCookiePolicy):
    """Browsers treat http://127.0.0.1 as a secure context, so they send Keycloak's ``Secure`` cookies there too."""

    def return_ok_secure(self, cookie: http.cookiejar.Cookie, request: urllib.request.Request) -> bool:
        return request.host.split(":")[0] == "127.0.0.1" or super().return_ok_secure(cookie, request)


def _opener() -> urllib.request.OpenerDirector:
    jar = http.cookiejar.CookieJar(policy=_LoopbackIsSecure())
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def sign_in(url: str, username: str, password: str) -> str:
    """Open ``url`` (a login or device page), sign in, accept a consent page if one is shown; return the last page."""
    browser = _opener()
    with browser.open(url, timeout=15) as page:
        body: str = page.read().decode()
    found = _FORM.search(body)
    assert found, "the Keycloak login form was not found"
    form = urllib.parse.urlencode({"username": username, "password": password, "credentialId": ""}).encode()
    with browser.open(html.unescape(found.group(1)), data=form, timeout=15) as page:
        body, here = page.read().decode(), str(page.url)
    consent = _ANY_FORM.search(body)
    if consent and 'name="accept"' in consent.group(2):
        fields = dict(re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', consent.group(2)))
        fields["accept"] = "Yes"
        target = urllib.parse.urljoin(here, html.unescape(consent.group(1)))
        with browser.open(target, data=urllib.parse.urlencode(fields).encode(), timeout=15) as page:
            body = str(page.read().decode())
    return body
