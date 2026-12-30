<p align="center">
  <img src="assets/vitatrace.png" width="144" height="144" alt="VitaTrace logo: two leaves forming the letter V">
</p>

<h1 align="center">VitaTrace · 生息</h1>

<p align="center"><a href="README.md">简体中文</a> | <strong>English</strong></p>

<p align="center">
  <strong>A personal health journal and follow-up assistant for Dots</strong><br>
  Record how you feel through conversation, and pick up where you left off at the next check-in.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#scheduled-check-ins">Scheduled check-ins</a> ·
  <a href="#privacy-and-data-management">Privacy and data management</a> ·
  <a href="vitatrace/references/protocol.md">Command reference</a>
</p>

## How VitaTrace follows up on a symptom

You can begin with "My tooth hurts today." VitaTrace records only the description you confirm in your local profile. If scheduled check-ins are enabled, it prioritizes unresolved symptoms the next time you enter a private conversation.

> **VitaTrace** Does that tooth still hurt today?
>
> **You** Much better, but it still hurts a little when I eat.
>
> **VitaTrace** I'll record "less painful than yesterday, still hurts when eating" and check on that tooth next time. Is that accurate?

The change is recorded as **improved**. VitaTrace closes this follow-up only when you explicitly confirm that the pain has stopped. Days without a response are marked as unknown.

| Scenario | What VitaTrace does |
| :--- | :--- |
| Create a profile | Start with a conversation or a de-identified report; record basic information, medical history, symptoms, medication, allergies, and tests as needed. Any item can be skipped. |
| Lifestyle profile | Maintain 16 independently confirmed fields for diet, exercise, sleep and daily routines with dated history; unknowns remain blank, and existing profiles need not be recreated. |
| Verify reports | Display dates, excerpts, and sources item by item; save only what you confirm. Distinguish self-reports, clinician documents, and unverified excerpts. |
| Ongoing follow-up | Prioritize one symptom per check-in, retaining its historical changes. Skip routine check-ins if you have already recorded how you feel that day. |
| Review trends | View daily reports or records over the last 7 or 30 days. Summaries include symptom changes, record IDs, missing days, and pending follow-ups. |

## Quick start

### 1. Install the local Skill

Python 3.11 or later is required, with built-in SQLite support for `serialize` and `deserialize`. These examples use PowerShell 7. Run them at the repository root in the Python environment used by the local host.

```powershell
python -B -m pip install --no-cache-dir -r vitatrace/requirements.txt
```

Copy the entire [`vitatrace/`](vitatrace/) directory to your local Skills directory, preserving the relative locations of `SKILL.md`, `scripts/`, and `references/`. With Codex's default directory, the entry point should be `~/.codex/skills/vitatrace/SKILL.md`. If already installed, try it in a new session.

> Use $vitatrace to explain the profile setup process without recording anything yet.

### 2. Configure private storage

Before saving for the first time, have a trusted local launcher provide these environment variables to the process. Keep the key in a credential store rather than writing it into conversations, scripts, or repositories.

| Environment variable | Requirement |
| :--- | :--- |
| `VITATRACE_HOME` | Absolute path to an existing private directory outside Git repositories, public directories, and synchronized drives. |
| `VITATRACE_PROFILE` | Anonymous identifier for the current member. Confirm the target profile before switching members. |
| `VITATRACE_KEY` | Random 32-byte key represented as 64 hexadecimal characters. Store separately from backups. |

If a private input channel is not yet available, start with the [synthetic-data example](#local-verification).

### 3. Finish initial profile setup

After agreeing to save, confirm your time zone and choose to begin with a conversation, a report, or both. VitaTrace reads back the information to be saved before completing setup. You can correct descriptions, skip unknown items, or continue another time.

Reports support labeled text and structured excerpts. Images and scanned PDFs require authorized local recognition capability provided by the host. The CLI does not proactively scan files or call online recognition services.

## Scheduled check-ins

**Profile setup and scheduled check-ins require separate authorization.** Installing the Skill or completing a profile does not automatically send messages. You can specify local time and intervals, such as "Check in at 9 every evening, unless I've already recorded something that day."

1. **Save preferences.** Confirm time, time zone, interval, and delivery channel, then use `schedule` to save local settings.
2. **Dry run.** In the Skill directory with environment variables configured, run `python -B scripts/dots.py --dry-run`. `due` indicates that a check-in is due; `quiet` indicates no message this time. A dry run does not consume the day's reminder slot.
3. **Register a schedule.** Confirm the host can execute commands locally and remain silent when output is empty. Configure `--claim` according to the [scheduling protocol](vitatrace/references/protocol.md#dots-定时接入), then verify the recipient and next run time in Scheduled.

A notification shows only "Is now a good time to chat for a moment?" Once a private conversation begins, `recall` loads symptoms requiring follow-up that day. If the device comes back online within three hours of the agreed time and still on the same day, one catch-up check-in is possible. Once claimed for the day, the prompt is not resent even if delivery fails.

Use `pause`, `resume`, or `stop` to suspend, resume, or revoke check-ins, and update the host schedule accordingly. The CLI does not remain running in the background. For local access and schedule management, see [OpenAI's guide to getting started with your Dot](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot).

## Privacy and data management

VitaTrace's local CLI processes SQLite data in memory and encrypts it with AES-256-GCM before writing to disk. One trusted account may manage multiple profiles; different accounts should use separate directories and keys.

| Operation | Data behavior |
| :--- | :--- |
| Correction and deletion | `edit` marks a correction by the user. Deleting a symptom with `delete` also removes its related follow-ups. |
| Export and backup | `export` outputs plaintext JSON, to be sent only to a trusted local destination. `backup` generates an encrypted `.vt` file. |
| Restore | `restore` writes only to an empty profile and requires the original key and profile identifier. Check-ins require new authorization after restoration. |
| Erase a profile | `erase` clears the current profile. Existing backups, previous exports, chat history, and host schedules must be handled separately. |

> [!IMPORTANT]
> Encryption protects local storage. Chat, terminal logs, and host processes may encounter plaintext. Windows users also need to restrict directory access. Do not provide real health information to unauthorized cloud sessions or logged command lines.

### Medical boundaries

VitaTrace is for recording and communication only. It cannot diagnose, prescribe, adjust doses, or replace emergency care. Keyword checks can miss relevant symptoms or produce false alarms. Safety prompts reference NHS guidance on [chest pain](https://www.nhs.uk/symptoms/chest-pain/), [shortness of breath](https://www.nhs.uk/symptoms/shortness-of-breath/), and [toothache](https://www.nhs.uk/symptoms/toothache/); lifestyle suggestions reference the [CDC sleep guide](https://www.cdc.gov/sleep/about/index.html). No internet connection is used at runtime.

## Local verification

Open a separate PowerShell 7 session at the repository root. Tests use fictional records, random keys, and an isolated temporary directory; a real profile is not required.

```powershell
$env:VITATRACE_TEST_ROOT = 'D:\Codex\VitaTrace-tests'
New-Item -ItemType Directory -Force $env:VITATRACE_TEST_ROOT | Out-Null
$env:TEMP = $env:VITATRACE_TEST_ROOT
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
python -B -m unittest discover -s tests -v
```

<details>
<summary>CLI example · Create a profile, record toothache, dry-run a check-in, and generate a daily report</summary>

Continue in the same test session. The key below is valid only for this session; do not use it for real profiles. The dry run should return `due: true` and `deliver: false`, and the daily report should show the toothache still pending follow-up.

```powershell
$env:VITATRACE_HOME = (New-Item -ItemType Directory (Join-Path $env:VITATRACE_TEST_ROOT (New-Guid))).FullName
$env:VITATRACE_PROFILE = 'demo'
$env:VITATRACE_KEY = python -B -c "import secrets; print(secrets.token_hex(32))"
$cli = 'vitatrace/scripts/vita.py'
'{"op":"init","profile":"demo","consent":true,"zone":"Asia/Shanghai","event":"a"}' | python -B $cli
'{"op":"add","profile":"demo","event":"b","kind":"symptom","day":"2026-04-02","value":"牙痛"}' | python -B $cli
'{"op":"finish","profile":"demo","event":"c","confirm":true}' | python -B $cli
'{"op":"schedule","profile":"demo","event":"d","time":"09:00","authorize":true}' | python -B $cli
'{"op":"tick","profile":"demo","dry_run":true,"at":"2099-01-01T09:10:00+08:00"}' | python -B $cli
'{"op":"report","profile":"demo","end":"2026-04-02"}' | python -B $cli
```

</details>

**Verified:** Windows, Python 3.13.7, SQLite 3.50.4, cryptography 46.0.5, and tzdata 2025.3. All 14 [synthetic tests](tests/test_vita.py) passed, covering end-to-end CLI workflows, concurrent deduplication, daylight saving time, late entries, attachment confirmation, incorrect keys, editing and deletion, and recovery from corrupted backups. Skill structure validation passed.

**Dots cloud verification:** Linux, Python 3.12.16, SQLite 3.55.0, cryptography 50.0.0. All 14 synthetic tests passed in an isolated private test directory outside Git. For cloud deployment, scheduled tasks can call the verified Skill entry point directly. If the default Skills directory is read-only, use an independent user directory and specify the entry point explicitly, without relaxing profile-directory security checks. Real scheduled-task registration has been verified; it remains silent until user authorization and initial profile setup are complete.

**Not yet verified:** Processing real medical documents, OCR accuracy, actual background wake-up and message delivery, or long-term persistence of cloud profiles.

## Design references

VitaTrace's code, protocol, and test examples were written independently. The following licenses apply to their respective reference projects.

- [MediWise](https://github.com/JuneYaooo/mediwise-health-suite) · [MIT](https://github.com/JuneYaooo/mediwise-health-suite/blob/HEAD/LICENSE)<br>
  References for local SQLite profiles, attachment confirmation, and the [health-item follow-up lifecycle](https://github.com/JuneYaooo/mediwise-health-suite/blob/af1f8d8cdff1545cb7e83516bcc3c1028e8dfff0/mediwise-health-tracker/scripts/health_memory.py).
- [Health Skill](https://github.com/googlarz/health-skill) · [MIT](https://github.com/googlarz/health-skill/blob/HEAD/LICENSE)<br>
  Reference for [conversational profile creation and daily check-ins](https://github.com/googlarz/health-skill/blob/HEAD/SKILL.md).
- [Tula](https://github.com/realactivity/tula) · [Apache-2.0](https://github.com/realactivity/tula/blob/HEAD/LICENSE)<br>
  References for [private workspaces and channel isolation](https://github.com/realactivity/tula/blob/3192a76c24fc83701a5e5394c02567e3af6cc659/docs/security-model.md), daily summaries, and long-term changes. Upstream health-records and wren retain MIT terms; trademarks are separate.

## Licenses and third-party dependencies

The original software code, documentation, and tests are released under the [MIT License](LICENSE). This license does not grant rights to brand logos, trademarks, or third-party works. The design references above remain under their respective licenses.

Runtime dependencies are installed separately by the user; releases do not bundle third-party dependencies or real health data:

- [cryptography](https://github.com/pyca/cryptography/blob/main/LICENSE): Dual-licensed under Apache-2.0 or BSD-3-Clause.
- [tzdata](https://github.com/python/tzdata/blob/master/LICENSE): Apache-2.0; its IANA time zone data is distributed under the original terms.

---

<p align="center">
  <a href="vitatrace/SKILL.md">Conversation guidelines</a> ·
  <a href="vitatrace/references/protocol.md">CLI and scheduling protocol</a> ·
  <a href="tests/test_vita.py">Tests</a>
</p>
