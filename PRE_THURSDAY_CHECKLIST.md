# RoofBot Pre-Thursday Checklist

Everything you need to prepare before Thursday (Phase 1 build day).

---

## ✅ What You've Already Done (This Week)

- [x] Installed Homebrew
- [x] Installed Python 3.11
- [x] Installed Git
- [x] Installed VS Code
- [x] Created `roofbot` folder
- [x] Created Python virtual environment (`venv`)
- [x] Created `.env` file with API keys
- [x] Got Twilio account + phone number
- [x] Got Anthropic API key

---

## 📋 Before Thursday: Setup Preparation (30 minutes)

### Step 1: Create GitHub Account
- [ ] Go to [github.com](https://github.com)
- [ ] Sign up (free)
- [ ] Verify email
- [ ] Note your username (e.g., `hadis-tech`)

### Step 2: Create GitHub Repository
- [ ] Log into GitHub
- [ ] Click **+** (top-right) → **New repository**
- [ ] **Name:** `roofbot`
- [ ] **Description:** "AI-powered intake system for roofing contractors"
- [ ] **Visibility:** Public (so you can show it to others)
- [ ] **Do NOT** initialize with README/gitignore (we have these)
- [ ] Click **Create repository**
- [ ] Copy the HTTPS URL (looks like: `https://github.com/YOUR_USERNAME/roofbot.git`)

### Step 3: Prepare Your Local Folder
In VS Code, in your `roofbot` folder:

- [ ] Open Terminal (in VS Code: Ctrl+` or Cmd+`)
- [ ] Verify you're in `roofbot` folder: `pwd` should show `.../roofbot`
- [ ] Verify virtual environment exists: `ls -la` should show `venv/` folder
- [ ] Verify `.env` file exists and is filled in (check all 4 keys)

### Step 4: Copy the Updated setup.py
The latest `setup.py` I created includes:
- Git initialization
- GitHub integration
- Logging setup
- Makefile with git shortcuts

**You need to replace your old setup.py with the new one.**

Go to [this file I created](/home/claude/setup_with_github.py) and copy the entire content.

In VS Code:
- [ ] Open `roofbot/setup.py` (if it exists from before)
- [ ] Delete all content
- [ ] Paste the new setup.py code
- [ ] Save (`Cmd + S`)

If you don't have setup.py yet:
- [ ] Right-click in left sidebar → New File
- [ ] Name it `setup.py`
- [ ] Paste the new setup.py code
- [ ] Save

---

## 🚀 Thursday Morning: The Full Setup (Takes ~15 minutes)

When you're ready Thursday, do this in Terminal:

```bash
# Navigate to your roofbot folder
cd ~/roofbot

# Activate virtual environment
source venv/bin/activate

# You should see (venv) in your prompt

# Run the setup script
python3 setup.py
```

This will:
1. ✅ Create all folders
2. ✅ Create all config files
3. ✅ Install Python dependencies
4. ✅ Initialize Git repository
5. ✅ Create initial commit

You'll see lots of ✓ checkmarks, then final instructions.

---

## 🔗 Thursday: Link to GitHub (Takes ~2 minutes)

After `setup.py` completes, you'll have a local Git repo. Now link it to GitHub:

```bash
# Replace YOUR_USERNAME and YOUR_URL with actual values
git remote add origin https://github.com/YOUR_USERNAME/roofbot.git

# Set main as the default branch
git branch -M main

# Push your code to GitHub
git push -u origin main
```

That's it! Your code is now on GitHub.

Verify: Go to `https://github.com/YOUR_USERNAME/roofbot` in your browser. You should see your files!

---

## 📁 After Thursday: Your Project Structure Will Look Like This

```
roofbot/
├── venv/                          # Virtual environment
├── .git/                          # Git repo (hidden)
├── .github/
│   └── workflows/
│       └── python-app.yml        # CI/CD (future)
├── src/
│   ├── __init__.py
│   ├── app.py                    # (You'll create this)
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── claude_handler.py     # (You'll create this)
│   │   └── photo_handler.py      # (You'll create this)
│   └── utils/
│       ├── __init__.py
│       ├── logging.py            # (Created by setup.py)
│       └── state_manager.py      # (You'll create this)
├── config/                        # (For later)
├── tests/
│   └── __init__.py
├── client_states/                # JSON files per client
├── logs/                         # Log files (auto-created)
├── .env                          # Your secrets (git ignored)
├── .env.example                  # Template for others
├── .gitignore                    # Git ignore rules
├── README.md                     # Project docs
├── Makefile                      # Shortcuts
├── requirements.txt              # Python dependencies
└── setup.py                      # (This setup script)
```

---

## 🧠 What's Ready for Thursday (Knowledge)

You don't need to memorize this, but know it exists:

- **Logging Guide** (`LOGGING_GUIDE.md`): How to use logging in every file
  - `logger.debug()`, `logger.info()`, `logger.error()`, etc.
  - Logs go to `logs/roofbot_YYYYMMDD.log`
  - View with: `tail -f logs/roofbot_*.log` or `make logs`

- **Git Workflow Guide** (`GIT_WORKFLOW.md`): How to use Git and GitHub
  - Basic commands: `git add .`, `git commit -m "message"`, `git push`
  - Or use shortcuts: `make git-commit`, `make git-push`

- **Phase 1 Plan**: What you'll build Thursday
  - Flask server receiving Twilio webhooks
  - Claude integration for intake questions
  - State management (remember each client)
  - Test end-to-end conversation

---

## 🛠️ Thursday's Makefile Shortcuts (Bookmark These)

Once setup.py runs, you'll have a Makefile with easy shortcuts:

```bash
make install    # Install dependencies (already done by setup.py)
make run        # Start the Flask server
make test       # Run tests
make logs       # View logs in real-time
make clean      # Remove cache files
make git-status # Check git status
make git-commit # Stage and commit (interactive)
make git-push   # Push to GitHub
make help       # See all commands
```

Use these all the time on Thursday!

---

## 📞 Thursday's Working Setup

When everything is done, your development loop will be:

1. **Edit code** in VS Code
2. **Run tests** (once we have them): `make test`
3. **Start server**: `make run` (in one Terminal tab)
4. **Test in phone**: Send message to Twilio number
5. **View logs**: `make logs` (in another Terminal tab)
6. **Commit changes**: `make git-commit MSG="Add feature X"`
7. **Push to GitHub**: `make git-push`

---

## ⏰ Timeline

**Before Thursday:**
- 5 min: Create GitHub account + repo
- 10 min: Replace setup.py with new version
- 5 min: Verify everything is ready

**Thursday:**
- 15 min: Run `python3 setup.py`
- 2 min: Link to GitHub
- 2-3 hours: Build Phase 1

---

## ✨ By the End of Thursday You'll Have

- ✅ Professional project structure
- ✅ Version control (Git + GitHub)
- ✅ Structured logging (see what's happening)
- ✅ Flask server receiving Twilio webhooks
- ✅ Claude integration for intake questions
- ✅ State persistence (remember clients)
- ✅ Working end-to-end test

---

## 🆘 If Something Doesn't Work

**"setup.py not found"**
- Make sure you created `setup.py` in the `roofbot` folder
- Check with: `ls -la setup.py`

**"Cannot connect to GitHub"**
- Verify your GitHub username and repo URL
- Check: `git remote -v`

**"Dependencies won't install"**
- Make sure virtual environment is activated: `source venv/bin/activate`
- Check Python version: `python3 --version` (should be 3.11+)

**"Anything else"**
- I'll be here Thursday to debug!
- Come back anytime with questions

---

## 📝 Quick Summary

| When | What | How Long |
|------|------|----------|
| **Before Thursday** | Create GitHub account, update setup.py | 20 min |
| **Thursday AM** | Run setup.py, link to GitHub | 20 min |
| **Thursday** | Build Phase 1 (Flask + Claude + state) | 2-3 hrs |
| **By EOD Thursday** | Working intake system, committed to GitHub | ✅ |

---

## Questions?

- See `LOGGING_GUIDE.md` for logging questions
- See `GIT_WORKFLOW.md` for Git questions
- See `README.md` for project overview
- Slack/message me anytime

**See you Thursday!** 🚀
