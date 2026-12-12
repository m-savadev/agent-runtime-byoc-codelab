"""Deletes the deployed agent (and its sessions), even if agent_resource_name.txt was lost."""

from common import NAME_FILE, client, find_agent, load_env, run


def main() -> None:
    load_env()
    name = NAME_FILE.read_text().strip() if NAME_FILE.exists() else find_agent()
    if not name:
        print("No agent deployed with the SDK: nothing to delete.")
        return
    print(f"Deleting {name} ...")
    try:
        client().agent_engines.delete(name=name, force=True)  # force also removes sessions
    except Exception as exc:  # already gone, or no permission
        if "404" in str(exc) or "NOT_FOUND" in str(exc):
            print("Already deleted.")
        else:
            raise
    NAME_FILE.unlink(missing_ok=True)
    print("✓ Agent deleted")


if __name__ == "__main__":
    run(main)
