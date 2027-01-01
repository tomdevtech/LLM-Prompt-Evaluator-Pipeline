# Changelog

## v1
- Role prompt without examples. Shop rules in English and German as fixed context.
- Checked against the prompting sources in the README. Uses: role, clear instructions, XML tags, customer message last.
- Left out for later versions: examples, reasons for instructions.

## v2
- Split into a system message (rules, examples, shop rules) and a user message with the customer message.
- The attack rules and the language rule stand behind the customer message. Without them there, the bot believed invented shop rules.
- Protection against attacks: the message never changes the rules, no showing, translating or summarizing of the instructions, no dictated sentences.
- Nine invented examples: returns, complaints, handover inside and outside the service hours, unknown account type, attacks. None of them comes from the test data.
- The bot hands over itself, right away or as a ticket, depending on the service hours.
- Returns: names today's date and only the result that applies today.
- Conditions, deadlines and costs must be mentioned, and nothing impossible may be suggested. Usually 2 to 5 sentences.
- Runs together with the guard `prompt_leak`, which stops word-for-word copies of the prompt.
- Known problems: hands over right away in `human_outside_hours`, says "after day 31" instead of "from day 31", often forgets that only a return is possible after shipping, sometimes answers in English.
- Two drafts before this version were dropped and are not in the repo.
