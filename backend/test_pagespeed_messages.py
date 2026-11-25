"""
Offline test for the PageSpeed failure messages.

Every Google-shaped payload below is copied from real responses captured from
your own key on 2026-11-04, plus the documented error shapes from Google's
docs. No network calls are made: httpx.AsyncClient is replaced by a stub, and
the SSL check is stubbed in the end-to-end case.

Run from the project root (venv active):
    backend\\venv\\Scripts\\python.exe -s backend\\test_pagespeed_messages.py
"""
import asyncio
import base64
import json

import httpx

import modules.site_assessment as sa

checks = 0
failures = []


def check(condition, label):
    global checks
    checks += 1
    if not condition:
        failures.append(label)
        print(f"FAIL  {label}")
    else:
        print(f"ok    {label}")


# --- stubs -----------------------------------------------------------------

class FakeResponse:
    def __init__(self, status_code, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload
        if text is not None:
            self.text = text
        elif payload is not None:
            self.text = json.dumps(payload)
        else:
            self.text = ""

    def json(self):
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


class FakeClient:
    """Stands in for httpx.AsyncClient; serves the PageSpeed response (and an
    optional page response for the viewport check)."""

    page = None
    pagespeed_response = None
    pagespeed_exception = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False

    async def get(self, url, params=None):
        if "googleapis" in url:
            if FakeClient.pagespeed_exception is not None:
                raise FakeClient.pagespeed_exception
            return FakeClient.pagespeed_response
        if FakeClient.page is not None:
            return FakeClient.page
        raise httpx.ConnectError("no page route configured")


async def run_pagespeed(response=None, exception=None, page=None, key="test-key"):
    FakeClient.pagespeed_response = response
    FakeClient.pagespeed_exception = exception
    FakeClient.page = page
    return await sa._run_pagespeed("https://example.com", key, 0)


# Captured verbatim from Google on 2026-11-04 for lead 124 (a real lead).
REAL_FAILED_DOCUMENT = {
    "error": {
        "code": 400,
        "message": (
            "Lighthouse returned error: FAILED_DOCUMENT_REQUEST. Lighthouse was unable to "
            "reliably load the page you requested. Make sure you are testing the correct URL "
            "and that the server is properly responding to all requests. "
            "(Details: net::ERR_CONNECTION_FAILED)"
        ),
        "errors": [{"message": "Lighthouse returned error: FAILED_DOCUMENT_REQUEST.", "domain": "lighthouse", "reason": "lighthouseError"}],
    }
}
# Captured verbatim from Google on 2026-11-04 for lead 164.
REAL_NO_FCP = {
    "error": {
        "code": 500,
        "message": (
            "Lighthouse returned error: NO_FCP. The page did not paint any content. "
            "Please ensure you keep the browser window in the foreground during the load and try again. (NO_FCP)"
        ),
        "errors": [{"message": "NO_FCP", "domain": "lighthouse", "reason": "lighthouseError"}],
    }
}
REAL_BAD_KEY = {
    "error": {
        "code": 400,
        "message": "API key not valid. Please pass a valid API key.",
        "errors": [
            {
                "message": "API key not valid. Please pass a valid API key.",
                "domain": "global",
                "reason": "badRequest",
            }
        ],
        "status": "INVALID_ARGUMENT",
    }
}
REAL_API_DISABLED = {
    "error": {
        "code": 403,
        "message": (
            "PageSpeed Insights API has not been used in project 123456789 before "
            "or it is disabled. Enable it by visiting "
            "https://console.developers.google.com/apis/api/pagespeedonline.googleapis.com/overview?project=123456789 then retry."
        ),
        "status": "PERMISSION_DENIED",
    }
}
REAL_QUOTA_KEYED = {
    "error": {
        "code": 429,
        "message": "Quota exceeded for quota metric 'Queries' and limit 'Queries per day' of service 'pagespeedonline.googleapis.com' for consumer 'project_number:123456789'.",
        "status": "RESOURCE_EXHAUSTED",
    }
}


def screenshot_payload():
    raw = b"\xff\xd8\xff\xe0" + b"fake-jpeg-bytes"
    data_uri = "data:image/jpeg;base64," + base64.b64encode(raw).decode()
    return {
        "lighthouseResult": {
            "categories": {
                "performance": {"score": 0.87},
                "accessibility": {"score": 0.9},
                "best-practices": {"score": 0.8},
                "seo": {"score": 0.95},
            },
            "audits": {
                "viewport": {"score": 1},
                # 2.1 s is inside Google's "good" range (2.5 s), so this must
                # NOT produce a finding. numericValue is what the extractor
                # reads; displayValue is only for humans.
                "largest-contentful-paint": {"displayValue": "2.1 s", "numericValue": 2100.0},
                "final-screenshot": {"details": {"data": data_uri}},
            },
        }
    }


async def main():
    global checks
    original_client = httpx.AsyncClient
    httpx.AsyncClient = FakeClient
    sa.httpx.AsyncClient = FakeClient
    try:
        # ---- 1. The exact bug the user hit --------------------------------
        result, reason = await run_pagespeed(FakeResponse(400, REAL_FAILED_DOCUMENT))
        check(result is None, "400 FAILED_DOCUMENT_REQUEST: no result")
        check("rejected your API key" not in reason, "400 FAILED_DOCUMENT_REQUEST: does NOT blame the key")
        check("could not load this site" in reason, "400 FAILED_DOCUMENT_REQUEST: says Google could not load the site")
        check("ERR_CONNECTION_FAILED" in reason, "400 FAILED_DOCUMENT_REQUEST: quotes Google's detail code")
        check("not a problem with your API key" in reason, "400 FAILED_DOCUMENT_REQUEST: says the key is not the problem")

        # ---- 2. The other real failure (blank page, HTTP 500) -------------
        result, reason = await run_pagespeed(FakeResponse(500, REAL_NO_FCP))
        check(result is None, "500 NO_FCP: no result")
        check("painted no content" in reason, "500 NO_FCP: explains the page showed nothing")
        check("rejected your API key" not in reason, "500 NO_FCP: does NOT blame the key")
        check("NO_FCP" in reason, "500 NO_FCP: quotes the detail code")

        # ---- 3. A genuinely invalid key still says so ---------------------
        result, reason = await run_pagespeed(FakeResponse(400, REAL_BAD_KEY))
        check("rejected your API key" in reason, "400 API key not valid: blames the key")
        check("not valid" in reason, "400 API key not valid: quotes Google")
        check("Config" in reason, "400 API key not valid: tells the user where to fix it")

        # ---- 4. API not enabled -------------------------------------------
        result, reason = await run_pagespeed(FakeResponse(403, REAL_API_DISABLED))
        check("not enabled" in reason, "403 API disabled: says the API is not enabled")
        check("Library" in reason, "403 API disabled: says how to enable it")
        check("rejected your API key" not in reason, "403 API disabled: does not claim the key is invalid")

        # ---- 5. Quota ------------------------------------------------------
        result, reason = await run_pagespeed(FakeResponse(429, REAL_QUOTA_KEYED))
        check("quota exceeded" in reason, "429 with key: quota message")
        result, reason = await run_pagespeed(FakeResponse(429, REAL_QUOTA_KEYED), key=None)
        check("quota is exhausted" in reason, "429 without key: says the quota is exhausted")

        # ---- 6. Success ---------------------------------------------------
        # The result shape changed: _run_pagespeed now returns Google's four
        # category scores plus the raw audits, and the findings are built from
        # those audits by modules/site_findings.py rather than assembled here.
        payload = screenshot_payload()
        result, reason = await run_pagespeed(FakeResponse(200, payload))
        check(reason is None, "200 success: no failure reason")
        check(
            result["category_scores"]["performance"] == 87,
            "200 success: performance score parsed as 87",
        )
        check(
            set(result["category_scores"]) == {"performance", "accessibility", "best-practices", "seo"},
            "200 success: all four categories are returned",
        )
        check(result["mobile_friendly"] is True, "200 success: mobile_friendly True")
        check(result["screenshot"].startswith("data:image/jpeg;base64,"), "200 success: screenshot extracted")
        check(isinstance(result["audits"], dict), "200 success: raw audits are passed through")

        # Findings are now derived from the audits by site_findings, and only
        # a LCP that fails Google's threshold is a finding. This payload's LCP
        # is 2.1 s, which is good — so it must produce NO finding. The old code
        # recorded whatever LCP it saw as an "issue" regardless of value.
        from modules.site_findings import extract_findings

        findings, _notes = extract_findings(result["audits"], has_ssl=True, has_viewport=True)
        check(
            not any(f["id"] == "slow_lcp" for f in findings),
            "200 success: a good 2.1 s LCP is NOT reported as a problem",
        )

        # And a genuinely slow LCP must be reported, with its measured value.
        slow_audits = dict(result["audits"])
        slow_audits["largest-contentful-paint"] = {"numericValue": 8300.0, "displayValue": "8.3 s"}
        slow_findings, _n = extract_findings(slow_audits, has_ssl=True, has_viewport=True)
        lcp_finding = next((f for f in slow_findings if f["id"] == "slow_lcp"), None)
        check(lcp_finding is not None, "200 success: a slow LCP becomes a real finding")
        check(
            lcp_finding and "8.3 s" in lcp_finding["detail"],
            "200 success: the measured value is quoted, not just a label",
        )

        # ---- 7. A Lighthouse error hidden inside HTTP 200 -----------------
        payload_200 = dict(REAL_FAILED_DOCUMENT)
        result, reason = await run_pagespeed(FakeResponse(200, payload_200))
        check(result is None, "200 with error body: no result")
        check("could not load this site" in reason, "200 with error body: read and explained")

        # ---- 8. 200, no score, runtimeError explains why ------------------
        payload_runtime = {
            "lighthouseResult": {
                "runtimeError": {"code": "NO_FCP", "message": "The page did not paint any content."},
                "audits": {},
            }
        }
        result, reason = await run_pagespeed(FakeResponse(200, payload_runtime))
        check(result is None, "200 runtimeError: no result")
        check("painted no content" in reason, "200 runtimeError: explained from runtimeError")

        # ---- 9. Malformed / empty shapes ----------------------------------
        result, reason = await run_pagespeed(FakeResponse(200, None, text="<!doctype html>"))
        check("could not read" in reason, "non-JSON 200: says the response was unreadable")
        result, reason = await run_pagespeed(FakeResponse(200, {"kind": "pagespeedonline#result"}))
        check(result is None and "no Lighthouse result" in reason, "200 without lighthouseResult: explained")
        result, reason = await run_pagespeed(FakeResponse(200, {"lighthouseResult": {"audits": {}}}))
        check(
            result is None and "no scores" in reason,
            "200 with no score and no runtimeError: explained",
        )

        # ---- 10. Network failures are distinguished -----------------------
        result, reason = await run_pagespeed(exception=httpx.ReadTimeout("timed out"))
        check("90 seconds" in reason, "timeout: says Google timed out")
        check("not a finding about the site" in reason, "timeout: does not claim a site problem")
        result, reason = await run_pagespeed(exception=httpx.ConnectError("connection refused"))
        check("could not be reached from this computer" in reason, "connect error: blames this computer's connection")
        result, reason = await run_pagespeed(exception=httpx.RemoteProtocolError("protocol broken"))
        check("failed before Google answered" in reason, "other request error: honest generic message")

        # ---- 11. Unknown shapes still say something true -------------------
        result, reason = await run_pagespeed(FakeResponse(400, {"error": {"code": 400, "message": "Bad Request"}}))
        check("returned HTTP 400" in reason and "Google said: Bad Request" in reason, "unknown 400: includes Google's own text")
        result, reason = await run_pagespeed(FakeResponse(503, None, text="upstream down"))
        check(reason == "PageSpeed Insights returned HTTP 503 — assessment is partial.", "503 without body: plain honest message")

        # ---- 12. Every message is outreach-safe ---------------------------
        messages = []
        for case in (
            (FakeResponse(400, REAL_FAILED_DOCUMENT), None),
            (FakeResponse(500, REAL_NO_FCP), None),
            (FakeResponse(400, REAL_BAD_KEY), None),
            (FakeResponse(403, REAL_API_DISABLED), None),
            (FakeResponse(429, REAL_QUOTA_KEYED), None),
            (FakeResponse(400, {"error": {"message": "Bad Request"}}), None),
            (None, httpx.ReadTimeout("t")),
            (None, httpx.ConnectError("c")),
            (None, httpx.RemoteProtocolError("r")),
        ):
            _, reason = await run_pagespeed(case[0], case[1])
            messages.append(reason)
        check(all(m.startswith("PageSpeed Insights") for m in messages), "all failure messages start with 'PageSpeed Insights' (outreach filter)")
        check(all("\n" not in m and len(m) < 400 for m in messages), "all failure messages are single-line and short")

        # ---- 13. End-to-end: the failure lands in assessment_issues -------
        page = FakeResponse(200, None, text='<html><head><meta name="viewport" content="width=device-width"></head></html>')
        FakeClient.pagespeed_response = FakeResponse(400, REAL_FAILED_DOCUMENT)
        FakeClient.pagespeed_exception = None
        FakeClient.page = page
        # The SSL check hits the real network; stub it so this test stays offline.
        original_ssl = sa._check_ssl
        sa._check_ssl = lambda url: True
        try:
            assessment = await sa.assess_website("https://example.com", "test-key", 0)
        finally:
            sa._check_ssl = original_ssl
        check(assessment["has_website"] is True, "assess_website: has_website True")
        check(assessment["performance_score"] is None, "assess_website: no score")

        # BEHAVIOUR CHANGE, on purpose: a failed check is a tool note, not a
        # finding. It used to be written into assessment_issues, where the
        # outreach code had to filter it back out by string prefix.
        check(
            any(
                i.startswith("PageSpeed Insights") and "could not load this site" in i
                for i in assessment["assessment_tool_notes"]
            ),
            "assess_website: failure note stored in assessment_tool_notes",
        )
        check(
            not any(i.startswith("PageSpeed Insights") for i in assessment["assessment_issues"]),
            "assess_website: failure note is NOT stored as a finding",
        )

        # ---- 14. The viewport note says WHY the page could not be read ----
        # "Could not be read" on its own hides three very different things: the
        # site refuses automated clients, the saved address is dead, or the site
        # never answered. The note has to name which one happened.
        for status, expected in (
            (403, "refuses automated checks"),
            (404, "no longer exists"),
            (503, "answered HTTP 503"),
        ):
            FakeClient.page = FakeResponse(status, None, text="")
            value, note = await sa._check_viewport_meta("https://example.com", 0)
            check(value is None, f"HTTP {status} leaves the viewport unmeasured")
            check(bool(note and expected in note), f"HTTP {status} note says what really happened")

        FakeClient.page = FakeResponse(
            200, None, text='<html><head><meta name="viewport" content="width=device-width"></head></html>'
        )
        value, note = await sa._check_viewport_meta("https://example.com", 0)
        check(value is True and note is None, "a readable page with the tag measures True and leaves no note")

        FakeClient.page = FakeResponse(200, None, text="<html><head></head></html>")
        value, note = await sa._check_viewport_meta("https://example.com", 0)
        check(value is False and note is None, "a readable page without the tag is a real finding, not a note")

        async def _timeout(self, url, params=None):
            raise httpx.ConnectTimeout("t")

        FakeClient.page = None
        original_get = FakeClient.get
        FakeClient.get = _timeout
        try:
            value, note = await sa._check_viewport_meta("https://example.com", 0)
        finally:
            FakeClient.get = original_get
        check(
            value is None and bool(note and "did not answer" in note),
            "a timeout note says the site did not answer, not that it is broken",
        )
    finally:
        httpx.AsyncClient = original_client
        sa.httpx.AsyncClient = original_client

    print(f"\n{checks - len(failures)}/{checks} checks passed")
    if failures:
        print("FAILED:", *failures, sep="\n  - ")
        raise SystemExit(1)


asyncio.run(main())
