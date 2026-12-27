# Changelog

English · [简体中文](CHANGELOG.zh-CN.md)

## 0.2.0 (2026-12-27)

### Upgrading

- Qwen3 4B is the default model now. If you use `qwen3:8b` in Ollama and never chose it under **System → Local model**, choose it there once; a choice you made stays.

### Added

- **AI model in the macOS app:** one click downloads Qwen3 4B or 8B, checks the file and tests the model. It goes on after a broken connection and works offline afterwards. Ollama and the terminal aren't needed; those who use Ollama, LM Studio or another program can go on doing so, under **Advanced**.

### Changed

- **Recommended model:** Qwen3 4B, for its smaller download and higher speed. Qwen3 8B is the more accurate choice.

- **Dashboard:** the first page has one main action, **Start matching**, with the best matches below it. Progress shows in the same place. Run options and the search terms open from buttons.
- **Analysis:** the dashboard and each job page show small charts: how scores are spread, which skills you have, what a score is made of, and how far applications got. Press a chart to read the numbers, jobs and skills behind it. A chart without data isn't shown.
- **First start:** a few steps lead to the first run: the AI model (in the macOS app), upload, check, start matching.
- **Menu:** a quiet column along the left edge that you can hide. The four sections open one at a time, and your own materials are at the bottom under your name. Appearance and workspace moved into the ⚙ menu.
- **Light theme:** plain white with thin lines and one blue, without the coloured background. The dark theme keeps its look.
- **Writing:** letters, answers and writing samples are edited in a normal reading font with more room. Only settings, code and logs keep a fixed-width font.
- **Job page:** materials come first. The score's reasons open from the charts at the top; the posting, the record of steps and the raw details have tabs of their own, and what to check before you apply stays next to them.
- **Less text:** explanations are gone or much shorter on every page, and settings, rules and logs stay closed until you open them.

### Known limits

- The built-in model comes with the macOS app only, for Apple silicon. On Linux and from the source, use Ollama, LM Studio or another program, or build the same program with `scripts/build_llama.py`.
- Qwen3 4B makes more mistakes than 8B when it compares a job with your experience. In one small comparison it missed the degree in the sample profile and took a line about SQL reports for Snowflake experience. The program's own rules check every sentence with either model.
- The model files come from Hugging Face or ModelScope. Where both are blocked, only Ollama or another program helps.
- A job whose materials were prepared before the AI model was ready keeps them, with a score from rules. Jobs that were only scored are scored again on the next run. Let the download finish before you start matching.
- The macOS app is not notarized by Apple, so macOS blocks its first start until you allow it.
- What is listed [for 0.1.0](#known-limits-1) still holds.

## 0.1.0 (2026-12-27)

The first public release. "Changed" and "Removed" compare it with the version on `main` before pull request 3, for people who used that.

### Upgrading

- Old databases are upgraded when opened. The first live run may move old waiting jobs to "Closed"; set a job's status back to reopen it.
- Install again with `pip install -e ".[dev,ui,cloud]"`: the `scrape` extra is gone.
- Letters written by an older version can't be exported until the job is run again or you edit them.
- An answer that an older version learned from your edits may hold a name you had then. If it looks like that, it isn't sent to a cloud service until you put [Your Name] in its place in the answer bank. Two words with capitals, such as Google Sheets, count too.
- For an old application only the current status is known: add an interview that came before a rejection by hand on the job page.
- A model on another computer in your home no longer works; it has to run on this one.

### Added

- A directory of 1502 companies with public job boards, on by default, and `accuratejob ats merge` to add a list.
- Career sites on SAP SuccessFactors, Phenom, Avature and Eightfold, next to the nine systems read before.
- Several companies are read at the same time (`ats.companies_at_once`, 12). The pause between two requests to one address stays, and after "too many requests" all companies on the same servers wait.
- The robots.txt of a company's own career site, of Workday and of BambooHR is read first, and that of every other address such a site links or forwards to. What it shuts out isn't read, and the run says so.
- A job page that can't be read no longer costs you the company's other jobs, and a page this program doesn't understand is reported instead of counting as "no jobs".
- Cloud writing with your own Claude or OpenAI key (System → Cloud writing, `accuratejob setup-cloud`).
- Resume and cover letter as Word or PDF.
- A record of every application step with dates and notes, and follow-up reminders.
- Waiting jobs are checked and closed ones leave the queue.
- `accuratejob nightly`, off until you schedule it.
- A form for search terms, places, filters and companies, and a clean-up that lists files before it deletes them.
- A note when there is a newer version. Once a day the interface asks GitHub; it tells you so first and waits for your OK. It never downloads or installs anything, and one click turns it off.
- Qwen3 4B as the choice for speed and for computers with less memory. Qwen3 8B stays the recommended model. The setup page suggests a size by memory and says when other programs hold too much of it.
- The PolyForm Noncommercial 1.0.0 licence. Free for noncommercial use; this is source-available, not open source.

### Changed

- **Facts:** each sentence a model writes needs a line of your own materials that backs it. The program checks the quote itself, and what it can't confirm is taken out or marked for you. No such check is perfect, so read each draft before you send it. Two true lines don't add up to a third: each action, with its object and for whom, has to stand in one line of yours.
- **Filters:** a job is dropped only when the posting clearly rules you out. Unclear requirements and empty profile fields become a note. Work permits and citizenship for Canada and the US are compared with your profile. When a posting names several levels or several ways in, the lowest counts.
- **Employers:** when a company's job board also has the jobs of its other companies (Danaher's has those of Beckman Coulter), a job gets the name of the company that hires. If the posting leaves that open, you are asked before a letter names one.
- **Settings:** a choice that ends in an error leaves the file, its backups and the models in use as they were, and a wrong value in a model profile is refused by its name.
- **Scores:** without evidence a score is at most 2, and a job the model failed on is scored again next time.
- **Local models** must run on this computer. Qwen3 8B is recommended; others work, without a promise about quality.
- **Cloud models** get the posting, the one text a draft is based on and the stories linked to it, and nothing once a style profile exists. After a failed call that one draft and its later versions stay on your computer. Your name from the profile is added there, after the last request, and comes off again before a letter is reused for another job.
- **macOS app:** quitting it also stops the Ollama it started, which used to stay in memory. That holds too when you quit while Ollama is just starting, and for the `run` and `nightly` commands when you log out or shut down.
- **A run says what it is doing:** how many companies it has read, which job it scores or prepares, and at the end which of your own companies, or how many of the directory, couldn't be read.
- **Clear messages instead of a traceback** when Ollama or the model is missing, an API key is refused, there is no internet, your profile isn't filled in, a file isn't there or a settings file has a typing mistake. Without internet a run stops after 8 companies.
- **Ollama starts by itself** for every command that uses the model, for reading a resume and for the style profile, not only for runs, and stops afterwards. `accuratejob models --check` counts `auto` as working with a local model alone.
- **Commands:** `setup-cloud`, `setup-model` and `ui` change the file you name with `--config`, and `setup-cloud` says when the current profile doesn't use what you saved.

### Removed

- Reading job sites. LinkedIn, Indeed, Glassdoor, ZipRecruiter and Monster get no request, whatever the settings say. JobSpy is gone.
- The `offline` profile. Settings that name it use `local`. A profile of your own with this name keeps its local model, but it uses no cloud service either.

### Security

- Your key is read from `.env` only. Logs, reports, the interface and other programs don't get it, and settings with a key in them, or with the same name twice, can't be saved or copied into a backup. A wrong `matching.skill_priority_weights` is an error instead of quietly becoming the default.
- Links on job pages can't open files, this computer or local network addresses, also when a public name leads there. Through a system proxy only the written address can be checked.
- The profile `local`, and every night without `nightly.allow_cloud: true`, use no cloud service, whatever other settings say.

### Known limits

- Writing with the real Claude and OpenAI services has not been tried; the tests use stand-ins.
- The macOS app is not notarized by Apple, so macOS blocks its first start until you allow it.
- What a sentence adds to your own words is judged by rules about wording, and rules miss some wordings, above all when a detail moves to another thing in the same sentence. On a fixed set of 239 false rewordings from five reviews none reaches a file, but the rules were corrected with that set. Read each draft before you send it.
- The same goes for the filters: of 335 suitable postings in that set none is dropped wrongly. Postings worded in other ways can be, so look through "Filtered" now and then.
- A small town in small letters beside "Hybrid", such as "Hybrid (guelph)", is shown together with the company's offices, because the program can't tell it from words such as "as agreed".
- The fact check is strict: true sentences in new words are sometimes left out, such as "I wrote KPI reports every week" for "weekly KPI reports" or "I prepared reports" for "… to prepare reports". Without a graphics card one answer of the model took about two minutes on 4 processor cores, and a job with full materials needs many: let such a run work overnight.
- A small local model sometimes adds true but unrelated sentences from your profile to a short answer. Such drafts say "Needs review"; delete what doesn't belong.
- A question to the employer in a letter may assume something the posting doesn't say. The fact check covers what a letter says about you, not about the company; read it before you send it.
- If the local model doesn't finish while your style profile is built (it has 5 minutes), only the statistics are saved, and the interface doesn't say so. Drafts use the statistics, so this changes only the description you see; build it again to get one.
- The filters and lists are made for jobs in Canada and the US.
- "San Francisco, CA" is California and "Regina, SK, CA" Canada. A small Canadian town written as "Town, CA", without province or postal code, isn't found by a search for Canada; add the town to the places.
- A job that a Phenom site lists in another place, though it can be done remotely, is recognized only by opening it. At most 40 such jobs of a company are opened in a run.
- Which company hires is read from the posting. A board that never says that a job is for another company of the group can't be told apart; read the posting before you send a letter. When the posting and its data name different companies, the letter keeps the name of the board's owner and asks you to confirm it; that can also happen when the other name is only the owner's legal name.
- Of a SmartRecruiters board only the first 2,000 jobs of its list are looked at.
- Reading the whole directory takes about an hour. One run with the default settings took 56 minutes and got an answer from 1,418 of the 1,502 boards, most of them without a job that matched. It was one run by the author, on an earlier commit of this version. Nearly half are on Greenhouse, which asked twice to go slower, and the program then waits longer between its requests. The time named at the start of a run doesn't count that, so it can be too short. The run says how far it is. `ats.directory: false` reads only the companies you added.
- A career site whose robots.txt shuts out its first page is left alone even when it allows the pages below, so its jobs are missing. The message names the page.
- 75 job boards of the directory (58 on Workday and 17 on BambooHR) were confirmed when the list was compiled, but this program has not read them yet: the test machine's network blocks them. A run says at its end how many boards couldn't be read, and which were read only in part. Anduril and SpaceX are in the directory, too, but their lists of jobs are larger than the 30 MB this program takes from one page, so they can't be read for now. Seven boards on Workable were not read in that run either, because Workable answered "too many requests".
- Boards on Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee and Personio are read through the interfaces that these systems publish for job lists, without looking at robots.txt. When one of them asks to wait more than 10 minutes, its companies are left for the next run; how long it asked for is kept in `output/state/waits.json` (on a full or read-only disk only the current run knows), so a run started right after it, or already under way, asks for nothing there. More than 30 days are kept as 30. SmartRecruiters allows its interface only to LinkedIn's bot, so the directory has none of its boards; one that you add yourself is still read.
- The summary of a run writes "1 companies" when one company was read only in part, and names at most ten of them; a "…" is the only sign that there are more. The count itself is right.
- Oracle, iCIMS, Taleo and Jobvite career sites can't be read as a whole. Import single jobs from them by their link.
- Files must be saved as UTF-8. With a damaged database a command still ends with Python's own error text.
- Windows is not supported.
