# Django Signals — Synchronous, Threading & Transaction Behavior

A runnable Django project that proves, with executed code, three default
behaviors of Django signals (`django.db.models.signals.post_save`):

1. They run **synchronously**.
2. They run on the **same thread** as the caller.
3. They run inside the **same database transaction** as the caller.

## Project layout

```
signals_demo/
    manage.py
    signals_demo/          # project config (settings, urls, wsgi)
    demo/
        models.py          # DemoModel + SignalLog
        signals.py          # the post_save receiver used in all 3 proofs
        apps.py             # connects signals.py on app startup
        management/commands/demonstrate_signals.py   # runs all 3 experiments
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install django==3.2.25
python manage.py migrate
```

## Run the proofs

```bash
python manage.py demonstrate_signals
```

This single command runs all three experiments back to back and prints a
`CONCLUSION:` line for each. The full design is in
`demo/management/commands/demonstrate_signals.py`; the receiver it relies
on is in `demo/signals.py`. The logic for each proof:

### Q1 — Synchronous or asynchronous?
The receiver `time.sleep(3)`s only when triggered by an object named
`'sleep_test'`. We time `DemoModel.objects.create(name='sleep_test')` from
the calling code. If signals were asynchronous (fire-and-forget, e.g. via a
background thread or task queue), `.create()` would return almost
immediately, well under 3 seconds, while the receiver kept sleeping in the
background. Instead, `.create()` consistently takes **~3.0 seconds** to
return, proving the caller is blocked until the receiver finishes —
i.e. synchronous execution.

### Q2 — Same thread as the caller?
We capture `threading.get_ident()` in the calling code, then temporarily
attach a second receiver that captures `threading.get_ident()` from inside
the signal handler. Both IDs are identical in the output, proving the
receiver executes on the caller's own thread rather than being dispatched
to a worker thread.

### Q3 — Same DB transaction as the caller?
Inside a `transaction.atomic()` block we create a `DemoModel`, which
triggers the receiver to write a `SignalLog` row. We then deliberately
raise an exception to force Django to roll back the entire `atomic()`
block. After the rollback, **neither** the `DemoModel` row **nor** the
`SignalLog` row written by the receiver exist in the database. If the
receiver had committed its write independently (a separate transaction),
the `SignalLog` row would have survived the caller's rollback. Because it
didn't survive, the receiver's write must have been part of the same,
still-open transaction as the caller.

## Notes
- Tested against Django 3.2.25 (matching the linked docs) with the default
  SQLite backend.
- `demo/signals.py` connects via the `@receiver` decorator, and
  `demo/apps.py.ready()` imports that module so the connection is made
  when the app registry is populated — the standard Django pattern.
