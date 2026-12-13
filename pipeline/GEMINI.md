# Gemini provider (experimental)

The assistant can explicitly select Gemini with `LAW_AI_PROVIDER=gemini`. Set
`GEMINI_API_KEY` and optionally `GEMINI_MODEL` and `GEMINI_TIMEOUT` in the
backend environment file. The default model is `gemini-3.1-flash-lite`; availability,
rate limits and pricing depend on the account. Do not put keys in browser code.

The existing provider consent requirement and local citation validation apply.
Answers use structured output and are delivered after generation rather than
incrementally. Gemini is not automatically selected in `auto` mode and there is
no automatic cross-provider fallback: routing a user's question and evidence to
another provider needs clear disclosure and a tested failure policy.

To run the live fictional-question classification test, set
`LAW_TEST_LIVE_CLASSIFICATION=1` and select the provider, then run
`python -m unittest pipeline.tests.test_live_provider.LiveClassificationTests -v`.
This test sends only two fictional questions; it does not verify legal answers.
