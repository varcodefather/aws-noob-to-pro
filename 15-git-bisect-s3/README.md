# Which commit broke our S3 handler?

Use a fresh directory on Linux with Bash, Git and Python 3. No cloud access needed. Run setup once. It refuses to overwrite an existing invoices directory. Each revision represents a change to a small example repository. Commit hashes vary.

```bash
bash setup.sh
cd invoices
git status
git log --oneline
python3 ../check.py
git switch --detach v1
python3 ../check.py
git switch main
git bisect start
git bisect bad
git bisect good v1
```

Run `python3 ../check.py` after each checkout. Mark both passing cases with `git bisect good` or a filename mismatch with `git bisect bad`. Use `git bisect skip` if you cannot test this revision. Stop once Git identifies first bad commit.

```bash
git bisect reset
git bisect start v2 v1
git bisect run python3 ../check.py
git show refs/bisect/bad
cat ../event.json
git bisect reset
nvim handler.py
```

Change return expression to `unquote_plus(obj["key"])`. Save with Esc then `:wq` and Enter. Verify with `python3 ../check.py --extra` and `git diff`.

This exercise isolates decoding for one direct S3 notification record. In production process each record, validate event shape and test actual reads separately. This check deliberately skips exceptions to isolate filename mismatches. Adapt exception handling for your project.

[Git bisect](https://git-scm.com/docs/git-bisect) · [S3 notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/notification-content-structure.html) · [Python URL parsing](https://docs.python.org/3/library/urllib.parse.html#urllib.parse.unquote_plus)
