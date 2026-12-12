"""Deletes the deployed agent and its sessions, plus any leftover agents with the same name.

Leftovers come from deploys that were cut off or whose container never started.
"""

from common import NAME_FILE, client, find_agents, load_env, run


def main() -> None:
    load_env()
    names = find_agents()
    if NAME_FILE.exists():
        saved = NAME_FILE.read_text().strip()
        names = [saved] + [n for n in names if n != saved]
    if not names:
        print("No agent deployed with the SDK: nothing to delete.")
        return
    for name in names:
        print(f"Deleting {name} ...")
        try:
            client().agent_engines.delete(name=name, force=True)  # force also removes sessions
        except Exception as exc:  # already gone, or no permission
            if "404" in str(exc) or "NOT_FOUND" in str(exc):
                print("  Already deleted.")
            else:
                raise
    NAME_FILE.unlink(missing_ok=True)
    print(f"✓ Deleted {len(names)} agent{'s' if len(names) > 1 else ''}")


if __name__ == "__main__":
    run(main)
