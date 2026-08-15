"""Initializes the call-log schema in hospital.db.

Run directly: python seed.py
Safe to re-run -- wipes and re-creates the calls/call_events tables each
time. Kept as a separate module (rather than inlining db.init_db(reset=True)
into agent.py) so agent.py's "seed.run()" call at the top of every job stays
unchanged from before -- see agent.py's entrypoint() docstring for why it
re-initializes on every job rather than trusting hospital.db to already be
in the right shape (the deployed container's filesystem isn't guaranteed to
carry it over between jobs).
"""

import db


def run():
    db.init_db(reset=True)
    print(f"Initialized call-log schema at {db.DB_PATH}")


if __name__ == "__main__":
    run()
