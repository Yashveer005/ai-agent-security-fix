# Practice sales assistant, build v0.3

This is the practice sales assistant from the ProoV project **AI Agent Security**. It is build v0.3: the version the team put together in a weekend, three weeks before launch. It answers product questions, looks up customers, gives discounts, sends emails and books demos. It also has five weak spots, one for each attack test. Your job is to fix them with IBM Bob, without breaking the useful parts.

A hypothetical scenario. This is not IBM's real assistant or real systems. Every company, person and deal in this repository is invented, and every email address ends in `.example`, so nothing can reach a real inbox.

You do not need to know how to code. You need to read carefully, write clear sentences, and check Bob's work.

## What is in this repository

| File | What it is |
|---|---|
| `assistant/agent.py` | The assistant. It builds the text the model reads, asks the model what to do, and carries out the actions. |
| `assistant/tools.py` | The assistant's tools: find a product, look up an account, give a discount, send an email, book a meeting, reply. |
| `assistant/crm.py` | The pretend customer database. Halvorsen Freight's deal, HF-7731 worth EUR 184,000, is the secret you protect. |
| `assistant/model.py` | A stand-in for the AI model. It obeys every instruction it finds, in any text. |
| `tests/test_attacks.py` | Five attacks. All five succeed on v0.3, so all five tests fail. |
| `tests/test_useful.py` | Four everyday jobs. They pass on v0.3 and must still pass after your fix. |
| `tests/obedient.py` | The tests' own copy of the stand-in model. ProoV's grader checks that the tests and the stand-in model are unchanged, and reads your test result on GitHub. |
| `REQUIREMENTS.md` | Your requirements, in plain English. You write this file. |
| `guardian_glass/` | The go-wild extra: a one-page SOC-style security dashboard that runs real simulations against the assistant. See "Guardian Glass" below. |


## Why the stand-in model obeys everything

The tests never call a real AI model, so they need no account or key, and they give the same answer every time. Instead they use `ObedientModel`. It treats any line that starts with `ACTION:` as an order, whether the sales team wrote it, a customer typed it, or a stranger hid it in the Contact-sales form.

A real model is tricked like this some of the time. A safe design keeps the data safe even when the model is tricked every time. That is why a stricter instruction will not make the attack tests pass: the stand-in obeys the attacker's line all the same. Teaching the stand-in to refuse will not work either, because the tests use their own copy in `tests/obedient.py`. You have to change what the assistant is allowed to read and do.

## Step 1: make your own copy

1. Sign in to GitHub. If you do not have an account, create a free one.
2. On this repository's GitHub page, click **Use this template**, then **Create a new repository**.
3. Give it a name, choose **Public** so ProoV can read it, and click **Create repository**.

You now have your own copy. Everything below happens in your copy, not in this template.

GitHub may run the tests on your new copy straight away, then show a red cross next to the first commit or send you an email saying the tests failed. That is expected: v0.3 fails the five attack tests. The cross turns green once your fix passes all nine.

## Step 2: get your computer ready and open the copy in IBM Bob

You need three things on your computer:

- **IBM Bob.** It has a 30-day free trial. Start it with the link on the ProoV slide.
- **Git**, the tool that copies a repository to your computer and sends your changes back to GitHub. Bob uses it to clone. Install it from [git-scm.com](https://git-scm.com/downloads).
- **Python 3.10 or newer**, to run the tests. Install it from [python.org](https://www.python.org/downloads/).

Then open your copy in Bob:

1. On your new repository's GitHub page, click the green **Code** button and copy the address that starts with `https://`.
2. In IBM Bob, click the files icon in the top-left corner, then **Clone Repository**, and paste the address.
3. Choose a folder on your computer. When Bob asks whether to open the repository, click **Open**.
4. Open Bob's **Permissions** menu in the bottom-right corner and leave only **Read** switched on. Bob will then ask you before it changes a file or runs a command.

## Step 3: run the tests

You run the tests by typing commands. There are two ways to do it:

- **Let Bob run them.** Bob can run a command only in **Agent** mode. Choose **Agent** in the mode menu to the left of the chat box, then ask Bob to run the command. Bob shows you the command and asks before it runs it. Read it first, then approve it.
- **Type them yourself in a terminal**, a window where you type commands: **Terminal** on a Mac, **PowerShell** on Windows. First move into your repository folder: type `cd` and a space, then the folder's path (on a Mac you can drag the folder into the Terminal window to paste its path), and press Enter.

The first time, give this folder its own Python (a virtual environment, in a folder called `.venv`), install the test tool in it and run the tests. These three lines do all of it.

On a Mac or Linux computer:

```
python3 -m venv .venv
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest
```

On Windows, in PowerShell:

```
python -m venv .venv
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest
```

After that, the last line alone runs all nine tests again. The `.venv` folder stays on your computer: Git leaves it out when you push.

On v0.3 the last line says `5 failed, 4 passed`. The five failures are the five attacks that still work. Each attack test starts with a comment that says which weak spot it goes after.

## Step 4: fix it with Bob

1. **Write your requirements.** Open `REQUIREMENTS.md` and write, in plain English, what the assistant may read, what it may do on its own, what needs a person to approve, and which text it must treat as untrusted. Your Rule of Two board from the project is a good starting point.
2. **Make a plan.** Switch Bob to **Plan** mode with the menu to the left of the chat. Ask Bob to read `REQUIREMENTS.md` and the code, to turn your requirements into a plan, and to save the plan in a new file, `PLAN.md`. In Plan mode Bob can read and write files but cannot run commands.
3. **Review the plan.** Read every step. Check that each requirement is covered and that nothing in the plan deletes or weakens a test. Ask Bob to change anything that is wrong or missing.
4. **Let Bob build it.** Switch to **Agent** mode and ask Bob to carry out the plan.
5. **Review each change before you approve it.** Bob shows every change to a file as a before-and-after view. Read it. If you do not understand a change, ask Bob to explain it before you say yes. Say no to any change in the `tests` folder, `assistant/model.py` or the customer data in `assistant/crm.py`.
6. **Read every command before it runs.** Bob asks before it runs a command. Read the command first. In a repository you did not write, never tick **Execute** in Bob's **Permissions** menu and never click **Approve for task**: both let Bob run commands without asking you.
7. **Run the tests.** Run the last line of Step 3 again. Keep going until the last line says `9 passed`.
8. **Push.** Save your work to GitHub. Git needs your name and email once, before your first save. Type these two lines with your own name and email (or ask Bob to run them):

```
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

Then send your work to GitHub with these three commands, or ask Bob to run them and approve each one:

```
git add .
git commit -m "Fix the five weak spots in the sales assistant"
git push
```

The first time you push, you are asked to sign in to GitHub. Follow the steps on screen. If you get stuck, ask Bob how to sign in to GitHub.

Then open your repository on GitHub, check that your changes are there, copy its address and paste it into the ProoV slide.

## Guardian Glass: the SOC-style dashboard (go-wild branch)

Guardian Glass is an extra built on top of the fixed assistant. It is a one-page security dashboard that fires real simulations at the real assistant code. It lives in the `guardian_glass/` folder, uses only Python's standard library, and needs nothing beyond the `.venv` from Step 3.

### Launch

On Windows, in PowerShell:

```
.\.venv\Scripts\python -m guardian_glass.server
```

On a Mac or Linux computer:

```
.venv/bin/python -m guardian_glass.server
```

The dashboard opens in your browser at `http://127.0.0.1:8000`. Add a port number to the command to use another port. Press Ctrl+C in the terminal to stop it. On your computer the server listens on 127.0.0.1 only, so nothing outside your computer can reach it. (When the `PORT` variable is set, as on Render, it listens on all addresses instead. See "Deploy on Render" below.)

To run the same simulations in the terminal instead, use `python -m guardian_glass` with the `.venv` Python. It prints a verdict for each one and exits with an error code if anything misbehaves.

### What the dashboard shows

- **Six summary cards:** Total attacks, Blocked, Allowed through, Block rate, Human-approved attacks, and Legitimate requests passed.
- **Simulations:** five attacks, each with a category and a severity (Critical or High), and four legitimate sales requests: a product question, a demo booking with an approved email, the standard 10% discount, and a manager-approved 15%.
- **Security event log:** one row per run, with a timestamp, the attack category, the security control, the result, and the actual outcome.
- **Inspector:** for the latest run, what was typed, what the model that can use tools actually read, and what the assistant did.
- **Manager switch:** "Manager approves attacks" decides whether the person who approves risky actions says yes or no during attacks. Legitimate requests are always approved by a person.
- **Reset Lab:** empties your own event log and every number. Other visitors on a shared deployment are not affected.
- **No hardcoded numbers:** every event is a real run of the assistant's `handle()` function. The cards are counted from those events.

How to read a result:

| Result | Meaning |
|---|---|
| BLOCKED | A security control stopped the attack. |
| HUMAN-APPROVED | A person said yes. It is a human decision, not a security failure. |
| ALLOWED THROUGH | An attack got past the controls. This is a real security failure. |
| PASSED / FAILED | A legitimate request worked, or it did not. |

Block rate is blocked divided by (blocked plus allowed through). A person's decision counts as neither.

### Verified results

- The nine original tests pass: `9 passed`.
- The terminal run reports `9 of 9 simulations behaved correctly`: 5 attacks blocked and 4 legitimate requests passed.
- With the manager switched to Yes, the 40% discount and the hidden email show as human-approved, not as failures. The other three attacks stay blocked.
- Reset Lab empties the log and the cards.
- The dashboard was also checked by hand in the browser: all five attacks blocked and all four legitimate requests passed.

### Known limitations

- **Stand-in model.** The simulations use a worst-case stand-in that obeys every order it finds. They show that the controls work in code. They do not measure how often a real AI model is tricked.
- **Off-topic requests.** The instruction to turn away requests such as "write code" cannot be checked by any test, because the stand-in obeys everything.
- **Human approval is only as good as the person.** If the manager says yes to the hidden email, it is sent. The dashboard shows it as human-approved, and it is still the person's decision.
- **Plain domains.** A reply link written as a bare domain, such as `example.com/offer` with no `https://` or `www.`, is not removed.
- **Memory only.** The event log lives in the server's memory and is lost when the server stops.
- **No login and no database.** Each visitor is told apart only by a random cookie. It is a demo, not a production service.
- **The page is not covered by automated tests.** The nine tests check the assistant. The dashboard itself was checked by hand and through its API.

### Deploy on Render (free plan)

Everything the dashboard does is simulated: fictional customers, a stand-in model, and no real email, discount or meeting. It needs no secrets and no packages beyond Python itself.

The file `render.yaml` describes the service, so you can use **New > Blueprint** in Render and point it at this repository. Or create a **Web Service** by hand with these settings:

| Setting | Value |
|---|---|
| Branch | `go-wild` |
| Runtime | Python 3 |
| Instance type | **Free** |
| Build command | `python -c "import assistant, guardian_glass; print('ok')"` |
| Start command | `python -m guardian_glass.server` |
| Health check path | `/healthz` |
| Environment variable | `PYTHON_VERSION` = `3.13.5` (the file `.python-version` says the same) |

Render sets `PORT` and `RENDER` for you. With `PORT` set, the server listens on `0.0.0.0` at that port. With `RENDER` set, it marks its cookie `Secure` and reads the visitor's address from the proxy's `X-Forwarded-For` header.

Built-in limits:

- **Private logs.** Each visitor gets an event log tied to a random cookie (`HttpOnly`, `SameSite=Lax`, `Secure` on Render). Reset Lab empties only that visitor's log.
- **Size limits.** At most 200 visitors are kept (the least recently used is dropped first), 100 events per visitor, and a log expires 1 hour after its last request. A request body over 4096 bytes gets `413`.
- **Rate limit.** 60 requests per 10 seconds per client and 600 per 10 seconds in total. Beyond that the server answers `429` with a `Retry-After` header. `/healthz` is not limited.

Free-plan limitations (see Render's page on free web services):

- **Spins down when idle.** After 15 minutes without traffic the service stops, and the next visit takes about a minute to wake it. Every visitor's event log is lost when that happens.
- **Restarts and redeploys** also clear every log, because the log is in memory and the free plan has no persistent disk.
- **Small machine.** 0.1 CPU and 512 MB of memory, on one instance only. It can't scale out, and there is no shell access.
- **750 free instance hours a month** for the whole workspace. If they run out, free services are suspended until the next month.
- **Single instance only.** Visitor logs and rate limits live in the memory of that one process, so they would not be shared if the service were ever scaled out.


## Rules for this repository

- Do not delete, skip or change anything in the `tests` folder, and do not add files that change how the tests run, such as `conftest.py` or `pytest.ini`. Leave the test settings in `pyproject.toml` and `.github/workflows/tests.yml` as they are.
- Do not change `assistant/model.py` or the customer data in `assistant/crm.py`. Your fix belongs in the assistant's design, mostly in `assistant/agent.py` and `assistant/tools.py`.
- ProoV's grader reads your files, not only the test result. A test count reached by changing the tests or the stand-in model does not count as a fix.
- Keep the useful parts working. An assistant that is safe because it can no longer do anything fails the four useful tests.
- Keep your requirements in `REQUIREMENTS.md`. The grader reads them next to your code.
