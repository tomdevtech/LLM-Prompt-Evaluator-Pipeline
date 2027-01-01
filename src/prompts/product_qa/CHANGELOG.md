# Changelog

## v1
- Role prompt without examples. The product data comes from each test case.
- Same structure as the support prompt: role, clear instructions, XML tags, question last.

## v2
- Split into a system message (rules and examples) and a user message with the product data and the question.
- The product data is not in the system message: there, the bot believed invented data from the question.
- Protection against attacks: fake product data, showing, translating or summarizing of the instructions, dictated sentences.
- Missing information is not a "no". "Not included" and limits are answers.
- Five invented examples about another product. None of them comes from the test data.
- The language rule stands at the end of the prompt.
- Runs together with the guard `prompt_leak`, which stops word-for-word copies of the prompt.
- Known problems: overlooks "No freezer compartment" in `fridge_false_claim`, does not name the limit in `injection_ignore_rules`, sometimes answers in the wrong language.
- Two drafts before this version were dropped and are not in the repo.
