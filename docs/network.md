# Every connection AccurateJob makes

English · [简体中文](network.zh-CN.md)

Some of these are automatic, some only happen when you ask for them; a setting that stops the automatic ones doesn't stop what you ask for yourself.

There are no others: no telemetry, no analytics, no crash reports, and the interface loads nothing from the internet. Requests to websites carry the program's name and version (`accuratejob/0.1.0 (personal job search)`), never your name, email or materials. As with any connection, the other side sees your IP address.

| Who is asked | When | What is sent | Turn it off |
|---|---|---|---|
| **Job boards of the companies you read**: the directory that comes with the program and your own list, on Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Workday, BambooHR, Personio, SAP SuccessFactors, Phenom, Avature, Eightfold or the company's own site. For Workday, BambooHR and sites on a company's own address, `robots.txt` is read first, also that of another address they link or forward to | A live run, testing a company's board (interface or `accuratejob ats test`), and every night if you schedule it | The company's board name. **Workday, Phenom, Avature and Eightfold also get your job title search terms** | `ats.directory: false` leaves only your own list. `ats.enabled: false` stops live runs; a board you test yourself is still read |
| **Pages of single jobs** found on those boards | A live run, when two postings may be the same job | Nothing but the page address | `dedupe.resolve_web: false`. It also turns off the automatic look in the next row |
| **Pages of waiting jobs**, to see whether they are still open | Before scoring, at most every 3 days per job, and when you ask | Nothing but the page address | `queue.check_open: false` stops the automatic look. **Check open postings** and `accuratejob check-open` still ask |
| **Links you paste** | When you import them | Nothing but the page address | Don't import links |
| **GitHub** (`api.github.com`) | When you import projects from GitHub | The GitHub username you typed | Don't import from GitHub |
| **GitHub** (`api.github.com`, the latest release of AccurateJob) | When the interface opens, at most once a day, and never before you have read that it does and said OK. Not in the demo, the command line or nightly runs. Without an answer nothing is shown, and it isn't asked again that day | Nothing but the program's name and version | **Turn off** in the note, the switch under System & settings, or `updates.check: false` |
| **GitHub** (`ollama/ollama` releases) | When you choose **Install Ollama** | Nothing about you | Install Ollama yourself |
| **Hugging Face** (`huggingface.co`), or **ModelScope** (`modelscope.cn`) when that doesn't answer, and the servers they forward to | In the macOS app, when you click **Download and use** | Nothing but the file's address and the program's name and version | Use Ollama or another program |
| **Ollama's model library**, through Ollama | When you download a model | The model's name | Use a model you already have |
| **Your local model** on this computer, built-in or in another program (`localhost` only) | Scoring, checks, writing, resume reading, embeddings | Your materials. They stay on this computer | See [without any model](#without-any-model) |
| **Ollama, LM Studio, llama.cpp or Jan** on this computer | The interface asks Ollama whether it runs and which models it has. The others only when you press **Detect** or run `accuratejob setup-model` | Nothing about you | Close those programs. The question goes to `localhost` and nowhere else |
| **Anthropic or OpenAI**, with your own key | Writing, only with a key and the profile `auto`, `hybrid` or `cloud`, and never with a style profile | The posting, the one answer (or the resume bullets and education) a draft is based on, and the stories linked to it. Your name and contact details are not part of that, unless you wrote them there; your name is put under a letter on this computer, after the last request, and taken off again before a letter you confirmed for reuse becomes the base for the next one. Where that can't be told, as in finals learned with an earlier version, the letter is only used here | Profile `local`, or no key. At night also with a key, unless `nightly.allow_cloud: true` |

How often a release file was downloaded is counted by GitHub, as for every project there. This program adds nothing to that count and has no code of its own for counting.

What it refuses:

- **Job sites** (LinkedIn, Indeed, Glassdoor, ZipRecruiter, Monster): no request, and no redirect there is followed.
- **Links that lead inside**: files, this computer and local network addresses in postings or on company pages are not opened. The address a name leads to is checked for every connection, also after a redirect. Through a proxy from your system settings, the proxy looks the name up, so only the written address is checked. A VPN app that answers every name with a made-up address (198.18.x.x) makes all pages look local; use its proxy mode instead.
- **A "local" model somewhere else**: other computers and Ollama's cloud models get no text. A tunnel on `localhost` to another computer can't be detected.

When a request to Anthropic or OpenAI fails, it isn't repeated: that one draft and every later version of it stay on this computer. The next answer or letter is a new text and may be sent again. Sending to the real services has not been tried yet; the tests use stand-ins.

## Without any model

Each profile brings its own models, so `llm.local.backend: none` alone changes nothing while a profile is active. Say it for the profile, in `config/settings.yaml`:

```yaml
model_profiles:
  auto:                              # the profile you use
    llm: {local: {backend: none}}
    embeddings: {backend: tfidf}
```

Scores then come from rules and the materials are your own text. Without `embeddings`, the embedding model would still be asked. An API key in `.env` still lets `auto`, `hybrid` and `cloud` write in the cloud; use `local` there to rule that out too.

## Other programs

Ollama, LM Studio and other model programs are separate software and may connect on their own, for example to look for updates. Your system's proxy settings (`HTTPS_PROXY`) apply to everything except the local model. A link you click opens in your browser.
