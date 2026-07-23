# RoofBot Git Workflow Guide

This guide explains how to use Git and GitHub with the RoofBot project.

---

## What is Git?

Git is **version control**. It tracks every change you make to your code, so you can:
- ✅ See what changed and when
- ✅ Go back to an earlier version if you break something
- ✅ Collaborate with others
- ✅ Back up your code to GitHub

---

## Initial Setup (Before First Push)

### 1. Create a GitHub Account
Go to [github.com](https://github.com) and create a free account.

### 2. Create a New Repository on GitHub
1. Log in to GitHub
2. Click **+** (top-right) → **New repository**
3. Name it: `roofbot`
4. Description: "AI-powered intake system for roofing contractors"
5. **Do NOT** initialize with README, .gitignore, or license (we already have these)
6. Click **Create repository**
7. You'll see instructions—we don't need them (setup.py handles it)

### 3. Link Your Local Repo to GitHub
After `setup.py` runs and creates the local git repo, do this:

```bash
# Replace YOUR_USERNAME with your actual GitHub username
git remote add origin https://github.com/YOUR_USERNAME/roofbot.git

# Set main as default branch
git branch -M main

# Push to GitHub
git push -u origin main
```

Now your local repo is connected to GitHub.

---

## Daily Workflow

### Check What Changed
```bash
git status
```

Shows:
- Red files = modified but not staged
- Green files = staged and ready to commit
- Files in `client_states/` and `logs/` are ignored (not shown)

### Make Changes → Commit → Push

**Three-step process:**

#### Step 1: Stage Your Changes
```bash
# Stage specific files
git add src/app.py src/handlers/claude_handler.py

# Or stage everything
git add .
```

#### Step 2: Commit with a Message
```bash
git commit -m "Add Claude integration for intake flow"
```

**Good commit messages:**
- ✅ "Add WhatsApp photo support"
- ✅ "Fix Twilio webhook error handling"
- ✅ "Update logging format for debugging"
- ❌ "update code"
- ❌ "fix bug"
- ❌ "asdf"

#### Step 3: Push to GitHub
```bash
git push
```

Now your code is backed up on GitHub!

---

## Using Makefile Shortcuts

Instead of typing git commands, use the Makefile:

```bash
# Check status
make git-status

# Stage and commit (prompts for message)
make git-commit

# Push to GitHub
make git-push

# View commit history
make git-log
```

---

## Branching (For Larger Features)

If you're working on a big feature, create a branch so you don't break the main code:

```bash
# Create and switch to a new branch
git checkout -b feature/voice-support

# Make your changes, commit, and push
git add .
git commit -m "Add voice message transcription"
git push origin feature/voice-support

# When done, switch back to main
git checkout main

# Merge your branch into main
git merge feature/voice-support

# Push to GitHub
git push

# Delete the branch (optional)
git branch -d feature/voice-support
```

---

## Viewing History

### See Recent Commits
```bash
git log --oneline
```

Shows the 10 most recent commits:
```
a1b2c3d Add Claude integration
e4f5g6h Update logging
i7j8k9l Initial commit
```

### See What Changed in a Commit
```bash
git show a1b2c3d
```

Shows the exact lines that changed.

### See All Changes Since Last Commit
```bash
git diff
```

---

## Undoing Mistakes

### Undo Unstaged Changes
```bash
# Discard changes to a file
git checkout src/app.py

# Discard all changes
git checkout .
```

### Undo a Commit (Keep Changes)
```bash
git reset HEAD~1
```

This moves your last commit back—the changes are still there, just unstaged.

### Undo a Commit (Discard Changes)
```bash
git revert HEAD
```

This creates a new commit that reverses the changes. (Better for shared code.)

### Go Back to an Earlier Commit
```bash
# See the commit hash
git log --oneline

# Go back to that commit
git checkout a1b2c3d
```

---

## GitHub Features

### View Your Code Online
Go to `https://github.com/YOUR_USERNAME/roofbot`

You'll see:
- File structure
- All commits
- Recent changes

### Collaborating (When You're Ready)
1. Click **Settings** → **Collaborators**
2. Add your friend's GitHub username
3. They can now push code too

### Viewing Issues/Pull Requests (Future)
For now, just use GitHub to:
- ✅ Back up your code
- ✅ See commit history
- ✅ Review what changed when

Later, use for:
- Issues (bug tracker)
- Pull Requests (code review)
- Releases (versioning)

---

## `.env` and Secrets

**Important:** Your `.env` file is in `.gitignore`, so it NEVER goes to GitHub.

This means:
- ✅ Your API keys are safe
- ✅ Everyone can see the project structure
- ✅ New collaborators copy `.env.example` and fill in their own credentials

---

## Workflow Example (Thursday)

Here's how you'll use Git on Thursday:

```bash
# 1. After setup.py, you already have a git repo with initial commit

# 2. Create your first files (app.py, claude_handler.py, etc.)
code src/app.py

# 3. Check what you changed
git status

# 4. Stage and commit
git add .
git commit -m "Implement basic Flask webhook handler"

# 5. Push to GitHub
git push

# 6. View on GitHub
# Open https://github.com/YOUR_USERNAME/roofbot in browser
```

Repeat this for each major feature:
- Commit 1: "Add Flask webhook for SMS/WhatsApp"
- Commit 2: "Integrate Claude for intake questions"
- Commit 3: "Add state management for client conversations"
- Commit 4: "Add photo analysis with Claude vision"
- etc.

---

## Common Issues

### "fatal: not a git repository"
```bash
# You're in the wrong folder or git isn't initialized
cd roofbot
git status
```

### "error: Your local changes to the following files would be overwritten"
```bash
# You have unstaged changes
git add .
git commit -m "Save work before pulling"
git push
```

### "fatal: The current branch main has no upstream branch"
```bash
# First push to a new branch
git push -u origin main
```

### "error: failed to push some refs"
```bash
# GitHub has changes you don't have locally
git pull
# Then push again
git push
```

---

## Best Practices

✅ **DO:**
- Commit early and often (even small changes)
- Write clear commit messages
- Use branches for big features
- Push to GitHub daily (backup!)
- Check `git status` before committing

❌ **DON'T:**
- Commit `.env` or secrets
- Commit `venv/` or `__pycache__/`
- Wait too long between commits
- Write "fix" or "update" as commit messages
- Force push to main (`git push --force`) unless you know what you're doing

---

## Useful Commands Reference

```bash
# Status
git status                    # See what changed
git log --oneline            # See commit history
git diff                      # See detailed changes

# Staging & Committing
git add .                     # Stage everything
git add src/app.py           # Stage specific file
git commit -m "message"       # Commit with message
git commit -am "message"      # Stage and commit at once

# Pushing & Pulling
git push                      # Push to GitHub
git push origin main         # Push specific branch
git pull                     # Pull changes from GitHub

# Branching
git branch                   # See branches
git checkout -b feature/x    # Create and switch to branch
git merge feature/x          # Merge branch into current
git branch -d feature/x      # Delete branch

# Undoing
git checkout src/app.py      # Discard changes to file
git reset HEAD~1             # Undo last commit (keep changes)
git revert HEAD              # Undo last commit (create new commit)

# Remote
git remote -v                # See GitHub connections
git remote add origin URL    # Connect to GitHub
```

---

## Thursday Checklist

- [ ] Create GitHub account
- [ ] Create `roofbot` repository on GitHub
- [ ] Run `setup.py` (creates local git repo)
- [ ] Link to GitHub: `git remote add origin ...`
- [ ] Push initial commit: `git push -u origin main`
- [ ] View on GitHub: `https://github.com/YOUR_USERNAME/roofbot`
- [ ] Make code changes
- [ ] Commit and push regularly
- [ ] Check GitHub to see your commits

---

## Questions?

- GitHub Help: [github.com/git-guides](https://github.com/git-guides)
- Git Docs: [git-scm.com](https://git-scm.com)
- Run: `git help COMMAND` for any command
