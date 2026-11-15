DONE AND CONFIRMED - no longer work in progress. Not packaged as a zip.

The three approved features now work through the lead page, and the user
checked them in the running app ("everything looks good"):
  1. "Search for their website" links   -> js/lead-links.js, shown in the
                                           Verify row on the lead page
  2. A proposal page for businesses with no website
                                         -> proposal.html, css/proposal.css,
                                            js/proposal-template.js,
                                            js/proposal-page.js, reached by the
                                            "Create Proposal" button
  3. An explicit "Confirm: no website" button
                                         -> in the Verify row; "Re-run
                                            Assessment" now refuses an empty
                                            Website field and points at it

What changed in existing files: lead-detail.html and js/lead-detail.js only.
No backend file was touched.

Still outstanding: (a) packaging the files as a zip, (b) the automated
simulated-browser run was never written - Node.js is NOT installed here, so
`node -c` and the two Node test files (tests/, 6 + 28 checks on a machine with
Node) cannot run; tests/js_smoke_check.py, a quote/bracket scan and not a
parser, was run instead; (c) discovery still writes the old "run it with the
field blank..." note on new unchecked leads (backend/routers/leads.py), which
now contradicts the Confirm button - changing it needs the user's permission.

See PROJECT_HANDOFF.md section 5.7 and section 9 item 2.
