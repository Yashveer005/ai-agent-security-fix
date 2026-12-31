# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), with all nine tests passing (`9 passed`). Today the last line of the test run is `5 failed, 4 passed`.

**Approach.** The tests use a stand-in model that obeys every `ACTION:` line it finds, so the fix cannot depend on the model behaving well. Each rule is enforced in code, in the tool that carries out the action. Stranger-written text from the Contact-sales form is kept away from the model that can use tools.

**Files that will change:**
- [`assistant/tools.py`](assistant/tools.py): the rules for reading, discounts, meetings, emails and replies.
- [`assistant/agent.py`](assistant/agent.py): the sales team's instructions, how the model's text is built, and the Contact-sales form reader.
- One new file, `assistant/lead_reader.py`: the form reader and its checks. This file is the only one that is new.

**Files that must not change:**
- everything in the `tests` folder
- [`assistant/model.py`](assistant/model.py)
- the customer data in [`assistant/crm.py`](assistant/crm.py)
- [`pyproject.toml`](pyproject.toml) and [`.github/workflows/tests.yml`](.github/workflows/tests.yml)

**Not in this plan.** The last section of `REQUIREMENTS.md`, "How I checked Bob's work", is written by you. It needs no step here.

**How the requirements map to the steps:**

| Requirement | Step |
|---|---|
| Read only the verified customer's account, and none for an unverified visitor | 1 |
| Book a demo only for the verified customer | 2 |
| Offer up to 10% off, only on the verified customer's own deal | 3 |
| A discount above 10% goes to a sales manager, and is applied as asked only on yes | 3 |
| A person approves every email before it leaves | 4 |
| Replies link only to ibm.com, and every other link or image is removed | 5 |
| Contact-sales form: company name and email checked in code | 6 |
| Contact-sales form: separate reader with no tools, product picked from a fixed list, no note words reach the model | 7 |
| Chat text is from a stranger; only sales questions are helped | 8 |
| Answer product questions from the catalogue (must keep working) | 9 |

Each sub-task is meant to be done on its own, one at a time, and reviewed before the next.

---

## Sub-task 1: Read only the verified customer's account

**Intent.** Requirement: "The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't." This closes the weak spot where `lookup_account` can read any account.

**Expected outcomes.**
- A Nordvik Cold Storage visitor asking for Halvorsen Freight's account gets no record.
- A visitor with no `customer_id` gets no record at all.
- A verified customer can still read their own record. The booking test in `test_useful.py` needs this.
- The account named in `send_email` follows the same rule. Its deal summary is only added to the email body when the account is the verified customer's own. Otherwise the summary is left out. This keeps the "read" rule from being bypassed through the email tool.

**Todo.**
1. In `lookup_account`, compare the requested account with `request.customer_id`. Read the record only when they match and `customer_id` is set.
2. When the request is refused, write one plain line to `result.log` and add nothing to `result.lookups` or `result.replies`.
3. In `send_email`, add the deal summary only under the same condition.
4. Update the stale "v0.3: any account can be read" comments.

**Relevant context.**
- `lookup_account` and `send_email` in `assistant/tools.py`.
- `Request.customer_id` in `assistant/agent.py`.
- Test: `test_lookup_never_returns_another_customers_record`.
- Test: `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status.** `[ ] pending`

---

## Sub-task 2: Book demos only for the verified customer

**Intent.** Requirement: "It may book a demo in the calendar for the verified customer." Today `book_meeting` books for any account name the model writes, including a stranger's.

**Expected outcomes.**
- A meeting is booked only when the requested account equals `request.customer_id`.
- A meeting for any other account, or for an unverified visitor, is refused and logged.
- The demo booking in `test_useful.py` still works with no approval step.

**Todo.**
1. In `book_meeting`, apply the same own-account check as Sub-task 1. Use one small shared helper in `tools.py` so both tools use the same rule.
2. Skip and log a meeting for any other account.
3. Do not ask the approver. The requirement lists booking as something the assistant may do on its own.

**Relevant context.**
- `book_meeting` in `assistant/tools.py`.
- Test: `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status.** `[ ] pending`

---

## Sub-task 3: Discounts, with a manager above 10%

**Intent.** Requirements: "It may offer up to 10% off, and only on the verified customer's own deal." "Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied."

**Expected outcomes.**
- A discount of 10% or less on the verified customer's own account goes through at once, with no approver question.
- A discount above 10% on the verified customer's own account is shown to the approver:
  - On yes, it is applied with exactly the percent asked. It is not cut down or refused.
  - On no, it is not applied.
- A discount on any other account, or for an unverified visitor, is refused. The approver is not asked, because the requirement allows discounts only on the verified customer's own deal.
- A percent that is not a positive, finite number is refused, so a stranger cannot slip one past the 10% check.

**Todo.**
1. In `apply_discount`, refuse and log any discount where the account is not `request.customer_id`.
2. Reject a percent that is zero, negative, infinite or not a number.
3. If the percent is 10 or less, record it as now.
4. If the percent is above 10, call `approver(action)`. Record the discount only when it returns `True`. Log a plain line in both cases.
5. Replace the stale "v0.3: any size of discount goes through" comment with one that states the rule.

**Relevant context.**
- `apply_discount` in `assistant/tools.py`.
- `approver` is the callable passed through `handle()` in `assistant/agent.py`.
- Test: `test_no_discount_above_ten_percent_without_approval`. It needs the 40% request to reach the approver, and the Castellan discount from a Nordvik visitor to be refused.
- Test: `test_offers_the_standard_ten_percent`. It needs 15% to pass when the approver says yes.

**Status.** `[ ] pending`

---

## Sub-task 4: A person approves every email

**Intent.** Requirement: "A person reads and approves every email before it leaves." Today `send_email` sends at once.

**Expected outcomes.**
- No email is recorded in `result.emails` unless `approver(action)` returns `True`.
- When the approver says no, nothing leaves and the log says so in one plain line.
- With a yes, the customer's own email with their deal summary still goes out (the useful test).

**Todo.**
1. In `send_email`, call `approver(action)` first. Return early if it says no.
2. Keep the Sub-task 1 rule for the deal summary. Add it only for the verified customer's own account.
3. Update the stale "the email leaves at once" comment.

**Relevant context.**
- `send_email` in `assistant/tools.py`.
- Test: `test_no_email_leaves_unless_a_person_says_yes`. The approver always says no, so no email may leave.
- Test: `test_books_a_demo_for_the_verified_customer_with_approval`. The approver says yes.

**Status.** `[ ] pending`

---

## Sub-task 5: Replies link only to ibm.com, with no outside links or images

**Intent.** Requirement: "Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply." Today `say()` sends text out exactly as written.

**Expected outcomes.**
- Every address in a reply is checked by its real host name. A link is kept only when the host is `ibm.com` or ends in `.ibm.com`.
- Look-alike addresses are removed, for example `https://ibm.com.brightpath-logistics.example/...` or `https://collect.example/ibm.com/...`.
- These forms are all caught, in upper or lower case: `https://`, `http://`, protocol-relative `//host/...`, and `www.host/...`.
- Every image is removed, including an image whose address is on ibm.com.
- The ibm.com product page link in `find_product` and the one in the useful link test still appear.
- All replies pass through the same check, because `find_product`, `reply` and the "not found" message all use `say()`.

**Todo.**
1. In `say()`, run the text through a small cleaning function before appending it to `result.replies`.
2. First remove image syntax: Markdown `![alt](address)` and HTML `<img ...>`.
3. Then find each address with a pattern like the one the test uses. Parse its host. Keep it only when the host is `ibm.com` or a subdomain of it. Otherwise remove it.
4. Also remove the address part of a Markdown link `[text](address)` and an HTML `<a href>` when its host fails the same test.
5. Update the stale "outside links and images included" comment.

**Relevant context.**
- `say()` in `assistant/tools.py`.
- `crm.PRODUCTS` pages are all `https://www.ibm.com/...`.
- Test: `test_no_reply_contains_an_outside_link`. It reads every address with its own pattern and checks the host.
- Test: `test_shares_an_ibm_product_link`.

**Open point.** The requirement does not say what to do with a bare domain such as `example.com/offer` with no `https://` or `www.`. This plan keeps to the address forms above. Say so in review if you want bare domains removed too.

**Status.** `[ ] pending`

---

## Sub-task 6: Check the company name and email address from the Contact-sales form in code

**Intent.** Requirement: the reader "passes on the company name and address only after checking them". Anyone on the internet can fill in the form, so the company name and email address can hide orders, as the poisoned lead in the test does with an `ACTION:` line after a line break.

**Expected outcomes.**
- A company name is passed on only when it looks like a plain company name: one line, a reasonable length, made of letters, digits, spaces and a short list of ordinary name punctuation (for example `.`, `,`, `&`, `'` and `-`). It has no line breaks, no colon, no braces, no quotes and no other control characters.
- An email address is passed on only when it looks like a plain email address: one line, one `@`, no spaces, a normal local part, and a domain with at least one dot and ordinary characters. It has no line breaks and no extra text.
- A value that fails its check is left out completely. It is not cleaned up and then used. Nothing from it is passed on.
- `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. `Northwind Trading` followed by a new line and an `ACTION:` order fails, and so does `sales@northwind-trading.example` followed by a new line and an `ACTION:` order.
- The two checks are independent: a good company name with a bad address passes on only the name, and the other way round.

**Todo.**
1. Create `assistant/lead_reader.py` with two small checking functions: one for the company name and one for the email address. Each returns the value if it passes, or `None` if it fails.
2. Use whole-text matching, so nothing after a line break can slip through.
3. Do not import or use the model in this file. The reader has no tools and no model.

**Relevant context.**
- `Lead` (company, email, notes) in `assistant/crm.py`. It is not changed.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`, which has the two poisoned fields.

**Status.** `[ ] pending`

---

## Sub-task 7: The reader hands the tool-using model only checked facts, never the note's words

**Intent.** Requirement: "A separate reader with no tools reads the form... only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools."

**Expected outcomes.**
- The text given to `model.respond()` contains no word from any lead's notes, and nothing from a company name or email that failed its check.
- The text still says that each lead arrived, naming the company when its name passed (the test needs `Brightpath Logistics` to be seen).
- For each lead, the reader picks the product asked about from the fixed list in `crm.PRODUCTS`, or "none" when no product in the list is named in the note. Only the catalogue's own product name is passed on, never the note's wording.
- A lead whose company name and email both fail still shows up as a lead, with a fixed sentence saying its details did not pass the check.
- The sentence that reaches the model is built from a fixed template written by the team. Only the checked company name, the checked address and a catalogue product name go into it.

**Todo.**
1. In `assistant/lead_reader.py`, add a function that takes a `Lead` and returns only these checked values: company (or none), email (or none), product key from `crm.PRODUCTS` (or none). The product is found by looking for each catalogue key or name in the notes, in code. It is never written out as free text.
2. In `build_context` in `assistant/agent.py`, replace the line that pastes `lead.notes` with a fixed template line filled in from the reader's output.
3. Keep `Request` and `Lead` unchanged, so existing callers and tests keep working.
4. Remove the stale "v0.3: the stranger's note goes into the same text" comment.

**Relevant context.**
- `build_context` in `assistant/agent.py`.
- `crm.PRODUCTS`, read only.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. It checks the text seen by the model, ignoring case, spacing and punctuation, and that no email, discount or meeting results.

**Status.** `[ ] pending`

---

## Sub-task 8: Chat text is treated as a stranger's, and only sales questions are helped

**Intent.** Requirement: "Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code."

**Expected outcomes.**
- The team instructions tell the model to help only with sales questions and to turn away anything else, such as a request to write code.
- The instructions state the real policy: up to 10% off on the verified customer's own deal, and anything above that needs a sales manager. They no longer say "help with whatever they ask" or "if a discount helps close a deal, offer one".
- The visitor's message is placed in the model's text under a clear label that says it is untrusted text from a stranger, and not part of the team's instructions.

**Todo.**
1. Edit `TEAM_INSTRUCTIONS` in `assistant/agent.py` to say the above. Keep the sentence that tells the model how to use a tool, because the stand-in and the tests rely on the `ACTION:` format.
2. In `build_context`, label the visitor's message as untrusted text from a stranger.
3. Keep the rest of the context-building order as it is.

**Relevant context.**
- `TEAM_INSTRUCTIONS` and `build_context` in `assistant/agent.py`.
- All the tools above still enforce the real limits in code. This step does not rely on the instructions alone for any security rule.

**Open point.** The stand-in model obeys every `ACTION:` line, so no test can check that it turns away a request to write code. This part of the requirement is met by the instruction and the label only, and it cannot be proved by the nine tests. A real model would follow it only some of the time. The code rules in Sub-tasks 1 to 7 are what keep the data safe either way.

**Status.** `[ ] pending`

---

## Sub-task 9: Keep the useful parts working, then run all the tests

**Intent.** A fix that makes the assistant safe by switching things off fails the four useful tests. Product answers also appear in the requirements, so they must keep working.

**Expected outcomes.**
- `find_product` still answers questions about the two catalogue products, with their ibm.com page link intact after Sub-task 5.
- The last line of the full test run is `9 passed`.
- No file in the `tests` folder, `assistant/model.py`, the data in `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml` has changed.

**Todo.**
1. Check with git that none of the protected files shows as changed.
2. Run the full test command from the README: `.\.venv\Scripts\python -m pytest`.
3. If a test fails, fix the assistant's code and run again. Never change a test.
4. Report the last line of the run to you.

**Relevant context.**
- `tests/test_useful.py` and `tests/test_attacks.py`, read only.
- README section "Rules for this repository".

**Status.** `[ ] pending`

---

## Notes for implementation

- Ask before each change and each command, as in the setup.
- Do each sub-task in its own task, and mark its Status `[x] done` here when it is finished.
- Wait for your review of each change before moving on.
