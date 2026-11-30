# IG Research

**Study the Instagram creators you look up to: their best videos, their hooks and how they edit.**

You give IG Research a list of Instagram accounts. It pulls their Reels and shows which ones did far better than usual. It writes out what was said in each video, then finds:

- **The outliers.** Reels that got 2x, 5x or 10x that creator's normal views. Those are the ones worth studying.
- **The hook.** The exact first line, the type of hook, and a fill-in-the-blanks template you can reuse.
- **The rehooks.** Lines in the middle of the video that pull viewers back in, and when they happen.
- **The editing style.** How many cuts, how long each shot lasts, and how fast the edit feels, for each video and each creator.
- **Takeaways for you.** Three ideas for using what worked in your own content.

It runs on your own computer. Your lists, notes and results stay on your computer.

![A Reel broken down: hook, rehooks, structure and editing](docs/screenshots/reel-detail.png)

---

## What you need

| | Cost | Needed? |
|---|---|---|
| A Mac or Windows computer | | Yes |
| **Python** (free software the app runs on) | Free | Yes. Step 2 shows how to get it |
| **Apify** account (pulls the Reels from Instagram) | Free plan includes $5 of credit every month. That covers about 1,900 Reels | Yes |
| **Anthropic** account (Claude, the AI that breaks down hooks and editing) | Pay as you go. About 2 to 5 cents per video. $5 lasts a long time | Optional, but it is the best part |

Without the Anthropic key, you still get outlier scores, full transcripts and editing stats. The AI breakdowns need the key.

---

## Setup on a Mac (about 15 minutes, only once)

### 1. Download the app

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Open your **Downloads** folder and double-click the ZIP to unzip it.
3. Move the `ig-research` folder somewhere easy to find, like your **Documents** folder.

### 2. Install Python

1. Go to [python.org/downloads](https://www.python.org/downloads/).
2. Click the big yellow **Download Python** button.
3. Open the file you downloaded and click **Continue** through the installer until it says it is done.

### 3. Start the app

1. Open the `ig-research` folder and double-click **`start-mac.command`**.
2. **The first time, your Mac will probably block it.** You may see a message like *"Apple could not verify start-mac.command is free of malware"*. That happens with any app that isn't from the App Store. To allow it:
   - Click **Done** (or **OK**) to close the message.
   - Open **System Settings**, then **Privacy & Security**.
   - Scroll down. Next to *"start-mac.command was blocked"*, click **Open Anyway**, then enter your Mac password.
   - (On older Macs: right-click the file, choose **Open**, then click **Open** again.)
3. A black Terminal window opens. **The first time it installs what it needs, which takes a few minutes.** Leave it alone until your browser opens the app.

> **Keep the Terminal window open while you use the app.** Closing it stops the app. Next time, just double-click `start-mac.command` again. It opens in a few seconds.

<details>
<summary>Double-clicking does nothing, or says "permission denied"?</summary>

1. Open the **Terminal** app (press Cmd + Space, type `Terminal`, press Enter).
2. Type `bash ` (the word bash, then a space). Don't press Enter yet.
3. Drag `start-mac.command` from the folder into the Terminal window, then press **Enter**.
</details>

### 4. Add your keys

A "key" is like a password that lets this app use a service on your account. You copy it from that service's website and paste it into the app. The app shows you where on the **Settings** page, but here are the steps too:

**Apify key (required)**
1. Sign up for free at [apify.com](https://console.apify.com/sign-up).
2. Go to [Settings → API & Integrations](https://console.apify.com/settings/integrations).
3. Click the copy button next to **Personal API token**.
4. In IG Research, open **Settings**, paste it into the Apify box and click **Save keys**.

**Anthropic key (for AI breakdowns)**
1. Sign up at [console.anthropic.com](https://console.anthropic.com/).
2. Go to **Billing** and add credit. $5 is plenty to start.
3. Go to [API Keys](https://console.anthropic.com/settings/keys) and click **Create Key**. Give it any name.
4. **Copy it right away.** It is only shown once.
5. In IG Research, open **Settings**, paste it into the Anthropic box and click **Save keys**.

Your keys stay in a file called `.env` inside the app folder. Never share that file or post your keys anywhere.

### 5. Tell it about you

Still on **Settings**, scroll down to **Persona**. Replace the examples with your own niche, audience and style, then click **Save settings**. The AI uses this to make its takeaways fit you.

---

## Setup on Windows

Same as the Mac steps, with these differences:
- In step 2, **tick "Add python.exe to PATH"** on the first screen of the Python installer.
- In step 3, double-click **`start-windows.bat`**. If Windows shows *"Windows protected your PC"*, click **More info**, then **Run anyway**.

---

## How to use it

1. **Accounts.** Paste the Instagram handles you want to study (like `@creatorname`, or a link to their profile). You can paste several at once. Start with 5 to 10.
2. Click **Refresh**. It shows what the pull will cost before anything runs. The first pull grabs each new account's last 40 Reels. Later refreshes grab the newest 15.
3. Wait a bit. The app transcribes each video and measures its cuts, best performers first. Progress shows in the top bar. The first time, it also downloads the speech-to-text model (about 460 MB).
4. **Feed.** Sort by **Outlier score** to see each creator's biggest hits. Click a Reel to open it.
5. Click **Break down** (or press **B**) to get the AI analysis: hook, rehooks, structure, editing style and takeaways.
6. Press **S** to shortlist the ones you love. Use the **My Notes** tab to write down visual hooks, on-screen text and editing tricks you notice.
7. **Hooks** and **Rehooks** collect every hook and rehook you've broken down in one place. Copy a hook template and fill in the [brackets] with your topic.

### What the numbers mean

- **Outlier score.** This Reel's views divided by the creator's typical views (the median over the 90 days before it). **3x** means it got three times their normal views. "approx" means there wasn't much history yet.
- **ER (engagement rate).** Likes plus comments, divided by views.
- **Editing pace.** Based on the average time between cuts:
  - *Very fast*: under 1.5 seconds
  - *Fast*: under 3 seconds
  - *Medium*: under 6 seconds
  - *Slow / long takes*: 6 seconds or more

  Only hard cuts are counted. Zooms, text pop-ups and transitions inside one shot are not.
- **Fresh Reels** (under 3 days old) are still gaining views, so a low score on them means "not yet". Check again after the next refresh.

### Costs at a glance

| What | Price |
|---|---|
| Pulling Reels (Apify) | About $0.0026 per Reel. 10 accounts × 40 Reels ≈ $1.05 the first time, then ≈ $0.40 per refresh |
| Transcripts + editing stats | Free (runs on your computer) |
| AI breakdowns (Anthropic) | About 2 to 5 cents each. You choose which Reels to break down |

The Refresh button warns you before you go over Apify's free $5 for the month.

---

## Questions and fixes

| Problem | What to do |
|---|---|
| Mac says it can't verify the file | See step 3 above (**Privacy & Security → Open Anyway**) |
| "Python is not installed yet" | Install Python (step 2), then double-click the start file again |
| Setup stopped with an error | Check your internet, then double-click the start file again. Still stuck? Delete the hidden `.venv` folder in the app folder (on a Mac, press **Cmd + Shift + .** to show hidden files) and try again |
| "No Apify key yet" | Paste it on the **Settings** page |
| "Anthropic API key was rejected" | Make a new key at [console.anthropic.com](https://console.anthropic.com/settings/keys) and paste it in Settings |
| "lacks permission (is billing set up?)" | Add credit under **Billing** in the Anthropic console |
| The Instagram video player is blank | Some Reels block embedding. Click **Open on Instagram** |
| Transcription skipped with "link expired" | Instagram video links expire after a while. Click **Refresh** on the Accounts page and they'll be retried |
| The page won't load | Make sure the Terminal window is still open. If you closed it, double-click the start file again |
| "already running" | The app is already open in another window. Close it there first. If the computer crashed, wait 5 minutes |
| Want to try it before getting keys? | In Terminal, in the app folder: `.venv/bin/python igr.py demo` shows the app with sample data |

## Updating

Download the new ZIP, unzip it, and copy your `.env` file, `data` folder and `notes` folder from your old `ig-research` folder into the new one. If you used `git clone`, run `git pull` instead. The start file installs anything new by itself.

---

## For the technically curious

- Plain Python with no web framework (standard library HTTP server and SQLite), plus a vanilla HTML/JS front end in `web/`.
- Reels come from the [`apify/instagram-reel-scraper`](https://apify.com/apify/instagram-reel-scraper) actor through Apify's REST API.
- Transcription uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) locally. The model size can be changed in Settings. Models download to `~/Library/Application Support/igr/models` (Mac) or `%LOCALAPPDATA%\igr\models` (Windows).
- Cut detection uses ffmpeg's scene-change filter (bundled through `imageio-ffmpeg`, so nothing extra to install).
- AI breakdowns call Claude through the official `anthropic` Python SDK. The default model is `sonnet` (Claude Sonnet 5.5); `opus` and `haiku` also work, or any full model ID. If you have [Claude Code](https://claude.com/claude-code) installed and signed in, the app uses it automatically when no API key is set.
- Everything you create lives in `data/` (database and thumbnails) and `notes/` (markdown copies of every breakdown, plus Hook and Rehook libraries you can open in Obsidian or any notes app). Both are git-ignored.
- Command line: `python igr.py --help` (serve, refresh, transcribe, breakdown, notes, demo).
- Tests: `cd tests && ../.venv/bin/python -m unittest discover -s .`

## License

MIT. See [LICENSE](LICENSE).
